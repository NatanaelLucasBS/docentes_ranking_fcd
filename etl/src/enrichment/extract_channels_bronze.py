#!/usr/bin/env python3
"""
Extrator da Camada Bronze de Canais de Comunicação Ativos (Fase 2 / Etapa a — Parte 2).

Fontes Públicas e Institucionais Coletadas para `data/bronze/canais-externos/`:
1. Portal Público do Docente no SIGAA UFRN (`sigaa.ufrn.br/sigaa/public/docente/portal.jsf?siape=...`):
   Extrai metadados públicos declarados pelo próprio docente (Currículo Lattes, GitHub,
   YouTube, LinkedIn, Google Scholar, ORCID, ResearchGate, página pessoal/disciplinas,
   foto personalizada e descrição profissional).
2. OpenAlex API (`api.openalex.org`):
   Extrai autores institucionalmente afiliados à UFRN (perfis OpenAlex, ORCID verificado,
   total de obras indexadas, citações e obras em acesso aberto).
3. GitHub Public Search API (`api.github.com/search/users`):
   Busca complementar de contas acadêmicas explicitamente vinculadas à UFRN/IMD/DIMAp/DCA/ECT.

Conformidade Medallion:
Salva exclusivamente artefatos brutos estruturados (JSONL/JSON) e manifesto SHA-256 em
`data/bronze/canais-externos/`, sem aplicar regras de pontuação da Fase 3.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import html
import http.client
import json
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.io_utils import BRONZE_DIR, SILVER_DIR, read_utf8_csv, sha256_file  # noqa: E402

SILVER_DOCENTES = SILVER_DIR / "silver_dim_docentes.csv"
BRONZE_CHANNELS_DIR = BRONZE_DIR / "canais-externos"

USER_AGENT = "RankingDocentesUFRN-AcademicETL/1.0 (mailto:pesquisa.dados@ufrn.edu.br)"
URL_REGEX = re.compile(r"https?://[^\s\"'<>)\]]+", re.IGNORECASE)
BARE_DOMAIN_REGEX = re.compile(
    r"\b((?:www\.)?(?:github\.com|gitlab\.com|[a-z0-9-]+\.github\.io|youtube\.com|youtu\.be|"
    r"linkedin\.com/in|lattes\.cnpq\.br|orcid\.org|scholar\.google\.[a-z.]+|researchgate\.net)"
    r"/[^\s\"'<>)\]]*)",
    re.IGNORECASE,
)


class PublicChannelsBronzeExtractor:
    def __init__(self, out_dir: Path = BRONZE_CHANNELS_DIR) -> None:
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self._ssl_default = ssl.create_default_context()
        self._ssl_unverified = ssl._create_unverified_context()

    def fetch_bytes(self, url: str, timeout: int = 25, extra_headers: dict[str, str] | None = None) -> tuple[int, bytes]:
        headers = {"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Encoding": "gzip"}
        if extra_headers:
            headers.update(extra_headers)
        req = urllib.request.Request(url, headers=headers)

        def _read_resp(resp) -> tuple[int, bytes]:
            data = resp.read()
            if (resp.headers.get("Content-Encoding") or "").lower() == "gzip" or data[:2] == b"\x1f\x8b":
                try:
                    data = gzip.decompress(data)
                except Exception:
                    pass
            return resp.status, data

        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self._ssl_default) as resp:
                return _read_resp(resp)
        except urllib.error.HTTPError as he:
            return he.code, he.read() if he.fp else b""
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, ssl.SSLError):
                with urllib.request.urlopen(req, timeout=timeout, context=self._ssl_unverified) as resp:
                    return _read_resp(resp)
            raise

    def fetch_json(self, url: str, timeout: int = 30) -> dict[str, Any]:
        status, raw = self.fetch_bytes(url, timeout=timeout, extra_headers={"Accept": "application/json"})
        if status != 200:
            raise RuntimeError(f"HTTP {status} ao consultar {url}")
        return json.loads(raw.decode("utf-8", errors="replace"))

    def parse_sigaa_portal_html(self, siape: str, id_servidor: int, raw_bytes: bytes) -> dict[str, Any]:
        # SIGAA UFRN geralmente responde em ISO-8859-1 ou UTF-8
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1", errors="replace")

        unescaped = (
            html.unescape(text)
            .replace("\\u003d", "=")
            .replace("\\u0026", "&")
            .replace("\\/", "/")
        )
        lower = unescaped.lower()

        is_valid_page = ("portal público" in lower or "perfil pessoal" in lower or "docente" in lower) and (
            "não foi encontrado" not in lower
        )
        has_custom_photo = ("verfoto" in lower or "/sigaa/verfoto" in lower) and ("no_picture" not in lower)

        # Extrai URLs de canais relevantes em hrefs e no texto livre do perfil docente
        found_urls: set[str] = set()
        for m in URL_REGEX.findall(unescaped):
            cleaned = m.split("\\u00")[0].rstrip(".,;:!?)#\"'")
            low_u = cleaned.lower()
            if low_u.startswith("https://file:") or low_u.startswith("http://file:"):
                continue
            if any(
                skip in low_u
                for skip in (
                    "sigaa.ufrn.br/sigaa/css",
                    "sigaa.ufrn.br/shared",
                    "sigaa.ufrn.br/sigaa/javascript",
                    "sigaa.ufrn.br/sigaa/img",
                    "sigaa.ufrn.br/sigaa/public/docente/portal.jsf",
                    "ufrn.br/img",
                    "ufrn.br/institucional/politica-",
                    "w3.org/",
                    "java.sun.com",
                    "jboss.org",
                    "sistemas.ufrn.br/download",
                    "arquivos.info.ufrn.br",
                    "doi.org/",
                    "onlinelibrary.wiley.com",
                    "sciencedirect.com",
                    "springer.com/article",
                    "scielo.br",
                    "periodicos.",
                )
            ):
                continue
            found_urls.add(cleaned)

        for m in BARE_DOMAIN_REGEX.findall(unescaped):
            cleaned = m.rstrip(".,;:!?)")
            found_urls.add("https://" + cleaned.lstrip("/"))

        # Verifica se há descrição pessoal preenchida
        has_bio = False
        bio_snippet = ""
        bio_match = re.search(
            r"(?:Perfil Pessoal|Descrição Pessoal).*?<(?:dd|p|div|td)[^>]*>(.*?)</(?:dd|p|div|td)>",
            unescaped,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if bio_match:
            plain_bio = " ".join(re.sub(r"<[^>]+>", " ", bio_match.group(1)).split())
            if len(plain_bio) > 25 and "não informad" not in plain_bio.lower():
                has_bio = True
                bio_snippet = plain_bio[:300]

        return {
            "id_servidor": id_servidor,
            "siape": siape,
            "portal_url": f"https://sigaa.ufrn.br/sigaa/public/docente/portal.jsf?siape={siape}",
            "page_reachable": is_valid_page and len(raw_bytes) > 1500,
            "has_custom_photo": has_custom_photo,
            "has_personal_bio": has_bio,
            "bio_snippet": bio_snippet,
            "extracted_external_urls": sorted(found_urls),
        }

    def extract_sigaa_portals(self, docentes: list[dict[str, str]], max_workers: int = 24) -> Path:
        out_jsonl = self.out_dir / "sigaa_portais_docentes_raw.jsonl"
        existing_siapes: set[str] = set()
        if out_jsonl.exists():
            with open(out_jsonl, "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        try:
                            rec = json.loads(line)
                            if rec.get("siape"):
                                existing_siapes.add(str(rec["siape"]))
                        except json.JSONDecodeError:
                            pass

        pending = [d for d in docentes if d["siape"] not in existing_siapes]
        print(
            f"[Fase 2 -> Bronze] Portais SIGAA: {len(existing_siapes)} em cache, {len(pending)} pendentes...",
            flush=True,
        )
        if not pending:
            return out_jsonl

        tls_local = threading.local()

        def _get_conn() -> http.client.HTTPSConnection:
            conn = getattr(tls_local, "conn", None)
            if conn is None:
                conn = http.client.HTTPSConnection(
                    "sigaa.ufrn.br",
                    port=443,
                    timeout=10,
                    context=self._ssl_unverified,
                )
                tls_local.conn = conn
            return conn

        def _worker(doc: dict[str, str]) -> dict[str, Any]:
            siape = doc["siape"]
            sid = int(doc["id_servidor"])
            path = f"/sigaa/public/docente/portal.jsf?siape={siape}"
            full_url = f"https://sigaa.ufrn.br{path}"
            headers = {
                "User-Agent": USER_AGENT,
                "Accept": "text/html,*/*",
                "Accept-Encoding": "gzip",
                "Connection": "keep-alive",
            }
            for attempt in range(2):
                try:
                    conn = _get_conn()
                    conn.request("GET", path, headers=headers)
                    resp = conn.getresponse()
                    raw = resp.read()
                    status = resp.status
                    if (resp.getheader("Content-Encoding") or "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                        try:
                            raw = gzip.decompress(raw)
                        except Exception:
                            pass
                    if status == 200 and raw:
                        return self.parse_sigaa_portal_html(siape, sid, raw)
                    # Em caso de redirect ou erro HTTP, reinicia conexão da thread
                    conn.close()
                    tls_local.conn = None
                except Exception as exc:
                    try:
                        if getattr(tls_local, "conn", None):
                            tls_local.conn.close()
                    except Exception:
                        pass
                    tls_local.conn = None
                    if attempt == 1:
                        return {
                            "id_servidor": sid,
                            "siape": siape,
                            "portal_url": full_url,
                            "page_reachable": False,
                            "has_custom_photo": False,
                            "has_personal_bio": False,
                            "bio_snippet": "",
                            "extracted_external_urls": [],
                            "error": str(exc),
                        }
            return {
                "id_servidor": sid,
                "siape": siape,
                "portal_url": full_url,
                "page_reachable": False,
                "has_custom_photo": False,
                "has_personal_bio": False,
                "bio_snippet": "",
                "extracted_external_urls": [],
            }

        completed = 0
        t0 = time.time()
        with open(out_jsonl, "a", encoding="utf-8") as out_fh:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [pool.submit(_worker, doc) for doc in pending]
                for fut in concurrent.futures.as_completed(futures):
                    res = fut.result()
                    out_fh.write(json.dumps(res, ensure_ascii=False) + "\n")
                    completed += 1
                    if completed % 250 == 0 or completed == len(pending):
                        out_fh.flush()
                        rate = completed / max(0.1, time.time() - t0)
                        print(
                            f"  -> SIGAA processados: {completed}/{len(pending)} ({rate:.1f} pag/s)",
                            flush=True,
                        )
        return out_jsonl

    def extract_openalex_ufrn_authors(self) -> Path:
        out_json = self.out_dir / "openalex_ufrn_authors_raw.json"
        if out_json.exists() and out_json.stat().st_size > 1000:
            print(f"[Fase 2 -> Bronze] OpenAlex UFRN já em cache: {out_json}", flush=True)
            return out_json

        print("[Fase 2 -> Bronze] Buscando ID institucional da UFRN na OpenAlex...", flush=True)
        inst_search = self.fetch_json(
            "https://api.openalex.org/institutions?search=Universidade+Federal+do+Rio+Grande+do+Norte&per-page=5"
        )
        results = inst_search.get("results", [])
        if not results:
            raise RuntimeError("Instituição UFRN não encontrada na OpenAlex")
        ufrn_inst_id = results[0]["id"]  # Ex: https://openalex.org/I...
        print(f"  -> Instituição OpenAlex identificada: {ufrn_inst_id} ({results[0].get('display_name')})", flush=True)

        authors: list[dict[str, Any]] = []
        # Usa paginação padrão (page=1..45, até 9.000 autores da UFRN ordenados por produção),
        # que não exige api_key como o modo cursor na API OpenAlex atual.
        for page_num in range(1, 46):
            q_params = urllib.parse.urlencode(
                {
                    "filter": f"last_known_institutions.id:{ufrn_inst_id},works_count:>1",
                    "sort": "works_count:desc",
                    "per-page": 200,
                    "page": page_num,
                    "select": "id,orcid,display_name,display_name_alternatives,works_count,cited_by_count,summary_stats",
                }
            )
            url = f"https://api.openalex.org/authors?{q_params}"
            status, raw = self.fetch_bytes(url, timeout=45, extra_headers={"Accept": "application/json"})
            if status != 200 or not raw:
                print(f"  -> OpenAlex encerrou paginação na página {page_num} (HTTP {status}).", flush=True)
                break
            payload = json.loads(raw.decode("utf-8", errors="replace"))
            batch = payload.get("results", [])
            if not batch:
                break
            authors.extend(batch)
            if page_num % 5 == 0:
                print(f"  -> OpenAlex páginas={page_num}, autores acumulados={len(authors)}", flush=True)
            if len(batch) < 200:
                break
            time.sleep(0.15)

        with open(out_json, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "institution_id": ufrn_inst_id,
                    "total_authors": len(authors),
                    "authors": authors,
                },
                fh,
                ensure_ascii=False,
            )
        print(f"[Fase 2 -> Bronze] OpenAlex salvo: {len(authors)} autores afiliados à UFRN.", flush=True)
        return out_json

    def extract_github_ufrn_accounts(self) -> Path:
        out_json = self.out_dir / "github_ufrn_users_raw.json"
        if out_json.exists() and out_json.stat().st_size > 200:
            print(f"[Fase 2 -> Bronze] GitHub UFRN já em cache: {out_json}", flush=True)
            return out_json

        print("[Fase 2 -> Bronze] Consultando perfis públicos GitHub vinculados à UFRN...", flush=True)
        queries = [
            "UFRN in:bio",
            "Universidade Federal do Rio Grande do Norte in:bio",
            "IMD UFRN in:bio",
            "DIMAp in:bio",
            "UFRN in:company",
        ]
        users_by_login: dict[str, dict[str, Any]] = {}
        for q in queries:
            enc_q = urllib.parse.quote(q)
            url = f"https://api.github.com/search/users?q={enc_q}&per_page=100"
            status, raw = self.fetch_bytes(
                url,
                timeout=25,
                extra_headers={"Accept": "application/vnd.github+json"},
            )
            if status == 200 and raw:
                data = json.loads(raw.decode("utf-8", errors="replace"))
                for item in data.get("items", []):
                    users_by_login[item["login"]] = {
                        "login": item.get("login"),
                        "html_url": item.get("html_url"),
                        "type": item.get("type"),
                        "api_url": item.get("url"),
                    }
            time.sleep(1.2)

        # Busca detalhes (nome completo, bio, blog, public_repos) até o limite seguro sem autenticação (~45 perfis)
        # ou mais caso haja token GITHUB_API_TOKEN no ambiente
        gh_token = os.environ.get("GITHUB_API_TOKEN", "").strip()
        extra_hdr = {"Accept": "application/vnd.github+json"}
        if gh_token:
            extra_hdr["Authorization"] = f"Bearer {gh_token}"
        max_detail = 300 if gh_token else 45

        detailed_users: list[dict[str, Any]] = []
        for idx, u in enumerate(list(users_by_login.values())[:max_detail]):
            status, raw = self.fetch_bytes(u["api_url"], timeout=20, extra_headers=extra_hdr)
            if status == 200 and raw:
                d = json.loads(raw.decode("utf-8", errors="replace"))
                detailed_users.append(
                    {
                        "login": d.get("login"),
                        "name": d.get("name"),
                        "company": d.get("company"),
                        "blog": d.get("blog"),
                        "location": d.get("location"),
                        "bio": d.get("bio"),
                        "public_repos": d.get("public_repos", 0),
                        "followers": d.get("followers", 0),
                        "html_url": d.get("html_url"),
                    }
                )
            elif status == 403:
                # Rate limit atingido no modo anônimo
                break
            time.sleep(0.15 if gh_token else 0.4)

        with open(out_json, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "search_candidates_count": len(users_by_login),
                    "detailed_profiles_count": len(detailed_users),
                    "detailed_profiles": detailed_users,
                },
                fh,
                ensure_ascii=False,
                indent=2,
            )
        print(
            f"[Fase 2 -> Bronze] GitHub salvo: {len(users_by_login)} candidatos, {len(detailed_users)} perfis detalhados.",
            flush=True,
        )
        return out_json


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrator Bronze de Canais Ativos dos Docentes UFRN")
    parser.add_argument("--probe", action="store_true", help="Testa conectividade e parsing em 2 amostras rápidas")
    parser.add_argument("--extract-all", action="store_true", help="Executa coleta completa para data/bronze/canais-externos/")
    args = parser.parse_args()

    docentes = read_utf8_csv(SILVER_DOCENTES)

    extractor = PublicChannelsBronzeExtractor()

    if args.probe:
        sample = docentes[0]
        url = f"https://sigaa.ufrn.br/sigaa/public/docente/portal.jsf?siape={sample['siape']}"
        st, raw = extractor.fetch_bytes(url, timeout=20)
        parsed = extractor.parse_sigaa_portal_html(sample["siape"], int(sample["id_servidor"]), raw)
        oa = extractor.fetch_json(
            "https://api.openalex.org/institutions?search=Universidade+Federal+do+Rio+Grande+do+Norte&per-page=1"
        )
        print("PROBE SIGAA HTTP:", st, "bytes:", len(raw), "parsed:", parsed)
        print("PROBE OPENALEX:", oa["results"][0]["id"], oa["results"][0]["display_name"], "works:", oa["results"][0]["works_count"])
        return

    if args.extract_all:
        p_oa = extractor.extract_openalex_ufrn_authors()
        p_gh = extractor.extract_github_ufrn_accounts()
        p_sigaa = extractor.extract_sigaa_portals(docentes, max_workers=24)

        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "layer": "BRONZE_EXTERNAL_CHANNELS",
            "files": [
                {"name": p.name, "path": str(p), "size_bytes": p.stat().st_size, "sha256": sha256_file(p)}
                for p in (p_oa, p_gh, p_sigaa)
                if p.exists()
            ],
        }
        mpath = BRONZE_CHANNELS_DIR / "manifest_channels_bronze.json"
        with open(mpath, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=2)
        print(f"[Fase 2 -> Bronze] Manifesto salvo em {mpath}", flush=True)
        return

    parser.print_help()


if __name__ == "__main__":
    main()
