#!/usr/bin/env python3
"""
Gerador Oficial de Relatórios Analíticos sobre a Base Curada Final (Fase 2 / Etapa a).

Cumpre integralmente a parte final do Item (a) do enunciado:
"a) considere a etapa de preparação dos dados, com junção de bases, informações que
    julguem relevantes, que produzam uma base curada final usada para os relatórios"

Consome EXCLUSIVAMENTE `data/gold/gold_base_curada_docentes.csv` e `data/gold/gold_canais_docentes.csv`
e gera os relatórios analíticos tabulares (CSV) e executivo (Markdown) em `data/gold/relatorios/`.
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common.io_utils import GOLD_DIR, read_utf8_csv, write_utf8_csv  # noqa: E402

REPORTS_DIR = GOLD_DIR / "relatorios"


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    rows = read_utf8_csv(GOLD_DIR / "gold_base_curada_docentes.csv")
    canais = read_utf8_csv(GOLD_DIR / "gold_canais_docentes.csv")
    manifest = GOLD_DIR / "manifest_gold.json"
    coverage = json.loads(manifest.read_text(encoding="utf-8")).get("channel_coverage") if manifest.is_file() else None

    # 1. Relatório por Centro Acadêmico
    by_center: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by_center[r["sigla_centro"]].append(r)

    center_report_rows: list[dict[str, Any]] = []
    for centro, crows in sorted(by_center.items(), key=lambda kv: len(kv[1]), reverse=True):
        atu_vals = [float(x["media_historica_atuacao"]) for x in crows if x["media_historica_atuacao"] != ""]
        pos_vals = [float(x["media_historica_postura"]) for x in crows if x["media_historica_postura"] != ""]
        projs = sum(int(x["total_projetos_abertos_carreira"]) for x in crows)
        bolsas = sum(int(x["total_bolsas_remuneradas_carreira"]) for x in crows)
        orient = sum(int(x["total_orientacoes_carreira"]) for x in crows)
        ext_ch = sum(1 for x in crows if int(x["qtd_canais_externos_ativos"]) > 0)
        eleg = sum(1 for x in crows if x["elegivel_ranking"].lower() == "true")

        center_report_rows.append(
            {
                "sigla_centro": centro,
                "total_docentes": len(crows),
                "docentes_elegiveis_ranking": eleg,
                "media_atuacao_sala": round(statistics.mean(atu_vals), 3) if atu_vals else "",
                "media_postura_sala": round(statistics.mean(pos_vals), 3) if pos_vals else "",
                "total_projetos_abertos": projs,
                "media_projetos_por_docente": round(projs / len(crows), 2),
                "total_bolsas_remuneradas_abertas": bolsas,
                "media_bolsas_por_docente": round(bolsas / len(crows), 2),
                "total_orientacoes_carreira": orient,
                "docentes_com_canais_externos": ext_ch,
                "pct_presenca_digital_externa": round(100.0 * ext_ch / len(crows), 1),
            }
        )
    write_utf8_csv(REPORTS_DIR / "relatorio_01_por_centro_academico.csv", list(center_report_rows[0].keys()), center_report_rows)

    # 2. Relatório por Regime de Trabalho (Justificativa Factual para Pesos DE/40h vs 20h)
    by_regime: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by_regime[r["regime_trabalho"]].append(r)

    regime_report_rows: list[dict[str, Any]] = []
    for reg, rrows in sorted(by_regime.items(), key=lambda kv: len(kv[1]), reverse=True):
        atu_vals = [float(x["media_historica_atuacao"]) for x in rrows if x["media_historica_atuacao"] != ""]
        pesq_projs = [int(x["projetos_pesquisa_coordenados"]) for x in rrows]
        ic_bolsas = [int(x["bolsas_ic_remuneradas_abertas"]) for x in rrows]
        ens_projs = [int(x["projetos_ensino_abertos"]) for x in rrows]
        ext_acoes = [int(x["acoes_extensao_coordenadas"]) for x in rrows]

        regime_report_rows.append(
            {
                "regime_trabalho": reg,
                "total_docentes": len(rrows),
                "media_atuacao_sala": round(statistics.mean(atu_vals), 3) if atu_vals else "",
                "media_projetos_pesquisa": round(statistics.mean(pesq_projs), 2),
                "mediana_projetos_pesquisa": round(statistics.median(pesq_projs), 1),
                "media_bolsas_ic_abertas": round(statistics.mean(ic_bolsas), 2),
                "media_projetos_ensino_monitoria": round(statistics.mean(ens_projs), 2),
                "media_acoes_extensao": round(statistics.mean(ext_acoes), 2),
            }
        )
    write_utf8_csv(REPORTS_DIR / "relatorio_02_por_regime_trabalho.csv", list(regime_report_rows[0].keys()), regime_report_rows)

    # 3. Relatório de Cobertura de Canais de Comunicação Ativos
    plat_counter = Counter(c["plataforma"] for c in canais)
    canais_report_rows = [
        {
            "plataforma": plat,
            "docentes_com_canal_verificado": cnt,
            "percentual_corpo_docente": round(100.0 * cnt / len(rows), 2),
        }
        for plat, cnt in plat_counter.most_common()
    ]
    write_utf8_csv(REPORTS_DIR / "relatorio_03_cobertura_canais_ativos.csv", list(canais_report_rows[0].keys()), canais_report_rows)

    # 4. Relatório Factual de Destaques em Abertura de Projetos e Bolsas na Carreira (Sem Score Secreto)
    top_career = sorted(
        rows,
        key=lambda x: (int(x["total_projetos_abertos_carreira"]) + int(x["total_bolsas_remuneradas_carreira"])),
        reverse=True,
    )[:50]
    top_rows = [
        {
            "id_servidor": x["id_servidor"],
            "nome_completo": x["nome_completo"],
            "sigla_centro": x["sigla_centro"],
            "regime_trabalho": x["regime_trabalho"],
            "anos_carreira_ufrn": x["anos_carreira_ufrn"],
            "media_historica_atuacao": x["media_historica_atuacao"],
            "total_projetos_abertos_carreira": x["total_projetos_abertos_carreira"],
            "total_bolsas_remuneradas_carreira": x["total_bolsas_remuneradas_carreira"],
            "total_orientacoes_carreira": x["total_orientacoes_carreira"],
            "plataformas_ativas": x["plataformas_ativas"],
        }
        for x in top_career
    ]
    write_utf8_csv(REPORTS_DIR / "relatorio_04_amostra_volume_projetos_e_bolsas.csv", list(top_rows[0].keys()), top_rows)

    # 5. Relatório Executivo Consolidado em Markdown
    total_doc = len(rows)
    total_eleg = sum(1 for r in rows if r["elegivel_ranking"].lower() == "true")
    total_projs = sum(int(r["total_projetos_abertos_carreira"]) for r in rows)
    total_bolsas = sum(int(r["total_bolsas_remuneradas_carreira"]) for r in rows)
    total_orient = sum(int(r["total_orientacoes_carreira"]) for r in rows)
    triade_completa = sum(1 for r in rows if int(r["dimensoes_triade_com_projetos"]) == 3)

    md = [
        "# Relatório Analítico da Base Curada Final — Docentes UFRN (Etapa `a`)",
        "",
        f"- **Data de Emissão:** `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}`",
        "- **Fonte Exclusiva:** `data/gold/gold_base_curada_docentes.csv` (Arquitetura Medallion `Bronze -> Silver -> Gold`)",
        "",
        "## 1. Indicadores Globais da Carreira Docente Curada",
        "",
        f"- **Total de Docentes Únicos Ativos na Base Curada:** `{total_doc}`",
        f"- **Docentes Elegíveis ao Ranking Principal:** `{total_eleg}` (`{100.0*total_eleg/total_doc:.1f}%`)",
        f"- **Total Acumulado de Projetos Abertos/Coordenados na Carreira:** `{total_projs:,}`",
        f"- **Total Acumulado de Bolsas Remuneradas Abertas (Monitoria + IC + Extensão):** `{total_bolsas:,}`",
        f"- **Total Acumulado de Orientações Acadêmicas na Carreira:** `{total_orient:,}`",
        f"- **Docentes com Projetos Abertos simultaneamente em Ensino, Pesquisa e Extensão:** `{triade_completa}` (`{100.0*triade_completa/total_doc:.1f}%`)",
        "",
        "## 2. Desempenho e Produção Acumulada por Regime de Trabalho",
        "",
        "| Regime | Docentes | Média Atuação Sala | Média Proj. Pesquisa | Média Bolsas IC | Média Proj. Monitoria | Média Ações Extensão |",
        "|:---|---:|---:|---:|---:|---:|---:|",
    ]
    for rr in regime_report_rows:
        md.append(
            f"| **{rr['regime_trabalho']}** | {rr['total_docentes']} | {rr['media_atuacao_sala']} | "
            f"{rr['media_projetos_pesquisa']} | {rr['media_bolsas_ic_abertas']} | "
            f"{rr['media_projetos_ensino_monitoria']} | {rr['media_acoes_extensao']} |"
        )

    md.extend(
        [
            "",
            "## 3. Cobertura dos canais identificados",
            "",
            "Os resultados mostram vínculos identificados nas fontes consultadas. A cobertura depende da plataforma e do pareamento dos perfis.",
            "",
            *(
                [
                    f"O SIGAA foi consultado para {coverage['docentes_consultados_sigaa']} dos "
                    f"{coverage['docentes_no_recorte']} docentes. "
                    f"A coleta alcançou {coverage['portais_sigaa_alcancaveis']} portais.",
                    "",
                ]
                if coverage else []
            ),
            "| Plataforma | Docentes com canal identificado | Cobertura (%) |",
            "|:---|---:|---:|",
        ]
    )
    for cr in canais_report_rows:
        md.append(f"| `{cr['plataforma']}` | {cr['docentes_com_canal_verificado']} | {cr['percentual_corpo_docente']}% |")

    md.extend(
        [
            "",
            "## 4. Síntese por Centro Acadêmico / Unidade Especializada (Top 15)",
            "",
            "| Centro | Docentes | Elegíveis | Média Atuação | Total Projetos Abertos | Total Bolsas Abertas | % Canais Externos |",
            "|:---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for cr in center_report_rows[:15]:
        md.append(
            f"| **{cr['sigla_centro']}** | {cr['total_docentes']} | {cr['docentes_elegiveis_ranking']} | "
            f"{cr['media_atuacao_sala']} | {cr['total_projetos_abertos']} | "
            f"{cr['total_bolsas_remuneradas_abertas']} | {cr['pct_presenca_digital_externa']}% |"
        )

    out_md = REPORTS_DIR / "RELATORIO_EXECUTIVO_BASE_CURADA.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[Fase 2 -> Relatórios] 5 relatórios analíticos gerados em {REPORTS_DIR}")


if __name__ == "__main__":
    main()
