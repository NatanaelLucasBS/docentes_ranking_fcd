#!/usr/bin/env python3
"""
Transformação Bronze -> Silver de Canais de Comunicação Ativos (Fase 2 / Etapa a — Parte 2).

Lê os artefatos brutos de `data/bronze/canais-externos/` (OpenAlex UFRN, GitHub UFRN e
Portais Públicos SIGAA) + URLs de grupos de pesquisa da Fase 1, higieniza, classifica por
plataforma e grava `data/silver/silver_dim_canais_comunicacao.csv` (100% compatível com
`dim_canal_comunicacao` do PostgreSQL Star Schema).
"""

from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.io_utils import BRONZE_DIR, SILVER_DIR, norm_text, read_utf8_csv, write_utf8_csv  # noqa: E402

BRONZE_CHANNELS_DIR = BRONZE_DIR / "canais-externos"


def split_concatenated_urls(raw_url: str) -> list[str]:
    """Separa URLs coladas sem espaço pelo docente (ex: 'https://linkedin.../https://x.com/...')."""
    if not raw_url:
        return []
    u = html.unescape(raw_url).replace("\n", " ").replace("\r", " ").replace("\t", " ")
    # Insere espaço antes de http(s):// colado no meio da string
    u = re.sub(r"(?<!^)(https?://)", r" \1", u, flags=re.IGNORECASE)
    return [tok.strip() for tok in u.split() if tok.strip()]


def classify_external_url(raw_url: str) -> tuple[str, str] | None:
    """
    Classifica e higieniza uma URL externa encontrada no perfil do docente.
    Retorna `(plataforma, url_canonica)` ou `None` se for link irrelevante/inválido.
    """
    if not raw_url:
        return None
    u = (
        html.unescape(raw_url)
        .strip()
        .replace("\\u003d", "=")
        .replace("\\u0026", "&")
        .replace("\\/", "/")
    )
    u = re.split(r"[\s<>\"']", u)[0]
    for suffix in ("&quot", "&amp"):
        if u.endswith(suffix):
            u = u[: -len(suffix)]
    u = u.rstrip(".,;:!?)#\"'")
    if u.startswith("www."):
        u = "https://" + u
    if not (u.startswith("http://") or u.startswith("https://")):
        return None
    if len(u) < 12 or " " in u:
        return None

    low = u.lower()
    # Ignora buscas genéricas do YouTube/Google ou arquivos locais
    if "youtube.com/results?" in low or "google.com/search" in low or "file:///" in low:
        return None

    if "lattes.cnpq.br/" in low or "buscatextual.cnpq.br/" in low:
        m = re.search(r"lattes\.cnpq\.br/(\d{16})", low)
        if m:
            return ("LATTES", f"http://lattes.cnpq.br/{m.group(1)}")
        m2 = re.search(r"[?&]id=([A-Za-z0-9]+)", u)
        if m2:
            return ("LATTES", f"http://buscatextual.cnpq.br/buscatextual/visualizacv.do?id={m2.group(1)}")
        return ("LATTES", u)

    if "github.com/" in low or ".github.io" in low or "gitlab.com/" in low:
        if any(
            bad in low
            for bad in (
                "github.com/login",
                "github.com/join",
                "github.com/features",
                "qualitativedatarepository.github.io",
            )
        ):
            return None
        return ("GITHUB", u)

    if "youtube.com/" in low or "youtu.be/" in low:
        # Aceita canais (@handle, /channel/, /c/, /user/), playlists de aulas ou vídeos educativos
        if low in {"https://www.youtube.com", "https://youtube.com", "http://www.youtube.com"}:
            return None
        if low.endswith("watch?v") or low.endswith("watch?v="):
            return None
        return ("YOUTUBE", u)

    if "linkedin.com/in/" in low or "linkedin.com/pub/" in low or "linkedin.com/company/" in low:
        return ("LINKEDIN", u)

    if "orcid.org/" in low:
        m = re.search(r"(\d{4}-\d{4}-\d{4}-\d{3}[0-9xX])", u)
        if m:
            return ("ORCID", f"https://orcid.org/{m.group(1).upper()}")
        return None

    if "scholar.google." in low:
        return ("SCHOLAR", u)

    if "researchgate.net/profile/" in low or "researchgate.net/scientific-contributions/" in low:
        return ("RESEARCHGATE", u)

    # Portais acadêmicos de laboratórios / departamentos (.ufrn.br ou sites pessoais docentes)
    if ".ufrn.br" in low and not any(
        skip in low
        for skip in (
            "sigaa.ufrn.br",
            "sigrh.ufrn.br",
            "sipac.ufrn.br",
            "periodicos.ufrn.br",
            "repositorio.ufrn.br",
            "ufrn.br/imprensa",
            "ufrn.br/institucional",
        )
    ):
        if low not in {"http://www.ufrn.br", "https://www.ufrn.br", "http://ufrn.br", "https://ufrn.br"}:
            return ("PORTAL_ACADEMICO", u)

    return None


