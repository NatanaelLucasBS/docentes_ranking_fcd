#!/usr/bin/env python3
"""
Suíte Automatizada de Testes e Invariantes Matemáticos da Fase 3 (Etapa b).

Verifica:
1. Limites estritos [0, 100] nos 5 pilares e no score final + estrelas em [1.0, 5.0].
2. Invariante de Monotonicidade: abrir mais bolsas e projetos na carreira eleva o score.
3. Invariante Anti-Amostra Pequena: 3 avaliações nota 10 não superam 400 avaliações nota 9,8.
4. Compatibilidade com `fato_score_ranking` do PostgreSQL Star Schema.
5. Regra de Sigilo (RN01): funcionamento com `methodology.example.yaml` e zero constantes
   privadas expostas nos arquivos rastreados pelo Git.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common.io_utils import CONFIG_DIR, GOLD_DIR, PROJECT_ROOT, read_utf8_csv  # noqa: E402
from scoring.engine import CareerRankingEngine, load_methodology_config, resolve_methodology_path  # noqa: E402


class TestPhase3ScoringEngine(unittest.TestCase):
    def setUp(self) -> None:
        priv = resolve_methodology_path()
        self.cfg_path = priv if priv.exists() else (CONFIG_DIR / "methodology.example.yaml")
        self.cfg = load_methodology_config(self.cfg_path)

    def test_01_gold_ranking_output_bounds_and_uniqueness(self) -> None:
        rows = read_utf8_csv(GOLD_DIR / "gold_ranking_docentes_score.csv")
        self.assertGreater(len(rows), 2500)

        sids = [r["id_servidor"] for r in rows]
        self.assertEqual(len(sids), len(set(sids)), "Docente duplicado na tabela final do Ranking")

        positions = [int(r["posicao_geral"]) for r in rows]
        self.assertEqual(positions, list(range(1, len(rows) + 1)), "Posições gerais não sequenciais")

        for r in rows:
            for col in (
                "score_avaliacao_aulas",
                "score_ensino_monitoria",
                "score_pesquisa_bolsas",
                "score_extensao_bolsas",
                "score_canais_ativos",
                "score_final_ranking",
            ):
                val = float(r[col])
                self.assertTrue(0.0 <= val <= 100.0, f"{col} fora de [0, 100]: {val}")
            st = float(r["estrelas"])
            self.assertTrue(1.0 <= st <= 5.0, f"Estrelas fora de [1, 5]: {st}")
            selos = json.loads(r["selos_carreira"])
            self.assertIsInstance(selos, list)

    def test_02_monotonicity_projects_and_scholarships_elevate_score(self) -> None:
        """Mais bolsas e projetos abertos na carreira nunca reduzem (e elevam) o score."""
        if self.cfg_path == CONFIG_DIR / "methodology.example.yaml":
            self.skipTest("A metodologia final é necessária para validar os pesos.")
        engine = CareerRankingEngine(self.cfg)
        base_doc = {
            "id_servidor": 1,
            "sigla_centro": "CCET",
            "regime_trabalho": "DE",
            "anos_carreira_ufrn": 10.0,
            "total_discentes_avaliadores": 200,
            "media_historica_atuacao": 9.1,
            "media_historica_postura": 9.3,
            "dp_medio_avaliacao": 1.1,
            "turmas_graduacao_carreira": 20,
            "turmas_pos_carreira": 4,
            "projetos_ensino_abertos": 0,
            "bolsas_monitoria_abertas": 0,
            "orientacoes_tcc_graduacao": 2,
            "orientacoes_especializacao": 0,
            "orientacoes_mestrado": 0,
            "orientacoes_doutorado": 0,
            "projetos_pesquisa_coordenados": 0,
            "projetos_pesquisa_colaborados": 0,
            "grupos_pesquisa_liderados": 0,
            "bolsas_ic_remuneradas_abertas": 0,
            "planos_ic_voluntarios_abertos": 0,
            "artigos_qualis_a": 0,
            "livros_e_capitulos": 0,
            "patentes_e_softwares": 0,
            "obras_indexadas_openalex": 5,
            "acoes_extensao_coordenadas": 0,
            "bolsas_extensao_abertas": 0,
            "discentes_voluntarios_extensao": 0,
            "publico_atendido_extensao": 0,
            "plataformas_ativas": "SIGAA|LATTES",
        }
        active_doc = dict(base_doc)
        active_doc["id_servidor"] = 2
        active_doc["projetos_ensino_abertos"] = 4
        active_doc["bolsas_monitoria_abertas"] = 8
        active_doc["projetos_pesquisa_coordenados"] = 6
        active_doc["bolsas_ic_remuneradas_abertas"] = 15
        active_doc["acoes_extensao_coordenadas"] = 5
        active_doc["bolsas_extensao_abertas"] = 10

        anchor_ref = dict(active_doc)
        anchor_ref["id_servidor"] = 3
        anchor_ref["projetos_pesquisa_coordenados"] = 15
        anchor_ref["bolsas_ic_remuneradas_abertas"] = 30

        scored = engine.score_cohort([base_doc, active_doc, anchor_ref])
        self.assertGreater(scored[2].score_pesquisa_bolsas, scored[1].score_pesquisa_bolsas)
        self.assertGreater(scored[2].score_ensino_monitoria, scored[1].score_ensino_monitoria)
        self.assertGreater(scored[2].score_extensao_bolsas, scored[1].score_extensao_bolsas)
        self.assertGreater(scored[2].score_final_ranking, scored[1].score_final_ranking)

    def test_03_shrinkage_protects_against_tiny_sample_inflation(self) -> None:
        if self.cfg_path == CONFIG_DIR / "methodology.example.yaml":
            self.skipTest("A metodologia final é necessária para validar a suavização.")
        engine = CareerRankingEngine(self.cfg)
        common = {
            "sigla_centro": "CT",
            "regime_trabalho": "DE",
            "anos_carreira_ufrn": 8.0,
            "dp_medio_avaliacao": 0.8,
            "plataformas_ativas": "SIGAA",
        }
        tiny_perfect = {"id_servidor": 10, **common, "total_discentes_avaliadores": 3, "media_historica_atuacao": 10.0, "media_historica_postura": 10.0}
        veteran_consistent = {"id_servidor": 11, **common, "total_discentes_avaliadores": 500, "media_historica_atuacao": 9.75, "media_historica_postura": 9.80}
        avg_peers = [
            {"id_servidor": 20 + i, **common, "total_discentes_avaliadores": 120, "media_historica_atuacao": 8.6, "media_historica_postura": 8.8}
            for i in range(8)
        ]
        scored = engine.score_cohort([tiny_perfect, veteran_consistent] + avg_peers)
        self.assertGreater(
            scored[11].score_avaliacao_aulas,
            scored[10].score_avaliacao_aulas,
            "Turma minúscula de 3 alunos não deveria superar 500 avaliações consistentes",
        )

    def test_04_template_config_works_and_sql_columns_match(self) -> None:
        tpl_cfg = load_methodology_config(CONFIG_DIR / "methodology.example.yaml")
        engine_tpl = CareerRankingEngine(tpl_cfg)
        sample = read_utf8_csv(GOLD_DIR / "gold_base_curada_docentes.csv")[:20]
        res = engine_tpl.score_cohort(sample)
        self.assertEqual(len(res), 20)

        ddl = (PROJECT_ROOT / "database" / "migrations" / "001_initial_star_schema.sql").read_text(encoding="utf-8")
        sql_cols_expected = [
            "score_avaliacao_aulas",
            "score_ensino_monitoria",
            "score_pesquisa_bolsas",
            "score_extensao_bolsas",
            "score_canais_ativos",
            "bonus_carreira_completa",
            "score_final_ranking",
            "estrelas",
            "faixa_classificacao",
            "posicao_geral",
            "posicao_centro",
            "posicao_unidade",
            "total_turmas_carreira",
            "total_projetos_abertos_carreira",
            "total_bolsas_geradas_carreira",
            "total_orientacoes_carreira",
            "selos_carreira",
        ]
        out_cols = set(read_utf8_csv(GOLD_DIR / "gold_ranking_docentes_score.csv")[0].keys())
        for c in sql_cols_expected:
            self.assertIn(c, out_cols)
            self.assertIn(c, ddl)

    def test_05_no_private_weights_leaked_in_scoring_code(self) -> None:
        priv = resolve_methodology_path()
        if not priv.exists():
            self.skipTest("A metodologia final é necessária para comparar os parâmetros.")
        priv_cfg = load_methodology_config(priv)
        secret_tokens = [
            str(priv_cfg["regime_pillar_weights"]["40H"]["avaliacao_aulas"]),
            str(priv_cfg["regime_pillar_weights"]["20H"]["avaliacao_aulas"]),
            str(priv_cfg["career_intensity_blend"]["reference_quantile"]),
        ]
        for rel in ("etl/src/scoring/engine.py", "etl/src/scoring/run_phase3_scoring.py"):
            code_txt = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
            for tok in secret_tokens:
                self.assertNotIn(tok, code_txt, f"Constante privada vazou em {rel}: {tok}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
