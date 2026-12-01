#!/usr/bin/env python3
"""
Suíte Automatizada de Testes Ponta a Ponta da Fase 4 (Etapas c & d):
1. Integridade do Banco Star Schema (`ranking_docentes_ufrn.db`).
2. Consultas Gerais e por todas as 5 Dimensões + Filtros Combinados.
3. Dossiê Completo de Carreira Docente, Ranking de Centros e Comparador.
4. Governança `METHODOLOGY_VISIBILITY` (`private` vs `public`).
5. Roteamento HTTP da API + entrega dos ativos Frontend Web/PWA (`index.html`, `app.js`, `styles.css`).
6. Validação sintática (`ast.parse`) e conformidade de sigilo dos 3 Notebooks Google Colab (`.ipynb`).
"""

from __future__ import annotations

import ast
import io
import json
import os
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "etl" / "src"))

from backend.app.repository import RankingRepository  # noqa: E402
from backend.app.server import create_request_handler  # noqa: E402


class _MockSocket:
    def __init__(self, raw_request: bytes) -> None:
        self._rfile = io.BytesIO(raw_request)
        self.wfile = io.BytesIO()

    def makefile(self, mode: str, *args, **kwargs):
        return self._rfile if "r" in mode else self.wfile

    def sendall(self, data: bytes) -> None:
        self.wfile.write(data)


def dispatch_http_get(handler_cls, path: str) -> tuple[int, str, bytes]:
    raw_req = f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode("utf-8")
    sock = _MockSocket(raw_req)
    handler_cls(sock, ("127.0.0.1", 12345), None)
    raw_resp = sock.wfile.getvalue()
    head, body = raw_resp.split(b"\r\n\r\n", 1)
    head_lines = head.decode("iso-8859-1").splitlines()
    status_code = int(head_lines[0].split()[1])
    ctype = ""
    for ln in head_lines[1:]:
        if ln.lower().startswith("content-type:"):
            ctype = ln.split(":", 1)[1].strip()
    return status_code, ctype, body


class TestPhase4StarSchemaWebAndColab(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo = RankingRepository()
        cls.handler_cls = create_request_handler(cls.repo)

    def test_01_star_schema_overview_and_filters(self) -> None:
        summary = self.repo.get_overview_summary()
        self.assertGreater(summary["total_docentes_ranqueados"], 2500)
        self.assertGreater(summary["total_projetos_carreira"], 30000)
        self.assertGreater(summary["total_bolsas_carreira"], 40000)

        filters = self.repo.get_filter_options()
        centros = {c["sigla_centro"] for c in filters["centros"]}
        for expected in ("CCS", "CT", "CCET", "CCHLA", "CCSA", "IMD", "ECT", "CERES"):
            self.assertIn(expected, centros)

    def test_02_multidimensional_ranking_queries(self) -> None:
        for dim, col in (
            ("geral", "score_final_ranking"),
            ("avaliacao", "score_avaliacao_aulas"),
            ("pesquisa", "score_pesquisa_bolsas"),
            ("ensino", "score_ensino_monitoria"),
            ("extensao", "score_extensao_bolsas"),
            ("canais", "score_canais_ativos"),
        ):
            res = self.repo.query_ranking(dimension=dim, page=1, page_size=10)
            self.assertEqual(len(res["items"]), 10)
            vals = [item[col] for item in res["items"]]
            self.assertEqual(vals, sorted(vals, reverse=True), f"Ordenação quebrada na dimensão {dim}")

        imd_res = self.repo.query_ranking(centro="IMD", regime="DE", min_stars=3.5)
        self.assertGreater(imd_res["total"], 5)
        for item in imd_res["items"]:
            self.assertEqual(item["sigla_centro"], "IMD")
            self.assertEqual(item["regime_trabalho"], "DE")
            self.assertGreaterEqual(item["estrelas"], 3.5)

    def test_03_docente_career_dossier_and_comparator(self) -> None:
        top = self.repo.query_ranking(page=1, page_size=3)["items"]
        top_id = int(top[0]["id_servidor"])
        dossier = self.repo.get_docente_dossier(top_id)
        self.assertIsNotNone(dossier)
        assert dossier is not None
        self.assertIn("comparativo_centro", dossier)
        self.assertGreater(len(dossier["historico_avaliacoes"]), 0)
        self.assertGreater(len(dossier["projetos_e_bolsas"]), 0)
        self.assertGreater(len(dossier["canais_ativos"]), 0)

        compared = self.repo.compare_docentes([int(x["id_servidor"]) for x in top])
        self.assertEqual(len(compared), 3)

    def test_04_methodology_visibility_governance(self) -> None:
        prev = os.environ.get("METHODOLOGY_VISIBILITY")
        try:
            os.environ["METHODOLOGY_VISIBILITY"] = "private"
            priv_info = self.repo.get_methodology_info()
            self.assertIsNone(priv_info["public_parameters"])

            os.environ["METHODOLOGY_VISIBILITY"] = "public"
            pub_info = self.repo.get_methodology_info()
            self.assertIsNotNone(pub_info["public_parameters"])
        finally:
            if prev is None:
                os.environ.pop("METHODOLOGY_VISIBILITY", None)
            else:
                os.environ["METHODOLOGY_VISIBILITY"] = prev

    def test_05_http_endpoints_and_pwa_static_assets(self) -> None:
        st, ctype, body = dispatch_http_get(self.handler_cls, "/")
        self.assertEqual(st, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("Ranking dos Docentes UFRN", body.decode("utf-8"))

        for asset in ("/styles.css", "/app.js", "/manifest.json"):
            st_a, _, body_a = dispatch_http_get(self.handler_cls, asset)
            self.assertEqual(st_a, 200, f"Falha ao servir ativo {asset}")
            self.assertGreater(len(body_a), 50)

        st_api, ctype_api, body_api = dispatch_http_get(self.handler_cls, "/api/v1/ranking?dimension=pesquisa&page_size=5")
        self.assertEqual(st_api, 200)
        self.assertIn("application/json", ctype_api)
        payload = json.loads(body_api.decode("utf-8"))
        self.assertEqual(len(payload["items"]), 5)

    def test_06_colab_notebooks_valid_syntax_and_zero_secret_leak(self) -> None:
        nb_dir = PROJECT_ROOT / "notebooks"
        expected_nbs = [
            "01_Pipeline_Medallion_Dados_UFRN.ipynb",
            "02_Banco_Star_Schema_e_Motor_Ranking.ipynb",
            "03_Aplicacao_Web_Ranking_Colab.ipynb",
        ]
        for nb_name in expected_nbs:
            nb_path = nb_dir / nb_name
            self.assertTrue(nb_path.exists(), f"Notebook ausente: {nb_path}")
            raw_txt = nb_path.read_text(encoding="utf-8")
            self.assertNotIn("regime_pillar_weights:", raw_txt, f"Bloco de pesos exposto em {nb_name}")

            nb = json.loads(raw_txt)
            self.assertEqual(nb["nbformat"], 4)
            for idx, cell in enumerate(nb["cells"]):
                if cell["cell_type"] == "code":
                    py_lines = [
                        ln for ln in "".join(cell["source"]).splitlines() if not ln.lstrip().startswith("!")
                    ]
                    ast.parse("\n".join(py_lines), filename=f"{nb_name}#cell{idx}")

        nb03_txt = (nb_dir / "03_Aplicacao_Web_Ranking_Colab.ipynb").read_text(encoding="utf-8")
        self.assertIn("serve_kernel_port_as_window", nb03_txt)
        self.assertIn("serve_kernel_port_as_iframe", nb03_txt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
