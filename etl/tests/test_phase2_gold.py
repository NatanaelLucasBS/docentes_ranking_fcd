#!/usr/bin/env python3
"""
Suíte Automatizada de Auditoria da Fase 2 (Medallion Bronze -> Silver -> Gold -> Relatórios).
Verifica:
1. Manifesto e artefatos brutos de canais na Camada Bronze (`data/bronze/canais-externos/`).
2. Higienização, unicidade `(id_servidor, plataforma)` e compatibilidade SQL de `silver_dim_canais_comunicacao.csv`.
3. Integridade completa da Base Curada Final (`data/gold/gold_base_curada_docentes.csv`).
4. Geração efetiva dos 5 relatórios analíticos exigidos na Etapa (a).
5. Conformidade estrita com as regras de negócio do professor (zero vazamento da fórmula secreta).
"""

from __future__ import annotations

import csv
import hashlib
import json
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BRONZE_CH_DIR = PROJECT_ROOT / "data" / "bronze" / "canais-externos"
SILVER_DIR = PROJECT_ROOT / "data" / "silver"
GOLD_DIR = PROJECT_ROOT / "data" / "gold"
REPORTS_DIR = GOLD_DIR / "relatorios"


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class TestPhase2MedallionGoldAndReports(unittest.TestCase):
    def test_01_bronze_channels_artifacts_and_manifest(self) -> None:
        mpath = BRONZE_CH_DIR / "manifest_channels_bronze.json"
        self.assertTrue(mpath.exists(), "manifest_channels_bronze.json ausente")
        m = json.loads(mpath.read_text(encoding="utf-8"))
        self.assertEqual(len(m["files"]), 3)
        for item in m["files"]:
            p = Path(item["path"])
            self.assertTrue(p.exists(), f"Arquivo Bronze de canal ausente: {p}")
            self.assertGreater(p.stat().st_size, 100)
            self.assertEqual(p.stat().st_size, item["size_bytes"])
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), item["sha256"])

    def test_02_silver_channels_uniqueness_and_sql_compatibility(self) -> None:
        doc_ids = {r["id_servidor"] for r in read_csv(SILVER_DIR / "silver_dim_docentes.csv")}
        ch_rows = read_csv(SILVER_DIR / "silver_dim_canais_comunicacao.csv")
        self.assertGreater(len(ch_rows), 2500)

        pairs = [(r["id_servidor"], r["plataforma"]) for r in ch_rows]
        self.assertEqual(len(pairs), len(set(pairs)), "Par (id_servidor, plataforma) duplicado em Silver Canais")
        manifest = json.loads((SILVER_DIR / "manifest_silver_channels.json").read_text(encoding="utf-8"))
        self.assertEqual(len(doc_ids), manifest["docentes_no_recorte"])
        self.assertEqual(sum(platform == "SIGAA" for _, platform in pairs), manifest["portais_sigaa_alcancaveis"])
        self.assertLessEqual(manifest["portais_sigaa_alcancaveis"], manifest["docentes_consultados_sigaa"])
        self.assertLessEqual(manifest["docentes_consultados_sigaa"], len(doc_ids))

        for r in ch_rows:
            self.assertIn(r["id_servidor"], doc_ids)
            self.assertTrue(r["url_canal"].startswith("http"), f"URL malformada: {r['url_canal']}")

        ddl = (PROJECT_ROOT / "database" / "migrations" / "001_initial_star_schema.sql").read_text(encoding="utf-8")
        for col in ch_rows[0].keys():
            self.assertIn(col, ddl, f"Coluna '{col}' de silver_dim_canais_comunicacao ausente no DDL SQL")

    def test_03_gold_curated_base_completeness_and_consistency(self) -> None:
        silver_rows = read_csv(SILVER_DIR / "silver_resumo_carreira_docente.csv")
        gold_rows = read_csv(GOLD_DIR / "gold_base_curada_docentes.csv")
        self.assertEqual(len(gold_rows), len(silver_rows), "Perda ou duplicação de docentes na passagem Silver -> Gold")

        platforms_present = set()
        for r in gold_rows:
            if r["plataformas_ativas"]:
                platforms_present.update(r["plataformas_ativas"].split("|"))
            self.assertGreaterEqual(int(r["total_projetos_abertos_carreira"]), 0)
            self.assertGreaterEqual(int(r["total_bolsas_remuneradas_carreira"]), 0)

        # Garante que múltiplas plataformas reais foram capturadas e cruzadas
        for expected_plat in ("SIGAA", "LATTES", "OPENALEX", "ORCID", "GITHUB", "YOUTUBE"):
            self.assertIn(expected_plat, platforms_present, f"Plataforma {expected_plat} não encontrada na Base Gold")

    def test_04_analytical_reports_generated_from_gold(self) -> None:
        expected_reports = [
            "RELATORIO_EXECUTIVO_BASE_CURADA.md",
            "relatorio_01_por_centro_academico.csv",
            "relatorio_02_por_regime_trabalho.csv",
            "relatorio_03_cobertura_canais_ativos.csv",
            "relatorio_04_amostra_volume_projetos_e_bolsas.csv",
        ]
        for rep in expected_reports:
            p = REPORTS_DIR / rep
            self.assertTrue(p.exists(), f"Relatório obrigatório da Etapa (a) ausente: {p}")
            self.assertGreater(p.stat().st_size, 150)

    def test_05_business_rules_no_secret_methodology_in_gold_stage_a(self) -> None:
        gold_rows = read_csv(GOLD_DIR / "gold_base_curada_docentes.csv")
        cols = set(gold_rows[0].keys())
        # Etapa (a) não deve vazar o score secreto nem as estrelas da Etapa (b)
        self.assertNotIn("score_final_ranking", cols)
        self.assertNotIn("estrelas", cols)

        gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("data/gold/*", gitignore)
        self.assertIn("config/methodology.private.yaml", gitignore)


if __name__ == "__main__":
    unittest.main(verbosity=2)
