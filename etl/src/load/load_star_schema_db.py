#!/usr/bin/env python3
"""
Carregador do Banco de Dados Final em Esquema Estrela — Fase 4 / Etapa (d).

Popula fisicamente as 9 tabelas do modelo dimensional Estrela (`dim_unidade`, `dim_docente`,
`fato_avaliacao_semestre`, `fato_ensino_semestre`, `fato_projeto_bolsa_carreira`,
`fato_orientacao_carreira`, `dim_canal_comunicacao`, `dim_ciclo_ranking`, `fato_score_ranking`)
e cria a view unificada de consulta rápida `vw_ranking_carreira_docente`.

Suporta nativamente SQLite (`data/gold/ranking_docentes_ufrn.db` — execução instantânea local e
no Google Colab sem servidor externo) mantendo 100% de paridade estrutural com o DDL PostgreSQL.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.io_utils import GOLD_DIR, PROJECT_ROOT, SILVER_DIR, parse_float, parse_int, read_utf8_csv  # noqa: E402

DEFAULT_SQLITE_PATH = GOLD_DIR / "ranking_docentes_ufrn.db"
SCHEMA_SQL_FILE = PROJECT_ROOT / "database" / "migrations" / "001_initial_star_schema.sql"
VIEW_SQL_FILE = PROJECT_ROOT / "database" / "views" / "vw_ranking_carreira_docente.sql"


def build_sqlite_star_schema(db_path: Path = DEFAULT_SQLITE_PATH) -> dict[str, int]:
    """Publica o SQLite depois de concluir a carga e validar a integridade."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".ranking-", dir=db_path.parent) as temp:
        candidate = Path(temp) / db_path.name
        counts = _populate_sqlite_star_schema(candidate)
        candidate.replace(db_path)
        return counts