def main() -> None:
    docentes = read_utf8_csv(SILVER_DIR / "silver_resumo_carreira_docente.csv")

    name_to_docentes: dict[str, list[dict[str, str]]] = defaultdict(list)
    by_sid: dict[int, dict[str, str]] = {}
    for d in docentes:
        sid = int(d["id_servidor"])
        by_sid[sid] = d
        name_to_docentes[norm_text(d["nome_completo"], alnum_only=True)].append(d)

    # Armazena canais únicos por (id_servidor, plataforma)
    # Valor: dict(url_canal, verificado_ativo, metrica_principal, descricao_curta)
    channels_by_doc_plat: dict[tuple[int, str], dict[str, Any]] = {}
    now_iso = datetime.now(timezone.utc).isoformat()

    def _register(sid: int, plat: str, url: str, metrica: int, desc: str) -> None:
        key = (sid, plat)
        prev = channels_by_doc_plat.get(key)
        if prev is None or metrica > prev["metrica_principal"]:
            channels_by_doc_plat[key] = {
                "id_servidor": sid,
                "plataforma": plat,
                "url_canal": url[:500],
                "verificado_ativo": True,
                "metrica_principal": int(metrica),
                "descricao_curta": desc[:240],
                "ultima_coleta": now_iso,
            }

    # 1. Sementes de homepages válidas de Grupos de Pesquisa (Fase 1)
    for d in docentes:
        sid = int(d["id_servidor"])
        hp = (d.get("url_homepage_grupo_pesquisa") or "").strip()
        if hp and "." in hp and hp.lower() not in {"www", "www.", "http://", "https://"}:
            classified = classify_external_url(hp)
            if classified:
                plat, clean_url = classified
                _register(sid, plat, clean_url, 1, "Homepage registrada na base de Grupos de Pesquisa UFRN")

    # 2. Portais Públicos SIGAA (HTML bruto parseado em JSONL)
    sigaa_jsonl = BRONZE_CHANNELS_DIR / "sigaa_portais_docentes_raw.jsonl"
    sigaa_sampled = set()
    sigaa_reachable = set()
    if sigaa_jsonl.exists():
        with open(sigaa_jsonl, "r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                sid = int(rec["id_servidor"])
                if sid not in by_sid:
                    continue
                sigaa_sampled.add(sid)
                if not rec.get("page_reachable"):
                    continue
                sigaa_reachable.add(sid)

                raw_ext_urls = rec.get("extracted_external_urls") or []
                ext_urls: list[str] = []
                for ru in raw_ext_urls:
                    ext_urls.extend(split_concatenated_urls(ru))
                yt_video_count = 0
                first_yt_url = ""
                for u in ext_urls:
                    classified = classify_external_url(u)
                    if not classified:
                        continue
                    plat, clean_url = classified
                    if plat == "YOUTUBE":
                        yt_video_count += 1
                        # Prefere URL de canal (@ ou /channel/) sobre vídeo avulso se existir
                        if not first_yt_url or "/channel/" in clean_url or "/@" in clean_url or "/c/" in clean_url:
                            first_yt_url = clean_url
                    else:
                        _register(sid, plat, clean_url, 1, f"Canal público declarado no Portal Docente SIGAA ({plat})")

                if yt_video_count > 0 and first_yt_url:
                    _register(
                        sid,
                        "YOUTUBE",
                        first_yt_url,
                        yt_video_count,
                        f"Canal/aulas em vídeo vinculadas no Portal SIGAA ({yt_video_count} links)",
                    )

                # Registra o próprio Portal Público SIGAA quando ativo/acessível
                if rec.get("page_reachable"):
                    completeness = (
                        1
                        + (1 if rec.get("has_custom_photo") else 0)
                        + (1 if rec.get("has_personal_bio") else 0)
                        + (1 if len(ext_urls) > 0 else 0)
                    )
                    _register(
                        sid,
                        "SIGAA",
                        rec["portal_url"],
                        completeness,
                        "Portal Público Institucional Docente UFRN ativo",
                    )

    # 3. OpenAlex Institutional Authors (Obras abertas, citações e ORCID verificado)
    oa_path = BRONZE_CHANNELS_DIR / "openalex_ufrn_authors_raw.json"
    if oa_path.exists():
        oa_data = json.loads(oa_path.read_text(encoding="utf-8"))
        for author in oa_data.get("authors", []):
            cand_names = [author.get("display_name") or ""] + list(author.get("display_name_alternatives") or [])
            matched_sid: int | None = None
            for nm in cand_names:
                n_clean = norm_text(nm, alnum_only=True)
                matches = name_to_docentes.get(n_clean, [])
                if len(matches) == 1:
                    matched_sid = int(matches[0]["id_servidor"])
                    break
            if not matched_sid:
                continue

            works = int(author.get("works_count") or 0)
            cited = int(author.get("cited_by_count") or 0)
            h_idx = int((author.get("summary_stats") or {}).get("h_index") or 0)
            oa_url = author.get("id") or ""
            if oa_url and works > 0:
                _register(
                    matched_sid,
                    "OPENALEX",
                    oa_url,
                    works,
                    f"Perfil bibliográfico aberto ({works} obras, {cited} citações, h-index {h_idx})",
                )
            orcid_url = author.get("orcid") or ""
            if orcid_url:
                classified = classify_external_url(orcid_url)
                if classified:
                    _register(
                        matched_sid,
                        "ORCID",
                        classified[1],
                        works,
                        f"Identificador persistente ORCID verificado via OpenAlex ({works} obras)",
                    )

    # 4. Contas GitHub explicitamente afiliadas à UFRN
    gh_path = BRONZE_CHANNELS_DIR / "github_ufrn_users_raw.json"
    if gh_path.exists():
        gh_data = json.loads(gh_path.read_text(encoding="utf-8"))
        for prof in gh_data.get("detailed_profiles", []):
            nm = norm_text(prof.get("name"), alnum_only=True)
            if not nm:
                continue
            matches = name_to_docentes.get(nm, [])
            if len(matches) == 1:
                sid = int(matches[0]["id_servidor"])
                repos = int(prof.get("public_repos") or 0)
                gh_url = prof.get("html_url") or ""
                if gh_url:
                    _register(
                        sid,
                        "GITHUB",
                        gh_url,
                        max(1, repos),
                        f"Perfil GitHub acadêmico afiliado à UFRN ({repos} repositórios públicos)",
                    )
                blog = (prof.get("blog") or "").strip()
                if blog:
                    classified = classify_external_url(blog)
                    if classified and classified[0] != "GITHUB":
                        _register(sid, classified[0], classified[1], 1, "Link vinculado na bio acadêmica do GitHub")

    rows_sorted = sorted(channels_by_doc_plat.values(), key=lambda r: (r["id_servidor"], r["plataforma"]))
    out_csv = SILVER_DIR / "silver_dim_canais_comunicacao.csv"
    fieldnames = [
        "id_servidor",
        "plataforma",
        "url_canal",
        "verificado_ativo",
        "metrica_principal",
        "descricao_curta",
        "ultima_coleta",
    ]
    write_utf8_csv(out_csv, fieldnames, rows_sorted)

    plat_counts = Counter(r["plataforma"] for r in rows_sorted)
    manifest = {
        "docentes_no_recorte": len(docentes),
        "docentes_consultados_sigaa": len(sigaa_sampled),
        "portais_sigaa_alcancaveis": len(sigaa_reachable),
        "canais_identificados_por_plataforma": dict(plat_counts),
    }
    (SILVER_DIR / "manifest_silver_channels.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[Fase 2 -> Silver] {len(rows_sorted)} canais verificados salvos em {out_csv}")
    print("  -> Distribuição por plataforma:", dict(plat_counts.most_common()))


if __name__ == "__main__":
    main()
