#!/usr/bin/env python3
"""
Suíte Automatizada de Auditoria e Integridade da Fase 1 (Bronze -> Silver).
Valida proveniência do dados.ufrn.br, unicidade de chaves, integridade referencial,
higiene de status/notas, cobertura histórica integral da carreira e regras de sigilo.
"""

from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"
SILVER_DIR = PROJECT_ROOT / "data" / "silver"


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class TestPhase1BronzeAndSilver(unittest.TestCase):
    def test_01_bronze_manifest_complete_and_zero_errors(self) -> None:
        manifest_path = BRONZE_DIR / "manifest_bronze.json"
        self.assertTrue(manifest_path.exists(), "manifest_bronze.json ausente")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["errors"], [], f"Erros no download Bronze: {manifest['errors']}")
        self.assertGreaterEqual(manifest["total_files"], 95)
        for entry in manifest["files"]:
            p = Path(entry["local_path"])
            self.assertTrue(p.exists(), f"Arquivo Bronze ausente: {p}")
            self.assertGreater(p.stat().st_size, 0, f"Arquivo Bronze vazio: {p}")
            self.assertEqual(len(entry["sha256"]), 64)

    def test_02_dim_docentes_uniqueness_and_center_mapping(self) -> None:
        rows = read_csv(SILVER_DIR / "silver_dim_docentes.csv")
        self.assertGreater(len(rows), 2500)

        ids = [r["id_servidor"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)), "id_servidor duplicado em silver_dim_docentes.csv")

        all_siapes: list[str] = []
        for r in rows:
            all_siapes.extend(r["siapes_vinculados"].split("|"))
        self.assertEqual(len(all_siapes), len(set(all_siapes)), "SIAPE duplicado entre docentes distintos")

        mapped_centers = sum(1 for r in rows if r["sigla_centro"] and r["sigla_centro"] != "UFRN")
        ratio_centers = mapped_centers / len(rows)
        self.assertGreater(ratio_centers, 0.94, f"Baixa cobertura de Centros Acadêmicos: {ratio_centers:.2%}")

    def test_03_referential_integrity_across_all_silver_facts(self) -> None:
        valid_ids = {r["id_servidor"] for r in read_csv(SILVER_DIR / "silver_dim_docentes.csv")}
        fact_files = [
            "silver_fato_avaliacoes_semestre.csv",
            "silver_fato_ensino_semestre.csv",
            "silver_fato_projetos_bolsas_carreira.csv",
            "silver_fato_orientacoes_carreira.csv",
            "silver_resumo_carreira_docente.csv",
        ]
        for fname in fact_files:
            frows = read_csv(SILVER_DIR / fname)
            self.assertGreater(len(frows), 0, f"Tabela fato vazia: {fname}")
            orphan_ids = {r["id_servidor"] for r in frows if r["id_servidor"] not in valid_ids}
            self.assertEqual(orphan_ids, set(), f"Chaves órfãs em {fname}: {list(orphan_ids)[:5]}")

    def test_04_evaluation_bounds_and_full_historical_series(self) -> None:
        aval_rows = read_csv(SILVER_DIR / "silver_fato_avaliacoes_semestre.csv")
        years = set()
        for r in aval_rows:
            atu = float(r["media_atuacao_profissional"])
            pos = float(r["media_postura_profissional"])
            self.assertTrue(0.0 <= atu <= 10.0, f"Atuação fora de [0,10]: {atu}")
            self.assertTrue(0.0 <= pos <= 10.0, f"Postura fora de [0,10]: {pos}")
            years.add(int(r["ano"]))
        self.assertLessEqual(min(years), 2014, "Série histórica de avaliação truncada no início")
        self.assertGreaterEqual(max(years), 2025, "Série histórica de avaliação desatualizada")

    def test_05_clean_project_statuses_and_scholarship_sanity(self) -> None:
        pb_rows = read_csv(SILVER_DIR / "silver_fato_projetos_bolsas_carreira.csv")
        forbidden = {"REMOVIDA", "PROJETO CANCELADO", "NAO APROVADA", "SUBMETIDA"}
        for r in pb_rows:
            sit = r["situacao"].upper()
            for bad in forbidden:
                self.assertNotIn(bad, sit, f"Status inválido vazou para Silver: {sit}")
            bolsas = int(r["qtd_bolsas_remuneradas"])
            self.assertGreaterEqual(bolsas, 0)
            if r["dimensao"] == "EXTENSAO":
                self.assertLessEqual(bolsas, 30, f"Outlier de bolsas em ação única de extensão: {bolsas}")

    def test_06_business_rule_no_secret_methodology_leak(self) -> None:
        resumo_rows = read_csv(SILVER_DIR / "silver_resumo_carreira_docente.csv")
        cols = set(resumo_rows[0].keys())
        self.assertNotIn("score_final_ranking", cols)
        self.assertNotIn("estrelas", cols)

        gitignore_text = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("config/methodology.private.yaml", gitignore_text)
        self.assertIn("data/bronze/*", gitignore_text)
        self.assertIn("data/silver/*", gitignore_text)

    def test_07_sql_star_schema_matches_silver_columns(self) -> None:
        ddl_text = (PROJECT_ROOT / "database" / "migrations" / "001_initial_star_schema.sql").read_text(
            encoding="utf-8"
        )
        silver_tables_to_check = [
            "silver_dim_unidades.csv",
            "silver_fato_avaliacoes_semestre.csv",
            "silver_fato_ensino_semestre.csv",
            "silver_fato_projetos_bolsas_carreira.csv",
            "silver_fato_orientacoes_carreira.csv",
        ]
        for fname in silver_tables_to_check:
            rows = read_csv(SILVER_DIR / fname)
            for col in rows[0].keys():
                self.assertIn(col, ddl_text, f"Coluna '{col}' de {fname} ausente no DDL Star Schema SQL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