def _populate_sqlite_star_schema(db_path: Path) -> dict[str, int]:
    ddl_script = (
        SCHEMA_SQL_FILE.read_text(encoding="utf-8")
        + "\n"
        + VIEW_SQL_FILE.read_text(encoding="utf-8")
    )

    unidades = read_utf8_csv(SILVER_DIR / "silver_dim_unidades.csv")
    docentes = read_utf8_csv(SILVER_DIR / "silver_dim_docentes.csv")
    gold_curated = {int(r["id_servidor"]): r for r in read_utf8_csv(GOLD_DIR / "gold_base_curada_docentes.csv")}
    avaliacoes = read_utf8_csv(SILVER_DIR / "silver_fato_avaliacoes_semestre.csv")
    ensino = read_utf8_csv(SILVER_DIR / "silver_fato_ensino_semestre.csv")
    projetos = read_utf8_csv(SILVER_DIR / "silver_fato_projetos_bolsas_carreira.csv")
    orientacoes = read_utf8_csv(SILVER_DIR / "silver_fato_orientacoes_carreira.csv")
    canais = read_utf8_csv(GOLD_DIR / "gold_canais_docentes.csv")
    scores = read_utf8_csv(GOLD_DIR / "gold_ranking_docentes_score.csv")
    cycles = {(row["codigo_ciclo"], row["versao_metodologia"]) for row in scores}
    if len(cycles) != 1 or any(version.endswith("-template") for _, version in cycles):
        raise ValueError("A carga requer scores de um único ciclo com metodologia final.")

    valid_unit_ids = {int(u["id_unidade"]) for u in unidades}

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(ddl_script)
        with conn:
            conn.executemany(
                """
                INSERT INTO dim_unidade
                (id_unidade, sigla_unidade, nome_unidade, sigla_centro, nome_centro, tipo_unidade, municipio)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(u["id_unidade"]),
                        u["sigla_unidade"],
                        u["nome_unidade"],
                        u["sigla_centro"],
                        u["nome_centro"],
                        u["tipo_unidade"],
                        u["municipio"],
                    )
                    for u in unidades
                ],
            )

            conn.executemany(
                """
                INSERT INTO dim_docente (
                    id_servidor, siape, siapes_vinculados, nome_completo, nome_busca, sexo,
                    formacao, regime_trabalho, vinculo, categoria, classe_funcional,
                    docente_quadro_permanente, elegivel_ranking, data_admissao,
                    anos_carreira_ufrn, id_unidade, url_portal_sigaa, metodo_unificacao_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(d["id_servidor"]),
                        d["siape"],
                        d["siapes_vinculados"],
                        d["nome_completo"],
                        d["nome_busca"],
                        d["sexo"],
                        d["formacao"],
                        d["regime_trabalho"],
                        d["vinculo"],
                        d["categoria"],
                        d["classe_funcional"],
                        1 if str(d["docente_quadro_permanente"]).lower() == "true" else 0,
                        1
                        if str(gold_curated.get(int(d["id_servidor"]), {}).get("elegivel_ranking", "false")).lower()
                        == "true"
                        else 0,
                        d["data_admissao"] or None,
                        parse_float(d["anos_carreira_ufrn"], 0.0),
                        int(d["id_unidade"])
                        if d["id_unidade"] and int(d["id_unidade"]) in valid_unit_ids
                        else None,
                        d["url_portal_sigaa"],
                        d["metodo_unificacao_id"],
                    )
                    for d in docentes
                ],
            )

            conn.executemany(
                """
                INSERT INTO fato_avaliacao_semestre (
                    id_servidor, ano, periodo, qtd_turmas_avaliadas, total_discentes_avaliadores,
                    media_atuacao_profissional, dp_atuacao_profissional,
                    media_postura_profissional, dp_postura_profissional
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(a["id_servidor"]),
                        int(a["ano"]),
                        int(a["periodo"]),
                        int(a["qtd_turmas_avaliadas"]),
                        int(a["total_discentes_avaliadores"]),
                        float(a["media_atuacao_profissional"]),
                        float(a["dp_atuacao_profissional"]),
                        float(a["media_postura_profissional"]),
                        float(a["dp_postura_profissional"]),
                    )
                    for a in avaliacoes
                ],
            )

            conn.executemany(
                """
                INSERT INTO fato_ensino_semestre (
                    id_servidor, ano, periodo, qtd_turmas_graduacao, qtd_turmas_pos,
                    qtd_turmas_outros, carga_horaria_dedicada, qtd_componentes_distintos
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(e["id_servidor"]),
                        int(e["ano"]),
                        int(e["periodo"]),
                        int(e["qtd_turmas_graduacao"]),
                        int(e["qtd_turmas_pos"]),
                        int(e["qtd_turmas_outros"]),
                        int(e["carga_horaria_dedicada"]),
                        int(e["qtd_componentes_distintos"]),
                    )
                    for e in ensino
                ],
            )

            conn.executemany(
                """
                INSERT INTO fato_projeto_bolsa_carreira (
                    id_servidor, dimensao, codigo_oficial, titulo, papel_docente, situacao,
                    qtd_bolsas_remuneradas, qtd_discentes_voluntarios, publico_atendido,
                    ano_inicio, ano_fim
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(p["id_servidor"]),
                        p["dimensao"],
                        p["codigo_oficial"],
                        p["titulo"],
                        p["papel_docente"],
                        p["situacao"],
                        int(p["qtd_bolsas_remuneradas"]),
                        int(p["qtd_discentes_voluntarios"]),
                        int(p["publico_atendido"]),
                        parse_int(p["ano_inicio"], 0) or None,
                        parse_int(p["ano_fim"], 0) or None,
                    )
                    for p in projetos
                ],
            )

            conn.executemany(
                """
                INSERT INTO fato_orientacao_carreira
                (id_servidor, nivel_orientacao, modalidade_bolsa, bolsa_remunerada, ano, qtd_orientacoes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(o["id_servidor"]),
                        o["nivel_orientacao"],
                        o["modalidade_bolsa"],
                        1 if str(o["bolsa_remunerada"]).lower() == "true" else 0,
                        int(o["ano"]),
                        int(o["qtd_orientacoes"]),
                    )
                    for o in orientacoes
                ],
            )

            conn.executemany(
                """
                INSERT INTO dim_canal_comunicacao
                (id_servidor, plataforma, url_canal, verificado_ativo, metrica_principal, descricao_curta, ultima_coleta)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        int(c["id_servidor"]),
                        c["plataforma"],
                        c["url_canal"],
                        1 if str(c["verificado_ativo"]).lower() == "true" else 0,
                        int(c["metrica_principal"] or 0),
                        c["descricao_curta"],
                        c["ultima_coleta"],
                    )
                    for c in canais
                ],
            )

            first_score = scores[0]
            cur = conn.execute(
                "INSERT INTO dim_ciclo_ranking (codigo_ciclo, versao_metodologia, publicado_aberto) VALUES (?, ?, ?)",
                (first_score["codigo_ciclo"], first_score["versao_metodologia"], 0),
            )
            ciclo_id = int(cur.lastrowid)

            conn.executemany(
                """
                INSERT INTO fato_score_ranking (
                    id_ciclo, id_servidor, score_avaliacao_aulas, score_ensino_monitoria,
                    score_pesquisa_bolsas, score_extensao_bolsas, score_canais_ativos,
                    bonus_carreira_completa, score_final_ranking, estrelas, faixa_classificacao,
                    posicao_geral, posicao_centro, posicao_unidade, total_turmas_carreira,
                    total_projetos_abertos_carreira, total_bolsas_geradas_carreira,
                    total_orientacoes_carreira, selos_carreira
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        ciclo_id,
                        int(s["id_servidor"]),
                        float(s["score_avaliacao_aulas"]),
                        float(s["score_ensino_monitoria"]),
                        float(s["score_pesquisa_bolsas"]),
                        float(s["score_extensao_bolsas"]),
                        float(s["score_canais_ativos"]),
                        float(s["bonus_carreira_completa"]),
                        float(s["score_final_ranking"]),
                        float(s["estrelas"]),
                        s["faixa_classificacao"],
                        int(s["posicao_geral"]),
                        int(s["posicao_centro"]),
                        int(s["posicao_unidade"]),
                        int(s["total_turmas_carreira"]),
                        int(s["total_projetos_abertos_carreira"]),
                        int(s["total_bolsas_geradas_carreira"]),
                        int(s["total_orientacoes_carreira"]),
                        s["selos_carreira"],
                    )
                    for s in scores
                ],
            )

        tables = [
            "dim_unidade",
            "dim_docente",
            "fato_avaliacao_semestre",
            "fato_ensino_semestre",
            "fato_projeto_bolsa_carreira",
            "fato_orientacao_carreira",
            "dim_canal_comunicacao",
            "dim_ciclo_ranking",
            "fato_score_ranking",
            "vw_ranking_carreira_docente",
        ]
        counts = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]  # noqa: S608
            for t in tables
        }
        if counts["vw_ranking_carreira_docente"] != len(scores):
            raise ValueError("O banco final não contém todos os docentes pontuados na base Gold.")
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("O banco final falhou na verificação de integridade.")
        return counts
    finally:
        conn.close()


def main() -> None:
    counts = build_sqlite_star_schema(DEFAULT_SQLITE_PATH)
    size_mb = DEFAULT_SQLITE_PATH.stat().st_size / (1024 * 1024)
    print(f"[Fase 4 -> DB] Banco Star Schema populado em {DEFAULT_SQLITE_PATH} ({size_mb:.2f} MB)!")
    print(json.dumps(counts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
