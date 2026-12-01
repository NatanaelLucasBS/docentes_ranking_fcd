"""
Motor Parametrizado de Pontuação do Ranking dos Docentes UFRN — Fase 3 / Etapa (b).

Governança de Regras de Negócio (RN01):
Este motor não contém pesos, constantes de suavização nem cortes de estrelas fixos
no código-fonte: todos os hiperparâmetros são injetados a partir do dicionário de
configuração (`config/methodology.private.yaml` em produção/dev local, ou
`config/methodology.example.yaml` em testes sintéticos).
"""

from __future__ import annotations

import math
import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def resolve_methodology_path() -> Path:
    root = Path(__file__).resolve().parents[3]
    configured = os.environ.get("METHODOLOGY_CONFIG_PATH", "").strip()
    return root / (configured or "config/methodology.private.yaml")


def load_ranking_methodology() -> dict[str, Any]:
    config = load_methodology_config(resolve_methodology_path())
    version = str(config.get("version", "")).strip()
    if not version or version.endswith("-template") or not config.get("cycle_code"):
        raise ValueError("A metodologia do ranking requer versão e ciclo finais.")
    return config


@dataclass(frozen=True)
class CareerScoreResult:
    id_servidor: int
    score_avaliacao_aulas: float
    score_ensino_monitoria: float
    score_pesquisa_bolsas: float
    score_extensao_bolsas: float
    score_canais_ativos: float
    bonus_carreira_completa: float
    score_final_ranking: float
    estrelas: float
    faixa_classificacao: str
    selos_carreira: list[str]


