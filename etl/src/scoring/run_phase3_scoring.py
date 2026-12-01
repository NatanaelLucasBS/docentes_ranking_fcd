#!/usr/bin/env python3
"""
Orquestrador da Fase 3 (Etapa b):
Executa o Motor de Score sobre a Base Curada Final (`data/gold/gold_base_curada_docentes.csv`),
calcula posições (Geral, por Centro e por Unidade), grava `data/gold/gold_ranking_docentes_score.csv`
(compatível com `fato_score_ranking` do PostgreSQL) e gera o Memorial Matemático e Estatístico
privado em `docs/private/MEMORIAL_METODOLOGIA_ETAPA_B.md`.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.io_utils import CONFIG_DIR, GOLD_DIR, PROJECT_ROOT, read_utf8_csv, sha256_file, write_utf8_csv  # noqa: E402
from scoring.engine import CareerRankingEngine, load_methodology_config  # noqa: E402


def resolve_methodology_path() -> Path:
    env_rel = os.environ.get("METHODOLOGY_CONFIG_PATH", "").strip()
    if env_rel:
        p = Path(env_rel)
        return p if p.is_absolute() else (PROJECT_ROOT / p)
    priv = CONFIG_DIR / "methodology.private.yaml"
    return priv if priv.exists() else (CONFIG_DIR / "methodology.example.yaml")


def main() -> None:
    cfg_path = resolve_methodology_path()
    cfg = load_methodology_config(cfg_path)

    curated_all = read_utf8_csv(GOLD_DIR / "gold_base_curada_docentes.csv")
    eligible_rows = [r for r in curated_all if str(r.get("elegivel_ranking")).lower() == "true"]

    engine = CareerRankingEngine(cfg)
    score_map = engine.score_cohort(eligible_rows)

    # Ordena por score_final_ranking DESC (desempate determinístico por total de projetos+bolsas e avaliadores)
    eligible_sorted = sorted(
        eligible_rows,
        key=lambda r: (
            score_map[int(r["id_servidor"])].score_final_ranking,
            int(r["total_projetos_abertos_carreira"]) + int(r["total_bolsas_remuneradas_carreira"]),
            int(r["total_discentes_avaliadores"]),
        ),
        reverse=True,
    )

    center_rank_counter: Counter = Counter()
    unit_rank_counter: Counter = Counter()

    ranking_output_rows: list[dict[str, Any]] = []
    cycle_code = str(cfg.get("cycle_code", "2026.2"))

    for pos_geral, r in enumerate(eligible_sorted, start=1):
        sid = int(r["id_servidor"])
        res = score_map[sid]
        centro = r["sigla_centro"]
        uid = r["id_unidade"] or "SEM_UNIDADE"
        center_rank_counter[centro] += 1
        unit_rank_counter[uid] += 1

        turmas_tot = int(r["turmas_graduacao_carreira"]) + int(r["turmas_pos_carreira"])
        ranking_output_rows.append(
            {
                "codigo_ciclo": cycle_code,
                "versao_metodologia": str(cfg.get("version", "1.0.0")),
                "id_servidor": sid,
                "siape": r["siape"],
                "nome_completo": r["nome_completo"],
                "sigla_centro": centro,
                "id_unidade": r["id_unidade"],
                "nome_unidade": r["nome_unidade"],
                "regime_trabalho": r["regime_trabalho"],
                "anos_carreira_ufrn": r["anos_carreira_ufrn"],
                "score_avaliacao_aulas": res.score_avaliacao_aulas,
                "score_ensino_monitoria": res.score_ensino_monitoria,
                "score_pesquisa_bolsas": res.score_pesquisa_bolsas,
                "score_extensao_bolsas": res.score_extensao_bolsas,
                "score_canais_ativos": res.score_canais_ativos,
                "bonus_carreira_completa": res.bonus_carreira_completa,
                "score_final_ranking": res.score_final_ranking,
                "estrelas": res.estrelas,
                "faixa_classificacao": res.faixa_classificacao,
                "posicao_geral": pos_geral,
                "posicao_centro": center_rank_counter[centro],
                "posicao_unidade": unit_rank_counter[uid],
                "total_turmas_carreira": turmas_tot,
                "total_projetos_abertos_carreira": int(r["total_projetos_abertos_carreira"]),
                "total_bolsas_geradas_carreira": int(r["total_bolsas_remuneradas_carreira"]),
                "total_orientacoes_carreira": int(r["total_orientacoes_carreira"]),
                "selos_carreira": json.dumps(res.selos_carreira, ensure_ascii=False),
            }
        )

    out_score_csv = GOLD_DIR / "gold_ranking_docentes_score.csv"
    write_utf8_csv(out_score_csv, list(ranking_output_rows[0].keys()), ranking_output_rows)

    # Sumário estatístico da distribuição gerada
    final_scores = [row["score_final_ranking"] for row in ranking_output_rows]
    star_dist = Counter(row["estrelas"] for row in ranking_output_rows)
    band_dist = Counter(row["faixa_classificacao"] for row in ranking_output_rows)
    by_reg_scores: dict[str, list[float]] = defaultdict(list)
    for row in ranking_output_rows:
        by_reg_scores[row["regime_trabalho"]].append(row["score_final_ranking"])

    stats_summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config_used": cfg_path.name,
        "cycle_code": cycle_code,
        "total_ranked_docentes": len(ranking_output_rows),
        "score_distribution": {
            "min": round(min(final_scores), 2),
            "p10": round( sorted(final_scores)[int(0.10 * len(final_scores))], 2 ),
            "median": round(statistics.median(final_scores), 2),
            "mean": round(statistics.mean(final_scores), 2),
            "p90": round( sorted(final_scores)[int(0.90 * len(final_scores))], 2 ),
            "max": round(max(final_scores), 2),
            "stdev": round(statistics.stdev(final_scores), 2),
        },
        "stars_distribution": {str(k): star_dist[k] for k in sorted(star_dist.keys(), reverse=True)},
        "bands_distribution": dict(band_dist.most_common()),
        "mean_score_by_regime": {
            reg: round(statistics.mean(vals), 2) for reg, vals in by_reg_scores.items()
        },
        "output_sha256": sha256_file(out_score_csv),
    }

    with open(GOLD_DIR / "manifest_gold_scoring.json", "w", encoding="utf-8") as fh:
        json.dump(stats_summary, fh, ensure_ascii=False, indent=2)

    # Gera Memorial Privado Completo da Etapa (b) em docs/private/ (ignorado no Git durante dev)
    private_dir = PROJECT_ROOT / "docs" / "private"
    private_dir.mkdir(parents=True, exist_ok=True)
    memorial_path = private_dir / "MEMORIAL_METODOLOGIA_ETAPA_B.md"
    top15 = ranking_output_rows[:15]
    mem_lines = [
        "# Memorial de Definição e Justificativa da Metodologia do Score — Etapa (b)",
        "",
        "> **Documento Privado em Desenvolvimento (`RN01`):** Pronto para abertura integral na página pública do sistema na Fase 5 (`Etapa d`).",
        "",
        f"- **Ciclo Calculado:** `{cycle_code}` | **Versão:** `{cfg.get('version')}` | **Docentes Ranqueados:** `{len(ranking_output_rows)}`",
        "",
        "## 1. Distribuição Estatística Empírica Alcançada na UFRN",
        "",
        f"- **Mínimo:** `{stats_summary['score_distribution']['min']}` | **P10:** `{stats_summary['score_distribution']['p10']}` | "
        f"**Mediana:** `{stats_summary['score_distribution']['median']}` | **Média:** `{stats_summary['score_distribution']['mean']}` | "
        f"**P90:** `{stats_summary['score_distribution']['p90']}` | **Máximo:** `{stats_summary['score_distribution']['max']}`",
        "",
        "### Distribuição por Estrelas (`1.0★` a `5.0★`)",
        "",
        "| Estrelas | Quantidade de Docentes | Participação (%) |",
        "|---:|---:|---:|",
    ]
    for st in sorted(star_dist.keys(), reverse=True):
        cnt = star_dist[st]
        mem_lines.append(f"| `{st:.1f} ★` | {cnt} | {100.0 * cnt / len(ranking_output_rows):.1f}% |")

    mem_lines.extend(
        [
            "",
            "## 2. Amostra de Validação — Top 15 Carreiras no Ranking Geral UFRN",
            "",
            "| Pos | Docente | Centro | Regime | Score Final | Estrelas | Aval | Pesq/IC | Ens/Mon | Ext/Bolsas | Canais | Projs | Bolsas |",
            "|---:|:---|:---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for t in top15:
        mem_lines.append(
            f"| #{t['posicao_geral']} | {t['nome_completo']} | {t['sigla_centro']} | {t['regime_trabalho']} | "
            f"**{t['score_final_ranking']}** | {t['estrelas']}★ | {t['score_avaliacao_aulas']} | "
            f"{t['score_pesquisa_bolsas']} | {t['score_ensino_monitoria']} | {t['score_extensao_bolsas']} | "
            f"{t['score_canais_ativos']} | {t['total_projetos_abertos_carreira']} | {t['total_bolsas_geradas_carreira']} |"
        )

    memorial_path.write_text("\n".join(mem_lines) + "\n", encoding="utf-8")

    print(f"[Fase 3 -> Score] Ranking calculado para {len(ranking_output_rows)} docentes em {out_score_csv}!")
    print(json.dumps(stats_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
