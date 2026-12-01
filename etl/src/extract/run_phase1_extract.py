#!/usr/bin/env python3
"""
Orquestrador da Fase 1 (Ações 1.1 e 1.2):
- Modo `--discover`: consulta o catálogo completo do dados.ufrn.br e salva snapshot JSON em data/bronze/.
- Modo `--download`: baixa os CSVs históricos dos pacotes selecionados em config/ufrn_datasets.yaml
  e grava o manifesto auditável `data/bronze/manifest_bronze.json`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT / "etl" / "src"))

from extract.ckan_ufrn_client import CKAN_API_BASE, UFRNCkanExtractor  # noqa: E402


def cmd_discover(extractor: UFRNCkanExtractor, bronze_dir: Path) -> None:
    print("[Fase 1] Consultando catálogo completo de dados.ufrn.br via API CKAN v3...")
    packages = extractor.fetch_full_catalog()
    summary = []
    for p in packages:
        csv_resources = [
            {
                "id": r.get("id"),
                "name": r.get("name"),
                "format": r.get("format"),
                "url": r.get("url"),
            }
            for r in p.get("resources", [])
            if (r.get("format") or "").upper() == "CSV" or (r.get("url") or "").lower().endswith(".csv")
        ]
        summary.append(
            {
                "name": p.get("name"),
                "title": p.get("title"),
                "notes": (p.get("notes") or "")[:240],
                "num_csv_resources": len(csv_resources),
                "csv_resources": csv_resources,
            }
        )
    out_path = bronze_dir / "ufrn_ckan_catalog_snapshot.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "total_packages": len(summary),
                "packages": summary,
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )
    print(f"[Fase 1] Catálogo salvo em {out_path} ({len(summary)} pacotes encontrados).")


def cmd_download(extractor: UFRNCkanExtractor, config_path: Path, bronze_dir: Path) -> None:
    with open(config_path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)

    snapshot_map: dict[str, list[dict]] = {}
    snap_path = bronze_dir / "ufrn_ckan_catalog_snapshot.json"
    if snap_path.exists():
        with open(snap_path, "r", encoding="utf-8") as sf:
            for p in json.load(sf).get("packages", []):
                snapshot_map[p["name"]] = p.get("csv_resources", [])

    all_entries: list[dict] = []
    errors: list[dict] = []

    dimensions = cfg.get("dimensions", {})
    for dim_name, dim_cfg in dimensions.items():
        datasets = dim_cfg.get("datasets", [])
        for ds in datasets:
            slug = ds.get("slug")
            if not slug:
                continue
            print(f"[Fase 1] Extraindo pacote '{slug}' (dimensão: {dim_name})...", flush=True)
            try:
                cached_res = snapshot_map.get(slug)
                entries = extractor.download_package_csvs(slug, resources_override=cached_res)
                if not entries:
                    raise RuntimeError("O pacote não contém recursos CSV.")
                for e in entries:
                    e["dimension"] = dim_name
                all_entries.extend(entries)
                total_mb = sum(x["size_bytes"] for x in entries) / (1024 * 1024)
                print(f"  -> OK: {len(entries)} arquivos CSV ({total_mb:.2f} MB)", flush=True)
            except Exception as exc:
                print(f"  -> AVISO/ERRO em '{slug}': {exc}", flush=True)
                errors.append({"dimension": dim_name, "slug": slug, "error": str(exc)})

    manifest_path = bronze_dir / "manifest_bronze.json"
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_files": len(all_entries),
                "total_bytes": sum(x["size_bytes"] for x in all_entries),
                "errors": errors,
                "files": all_entries,
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )
    print(f"[Fase 1] Manifesto Bronze consolidado em {manifest_path} ({len(all_entries)} arquivos).")
    if errors:
        raise SystemExit(f"[Fase 1] Pacotes com erro ({len(errors)}): {[e['slug'] for e in errors]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrator Fase 1 — dados.ufrn.br (Camada Bronze)")
    parser.add_argument("--discover", action="store_true", help="Mapeia todos os pacotes reais do portal dados.ufrn.br")
    parser.add_argument("--download", action="store_true", help="Baixa os recursos CSV configurados em config/ufrn_datasets.yaml")
    args = parser.parse_args()

    bronze_dir = PROJECT_ROOT / "data" / "bronze"
    config_path = PROJECT_ROOT / "config" / "ufrn_datasets.yaml"
    extractor = UFRNCkanExtractor(
        bronze_dir=bronze_dir, base_api_url=os.environ.get("UFRN_CKAN_BASE_URL", CKAN_API_BASE)
    )

    if args.discover:
        cmd_discover(extractor, bronze_dir)
    if args.download:
        cmd_download(extractor, config_path, bronze_dir)
    if not args.discover and not args.download:
        parser.print_help()


if __name__ == "__main__":
    main()