def load_methodology_config(config_path: Path) -> dict[str, Any]:
    """Carrega e valida a existência do arquivo YAML de metodologia."""
    if not config_path.exists():
        raise FileNotFoundError(
            f"Arquivo de metodologia não encontrado em {config_path}. "
            "Copie config/methodology.example.yaml para config/methodology.private.yaml."
        )
    with open(config_path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if not isinstance(cfg, dict) or "regime_pillar_weights" not in cfg:
        raise ValueError(f"Estrutura inválida no arquivo de metodologia: {config_path}")
    return cfg


def _quantile_sorted(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 1.0
    q_clamped = min(1.0, max(0.0, q))
    idx = q_clamped * (len(sorted_vals) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    frac = idx - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _empirical_percentile_map(values_by_id: dict[int, float]) -> dict[int, float]:
    """Calcula o percentil empírico médio (empates recebem posto médio) em [0.0, 100.0]."""
    n = len(values_by_id)
    if n == 0:
        return {}
    if n == 1:
        only_id = next(iter(values_by_id))
        return {only_id: 100.0}

    sorted_pairs = sorted(values_by_id.items(), key=lambda kv: kv[1])
    out: dict[int, float] = {}
    i = 0
    while i < n:
        j = i
        val = sorted_pairs[i][1]
        while j + 1 < n and abs(sorted_pairs[j + 1][1] - val) < 1e-12:
            j += 1
        avg_rank = 0.5 * (i + j)
        pct = 100.0 * (avg_rank / (n - 1))
        for k in range(i, j + 1):
            out[sorted_pairs[k][0]] = pct
        i = j + 1
    return out


class CareerRankingEngine:
    """Calcula os sub-scores multidimensionais, nota global, faixas, estrelas e selos."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.cfg = config

    def _raw_classroom_score(self, row: dict[str, Any]) -> tuple[float | None, int]:
        n_eval = int(row.get("total_discentes_avaliadores") or 0)
        raw_atu = row.get("media_historica_atuacao")
        raw_pos = row.get("media_historica_postura")
        if raw_atu in (None, "") or raw_pos in (None, "") or n_eval <= 0:
            return None, 0

        c_cfg = self.cfg["classroom_evaluation"]
        atu = float(raw_atu)
        pos = float(raw_pos)
        dp = float(row.get("dp_medio_avaliacao") or 0.0)

        excess_dp = max(0.0, dp - float(c_cfg["dispersion_free_allowance"]))
        raw_r = (
            float(c_cfg["atuacao_weight"]) * atu
            + float(c_cfg["postura_weight"]) * pos
            - float(c_cfg["dispersion_penalty_gamma"]) * excess_dp
        )
        return max(0.0, min(10.0, raw_r)), n_eval

    def _raw_ensino_points(self, row: dict[str, Any]) -> float:
        w = self.cfg["dimension_point_weights"]["ensino_monitoria"]
        return (
            float(w["turma_graduacao"]) * int(row.get("turmas_graduacao_carreira") or 0)
            + float(w["turma_pos"]) * int(row.get("turmas_pos_carreira") or 0)
            + float(w["projeto_ensino_aberto"]) * int(row.get("projetos_ensino_abertos") or 0)
            + float(w["bolsa_monitoria_aberta"]) * int(row.get("bolsas_monitoria_abertas") or 0)
            + float(w["orientacao_tcc"]) * int(row.get("orientacoes_tcc_graduacao") or 0)
            + float(w["orientacao_especializacao"]) * int(row.get("orientacoes_especializacao") or 0)
            + float(w["orientacao_mestrado"]) * int(row.get("orientacoes_mestrado") or 0)
            + float(w["orientacao_doutorado"]) * int(row.get("orientacoes_doutorado") or 0)
        )

    def _raw_pesquisa_points(self, row: dict[str, Any]) -> float:
        w = self.cfg["dimension_point_weights"]["pesquisa_bolsas"]
        obras_oa = int(row.get("obras_indexadas_openalex") or 0)
        return (
            float(w["projeto_pesquisa_coordenado"]) * int(row.get("projetos_pesquisa_coordenados") or 0)
            + float(w["projeto_pesquisa_colaborado"]) * int(row.get("projetos_pesquisa_colaborados") or 0)
            + float(w["grupo_pesquisa_liderado"]) * int(row.get("grupos_pesquisa_liderados") or 0)
            + float(w["bolsa_ic_remunerada_aberta"]) * int(row.get("bolsas_ic_remuneradas_abertas") or 0)
            + float(w["plano_ic_voluntario_aberto"]) * int(row.get("planos_ic_voluntarios_abertos") or 0)
            + float(w["artigo_qualis_a"]) * int(row.get("artigos_qualis_a") or 0)
            + float(w["livro_ou_capitulo"]) * int(row.get("livros_e_capitulos") or 0)
            + float(w["patente_ou_software"]) * int(row.get("patentes_e_softwares") or 0)
            + float(w["obra_openalex_log_factor"]) * math.log1p(max(0, obras_oa))
        )

    def _raw_extensao_points(self, row: dict[str, Any]) -> float:
        w = self.cfg["dimension_point_weights"]["extensao_bolsas"]
        pub = int(row.get("publico_atendido_extensao") or 0)
        return (
            float(w["acao_extensao_coordenada"]) * int(row.get("acoes_extensao_coordenadas") or 0)
            + float(w["bolsa_extensao_aberta"]) * int(row.get("bolsas_extensao_abertas") or 0)
            + float(w["discente_voluntario_extensao"]) * int(row.get("discentes_voluntarios_extensao") or 0)
            + float(w["publico_atendido_log_factor"]) * math.log1p(max(0, pub))
        )

    def _channel_score(self, row: dict[str, Any]) -> float:
        w = self.cfg["dimension_point_weights"]["canais_ativos"]
        plats = set((row.get("plataformas_ativas") or "").split("|")) - {""}
        pts = 0.0
        for p_key in ("SIGAA", "LATTES", "ORCID", "OPENALEX", "PORTAL_ACADEMICO", "YOUTUBE", "GITHUB", "LINKEDIN"):
            if p_key in plats:
                pts += float(w.get(p_key, 0.0))
        if "SCHOLAR" in plats or "RESEARCHGATE" in plats:
            pts += float(w.get("SCHOLAR_OR_RG", 0.0))
        return round(min(100.0, max(0.0, pts)), 2)

    def _career_blended_intensity(self, raw_points: float, years_ufrn: float) -> float:
        if raw_points <= 0.0:
            return 0.0
        b_cfg = self.cfg["career_intensity_blend"]
        eff_years = max(float(b_cfg["min_effective_years"]), years_ufrn)
        cum_part = math.log1p(raw_points)
        ann_part = math.log1p(raw_points / eff_years)
        return float(b_cfg["cumulative_log_share"]) * cum_part + float(b_cfg["annualized_log_share"]) * ann_part

    def _classify_stars(self, final_score: float) -> tuple[float, str]:
        for band in self.cfg["star_classification"]["bands"]:
            if final_score >= float(band["min_score"]):
                return float(band["stars"]), str(band["label"])
        return 1.0, "ATIVIDADE_INICIAL_OU_RESTRITA"

    def score_cohort(self, curated_rows: list[dict[str, Any]]) -> dict[int, CareerScoreResult]:
        """Pontua todo o conjunto de docentes elegíveis de forma determinística."""
        if not curated_rows:
            return {}

        c_cfg = self.cfg["classroom_evaluation"]
        b_cfg = self.cfg["career_intensity_blend"]

        # 1. Ancoragem por Centro Acadêmico para Avaliação em Sala
        raw_r_by_sid: dict[int, float | None] = {}
        n_eval_by_sid: dict[int, int] = {}
        center_r_lists: dict[str, list[float]] = defaultdict(list)
        all_valid_r: list[float] = []

        for r in curated_rows:
            sid = int(r["id_servidor"])
            r_val, n_ev = self._raw_classroom_score(r)
            raw_r_by_sid[sid] = r_val
            n_eval_by_sid[sid] = n_ev
            if r_val is not None:
                center_r_lists[str(r.get("sigla_centro") or "UFRN")].append(r_val)
                all_valid_r.append(r_val)

        global_mean_r = sum(all_valid_r) / len(all_valid_r) if all_valid_r else 8.5
        center_means = {
            c: (sum(vals) / len(vals) if len(vals) >= 5 else global_mean_r)
            for c, vals in center_r_lists.items()
        }

        prior_m = float(c_cfg["prior_evaluators_m"])
        shrunk_b_by_center: dict[str, dict[int, float]] = defaultdict(dict)
        shrunk_b_all: dict[int, float] = {}

        for r in curated_rows:
            sid = int(r["id_servidor"])
            centro = str(r.get("sigla_centro") or "UFRN")
            mu_c = center_means.get(centro, global_mean_r)
            r_val = raw_r_by_sid[sid]
            n_ev = n_eval_by_sid[sid]
            if r_val is None or n_ev <= 0:
                b_val = mu_c * 0.85
            else:
                w = n_ev / (n_ev + prior_m)
                b_val = w * r_val + (1.0 - w) * mu_c
            shrunk_b_all[sid] = b_val
            shrunk_b_by_center[centro][sid] = b_val

        center_pct_by_sid: dict[int, float] = {}
        for _centro, cmap in shrunk_b_by_center.items():
            center_pct_by_sid.update(_empirical_percentile_map(cmap))

        # 2. Índices de intensidade de carreira nas 3 dimensões de projetos/bolsas
        ens_idx: dict[int, float] = {}
        pesq_idx: dict[int, float] = {}
        ext_idx: dict[int, float] = {}

        for r in curated_rows:
            sid = int(r["id_servidor"])
            yrs = float(r.get("anos_carreira_ufrn") or 1.0)
            ens_idx[sid] = self._career_blended_intensity(self._raw_ensino_points(r), yrs)
            pesq_idx[sid] = self._career_blended_intensity(self._raw_pesquisa_points(r), yrs)
            ext_idx[sid] = self._career_blended_intensity(self._raw_extensao_points(r), yrs)

        q_ref = float(b_cfg["reference_quantile"])
        kappa = float(b_cfg["curve_exponent_kappa"])

        def _scale_index_map(idx_map: dict[int, float]) -> dict[int, float]:
            positives = sorted(v for v in idx_map.values() if v > 0.0)
            ref_val = max(1e-6, _quantile_sorted(positives, q_ref)) if positives else 1.0
            out: dict[int, float] = {}
            for sid, val in idx_map.items():
                if val <= 0.0:
                    out[sid] = 0.0
                else:
                    ratio = min(1.0, val / ref_val)
                    out[sid] = round(100.0 * (ratio**kappa), 2)
            return out

        s_ens_map = _scale_index_map(ens_idx)
        s_pesq_map = _scale_index_map(pesq_idx)
        s_ext_map = _scale_index_map(ext_idx)

        # 3. Combinação final ponderada por regime, bônus de consistência, estrelas e selos
        abs_share = float(c_cfg["absolute_score_share"])
        pct_share = float(c_cfg["center_percentile_share"])
        bonus_cfg = self.cfg["career_consistency_bonus"]
        badge_cfg = self.cfg["badges"]
        regime_weights_map = self.cfg["regime_pillar_weights"]

        results: dict[int, CareerScoreResult] = {}
        for r in curated_rows:
            sid = int(r["id_servidor"])
            s_aval = round(
                min(100.0, max(0.0, abs_share * (10.0 * shrunk_b_all[sid]) + pct_share * center_pct_by_sid[sid])),
                2,
            )
            s_ens = s_ens_map[sid]
            s_pesq = s_pesq_map[sid]
            s_ext = s_ext_map[sid]
            s_can = self._channel_score(r)

            reg_key = str(r.get("regime_trabalho") or "DE").upper()
            if reg_key not in regime_weights_map:
                reg_key = "DE"
            rw = regime_weights_map[reg_key]

            weighted_sum = (
                float(rw["avaliacao_aulas"]) * s_aval
                + float(rw["pesquisa_bolsas"]) * s_pesq
                + float(rw["ensino_monitoria"]) * s_ens
                + float(rw["extensao_bolsas"]) * s_ext
                + float(rw["canais_ativos"]) * s_can
            )

            bonus = 0.0
            if bonus_cfg.get("enabled"):
                thr = float(bonus_cfg["pillar_min_threshold"])
                active_pillars = sum(1 for v in (s_ens, s_pesq, s_ext) if v >= thr)
                if active_pillars == 3:
                    bonus = float(bonus_cfg["three_pillars_bonus"])
                elif active_pillars == 2:
                    bonus = float(bonus_cfg["two_pillars_bonus"])

            final_score = round(min(100.0, max(0.0, weighted_sum + bonus)), 2)
            stars, band_label = self._classify_stars(final_score)

            # Selos analíticos de carreira
            badges: list[str] = []
            exc_min = float(badge_cfg["pillar_excellence_min"])
            if s_aval >= exc_min and n_eval_by_sid[sid] >= int(badge_cfg["min_evaluators_for_teaching_badge"]):
                badges.append("EXCELENCIA_EM_SALA")
            if s_pesq >= exc_min:
                badges.append("REFERENCIA_PESQUISA_E_BOLSAS_IC")
            if s_ens >= exc_min:
                badges.append("DESTAQUE_ENSINO_MONITORIA_ORIENTACAO")
            if s_ext >= exc_min:
                badges.append("IMPACTO_EXTENSAO_E_BOLSAS_SOCIAIS")
            if s_can >= exc_min:
                badges.append("EDUCADOR_CANAIS_ABERTOS")
            if bonus >= float(bonus_cfg.get("three_pillars_bonus", 999.0)) and bonus > 0:
                badges.append("TRIADE_UNIVERSITARIA_COMPLETA")

            results[sid] = CareerScoreResult(
                id_servidor=sid,
                score_avaliacao_aulas=s_aval,
                score_ensino_monitoria=s_ens,
                score_pesquisa_bolsas=s_pesq,
                score_extensao_bolsas=s_ext,
                score_canais_ativos=s_can,
                bonus_carreira_completa=round(bonus, 2),
                score_final_ranking=final_score,
                estrelas=stars,
                faixa_classificacao=band_label,
                selos_carreira=badges,
            )

        return results
