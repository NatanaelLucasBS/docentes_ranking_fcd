#!/usr/bin/env python3
"""
Construção da Camada Gold — Base Curada Final de Carreira Docente (Fase 2 / Etapa a — Parte 2).

Atende diretamente ao Item (a) do enunciado do professor:
"a) considere a etapa de preparação dos dados, com junção de bases, informações que
    julguem relevantes, que produzam uma base curada final usada para os relatórios"

Regras de Negócio Aplicadas:
- RN01 (Sigilo em dev): A Base Curada Gold (Etapa a) reúne apenas métricas factuais,
  auditadas e integradas de carreira (Ensino, Avaliação, Pesquisa/Bolsas IC, Monitoria,
  Extensão/Bolsas e Canais de Comunicação Ativos), SEM gravar pesos secretos nem
  estrelas da Fase 3.
- RN03 (Foco no Ranking): Consolida indicadores objetivos de validação das aulas por
  projetos e bolsas abertas em toda a carreira na UFRN.
- RN04 (Medallion): Lê exclusivamente da Camada Silver (`data/silver/`) e grava a
  Camada Gold (`data/gold/`).
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.io_utils import GOLD_DIR, SILVER_DIR, read_utf8_csv, sha256_file, write_utf8_csv  # noqa: E402


def main() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    carreira_rows = read_utf8_csv(SILVER_DIR / "silver_resumo_carreira_docente.csv")
    canais_rows = read_utf8_csv(SILVER_DIR / "silver_dim_canais_comunicacao.csv")

    canais_by_sid: dict[int, dict[str, dict[str, str]]] = defaultdict(dict)
    for c in canais_rows:
        canais_by_sid[int(c["id_servidor"])][c["plataforma"]] = c

    gold_rows: list[dict[str, Any]] = []
    for r in carreira_rows:
        sid = int(r["id_servidor"])
        cmap = canais_by_sid.get(sid, {})

        turmas_aval = int(r["turmas_avaliadas_carreira"] or 0)
        quadro_perm = str(r["docente_quadro_permanente"]).lower() == "true"
        turmas_totais = int(r["turmas_graduacao_carreira"] or 0) + int(r["turmas_pos_carreira"] or 0)
        projetos_totais = int(r["total_projetos_abertos_carreira"] or 0)
        bolsas_totais = int(r["total_bolsas_remuneradas_carreira"] or 0)
        orient_totais = int(r["total_orientacoes_carreira"] or 0)

        # Critério objetivo de elegibilidade na Base Curada para o Ranking Principal:
        # Docente ativo com histórico mínimo auditável na UFRN (>= 2 turmas avaliadas OU
        # docente permanente com atuação registrada em turmas/projetos).
        elegivel_ranking = (turmas_aval >= 2) or (quadro_perm and (turmas_aval >= 1 or turmas_totais >= 2))
        if elegivel_ranking:
            status_curadoria = "ELEGIVEL_RANKING_PRINCIPAL"
        else:
            status_curadoria = "EM_CONSOLIDACAO_HISTORICO_INICIAL"

        # Quantidade de dimensões da tríade (Ensino/Monitoria, Pesquisa, Extensão) com projetos/bolsas abertos
        dimensoes_com_projetos = (
            (1 if int(r["projetos_ensino_abertos"] or 0) > 0 else 0)
            + (1 if int(r["projetos_pesquisa_coordenados"] or 0) > 0 else 0)
            + (1 if int(r["acoes_extensao_coordenadas"] or 0) > 0 else 0)
        )

        # Consolidação factual dos canais de comunicação ativos
        plataformas_ativas = sorted(cmap.keys())
        canais_externos_alem_sigaa = [p for p in plataformas_ativas if p != "SIGAA"]
        obras_openalex = int(cmap["OPENALEX"]["metrica_principal"]) if "OPENALEX" in cmap else 0

        anos = max(0.5, float(r["anos_carreira_ufrn"] or 0.5))
        taxa_projetos_por_ano = round(projetos_totais / anos, 3)
        taxa_bolsas_por_ano = round(bolsas_totais / anos, 3)

        gold_rows.append(
            {
                # Identificação e Carreira Institucional
                "id_servidor": sid,
                "siape": r["siape"],
                "nome_completo": r["nome_completo"],
                "sigla_centro": r["sigla_centro"],
                "id_unidade": r["id_unidade"],
                "nome_unidade": r["nome_unidade"],
                "formacao": r["formacao"],
                "regime_trabalho": r["regime_trabalho"],
                "vinculo": r["vinculo"],
                "docente_quadro_permanente": quadro_perm,
                "data_admissao": r["data_admissao"],
                "anos_carreira_ufrn": float(r["anos_carreira_ufrn"] or 0.0),
                "qtd_progressoes_carreira": int(r["qtd_progressoes_carreira"] or 0),
                "elegivel_ranking": elegivel_ranking,
                "status_curadoria": status_curadoria,
                # Dimensão 1 — Avaliação Docente em Sala de Aula
                "semestres_avaliados": int(r["semestres_avaliados"] or 0),
                "turmas_avaliadas_carreira": turmas_aval,
                "total_discentes_avaliadores": int(r["total_discentes_avaliadores"] or 0),
                "media_historica_atuacao": r["media_historica_atuacao"],
                "media_historica_postura": r["media_historica_postura"],
                "dp_medio_avaliacao": r["dp_medio_avaliacao"],
                # Dimensão 2 — Ensino, Monitoria & Orientações
                "turmas_graduacao_carreira": int(r["turmas_graduacao_carreira"] or 0),
                "turmas_pos_carreira": int(r["turmas_pos_carreira"] or 0),
                "carga_horaria_total_carreira": int(r["carga_horaria_total_carreira"] or 0),
                "projetos_ensino_abertos": int(r["projetos_ensino_abertos"] or 0),
                "bolsas_monitoria_abertas": int(r["bolsas_monitoria_abertas"] or 0),
                "orientacoes_tcc_graduacao": int(r["orientacoes_tcc_graduacao"] or 0),
                "orientacoes_especializacao": int(r["orientacoes_especializacao"] or 0),
                "orientacoes_mestrado": int(r["orientacoes_mestrado"] or 0),
                "orientacoes_doutorado": int(r["orientacoes_doutorado"] or 0),
                "total_orientacoes_carreira": orient_totais,
                # Dimensão 3 — Pesquisa, Grupos & Bolsas de IC Abertas
                "projetos_pesquisa_coordenados": int(r["projetos_pesquisa_coordenados"] or 0),
                "projetos_pesquisa_colaborados": int(r["projetos_pesquisa_colaborados"] or 0),
                "grupos_pesquisa_liderados": int(r["grupos_pesquisa_liderados"] or 0),
                "bolsas_ic_remuneradas_abertas": int(r["bolsas_ic_remuneradas_abertas"] or 0),
                "planos_ic_voluntarios_abertos": int(r["planos_ic_voluntarios_abertos"] or 0),
                "artigos_qualis_a": int(r["artigos_qualis_a"] or 0),
                "artigos_outros_eventos": int(r["artigos_outros_eventos"] or 0),
                "livros_e_capitulos": int(r["livros_e_capitulos"] or 0),
                "patentes_e_softwares": int(r["patentes_e_softwares"] or 0),
                "obras_indexadas_openalex": obras_openalex,
                # Dimensão 4 — Extensão & Bolsas Sociais Abertas
                "acoes_extensao_coordenadas": int(r["acoes_extensao_coordenadas"] or 0),
                "bolsas_extensao_abertas": int(r["bolsas_extensao_abertas"] or 0),
                "discentes_voluntarios_extensao": int(r["discentes_voluntarios_extensao"] or 0),
                "publico_atendido_extensao": int(r["publico_atendido_extensao"] or 0),
                # Síntese Objetiva de Validação das Aulas por Projetos e Bolsas na Carreira
                "dimensoes_triade_com_projetos": dimensoes_com_projetos,
                "total_projetos_abertos_carreira": projetos_totais,
                "total_bolsas_remuneradas_carreira": bolsas_totais,
                "total_vagas_discentes_projetos_carreira": int(r["total_vagas_discentes_projetos_carreira"] or 0),
                "taxa_projetos_por_ano_ufrn": taxa_projetos_por_ano,
                "taxa_bolsas_por_ano_ufrn": taxa_bolsas_por_ano,
                # Dimensão 5 — Canais de Comunicação Ativos & Ciência Aberta
                "qtd_canais_ativos_total": len(plataformas_ativas),
                "qtd_canais_externos_ativos": len(canais_externos_alem_sigaa),
                "plataformas_ativas": "|".join(plataformas_ativas),
                "possui_lattes_publico": "LATTES" in cmap,
                "possui_orcid_verificado": "ORCID" in cmap,
                "possui_openalex_ativo": "OPENALEX" in cmap,
                "possui_github_ativo": "GITHUB" in cmap,
                "possui_youtube_ativo": "YOUTUBE" in cmap,
                "possui_linkedin_ativo": "LINKEDIN" in cmap,
                "possui_scholar_ou_rg": ("SCHOLAR" in cmap) or ("RESEARCHGATE" in cmap),
                "url_sigaa": cmap.get("SIGAA", {}).get("url_canal", r["url_portal_sigaa"]),
                "url_lattes": cmap.get("LATTES", {}).get("url_canal", ""),
                "url_orcid": cmap.get("ORCID", {}).get("url_canal", ""),
                "url_github": cmap.get("GITHUB", {}).get("url_canal", ""),
                "url_youtube": cmap.get("YOUTUBE", {}).get("url_canal", ""),
                "url_linkedin": cmap.get("LINKEDIN", {}).get("url_canal", ""),
            }
        )

    gold_csv = GOLD_DIR / "gold_base_curada_docentes.csv"
    fieldnames = list(gold_rows[0].keys())
    write_utf8_csv(gold_csv, fieldnames, gold_rows)

    # Exporta também a tabela de canais curada na Gold para uso direto nos relatórios e carga SQL
    gold_canais_csv = GOLD_DIR / "gold_canais_docentes.csv"
    write_utf8_csv(gold_canais_csv, list(canais_rows[0].keys()), canais_rows)

    # Dicionário de dados formal da Base Curada Final (Item a)
    dict_md = GOLD_DIR / "gold_dicionario_dados.md"
    dict_lines = [
        "# Dicionário de Dados — Base Curada Final (`gold_base_curada_docentes.csv`)",
        "",
        "Base curada produzida ao final da **Etapa (a)** seguindo a **Arquitetura Medallion (`Bronze -> Silver -> Gold`)**.",
        f"- **Total de Docentes Curados:** `{len(gold_rows)}`",
        f"- **Total de Variáveis Auditadas:** `{len(fieldnames)}`",
        "",
        "| # | Coluna | Descrição na Análise de Carreira do Ranking |",
        "|---:|:---|:---|",
    ]
    for i, col in enumerate(fieldnames, start=1):
        dict_lines.append(f"| {i} | `{col}` | Indicador curado e higienizado da carreira docente na UFRN |")
    dict_md.write_text("\n".join(dict_lines) + "\n", encoding="utf-8")

    elegiveis = sum(1 for g in gold_rows if g["elegivel_ranking"])
    channels_manifest = SILVER_DIR / "manifest_silver_channels.json"
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "layer": "GOLD_CURATED_CAREER_BASE",
        "total_docentes": len(gold_rows),
        "elegiveis_ranking_principal": elegiveis,
        "em_consolidacao_inicial": len(gold_rows) - elegiveis,
        "total_columns": len(fieldnames),
        "total_verified_channels": len(canais_rows),
        "channel_coverage": json.loads(channels_manifest.read_text(encoding="utf-8")) if channels_manifest.is_file() else None,
        "artifacts": [
            {"file": gold_csv.name, "size_bytes": gold_csv.stat().st_size, "sha256": sha256_file(gold_csv)},
            {
                "file": gold_canais_csv.name,
                "size_bytes": gold_canais_csv.stat().st_size,
                "sha256": sha256_file(gold_canais_csv),
            },
            {"file": dict_md.name, "size_bytes": dict_md.stat().st_size, "sha256": sha256_file(dict_md)},
        ],
    }
    with open(GOLD_DIR / "manifest_gold.json", "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    print(f"[Fase 2 -> Gold] Base Curada Final gerada com sucesso em {gold_csv}!")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
