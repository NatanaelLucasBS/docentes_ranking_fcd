"""
Cliente extrator robusto para a API CKAN v3 do Portal de Dados Abertos da UFRN (https://dados.ufrn.br).
Responsável pela Fase 1 / Etapa (a): Descoberta de pacotes, download resiliente com checksum SHA-256
e registro de manifesto auditável na Camada Bronze (data/bronze/).
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CKAN_API_BASE = "https://dados.ufrn.br/api/3/action"
USER_AGENT = "RankingDocentesUFRN-ETL/1.0 (Pesquisa Academica Ciencia de Dados)"


class UFRNCkanExtractor:
    """Consulta metadados e baixa recursos CSV/JSON oficiais do portal dados.ufrn.br."""

    def __init__(self, bronze_dir: Path, base_api_url: str = CKAN_API_BASE) -> None:
        self.bronze_dir = bronze_dir
        self.base_api_url = base_api_url.rstrip("/")
        self.bronze_dir.mkdir(parents=True, exist_ok=True)
        # Contexto TLS padrão com fallback caso cadeia ICP-Brasil/RNP falhe localmente
        self._ssl_default = ssl.create_default_context()
        self._ssl_unverified = ssl._create_unverified_context()

    def _open_url(self, url: str, timeout: int = 60):
        # Corrige eventuais espaços em URLs do portal CKAN da UFRN
        parsed = urllib.parse.urlsplit(url)
        safe_path = urllib.parse.quote(urllib.parse.unquote(parsed.path), safe="/:@&+$,;=-._~")
        safe_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, safe_path, parsed.query, parsed.fragment))
        req = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT})
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=self._ssl_default)
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, ssl.SSLError):
                return urllib.request.urlopen(req, timeout=timeout, context=self._ssl_unverified)
            raise

    def _get_json(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        url = f"{self.base_api_url}/{endpoint}{query}"
        for attempt in range(3):
            try:
                with self._open_url(url, timeout=45) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                if not payload.get("success"):
                    raise RuntimeError(f"Falha na resposta CKAN para {url}")
                return payload["result"]
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(1.5 * (attempt + 1))

    def fetch_full_catalog(self) -> list[dict[str, Any]]:
        """Recupera todos os pacotes públicos do portal dados.ufrn.br via paginação CKAN."""
        all_packages: list[dict[str, Any]] = []
        start = 0
        rows = 200
        while True:
            res = self._get_json("package_search", {"rows": rows, "start": start})
            batch = res.get("results", [])
            all_packages.extend(batch)
            count = res.get("count", 0)
            start += len(batch)
            if not batch or start >= count:
                break
        return all_packages

    def get_package_metadata(self, package_id_or_slug: str) -> dict[str, Any]:
        """Retorna metadados completos de um pacote específico no CKAN."""
        return self._get_json("package_show", {"id": package_id_or_slug})

    def download_package_csvs(
        self,
        package_slug: str,
        resources_override: list[dict[str, Any]] | None = None,
        name_filter_fn=None,
        skip_existing: bool = True,
        max_workers: int = 6,
    ) -> list[dict[str, Any]]:
        """
        Baixa os recursos CSV de um dataset para data/bronze/<package_slug>/ em paralelo
        controlado e retorna os registros de proveniência (URL, bytes, SHA-256).
        """
        if resources_override is not None:
            resources = resources_override
        else:
            pkg = self.get_package_metadata(package_slug)
            resources = pkg.get("resources", [])

        target_folder = self.bronze_dir / package_slug
        target_folder.mkdir(parents=True, exist_ok=True)

        tasks = []
        for res in resources:
            fmt = (res.get("format") or "").strip().upper()
            url = (res.get("url") or "").strip()
            res_name = (res.get("name") or "").strip()
            if not url:
                continue
            is_csv = fmt == "CSV" or url.lower().endswith(".csv")
            if not is_csv:
                continue
            if name_filter_fn and not name_filter_fn(res_name, url):
                continue
            tasks.append((res, url, res_name))

        def _fetch_one(item: tuple[dict[str, Any], str, str]) -> dict[str, Any]:
            res, url, res_name = item
            raw_filename = Path(urllib.parse.urlparse(url).path).name
            if not raw_filename.lower().endswith(".csv"):
                safe_slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in (res_name or res["id"]))
                raw_filename = f"{safe_slug}.csv"

            dest = target_folder / raw_filename
            if skip_existing and dest.exists() and dest.stat().st_size > 0:
                return {
                    "package_slug": package_slug,
                    "resource_id": res.get("id"),
                    "resource_name": res_name,
                    "source_url": url,
                    "local_path": str(dest),
                    "size_bytes": dest.stat().st_size,
                    "sha256": self._hash_file(dest),
                    "status": "cached_existing",
                    "extracted_at": datetime.now(timezone.utc).isoformat(),
                }

            hasher = hashlib.sha256()
            size_bytes = 0
            for attempt in range(3):
                try:
                    with self._open_url(url, timeout=180) as resp, open(dest, "wb") as out:
                        while True:
                            chunk = resp.read(1024 * 256)
                            if not chunk:
                                break
                            out.write(chunk)
                            hasher.update(chunk)
                            size_bytes += len(chunk)
                    break
                except Exception:
                    if dest.exists():
                        dest.unlink(missing_ok=True)
                    if attempt == 2:
                        raise
                    time.sleep(2 * (attempt + 1))

            return {
                "package_slug": package_slug,
                "resource_id": res.get("id"),
                "resource_name": res_name,
                "source_url": url,
                "local_path": str(dest),
                "size_bytes": size_bytes,
                "sha256": hasher.hexdigest(),
                "status": "downloaded",
                "extracted_at": datetime.now(timezone.utc).isoformat(),
            }

        manifest_entries: list[dict[str, Any]] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            for entry in pool.map(_fetch_one, tasks):
                manifest_entries.append(entry)
        return manifest_entries

    @staticmethod
    def _hash_file(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            while chunk := fh.read(1024 * 256):
                h.update(chunk)
        return h.hexdigest()
