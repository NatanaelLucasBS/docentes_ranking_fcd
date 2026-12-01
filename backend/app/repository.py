"""
Repositório de Consultas Analíticas sobre o Banco Star Schema — Fase 4 / Etapa (c).
Executa consultas SQL parametrizadas (protegidas contra SQL Injection) para:
- Ranking Geral e Ranking ordenado por qualquer Dimensão;
- Filtros combinados (Centro, Departamento, Regime, Estrelas e Busca por Nome/SIAPE);
- Dossiê Completo de Carreira do Docente (Radar vs Centro, Série Semestral, Projetos/Bolsas, Orientações e Canais);
- Ranking Agregado por Centros Acadêmicos e Comparador Lado-a-Lado.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

from yaml import YAMLError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "etl" / "src"))
from common.io_utils import GOLD_DIR, norm_text  # noqa: E402
from scoring.engine import load_ranking_methodology  # noqa: E402

DIMENSION_SORT_COLUMNS = {
    "geral": "score_final_ranking",
    "avaliacao": "score_avaliacao_aulas",
    "pesquisa": "score_pesquisa_bolsas",
    "ensino": "score_ensino_monitoria",
    "extensao": "score_extensao_bolsas",
    "canais": "score_canais_ativos",
}


class RankingRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (GOLD_DIR / "ranking_docentes_ufrn.db")

    def _connect(self) -> sqlite3.Connection:
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Banco Star Schema não encontrado em {self.db_path}. "
                "Execute `python3 etl/src/load/load_star_schema_db.py` primeiro."
            )
        conn = sqlite3.connect(f"file:{self.db_path.resolve().as_posix()}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _row_to_ranking_dict(row: sqlite3.Row, channels_map: dict[int, list[dict[str, Any]]] | None = None) -> dict[str, Any]:
        d = dict(row)
        try:
            d["selos_carreira"] = json.loads(d.get("selos_carreira") or "[]")
        except json.JSONDecodeError:
            d["selos_carreira"] = []
        if channels_map is not None:
            d["canais_ativos"] = channels_map.get(int(d["id_servidor"]), [])
        return d

    def get_overview_summary(self) -> dict[str, Any]:
        visibility = os.environ.get("METHODOLOGY_VISIBILITY", "private").strip().lower()
        with closing(self._connect()) as conn:
            summary = dict(
                conn.execute(
                    """
                    SELECT
                        COUNT(*) AS total_docentes_ranqueados,
                        ROUND(AVG(score_final_ranking), 2) AS media_score_ufrn,
                        ROUND(MAX(score_final_ranking), 2) AS maior_score_ufrn,
                        SUM(total_projetos_abertos_carreira) AS total_projetos_carreira,
                        SUM(total_bolsas_geradas_carreira) AS total_bolsas_carreira,
                        SUM(total_orientacoes_carreira) AS total_orientacoes_carreira,
                        SUM(total_turmas_carreira) AS total_turmas_carreira,
                        MAX(codigo_ciclo) AS codigo_ciclo
                    FROM vw_ranking_carreira_docente
                    """
                ).fetchone()
            )
            total_cadastrados = conn.execute("SELECT COUNT(*) FROM dim_docente").fetchone()[0]
            total_canais = conn.execute("SELECT COUNT(*) FROM dim_canal_comunicacao").fetchone()[0]
            stars_rows = conn.execute(
                """
                SELECT estrelas, COUNT(*) AS qtd
                FROM vw_ranking_carreira_docente
                GROUP BY estrelas
                ORDER BY estrelas DESC
                """
            ).fetchall()

        summary["total_docentes_ativos_ufrn"] = total_cadastrados
        summary["total_canais_verificados"] = total_canais
        summary["methodology_visibility"] = visibility
        summary["distribuicao_estrelas"] = [{"estrelas": r["estrelas"], "qtd": r["qtd"]} for r in stars_rows]
        return summary

    def get_filter_options(self) -> dict[str, Any]:
        with closing(self._connect()) as conn:
            centros = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT sigla_centro, MAX(nome_centro) AS nome_centro, COUNT(*) AS qtd_docentes
                    FROM vw_ranking_carreira_docente
                    GROUP BY sigla_centro
                    ORDER BY qtd_docentes DESC, sigla_centro ASC
                    """
                ).fetchall()
            ]
            unidades = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id_unidade, nome_unidade, sigla_centro, COUNT(*) AS qtd_docentes
                    FROM vw_ranking_carreira_docente
                    WHERE id_unidade IS NOT NULL
                    GROUP BY id_unidade, nome_unidade, sigla_centro
                    ORDER BY sigla_centro ASC, nome_unidade ASC
                    """
                ).fetchall()
            ]
            regimes = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT regime_trabalho, COUNT(*) AS qtd_docentes
                    FROM vw_ranking_carreira_docente
                    GROUP BY regime_trabalho
                    ORDER BY qtd_docentes DESC
                    """
                ).fetchall()
            ]
        return {"centros": centros, "unidades": unidades, "regimes": regimes}

    def query_ranking(
        self,
        dimension: str = "geral",
        q: str = "",
        centro: str = "",
        id_unidade: int | None = None,
        regime: str = "",
        min_stars: float | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        sort_col = DIMENSION_SORT_COLUMNS.get(dimension.lower(), "score_final_ranking")
        page = max(1, page)
        page_size = min(100, max(1, page_size))

        where_clauses = ["1=1"]
        params: list[Any] = []

        if q.strip():
            q_norm = f"%{norm_text(q)}%"
            q_raw = f"%{q.strip()}%"
            where_clauses.append("(nome_busca LIKE ? OR siape LIKE ? OR nome_unidade LIKE ?)")
            params.extend([q_norm, q_raw, q_raw.upper()])

        if centro.strip():
            where_clauses.append("sigla_centro = ?")
            params.append(centro.strip().upper())

        if id_unidade is not None and id_unidade > 0:
            where_clauses.append("id_unidade = ?")
            params.append(id_unidade)

        if regime.strip():
            where_clauses.append("regime_trabalho = ?")
            params.append(regime.strip().upper())

        if min_stars is not None and min_stars > 0:
            where_clauses.append("estrelas >= ?")
            params.append(float(min_stars))

        where_sql = " AND ".join(where_clauses)

        with closing(self._connect()) as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM vw_ranking_carreira_docente WHERE {where_sql}",  # noqa: S608
                params,
            ).fetchone()[0]
            total_pages = max(1, (total + page_size - 1) // page_size)
            page = min(page, total_pages)
            offset = (page - 1) * page_size

            rows = conn.execute(
                f"""
                SELECT *
                FROM vw_ranking_carreira_docente
                WHERE {where_sql}
                ORDER BY {sort_col} DESC, posicao_geral ASC, id_servidor ASC
                LIMIT ? OFFSET ?
                """,  # noqa: S608
                [*params, page_size, offset],
            ).fetchall()

            sids = [int(r["id_servidor"]) for r in rows]
            channels_map: dict[int, list[dict[str, Any]]] = {}
            if sids:
                placeholders = ",".join("?" for _ in sids)
                ch_rows = conn.execute(
                    f"""
                    SELECT id_servidor, plataforma, url_canal, metrica_principal
                    FROM dim_canal_comunicacao
                    WHERE id_servidor IN ({placeholders})
                    ORDER BY plataforma ASC
                    """,  # noqa: S608
                    sids,
                ).fetchall()
                for cr in ch_rows:
                    channels_map.setdefault(int(cr["id_servidor"]), []).append(dict(cr))

        items = []
        for idx, r in enumerate(rows):
            item = self._row_to_ranking_dict(r, channels_map)
            item["posicao_consulta"] = offset + idx + 1
            item["score_dimensao_ativa"] = item[sort_col]
            items.append(item)

        return {
            "dimension": dimension.lower() if dimension.lower() in DIMENSION_SORT_COLUMNS else "geral",
            "sort_column": sort_col,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "items": items,
        }

    def get_docente_dossier(self, id_servidor: int) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM vw_ranking_carreira_docente WHERE id_servidor = ?",
                (id_servidor,),
            ).fetchone()
            if row is None:
                return None

            profile = self._row_to_ranking_dict(row)

            # Médias do Centro Acadêmico para comparação justa no Gráfico Radar
            center_avg = dict(
                conn.execute(
                    """
                    SELECT
                        COUNT(*) AS total_docentes_centro,
                        ROUND(AVG(score_avaliacao_aulas), 2) AS media_avaliacao,
                        ROUND(AVG(score_ensino_monitoria), 2) AS media_ensino,
                        ROUND(AVG(score_pesquisa_bolsas), 2) AS media_pesquisa,
                        ROUND(AVG(score_extensao_bolsas), 2) AS media_extensao,
                        ROUND(AVG(score_canais_ativos), 2) AS media_canais,
                        ROUND(AVG(score_final_ranking), 2) AS media_final
                    FROM vw_ranking_carreira_docente
                    WHERE sigla_centro = ?
                    """,
                    (profile["sigla_centro"],),
                ).fetchone()
            )

            avaliacoes = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT ano, periodo, qtd_turmas_avaliadas, total_discentes_avaliadores,
                           media_atuacao_profissional, dp_atuacao_profissional,
                           media_postura_profissional, dp_postura_profissional
                    FROM fato_avaliacao_semestre
                    WHERE id_servidor = ?
                    ORDER BY ano ASC, periodo ASC
                    """,
                    (id_servidor,),
                ).fetchall()
            ]

            ensino_hist = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT ano, periodo, qtd_turmas_graduacao, qtd_turmas_pos,
                           carga_horaria_dedicada, qtd_componentes_distintos
                    FROM fato_ensino_semestre
                    WHERE id_servidor = ?
                    ORDER BY ano ASC, periodo ASC
                    """,
                    (id_servidor,),
                ).fetchall()
            ]

            projetos_bolsas = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT dimensao, codigo_oficial, titulo, papel_docente, situacao,
                           qtd_bolsas_remuneradas, qtd_discentes_voluntarios,
                           publico_atendido, ano_inicio, ano_fim
                    FROM fato_projeto_bolsa_carreira
                    WHERE id_servidor = ?
                    ORDER BY COALESCE(ano_inicio, 0) DESC, qtd_bolsas_remuneradas DESC, id_registro DESC
                    LIMIT 120
                    """,
                    (id_servidor,),
                ).fetchall()
            ]

            resumo_projetos_por_dim = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        dimensao,
                        COUNT(*) AS qtd_registros,
                        SUM(qtd_bolsas_remuneradas) AS bolsas_remuneradas,
                        SUM(qtd_discentes_voluntarios) AS discentes_voluntarios,
                        SUM(publico_atendido) AS publico_total
                    FROM fato_projeto_bolsa_carreira
                    WHERE id_servidor = ?
                    GROUP BY dimensao
                    ORDER BY bolsas_remuneradas DESC, qtd_registros DESC
                    """,
                    (id_servidor,),
                ).fetchall()
            ]

            orientacoes_resumo = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        nivel_orientacao,
                        SUM(qtd_orientacoes) AS total_orientacoes,
                        SUM(CASE WHEN bolsa_remunerada = 1 THEN qtd_orientacoes ELSE 0 END) AS com_bolsa_remunerada,
                        MIN(NULLIF(ano, 0)) AS primeiro_ano,
                        MAX(ano) AS ultimo_ano
                    FROM fato_orientacao_carreira
                    WHERE id_servidor = ?
                    GROUP BY nivel_orientacao
                    ORDER BY total_orientacoes DESC
                    """,
                    (id_servidor,),
                ).fetchall()
            ]

            canais = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT plataforma, url_canal, metrica_principal, descricao_curta
                    FROM dim_canal_comunicacao
                    WHERE id_servidor = ?
                    ORDER BY metrica_principal DESC, plataforma ASC
                    """,
                    (id_servidor,),
                ).fetchall()
            ]

        profile["comparativo_centro"] = center_avg
        profile["historico_avaliacoes"] = avaliacoes
        profile["historico_ensino"] = ensino_hist
        profile["resumo_projetos_bolsas"] = resumo_projetos_por_dim
        profile["projetos_e_bolsas"] = projetos_bolsas
        profile["orientacoes_por_nivel"] = orientacoes_resumo
        profile["canais_ativos"] = canais
        return profile

    def get_centers_ranking(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT
                    sigla_centro,
                    MAX(nome_centro) AS nome_centro,
                    COUNT(*) AS qtd_docentes,
                    ROUND(AVG(score_final_ranking), 2) AS media_score_final,
                    ROUND(MAX(score_final_ranking), 2) AS maior_score,
                    ROUND(AVG(score_avaliacao_aulas), 2) AS media_avaliacao,
                    ROUND(AVG(score_pesquisa_bolsas), 2) AS media_pesquisa,
                    ROUND(AVG(score_ensino_monitoria), 2) AS media_ensino,
                    ROUND(AVG(score_extensao_bolsas), 2) AS media_extensao,
                    ROUND(AVG(score_canais_ativos), 2) AS media_canais,
                    SUM(CASE WHEN estrelas >= 4.5 THEN 1 ELSE 0 END) AS qtd_excelencia,
                    SUM(total_projetos_abertos_carreira) AS total_projetos,
                    SUM(total_bolsas_geradas_carreira) AS total_bolsas
                FROM vw_ranking_carreira_docente
                GROUP BY sigla_centro
                HAVING COUNT(*) >= 5
                ORDER BY media_score_final DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def compare_docentes(self, server_ids: list[int]) -> list[dict[str, Any]]:
        clean_ids = [int(x) for x in server_ids[:4] if int(x) > 0]
        if not clean_ids:
            return []
        out = []
        for sid in clean_ids:
            d = self.get_docente_dossier(sid)
            if d:
                out.append(d)
        return out

    def get_methodology_info(self) -> dict[str, Any]:
        visibility = os.environ.get("METHODOLOGY_VISIBILITY", "private").strip().lower()
        base_info = {
            "visibility_mode": visibility,
            "dimensions": [
                {
                    "key": "avaliacao",
                    "title": "Avaliação Histórica em Sala",
                    "description": "Série histórica de atuação didática e postura profissional ponderada pelo número de discentes avaliadores e ancorada pelo Centro Acadêmico.",
                },
                {
                    "key": "pesquisa",
                    "title": "Pesquisa, Grupos & Bolsas de IC",
                    "description": "Projetos, grupos de pesquisa, iniciação científica e produção acadêmica registrada.",
                },
                {
                    "key": "ensino",
                    "title": "Ensino, Monitoria & Orientações",
                    "description": "Histórico de turmas na graduação/pós, projetos e bolsas de monitoria abertos nas disciplinas e orientações concluídas (TCC, Mestrado, Doutorado).",
                },
                {
                    "key": "extensao",
                    "title": "Extensão & Bolsas Sociais",
                    "description": "Ações de extensão, bolsas, participação discente e público atendido.",
                },
                {
                    "key": "canais",
                    "title": "Canais de comunicação",
                    "description": "Presença pública identificada em fontes como SIGAA, Lattes, ORCID e OpenAlex.",
                },
            ],
        }
        base_info["public_parameters"] = None
        base_info["notice"] = "Os parâmetros serão publicados na apresentação do projeto."
        if visibility != "public":
            return base_info

        base_info["notice"] = "Metodologia indisponível para a base atual."
        try:
            config = load_ranking_methodology()
            with closing(self._connect()) as conn:
                cycle = conn.execute(
                    "SELECT DISTINCT codigo_ciclo, versao_metodologia FROM vw_ranking_carreira_docente"
                ).fetchall()
        except (FileNotFoundError, ValueError, YAMLError, sqlite3.Error):
            return base_info
        if len(cycle) != 1 or tuple(cycle[0]) != (str(config["cycle_code"]), str(config["version"])):
            return base_info

        base_info["public_parameters"] = {key: value for key, value in config.items() if key != "visibility_mode"}
        base_info["notice"] = f"Ciclo {config['cycle_code']} · versão {config['version']}"
        base_info["scoring_steps"] = [
            (
                "Recorte. Entram docentes com pelo menos duas turmas avaliadas, ou docentes do quadro permanente "
                "com uma turma avaliada ou duas turmas registradas."
            ),
            (
                "Avaliação. Combina as médias históricas de atuação e postura e aplica o desconto de dispersão "
                "configurado. A nota é aproximada da média do centro com peso n/(n+m), em que n é o número de "
                "avaliadores e m é o parâmetro de suavização. Centros com menos de cinco docentes com avaliação "
                "válida usam a média geral. Na ausência de avaliação individual, usa-se 85% da média de "
                "referência. Se toda a base carece de avaliações, a referência é 8,5. A configuração define os "
                "pesos da nota ajustada, em escala de 0 a 100, e do percentil no centro."
            ),
            (
                "Ensino, pesquisa e extensão. Os registros recebem pesos por indicador. Para a pontuação bruta P "
                "e o tempo de carreira Y, usa-se uma combinação de log(1+P) e log(1+P/Y), com um piso para Y. "
                "Em cada dimensão, o índice positivo I recebe a nota 100 × min(1, I/Q)^κ, em que Q é o quantil "
                "dos índices positivos. A transformação considera o tempo de carreira e reduz o efeito de extremos."
            ),
            "Canais. Cada plataforma identificada contribui uma vez até o limite de 100 pontos. Scholar e ResearchGate compartilham um peso.",
            (
                "Nota geral. Soma das dimensões pelos pesos configurados para o regime de trabalho. Quando "
                "habilitado, o bônus é concedido se duas ou três dimensões de atividade atingem o piso. "
                "A nota vai de 0 a 100 e é arredondada a duas casas. A primeira faixa cujo mínimo a nota alcança "
                "define as estrelas."
            ),
            "Desempate geral. Maior soma de projetos e bolsas, seguido pelo número de avaliadores e pelo menor identificador institucional.",
        ]
        base_info["limitations"] = (
            "A pontuação reflete o recorte disponível e depende dos pesos escolhidos pelo grupo. "
            "Cobertura histórica desigual, avaliações ausentes e diferenças de oportunidade entre regimes "
            "afetam a comparação. A identificação de canais depende da cobertura das plataformas."
        )
        return base_info
