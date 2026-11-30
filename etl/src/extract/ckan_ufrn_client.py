"""
Cliente extrator para a API CKAN v3 do Portal de Dados Abertos da UFRN (https://dados.ufrn.br).
Responsável pela Fase 1 / Etapa (a): Ingestão automatizada para a Camada Bronze (data/bronze/).
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

CKAN_API_BASE = "https://dados.ufrn.br/api/3/action"


class UFRNCkanExtractor:
    """Consulta metadados e baixa recursos CSV/JSON oficiais do portal dados.ufrn.br."""

    def __init__(self, bronze_dir: Path, base_api_url: str = CKAN_API_BASE) -> None:
        self.bronze_dir = bronze_dir
        self.base_api_url = base_api_url.rstrip("/")
        self.bronze_dir.mkdir(parents=True, exist_ok=True)

    def _get_json(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        url = f"{self.base_api_url}/{endpoint}{query}"
        req = urllib.request.Request(url, headers={"User-Agent": "RankingDocentesUFRN-ETL/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not payload.get("success"):
            raise RuntimeError(f"Falha na resposta CKAN para {url}")
        return payload["result"]

    def search_packages(self, query: str, rows: int = 10) -> list[dict[str, Any]]:
        """Busca pacotes no catálogo dados.ufrn.br (ex: 'projetos de pesquisa', 'extensao')."""
        result = self._get_json("package_search", {"q": query, "rows": rows})
        return result.get("results", [])

    def get_package_resources(self, package_id_or_slug: str) -> list[dict[str, Any]]:
        """Lista todos os arquivos (CSV, JSON, Dicionário de Dados) de um dataset específico."""
        pkg = self._get_json("package_show", {"id": package_id_or_slug})
        return [
            {
                "id": r.get("id"),
                "name": r.get("name"),
                "format": (r.get("format") or "").upper(),
                "url": r.get("url"),
                "last_modified": r.get("last_modified") or r.get("created"),
            }
            for r in pkg.get("resources", [])
        ]

    def download_csv_resources(self, package_slug: str) -> list[Path]:
        """Baixa os arquivos CSV de um conjunto de dados para data/bronze/<package_slug>/."""
        target_folder = self.bronze_dir / package_slug
        target_folder.mkdir(parents=True, exist_ok=True)

        resources = self.get_package_resources(package_slug)
        saved_files: list[Path] = []
        for res in resources:
            if res["format"] != "CSV" or not res["url"]:
                continue
            filename = Path(urllib.parse.urlparse(res["url"]).path).name or f"{res['id']}.csv"
            dest = target_folder / filename
            req = urllib.request.Request(res["url"], headers={"User-Agent": "RankingDocentesUFRN-ETL/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as out:
                out.write(resp.read())
            saved_files.append(dest)
        return saved_files
