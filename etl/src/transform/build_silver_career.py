#!/usr/bin/env python3
"""
Pipeline de Transformação Bronze -> Silver (Fase 1 / Etapa a — Parte 1).

Objetivo:
Unificar toda a série histórica da carreira de cada docente ativo da UFRN a partir
dos 99 arquivos CSV oficiais em `data/bronze/`, gerando tabelas limpas, tipadas e
integradas por `id_servidor` e `siape` em `data/silver/`.

Regras de Negócio Garantidas:
- RN01: Nenhum peso secreto, fórmula ou faixa de estrelas é aplicado na Camada Silver.
- RN02: Universo ancorado na dimensão Pessoas (`docentes`) cruzada com Avaliação,
        Ensino/Monitoria, Pesquisa/IC e Extensão.
- RN03: Foco exclusivo em métricas históricas de carreira para o Ranking Docente
        (projetos e bolsas abertas como validação das aulas).
- RN04: Série histórica integral (`FULL_HISTORICAL_SERIES`), sem corte de 8 semestres.
"""

from __future__ import annotations

import csv
import json
import math
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"
SILVER_DIR = PROJECT_ROOT / "data" / "silver"
REFERENCE_DATE = date(2026, 11, 30)


def norm_text(val: str | None) -> str:
    """Remove acentos, caracteres de controle e espaços extras, convertendo para UPPERCASE."""
    if not val:
        return ""
    cleaned = unicodedata.normalize("NFKD", val).encode("ascii", "ignore").decode("ascii")
    return " ".join(cleaned.upper().split())


def parse_int(val: str | None, default: int = 0) -> int:
    if not val:
        return default
    s = val.strip().replace(",", ".")
    if not s or s.lower() == "null":
        return default
    try:
        return int(float(s))
    except ValueError:
        return default


def parse_float(val: str | None, default: float | None = None) -> float | None:
    if not val:
        return default
    s = val.strip().replace(",", ".")
    if not s or s.lower() in {"null", "nan", "none"}:
        return default
    try:
        num = float(s)
        return num if math.isfinite(num) else default
    except ValueError:
        return default


def parse_year(val: str | None) -> int | None:
    if not val:
        return None
    s = val.strip()
    if len(s) >= 4 and s[:4].isdigit():
        y = int(s[:4])
        if 1960 <= y <= 2035:
            return y
    val_i = parse_int(s, -1)
    if 1960 <= val_i <= 2035:
        return val_i
    return None


def parse_date_iso(val: str | None) -> str:
    if not val:
        return ""
    s = val.strip()[:10].replace("/", "-")
    if len(s) == 10 and s[:4].isdigit() and 1950 <= int(s[:4]) <= 2035:
        return s
    return ""


def iter_csv_rows(path: Path, delimiter: str = ";") -> Iterator[dict[str, str]]:
    """Leitor tolerante a BOM UTF-8, bytes inválidos pontuais e NUL esporádicos do SIGAA."""
    raw = path.read_bytes()
    if b"\x00" in raw:
        raw = raw.replace(b"\x00", b"")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
    for row in reader:
        yield row


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def normalize_regime(raw_jornada: str) -> str:
    j = norm_text(raw_jornada)
    if "DEDICACAO" in j or j == "DE":
        return "DE"
    if "40" in j:
        return "40H"
    if "20" in j:
        return "20H"
    return j or "OUTRO"


def siape_root(siape: str) -> str:
    """Extrai a raiz funcional do SIAPE para identificar duplo vínculo da mesma pessoa."""
    s = "".join(ch for ch in (siape or "").strip() if ch.isdigit())
    return s[-6:] if len(s) >= 7 else s


CENTER_NAME_TO_SIGLA = {
    "CENTRO DE CIENCIAS EXATAS E DA TERRA": "CCET",
    "CENTRO DE TECNOLOGIA": "CT",
    "CENTRO DE CIENCIAS DA SAUDE": "CCS",
    "CENTRO DE CIENCIAS HUMANAS, LETRAS E ARTES": "CCHLA",
    "CENTRO DE CIENCIAS SOCIAIS APLICADAS": "CCSA",
    "CENTRO DE BIOCIENCIAS": "CB",
    "CENTRO DE EDUCACAO": "CE",
    "CENTRO DE ENSINO SUPERIOR DO SERIDO": "CERES",
    "FACULDADE DE CIENCIAS DA SAUDE DO TRAIRI": "FACISA",
    "FACULDADE DE ENGENHARIA, LETRAS E CIENCIAS SOCIAIS DO SERIDO": "FELCS",
    "INSTITUTO METROPOLE DIGITAL": "IMD",
    "ESCOLA DE CIENCIAS E TECNOLOGIA": "ECT",
    "ESCOLA AGRICOLA DE JUNDIAI": "EAJ",
    "ESCOLA MULTICAMPI DE CIENCIAS MEDICAS DO RIO GRANDE DO NORTE": "EMCM",
    "ESCOLA DE MUSICA": "EMUFRN",
    "ESCOLA DE SAUDE": "ESUFRN",
    "NUCLEO DE EDUCACAO DA INFANCIA": "NEI",
    "INSTITUTO DO CEREBRO": "ICE",
    "INSTITUTO INTERNACIONAL DE FISICA": "IIF",
}


def resolve_center_sigla(nome_centro: str, nome_unidade: str, raw_sigla: str) -> str:
    nc = norm_text(nome_centro)
    nu = norm_text(nome_unidade)
    for key, sigla in CENTER_NAME_TO_SIGLA.items():
        if key in nu:
            # Unidades especializadas (IMD, EAJ, ECT, EMCM, EMUFRN, ESUFRN, NEI, FACISA, FELCS, ICE)
            if sigla in {"IMD", "EAJ", "ECT", "EMCM", "EMUFRN", "ESUFRN", "NEI", "FACISA", "FELCS", "ICE", "IIF"}:
                return sigla
    for key, sigla in CENTER_NAME_TO_SIGLA.items():
        if key in nc:
            return sigla
    for key, sigla in CENTER_NAME_TO_SIGLA.items():
        if key in nu:
            return sigla
    if "/" in raw_sigla:
        tail = raw_sigla.split("/")[-1].strip()
        if tail:
            return tail
    return raw_sigla or "UFRN"


def build_units_dimension() -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]]]:
    """Constrói dimensão de unidades integrando unidades.csv, unidadesacademica.csv e pesquisadores.csv."""
    raw_units: dict[int, dict[str, str]] = {}
    for r in iter_csv_rows(BRONZE_DIR / "unidades" / "unidades.csv"):
        uid = parse_int(r.get("id_unidade"), -1)
        if uid > 0:
            raw_units[uid] = r

    ua_units: dict[int, dict[str, str]] = {}
    ua_path = BRONZE_DIR / "unidades-academicas" / "unidadesacademica.csv"
    if ua_path.exists():
        for r in iter_csv_rows(ua_path):
            uid = parse_int(r.get("id_unidade"), -1)
            if uid > 0:
                ua_units[uid] = r

    pesq_centers: dict[int, tuple[str, str]] = {}
    pesq_path = BRONZE_DIR / "pesquisadores" / "pesquisadores.csv"
    if pesq_path.exists():
        for r in iter_csv_rows(pesq_path):
            uid = parse_int(r.get("id_unidade"), -1)
            uname = " ".join((r.get("unidade") or "").split())
            cname = " ".join((r.get("centro") or "").split())
            if uid > 0 and cname:
                pesq_centers[uid] = (uname, cname)

    # Também garante todas as unidades presentes em docentes.csv
    doc_units: dict[int, str] = {}
    for r in iter_csv_rows(BRONZE_DIR / "docentes" / "docentes.csv"):
        uid = parse_int(r.get("id_unidade_lotacao"), -1)
        lot = " ".join((r.get("lotacao") or "").split())
        if uid > 0 and lot:
            doc_units[uid] = lot

    all_uids = sorted(set(raw_units) | set(ua_units) | set(pesq_centers) | set(doc_units))
    units_map: dict[int, dict[str, Any]] = {}

    for uid in all_uids:
        ru = raw_units.get(uid, {})
        ua = ua_units.get(uid, {})
        pu_name, pu_center = pesq_centers.get(uid, ("", ""))

        nome_unidade = (
            " ".join((ru.get("nome_unidade") or "").split())
            or " ".join((ua.get("nome") or "").split())
            or doc_units.get(uid, "")
            or pu_name
        )
        sigla_unidade = (
            " ".join((ru.get("sigla") or "").split())
            or " ".join((ua.get("sigla") or "").split())
        )
        gestora_id = parse_int(ru.get("id_unidade_gestora") or ua.get("id_unidade_gestora"), -1)
        resp_id = parse_int(ru.get("id_unidade_responsavel") or ua.get("id_unidade_responsavel"), -1)

        nome_centro = pu_center
        if not nome_centro:
            if gestora_id in raw_units and gestora_id != 605:
                nome_centro = " ".join((raw_units[gestora_id].get("nome_unidade") or "").split())
            elif resp_id in raw_units and resp_id != 605:
                nome_centro = " ".join((raw_units[resp_id].get("nome_unidade") or "").split())
            else:
                nome_centro = (
                    " ".join((ru.get("unidade_gestora") or ua.get("unidade_gestora") or "").split())
                    or nome_unidade
                )

        raw_center_sigla = ""
        if gestora_id in raw_units and gestora_id != 605:
            raw_center_sigla = " ".join((raw_units[gestora_id].get("sigla") or "").split())
        sigla_centro = resolve_center_sigla(nome_centro, nome_unidade, raw_center_sigla or sigla_unidade)

        tipo_org = " ".join(
            (ru.get("tipo_unidade_organizacional") or ua.get("tipo_academica") or "UNIDADE").split()
        )
        units_map[uid] = {
            "id_unidade": uid,
            "sigla_unidade": sigla_unidade,
            "nome_unidade": nome_unidade,
            "sigla_centro": sigla_centro,
            "nome_centro": nome_centro or nome_unidade,
            "tipo_unidade": tipo_org,
            "municipio": " ".join((ru.get("municipio") or "NATAL").split()),
        }

    rows_sorted = sorted(units_map.values(), key=lambda x: x["id_unidade"])
    return units_map, rows_sorted


def build_docentes_and_crosswalk(units_map: dict[int, dict[str, Any]]):
    """
    Unifica docentes ativos (tratando duplo vínculo SIAPE) e constrói a ponte determinística
    entre `siape`, `id_servidor` (usado em avaliação/pesquisa/IC/orientações) e `nome_busca`.
    """
    docentes_path = BRONZE_DIR / "docentes" / "docentes.csv"
    grouped_by_person: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)

    for r in iter_csv_rows(docentes_path):
        siape = (r.get("siape") or "").strip()
        nome_norm = norm_text(r.get("nome"))
        if not siape or not nome_norm:
            continue
        grouped_by_person[(siape_root(siape), nome_norm)].append(r)

    def _bond_priority(row: dict[str, str]) -> tuple[int, int, str]:
        vinc = norm_text(row.get("vinculo"))
        vinc_score = 3 if "ATIVO PERMANENTE" in vinc else (2 if "VISITANTE" in vinc else 1)
        reg = normalize_regime(row.get("tipo_jornada_trabalho") or "")
        reg_score = {"DE": 3, "40H": 2, "20H": 1}.get(reg, 0)
        adm = parse_date_iso(row.get("admissao")) or "9999-12-31"
        return (-vinc_score, -reg_score, adm)

    persons: list[dict[str, Any]] = []
    siape_to_person_idx: dict[str, int] = {}
    name_to_person_idxs: dict[str, list[int]] = defaultdict(list)

    for (_root, nome_norm), bonds in grouped_by_person.items():
        bonds_sorted = sorted(bonds, key=_bond_priority)
        primary = bonds_sorted[0]
        all_siapes = sorted({(b.get("siape") or "").strip() for b in bonds_sorted if b.get("siape")})
        adm_dates = [parse_date_iso(b.get("admissao")) for b in bonds_sorted if parse_date_iso(b.get("admissao"))]
        earliest_adm = min(adm_dates) if adm_dates else ""

        anos_carreira = 0.0
        if earliest_adm:
            try:
                d0 = date.fromisoformat(earliest_adm)
                anos_carreira = round(max(0.1, (REFERENCE_DATE - d0).days / 365.25), 2)
            except ValueError:
                anos_carreira = 0.0

        # Se possui dois vínculos de 20h simultâneos, consolida regime efetivo como 40H;
        # se um vínculo é 40H e outro 20H ou DE, prevalece o maior regime contratual.
        regimes = [normalize_regime(b.get("tipo_jornada_trabalho") or "") for b in bonds_sorted]
        if "DE" in regimes:
            effective_regime = "DE"
        elif "40H" in regimes or regimes.count("20H") >= 2:
            effective_regime = "40H"
        elif "20H" in regimes:
            effective_regime = "20H"
        else:
            effective_regime = regimes[0]

        uid = parse_int(primary.get("id_unidade_lotacao"), -1)
        u_info = units_map.get(uid, {})
        idx = len(persons)
        persons.append(
            {
                "person_idx": idx,
                "primary_siape": (primary.get("siape") or "").strip(),
                "all_siapes": all_siapes,
                "nome_completo": " ".join((primary.get("nome") or "").split()),
                "nome_busca": nome_norm,
                "sexo": (primary.get("sexo") or "").strip(),
                "formacao": " ".join((primary.get("formacao") or "").split()),
                "regime_trabalho": effective_regime,
                "vinculo": " ".join((primary.get("vinculo") or "").split()),
                "categoria": " ".join((primary.get("categoria") or "").split()),
                "classe_funcional": " ".join((primary.get("classe_funcional") or "").split()),
                "id_unidade": uid if uid > 0 else "",
                "nome_unidade": u_info.get("nome_unidade") or " ".join((primary.get("lotacao") or "").split()),
                "sigla_centro": u_info.get("sigla_centro") or "UFRN",
                "data_admissao": earliest_adm,
                "anos_carreira_ufrn": anos_carreira,
                "matched_server_ids": set(),
                "match_tier": "UNMATCHED",
            }
        )
        for s in all_siapes:
            siape_to_person_idx[s] = idx
        name_to_person_idxs[nome_norm].append(idx)

    # --- TIER 1A: Ponte exata via projetos-de-ensino (tem siape E id_coordenador) ---
    for r in iter_csv_rows(BRONZE_DIR / "projetos-de-ensino" / "projetoensino.csv"):
        s = (r.get("siape") or "").strip()
        sid = parse_int(r.get("id_coordenador"), -1)
        if s in siape_to_person_idx and sid > 0:
            p = persons[siape_to_person_idx[s]]
            p["matched_server_ids"].add(sid)
            p["match_tier"] = "TIER1_EXACT_SIAPE"

    # --- TIER 1B: Ponte exata via id_turma (turmas.siape <-> avaliacaodocencia.id_docente) ---
    turma_to_siapes: dict[int, set[str]] = defaultdict(set)
    for t_csv in sorted((BRONZE_DIR / "turmas").glob("*.csv")):
        for r in iter_csv_rows(t_csv):
            tid = parse_int(r.get("id_turma"), -1)
            s = (r.get("siape") or "").strip()
            if tid > 0 and s in siape_to_person_idx:
                turma_to_siapes[tid].add(s)

    # Também coleta pares (id_servidor, nome_norm) em todas as bases de ID para Tier 2
    observed_id_names: dict[int, Counter] = defaultdict(Counter)

    for r in iter_csv_rows(BRONZE_DIR / "avaliacoes-de-docencia" / "avaliacaodocencia.csv"):
        did = parse_int(r.get("id_docente"), -1)
        tid = parse_int(r.get("id_turma"), -1)
        dname = norm_text(r.get("nome_docente"))
        if did <= 0:
            continue
        if dname:
            observed_id_names[did][dname] += 1
        if tid in turma_to_siapes:
            cand_siapes = turma_to_siapes[tid]
            if len(cand_siapes) == 1:
                s = next(iter(cand_siapes))
                p = persons[siape_to_person_idx[s]]
                if not dname or p["nome_busca"] == dname:
                    p["matched_server_ids"].add(did)
                    p["match_tier"] = "TIER1_EXACT_TURMA_SIAPE"
            else:
                for s in cand_siapes:
                    p = persons[siape_to_person_idx[s]]
                    if dname and p["nome_busca"] == dname:
                        p["matched_server_ids"].add(did)
                        p["match_tier"] = "TIER1_EXACT_TURMA_SIAPE"

    # Coleta pares (id_servidor, nome_norm) adicionais de pesquisadores, projetos, IC, grupos e orientações
    extra_id_name_sources = [
        (BRONZE_DIR / "pesquisadores" / "pesquisadores.csv", "id_servidor", "nome"),
        (BRONZE_DIR / "projetos-de-pesquisa" / "projetos-de-pesquisa.csv", "id_coordenador", "coordenador"),
        (BRONZE_DIR / "bolsistas-de-iniciacao-cientifica" / "bolsistas-iniciacao-cientificia.csv", "id_orientador", "orientador"),
        (BRONZE_DIR / "grupos-de-pesquisa" / "grupos-de-pesquisa.csv", "id_coordenador", "coordenador"),
    ]
    for fpath, id_col, name_col in extra_id_name_sources:
        for r in iter_csv_rows(fpath):
            sid = parse_int(r.get(id_col), -1)
            nm = norm_text(r.get(name_col))
            if sid > 0 and nm:
                observed_id_names[sid][nm] += 1

    for ori_csv in sorted((BRONZE_DIR / "orientacoes-docentes").glob("*.csv")):
        for r in iter_csv_rows(ori_csv):
            sid = parse_int(r.get("id_docente"), -1)
            nm = norm_text(r.get("nome_docente"))
            if sid > 0 and nm:
                observed_id_names[sid][nm] += 1

    # --- TIER 2: Correspondência determinística por Nome Completo Único ---
    for sid, name_counter in observed_id_names.items():
        top_name, _ = name_counter.most_common(1)[0]
        matching_idxs = name_to_person_idxs.get(top_name, [])
        if len(matching_idxs) == 1:
            p = persons[matching_idxs[0]]
            p["matched_server_ids"].add(sid)
            if p["match_tier"] == "UNMATCHED":
                p["match_tier"] = "TIER2_UNIQUE_FULLNAME"

    # Define id_servidor canônico (menor ID oficial ou chave determinística 900000000 + SIAPE)
    server_id_to_canonical: dict[int, int] = {}
    siape_to_canonical: dict[str, int] = {}
    unique_name_to_canonical: dict[str, int] = {}
    unit_name_to_canonical: dict[tuple[int, str], int] = {}

    dim_docentes_rows: list[dict[str, Any]] = []
    bridge_rows: list[dict[str, Any]] = []

    used_canonical_ids: set[int] = set()
    for p in persons:
        sids = sorted(sid for sid in p["matched_server_ids"] if sid not in used_canonical_ids)
        if sids:
            canonical_id = sids[0]
            origem_chave = p["match_tier"]
        else:
            canonical_id = 900_000_000 + parse_int(p["primary_siape"], p["person_idx"] + 1)
            origem_chave = "TIER3_SYNTHETIC_SIAPE"

        used_canonical_ids.add(canonical_id)
        p["id_servidor"] = canonical_id
        p["origem_chave"] = origem_chave

        for sid in p["matched_server_ids"] | {canonical_id}:
            server_id_to_canonical[sid] = canonical_id
            bridge_rows.append(
                {
                    "id_servidor_canonico": canonical_id,
                    "tipo_chave_origem": "ID_SERVIDOR",
                    "valor_chave_origem": str(sid),
                    "metodo_vinculo": origem_chave,
                }
            )
        for s in p["all_siapes"]:
            siape_to_canonical[s] = canonical_id
            bridge_rows.append(
                {
                    "id_servidor_canonico": canonical_id,
                    "tipo_chave_origem": "SIAPE",
                    "valor_chave_origem": s,
                    "metodo_vinculo": "EXACT_DOCENTES_CSV",
                }
            )

        if len(name_to_person_idxs[p["nome_busca"]]) == 1:
            unique_name_to_canonical[p["nome_busca"]] = canonical_id
        if p["id_unidade"]:
            unit_name_to_canonical[(int(p["id_unidade"]), p["nome_busca"])] = canonical_id

        vinc_norm = norm_text(p["vinculo"])
        is_efetivo_ou_visitante = ("SUBSTITUTO" not in vinc_norm) and ("TEMPORARIO" not in vinc_norm)

        dim_docentes_rows.append(
            {
                "id_servidor": canonical_id,
                "siape": p["primary_siape"],
                "siapes_vinculados": "|".join(p["all_siapes"]),
                "nome_completo": p["nome_completo"],
                "nome_busca": p["nome_busca"],
                "sexo": p["sexo"],
                "formacao": p["formacao"],
                "regime_trabalho": p["regime_trabalho"],
                "vinculo": p["vinculo"],
                "categoria": p["categoria"],
                "classe_funcional": p["classe_funcional"],
                "docente_quadro_permanente": is_efetivo_ou_visitante,
                "id_unidade": p["id_unidade"],
                "nome_unidade": p["nome_unidade"],
                "sigla_centro": p["sigla_centro"],
                "data_admissao": p["data_admissao"],
                "anos_carreira_ufrn": p["anos_carreira_ufrn"],
                "url_portal_sigaa": f"https://sigaa.ufrn.br/sigaa/public/docente/portal.jsf?siape={p['primary_siape']}",
                "metodo_unificacao_id": origem_chave,
            }
        )

    dim_docentes_rows.sort(key=lambda x: x["id_servidor"])
    return (
        dim_docentes_rows,
        bridge_rows,
        server_id_to_canonical,
        siape_to_canonical,
        unique_name_to_canonical,
        unit_name_to_canonical,
    )


def main() -> None:
    print("[Fase 1 -> Silver] 1/6 Construindo dimensão de Unidades e Centros Acadêmicos...", flush=True)
    units_map, dim_unidades_rows = build_units_dimension()
    write_csv(
        SILVER_DIR / "silver_dim_unidades.csv",
        ["id_unidade", "sigla_unidade", "nome_unidade", "sigla_centro", "nome_centro", "tipo_unidade", "municipio"],
        dim_unidades_rows,
    )

    print("[Fase 1 -> Silver] 2/6 Unificando Docentes e Ponte de Chaves (SIAPE <-> id_servidor)...", flush=True)
    (
        dim_docentes_rows,
        bridge_rows,
        sid_map,
        siape_map,
        uname_map,
        unit_name_map,
    ) = build_docentes_and_crosswalk(units_map)

    write_csv(
        SILVER_DIR / "silver_dim_docentes.csv",
        list(dim_docentes_rows[0].keys()),
        dim_docentes_rows,
    )
    write_csv(
        SILVER_DIR / "silver_bridge_chaves_docente.csv",
        ["id_servidor_canonico", "tipo_chave_origem", "valor_chave_origem", "metodo_vinculo"],
        bridge_rows,
    )

    # --- 3/6 FATO AVALIAÇÕES DE DOCÊNCIA POR SEMESTRE ---
    print("[Fase 1 -> Silver] 3/6 Consolidando série histórica de Avaliações de Docência (2013-2026)...", flush=True)
    aval_acc: dict[tuple[int, int, int], dict[str, float]] = defaultdict(
        lambda: {
            "turmas": 0,
            "discentes": 0,
            "sum_atuacao_w": 0.0,
            "sum_postura_w": 0.0,
            "sum_dp_atuacao_w": 0.0,
            "sum_dp_postura_w": 0.0,
            "w_total": 0.0,
        }
    )
    for r in iter_csv_rows(BRONZE_DIR / "avaliacoes-de-docencia" / "avaliacaodocencia.csv"):
        raw_did = parse_int(r.get("id_docente"), -1)
        cid = sid_map.get(raw_did) or uname_map.get(norm_text(r.get("nome_docente")))
        if not cid:
            continue
        ano = parse_year(r.get("ano"))
        periodo = parse_int(r.get("periodo"), 0)
        if not ano or periodo <= 0:
            continue
        qtd = max(1, parse_int(r.get("qtd_discentes"), 1))
        atu = parse_float(r.get("atuacao_profissional_media"))
        pos = parse_float(r.get("postura_profissional_media"))
        dp_atu = parse_float(r.get("atuacao_profissional_DP"), 0.0) or 0.0
        dp_pos = parse_float(r.get("postura_profissional_DP"), 0.0) or 0.0
        if atu is None or pos is None:
            continue

        bucket = aval_acc[(cid, ano, periodo)]
        bucket["turmas"] += 1
        bucket["discentes"] += parse_int(r.get("qtd_discentes"), 0)
        bucket["sum_atuacao_w"] += atu * qtd
        bucket["sum_postura_w"] += pos * qtd
        bucket["sum_dp_atuacao_w"] += dp_atu * qtd
        bucket["sum_dp_postura_w"] += dp_pos * qtd
        bucket["w_total"] += qtd

    fato_aval_rows: list[dict[str, Any]] = []
    for (cid, ano, periodo), b in sorted(aval_acc.items()):
        w = b["w_total"] or 1.0
        fato_aval_rows.append(
            {
                "id_servidor": cid,
                "ano": ano,
                "periodo": periodo,
                "qtd_turmas_avaliadas": int(b["turmas"]),
                "total_discentes_avaliadores": int(b["discentes"]),
                "media_atuacao_profissional": round(b["sum_atuacao_w"] / w, 3),
                "dp_atuacao_profissional": round(b["sum_dp_atuacao_w"] / w, 3),
                "media_postura_profissional": round(b["sum_postura_w"] / w, 3),
                "dp_postura_profissional": round(b["sum_dp_postura_w"] / w, 3),
            }
        )
    write_csv(
        SILVER_DIR / "silver_fato_avaliacoes_semestre.csv",
        [
            "id_servidor",
            "ano",
            "periodo",
            "qtd_turmas_avaliadas",
            "total_discentes_avaliadores",
            "media_atuacao_profissional",
            "dp_atuacao_profissional",
            "media_postura_profissional",
            "dp_postura_profissional",
        ],
        fato_aval_rows,
    )

    # --- 4/6 FATO ENSINO POR SEMESTRE (54 arquivos de Turmas) ---
    print("[Fase 1 -> Silver] 4/6 Consolidando 54 semestres históricos de Turmas ministradas...", flush=True)
    ensino_acc: dict[tuple[int, int, int], dict[str, Any]] = defaultdict(
        lambda: {"grad": 0, "pos": 0, "outros": 0, "ch": 0, "componentes": set()}
    )
    seen_turma_docente: set[tuple[int, int]] = set()
    for t_csv in sorted((BRONZE_DIR / "turmas").glob("*.csv")):
        for r in iter_csv_rows(t_csv):
            s = (r.get("siape") or "").strip()
            cid = siape_map.get(s)
            if not cid:
                continue
            tid = parse_int(r.get("id_turma"), -1)
            if tid > 0:
                if (tid, cid) in seen_turma_docente:
                    continue
                seen_turma_docente.add((tid, cid))
            ano = parse_year(r.get("ano"))
            periodo = parse_int(r.get("periodo"), 0)
            if not ano:
                continue
            sit = norm_text(r.get("situacao_turma"))
            if "EXCLUIDA" in sit or "CANCELADA" in sit or "INTERROMPIDA" in sit:
                continue
            nivel = norm_text(r.get("nivel_ensino"))
            b = ensino_acc[(cid, ano, periodo)]
            if "GRADUACAO" in nivel:
                b["grad"] += 1
            elif "STRICTO" in nivel or "LATO" in nivel or "MESTRADO" in nivel or "DOUTORADO" in nivel or "RESIDENCIA" in nivel:
                b["pos"] += 1
            else:
                b["outros"] += 1
            b["ch"] += max(0, parse_int(r.get("ch_dedicada_periodo"), 0))
            comp_id = parse_int(r.get("id_componente_curricular"), -1)
            if comp_id > 0:
                b["componentes"].add(comp_id)

    fato_ensino_rows: list[dict[str, Any]] = []
    for (cid, ano, periodo), b in sorted(ensino_acc.items()):
        fato_ensino_rows.append(
            {
                "id_servidor": cid,
                "ano": ano,
                "periodo": periodo,
                "qtd_turmas_graduacao": b["grad"],
                "qtd_turmas_pos": b["pos"],
                "qtd_turmas_outros": b["outros"],
                "carga_horaria_dedicada": b["ch"],
                "qtd_componentes_distintos": len(b["componentes"]),
            }
        )
    write_csv(
        SILVER_DIR / "silver_fato_ensino_semestre.csv",
        [
            "id_servidor",
            "ano",
            "periodo",
            "qtd_turmas_graduacao",
            "qtd_turmas_pos",
            "qtd_turmas_outros",
            "carga_horaria_dedicada",
            "qtd_componentes_distintos",
        ],
        fato_ensino_rows,
    )

    # --- 5/6 FATO PROJETOS & BOLSAS ABERTAS NA CARREIRA + ORIENTAÇÕES ---
    print("[Fase 1 -> Silver] 5/6 Consolidando Projetos e Bolsas abertas (Monitoria, Pesquisa/IC, Extensão)...", flush=True)
    projetos_bolsas_rows: list[dict[str, Any]] = []

    # 5A. Pré-conta produtos de extensão por id_atividade
    produtos_por_ativ: Counter = Counter()
    for r in iter_csv_rows(BRONZE_DIR / "produtos-de-extensao" / "produtos-extensao.csv"):
        aid = parse_int(r.get("id_atividade"), -1)
        if aid > 0:
            produtos_por_ativ[aid] += max(1, parse_int(r.get("tiragem"), 1) if not r.get("tipo_produto") else 1)

    # 5B. Pré-conta bolsas de IC abertas por (id_servidor_orientador, id_projeto_pesquisa) e totais de IC por docente
    ic_por_projeto: dict[tuple[int, int], dict[str, int]] = defaultdict(lambda: {"remuneradas": 0, "voluntarias": 0})
    ic_orientacoes_rows: list[dict[str, Any]] = []
    seen_ic_keys: set[tuple[int, int, str, int]] = set()

    for r in iter_csv_rows(BRONZE_DIR / "bolsistas-de-iniciacao-cientifica" / "bolsistas-iniciacao-cientificia.csv"):
        raw_oid = parse_int(r.get("id_orientador"), -1)
        cid = sid_map.get(raw_oid) or uname_map.get(norm_text(r.get("orientador")))
        if not cid:
            continue
        status = norm_text(r.get("status"))
        if "CANCELAD" in status or "EXCLUID" in status:
            continue
        ano = parse_year(r.get("ano")) or parse_year(r.get("inicio")) or 0
        disc_id = parse_int(r.get("id_discente"), 0)
        cod_proj = (r.get("codigo_projeto") or "").strip()
        dedup_key = (cid, disc_id, cod_proj, ano)
        if dedup_key in seen_ic_keys:
            continue
        seen_ic_keys.add(dedup_key)

        tipo_bolsa = norm_text(r.get("tipo_de_bolsa"))
        is_voluntario = ("VOLUNT" in tipo_bolsa) or ("SEM BOLSA" in tipo_bolsa) or not tipo_bolsa
        pid = parse_int(r.get("id_projeto_pesquisa"), -1)
        if pid > 0:
            if is_voluntario:
                ic_por_projeto[(cid, pid)]["voluntarias"] += 1
            else:
                ic_por_projeto[(cid, pid)]["remuneradas"] += 1

        ic_orientacoes_rows.append(
            {
                "id_servidor": cid,
                "nivel_orientacao": "INICIACAO_CIENTIFICA",
                "modalidade_bolsa": "VOLUNTARIO" if is_voluntario else (tipo_bolsa or "BOLSA_IC"),
                "bolsa_remunerada": not is_voluntario,
                "ano": ano,
                "qtd_orientacoes": 1,
            }
        )

    # 5C. Projetos de Ensino / Monitoria (Bolsas/Monitores abertos nas disciplinas)
    for r in iter_csv_rows(BRONZE_DIR / "projetos-de-ensino" / "projetoensino.csv"):
        s = (r.get("siape") or "").strip()
        raw_coord = parse_int(r.get("id_coordenador"), -1)
        cid = siape_map.get(s) or sid_map.get(raw_coord) or uname_map.get(norm_text(r.get("coordenador")))
        if not cid:
            continue
        monitores = max(0, parse_int(r.get("monitores"), 0))
        projetos_bolsas_rows.append(
            {
                "id_servidor": cid,
                "dimensao": "ENSINO_MONITORIA",
                "codigo_oficial": "",
                "titulo": " ".join((r.get("titulo") or "").split())[:300],
                "papel_docente": "COORDENADOR",
                "situacao": "REGISTRADO",
                "qtd_bolsas_remuneradas": monitores,
                "qtd_discentes_voluntarios": 0,
                "publico_atendido": 0,
                "ano_inicio": parse_year(r.get("data_inicio")) or "",
                "ano_fim": parse_year(r.get("data_fim")) or "",
            }
        )

    # 5D. Projetos de Pesquisa Coordenados
    seen_proj_pesq: set[tuple[int, int]] = set()
    projects_with_linked_ic: set[tuple[int, int]] = set()
    for r in iter_csv_rows(BRONZE_DIR / "projetos-de-pesquisa" / "projetos-de-pesquisa.csv"):
        raw_coord = parse_int(r.get("id_coordenador"), -1)
        uid = parse_int(r.get("id_unidade"), -1)
        cname = norm_text(r.get("coordenador"))
        cid = sid_map.get(raw_coord) or unit_name_map.get((uid, cname)) or uname_map.get(cname)
        if not cid:
            continue
        pid = parse_int(r.get("id_projeto_pesquisa"), -1)
        if pid > 0:
            if (cid, pid) in seen_proj_pesq:
                continue
            seen_proj_pesq.add((cid, pid))
        ic_counts = ic_por_projeto.get((cid, pid), {"remuneradas": 0, "voluntarias": 0})
        if pid > 0 and (ic_counts["remuneradas"] > 0 or ic_counts["voluntarias"] > 0):
            projects_with_linked_ic.add((cid, pid))

        projetos_bolsas_rows.append(
            {
                "id_servidor": cid,
                "dimensao": "PESQUISA",
                "codigo_oficial": (r.get("codigo_projeto") or "").strip(),
                "titulo": " ".join((r.get("titulo") or "").split())[:300],
                "papel_docente": "COORDENADOR",
                "situacao": " ".join((r.get("situacao") or "").split()),
                "qtd_bolsas_remuneradas": ic_counts["remuneradas"],
                "qtd_discentes_voluntarios": ic_counts["voluntarias"],
                "publico_atendido": 0,
                "ano_inicio": parse_year(r.get("ano")) or parse_year(r.get("data_inicio")) or "",
                "ano_fim": parse_year(r.get("data_fim")) or "",
            }
        )

    # Contabiliza cotas de IC orientadas em projetos nos quais o docente atuou como orientador sem ser o coordenador geral
    orphan_ic_by_docente: dict[int, dict[str, int]] = defaultdict(lambda: {"remuneradas": 0, "voluntarias": 0})
    for (cid, pid), counts in ic_por_projeto.items():
        if (cid, pid) not in projects_with_linked_ic:
            orphan_ic_by_docente[cid]["remuneradas"] += counts["remuneradas"]
            orphan_ic_by_docente[cid]["voluntarias"] += counts["voluntarias"]
    for cid, counts in orphan_ic_by_docente.items():
        if counts["remuneradas"] + counts["voluntarias"] > 0:
            projetos_bolsas_rows.append(
                {
                    "id_servidor": cid,
                    "dimensao": "PESQUISA",
                    "codigo_oficial": "IC_PLANOS_ORIENTADOS",
                    "titulo": "Planos de Trabalho e Bolsas de Iniciação Científica Orientados",
                    "papel_docente": "ORIENTADOR_IC",
                    "situacao": "CONSOLIDADO",
                    "qtd_bolsas_remuneradas": counts["remuneradas"],
                    "qtd_discentes_voluntarios": counts["voluntarias"],
                    "publico_atendido": 0,
                    "ano_inicio": "",
                    "ano_fim": "",
                }
            )

    # 5E. Grupos de Pesquisa Liderados (+ captura de home_page p/ Fase 2)
    lab_homepages_by_docente: dict[int, str] = {}
    for r in iter_csv_rows(BRONZE_DIR / "grupos-de-pesquisa" / "grupos-de-pesquisa.csv"):
        raw_coord = parse_int(r.get("id_coordenador"), -1)
        cname = norm_text(r.get("coordenador"))
        cid = sid_map.get(raw_coord) or uname_map.get(cname)
        if not cid:
            continue
        hp = (r.get("home_page") or "").strip()
        if hp and cid not in lab_homepages_by_docente:
            lab_homepages_by_docente[cid] = hp
        projetos_bolsas_rows.append(
            {
                "id_servidor": cid,
                "dimensao": "GRUPO_PESQUISA",
                "codigo_oficial": (r.get("codigo") or "").strip(),
                "titulo": " ".join((r.get("base_pesquisa") or "").split())[:300],
                "papel_docente": "LIDER",
                "situacao": " ".join((r.get("situacao") or "").split()),
                "qtd_bolsas_remuneradas": 0,
                "qtd_discentes_voluntarios": 0,
                "publico_atendido": 0,
                "ano_inicio": "",
                "ano_fim": "",
            }
        )

    # 5F. Atividades e Bolsas de Extensão Abertas (somente ações efetivamente aprovadas/executadas)
    VALID_EXT_STATUS = {
        "CONCLUIDA",
        "EM EXECUCAO",
        "APROVADO SEM RECURSOS",
        "APROVADO COM RECURSOS",
        "PENDENTE DE RELATORIO",
        "REGISTRO APROVADO",
        "RECONSIDERACAO APROVADA",
    }
    seen_ext: set[tuple[int, int]] = set()
    for r in iter_csv_rows(BRONZE_DIR / "atividades-de-extensao" / "atividades-extensao.csv"):
        sit = norm_text(r.get("situacao"))
        if sit not in VALID_EXT_STATUS:
            continue
        uid = parse_int(r.get("id_unidade"), -1)
        cname = norm_text(r.get("coordenador"))
        cid = unit_name_map.get((uid, cname)) or uname_map.get(cname)
        if not cid:
            continue
        aid = parse_int(r.get("id_atividade"), -1)
        if aid > 0:
            if (cid, aid) in seen_ext:
                continue
            seen_ext.add((cid, aid))

        raw_conc = max(0, parse_int(r.get("bolsas_concedidas"), 0))
        raw_solic = max(0, parse_int(r.get("bolsas_solicitadas"), 0))
        qtd_disc = max(0, parse_int(r.get("quantidade_discentes"), 0))

        # Proteção contra erro de digitação de vagas de curso em bolsas_concedidas
        # (ex: solic=0, disc=2, conc=189). Limita bolsas à equipe discente real ou edital solicitado.
        if raw_conc > 0 and raw_solic == 0 and qtd_disc == 0:
            bolsas_ext = 0
        elif qtd_disc > 0 and raw_conc > max(qtd_disc, raw_solic, 20):
            bolsas_ext = min(raw_conc, max(qtd_disc, raw_solic))
        else:
            bolsas_ext = min(raw_conc, 30)

        # Em EVENTO/CURSO, quantidade_discentes muitas vezes inclui ouvintes; limita equipe voluntária
        tipo_ativ = norm_text(r.get("tipo_atividade"))
        if tipo_ativ in {"PROJETO", "PROGRAMA"}:
            volunt_ext = min(50, max(0, qtd_disc - bolsas_ext))
        else:
            volunt_ext = min(15, max(0, qtd_disc - bolsas_ext))

        pub_total = max(0, parse_int(r.get("publico_interno"), 0)) + max(0, parse_int(r.get("publico_externo"), 0))
        projetos_bolsas_rows.append(
            {
                "id_servidor": cid,
                "dimensao": "EXTENSAO",
                "codigo_oficial": str(aid) if aid > 0 else "",
                "titulo": " ".join((r.get("titulo") or "").split())[:300],
                "papel_docente": "COORDENADOR",
                "situacao": " ".join((r.get("situacao") or "").split()),
                "qtd_bolsas_remuneradas": bolsas_ext,
                "qtd_discentes_voluntarios": volunt_ext,
                "publico_atendido": pub_total,
                "ano_inicio": parse_year(r.get("ano_projeto")) or parse_year(r.get("data_inicio")) or "",
                "ano_fim": parse_year(r.get("data_fim")) or "",
            }
        )

    write_csv(
        SILVER_DIR / "silver_fato_projetos_bolsas_carreira.csv",
        [
            "id_servidor",
            "dimensao",
            "codigo_oficial",
            "titulo",
            "papel_docente",
            "situacao",
            "qtd_bolsas_remuneradas",
            "qtd_discentes_voluntarios",
            "publico_atendido",
            "ano_inicio",
            "ano_fim",
        ],
        projetos_bolsas_rows,
    )

    # 5G. Orientações de TCC e Pós-Graduação (sem dupla contagem)
    tcc_count_by_docente: Counter = Counter()
    tcc_year_rows: dict[tuple[int, int], int] = Counter()
    for r in iter_csv_rows(BRONZE_DIR / "trabalhos-de-conclusao-de-curso" / "tccs.csv"):
        oname = norm_text(r.get("nome_orientador"))
        cid = uname_map.get(oname)
        if not cid:
            continue
        ano = parse_year(r.get("ano")) or parse_year(r.get("data_defesa")) or 0
        tcc_count_by_docente[cid] += 1
        tcc_year_rows[(cid, ano)] += 1

    pos_year_acc: dict[tuple[int, str, int], int] = Counter()
    grad_ori_series_by_docente: Counter = Counter()
    for ori_csv in sorted((BRONZE_DIR / "orientacoes-docentes").glob("*.csv")):
        digits = "".join(c for c in ori_csv.stem if c.isdigit())
        ano_file = int(digits[:4]) if len(digits) >= 4 else 0
        for r in iter_csv_rows(ori_csv):
            raw_did = parse_int(r.get("id_docente"), -1)
            cid = sid_map.get(raw_did) or uname_map.get(norm_text(r.get("nome_docente")))
            if not cid:
                continue
            g_conc = parse_int(r.get("orientacoes_graduacao_concluidas"), 0)
            e_conc = parse_int(r.get("orientacoes_especializacao_concluidas"), 0)
            m_conc = parse_int(r.get("orientacoes_mestrado_concluidas"), 0)
            d_conc = parse_int(r.get("orientacoes_doutorado_concluidas"), 0)
            grad_ori_series_by_docente[cid] += g_conc
            if e_conc > 0:
                pos_year_acc[(cid, "ESPECIALIZACAO", ano_file)] += e_conc
            if m_conc > 0:
                pos_year_acc[(cid, "MESTRADO", ano_file)] += m_conc
            if d_conc > 0:
                pos_year_acc[(cid, "DOUTORADO", ano_file)] += d_conc

    orientacoes_all_rows: list[dict[str, Any]] = list(ic_orientacoes_rows)
    for (cid, ano), cnt in sorted(tcc_year_rows.items()):
        orientacoes_all_rows.append(
            {
                "id_servidor": cid,
                "nivel_orientacao": "TCC_GRADUACAO",
                "modalidade_bolsa": "NAO_SE_APLICA",
                "bolsa_remunerada": False,
                "ano": ano,
                "qtd_orientacoes": cnt,
            }
        )
    for (cid, nivel, ano), cnt in sorted(pos_year_acc.items()):
        orientacoes_all_rows.append(
            {
                "id_servidor": cid,
                "nivel_orientacao": nivel,
                "modalidade_bolsa": "POS_GRADUACAO",
                "bolsa_remunerada": False,
                "ano": ano,
                "qtd_orientacoes": cnt,
            }
        )
    write_csv(
        SILVER_DIR / "silver_fato_orientacoes_carreira.csv",
        ["id_servidor", "nivel_orientacao", "modalidade_bolsa", "bolsa_remunerada", "ano", "qtd_orientacoes"],
        orientacoes_all_rows,
    )

    # --- 6/6 VISÃO RESUMO CONSOLIDADA DA CARREIRA POR DOCENTE ---
    print("[Fase 1 -> Silver] 6/6 Gerando tabela consolidada silver_resumo_carreira_docente.csv...", flush=True)
    # Produção científica histórica (indicadores-de-pesquisa) e progressões por SIAPE
    prod_pesq_by_cid: dict[int, dict[str, int]] = defaultdict(
        lambda: {"artigos_qualis_a": 0, "artigos_outros": 0, "livros_capitulos": 0, "patentes_softwares": 0}
    )
    for ind_csv in sorted((BRONZE_DIR / "indicadores-de-pesquisa").glob("*.csv")):
        for r in iter_csv_rows(ind_csv):
            cid = siape_map.get((r.get("siape") or "").strip()) or uname_map.get(norm_text(r.get("docente")))
            if not cid:
                continue
            p = prod_pesq_by_cid[cid]
            p["artigos_qualis_a"] += parse_int(r.get("revista_a1"), 0) + parse_int(r.get("revista_a2"), 0)
            p["artigos_outros"] += sum(
                parse_int(r.get(col), 0)
                for col in (
                    "revista_b1",
                    "revista_b2",
                    "revista_b3",
                    "revista_b4",
                    "revista_b5",
                    "revista_c",
                    "publicacao_em_evento_trabalho_completo",
                )
            )
            p["livros_capitulos"] += parse_int(r.get("livro_publicado"), 0) + parse_int(
                r.get("capitulo_de_livro_publicado"), 0
            )
            p["patentes_softwares"] += (
                parse_int(r.get("patente_concedida"), 0)
                + parse_int(r.get("pedido_exame_patente"), 0)
                + parse_int(r.get("programa_computador_registrado"), 0)
                + parse_int(r.get("produto_tecnologico"), 0)
            )

    progressoes_by_cid: Counter = Counter()
    for r in iter_csv_rows(BRONZE_DIR / "progressoes" / "progressoes.csv"):
        cid = siape_map.get((r.get("siape") or "").strip())
        if cid:
            progressoes_by_cid[cid] += 1

    # Agrega projetos colaborados adicionais via pesquisadores.csv (internos + externos)
    pesq_totals_by_cid: dict[int, dict[str, int]] = {}
    for r in iter_csv_rows(BRONZE_DIR / "pesquisadores" / "pesquisadores.csv"):
        raw_sid = parse_int(r.get("id_servidor"), -1)
        cid = sid_map.get(raw_sid) or uname_map.get(norm_text(r.get("nome")))
        if cid:
            pesq_totals_by_cid[cid] = {
                "coord_pesquisadores": parse_int(r.get("coordenador"), 0),
                "total_participacoes_pesq": parse_int(r.get("internos"), 0) + parse_int(r.get("externos"), 0),
            }

    # Indexa fatos já limpos por id_servidor
    aval_by_cid: dict[int, dict[str, float]] = defaultdict(
        lambda: {"turmas": 0, "discentes": 0, "w_atu": 0.0, "w_pos": 0.0, "w_dp": 0.0, "w": 0.0, "semestres": 0}
    )
    for row in fato_aval_rows:
        cid = row["id_servidor"]
        w = max(1, row["total_discentes_avaliadores"])
        a = aval_by_cid[cid]
        a["semestres"] += 1
        a["turmas"] += row["qtd_turmas_avaliadas"]
        a["discentes"] += row["total_discentes_avaliadores"]
        a["w_atu"] += row["media_atuacao_profissional"] * w
        a["w_pos"] += row["media_postura_profissional"] * w
        a["w_dp"] += (0.5 * row["dp_atuacao_profissional"] + 0.5 * row["dp_postura_profissional"]) * w
        a["w"] += w

    ens_by_cid: dict[int, dict[str, int]] = defaultdict(lambda: {"grad": 0, "pos": 0, "ch": 0, "semestres": 0})
    for row in fato_ensino_rows:
        cid = row["id_servidor"]
        e = ens_by_cid[cid]
        e["semestres"] += 1
        e["grad"] += row["qtd_turmas_graduacao"]
        e["pos"] += row["qtd_turmas_pos"]
        e["ch"] += row["carga_horaria_dedicada"]

    pb_by_cid: dict[int, dict[str, int]] = defaultdict(
        lambda: {
            "proj_ensino": 0,
            "bolsas_monitoria": 0,
            "proj_pesquisa_coord": 0,
            "grupos_pesquisa_lider": 0,
            "bolsas_ic_remuneradas": 0,
            "ic_voluntarios": 0,
            "acoes_extensao_coord": 0,
            "bolsas_extensao_concedidas": 0,
            "extensao_discentes_volunt": 0,
            "extensao_publico_atendido": 0,
        }
    )
    for row in projetos_bolsas_rows:
        cid = row["id_servidor"]
        dim = row["dimensao"]
        b = pb_by_cid[cid]
        if dim == "ENSINO_MONITORIA":
            b["proj_ensino"] += 1
            b["bolsas_monitoria"] += row["qtd_bolsas_remuneradas"]
        elif dim == "PESQUISA":
            if row["papel_docente"] == "COORDENADOR":
                b["proj_pesquisa_coord"] += 1
            b["bolsas_ic_remuneradas"] += row["qtd_bolsas_remuneradas"]
            b["ic_voluntarios"] += row["qtd_discentes_voluntarios"]
        elif dim == "GRUPO_PESQUISA":
            b["grupos_pesquisa_lider"] += 1
        elif dim == "EXTENSAO":
            b["acoes_extensao_coord"] += 1
            b["bolsas_extensao_concedidas"] += row["qtd_bolsas_remuneradas"]
            b["extensao_discentes_volunt"] += row["qtd_discentes_voluntarios"]
            b["extensao_publico_atendido"] += row["publico_atendido"]

    pos_ori_by_cid: dict[int, dict[str, int]] = defaultdict(lambda: {"esp": 0, "mestrado": 0, "doutorado": 0})
    for (cid, nivel, _ano), cnt in pos_year_acc.items():
        if nivel == "ESPECIALIZACAO":
            pos_ori_by_cid[cid]["esp"] += cnt
        elif nivel == "MESTRADO":
            pos_ori_by_cid[cid]["mestrado"] += cnt
        elif nivel == "DOUTORADO":
            pos_ori_by_cid[cid]["doutorado"] += cnt

    resumo_rows: list[dict[str, Any]] = []
    for d in dim_docentes_rows:
        cid = d["id_servidor"]
        av = aval_by_cid[cid]
        en = ens_by_cid[cid]
        pb = pb_by_cid[cid]
        pr = prod_pesq_by_cid[cid]
        po = pos_ori_by_cid[cid]
        pt = pesq_totals_by_cid.get(cid, {"coord_pesquisadores": 0, "total_participacoes_pesq": 0})

        proj_pesq_coord = max(pb["proj_pesquisa_coord"], pt["coord_pesquisadores"])
        proj_pesq_colab = max(0, pt["total_participacoes_pesq"] - proj_pesq_coord)

        total_tcc_grad = max(tcc_count_by_docente[cid], grad_ori_series_by_docente[cid])
        total_projetos_abertos = pb["proj_ensino"] + proj_pesq_coord + pb["acoes_extensao_coord"]
        total_bolsas_remuneradas = (
            pb["bolsas_monitoria"] + pb["bolsas_ic_remuneradas"] + pb["bolsas_extensao_concedidas"]
        )
        total_vagas_discentes_projetos = (
            total_bolsas_remuneradas + pb["ic_voluntarios"] + pb["extensao_discentes_volunt"]
        )
        total_orientacoes_carreira = (
            pb["bolsas_ic_remuneradas"]
            + pb["ic_voluntarios"]
            + total_tcc_grad
            + po["esp"]
            + po["mestrado"]
            + po["doutorado"]
        )

        w_av = av["w"]
        resumo_rows.append(
            {
                "id_servidor": cid,
                "siape": d["siape"],
                "nome_completo": d["nome_completo"],
                "sigla_centro": d["sigla_centro"],
                "id_unidade": d["id_unidade"],
                "nome_unidade": d["nome_unidade"],
                "formacao": d["formacao"],
                "regime_trabalho": d["regime_trabalho"],
                "vinculo": d["vinculo"],
                "docente_quadro_permanente": d["docente_quadro_permanente"],
                "data_admissao": d["data_admissao"],
                "anos_carreira_ufrn": d["anos_carreira_ufrn"],
                "qtd_progressoes_carreira": progressoes_by_cid[cid],
                # Dimensão Avaliação em Sala
                "semestres_avaliados": int(av["semestres"]),
                "turmas_avaliadas_carreira": int(av["turmas"]),
                "total_discentes_avaliadores": int(av["discentes"]),
                "media_historica_atuacao": round(av["w_atu"] / w_av, 3) if w_av > 0 else "",
                "media_historica_postura": round(av["w_pos"] / w_av, 3) if w_av > 0 else "",
                "dp_medio_avaliacao": round(av["w_dp"] / w_av, 3) if w_av > 0 else "",
                # Dimensão Ensino & Monitoria
                "turmas_graduacao_carreira": en["grad"],
                "turmas_pos_carreira": en["pos"],
                "carga_horaria_total_carreira": en["ch"],
                "projetos_ensino_abertos": pb["proj_ensino"],
                "bolsas_monitoria_abertas": pb["bolsas_monitoria"],
                # Dimensão Pesquisa & Bolsas IC
                "projetos_pesquisa_coordenados": proj_pesq_coord,
                "projetos_pesquisa_colaborados": proj_pesq_colab,
                "grupos_pesquisa_liderados": pb["grupos_pesquisa_lider"],
                "bolsas_ic_remuneradas_abertas": pb["bolsas_ic_remuneradas"],
                "planos_ic_voluntarios_abertos": pb["ic_voluntarios"],
                "artigos_qualis_a": pr["artigos_qualis_a"],
                "artigos_outros_eventos": pr["artigos_outros"],
                "livros_e_capitulos": pr["livros_capitulos"],
                "patentes_e_softwares": pr["patentes_softwares"],
                # Dimensão Extensão & Bolsas Sociais
                "acoes_extensao_coordenadas": pb["acoes_extensao_coord"],
                "bolsas_extensao_abertas": pb["bolsas_extensao_concedidas"],
                "discentes_voluntarios_extensao": pb["extensao_discentes_volunt"],
                "publico_atendido_extensao": pb["extensao_publico_atendido"],
                # Orientações Acumuladas na Carreira
                "orientacoes_tcc_graduacao": total_tcc_grad,
                "orientacoes_especializacao": po["esp"],
                "orientacoes_mestrado": po["mestrado"],
                "orientacoes_doutorado": po["doutorado"],
                # Totais Consolidados de Validação das Aulas na Carreira
                "total_projetos_abertos_carreira": total_projetos_abertos,
                "total_bolsas_remuneradas_carreira": total_bolsas_remuneradas,
                "total_vagas_discentes_projetos_carreira": total_vagas_discentes_projetos,
                "total_orientacoes_carreira": total_orientacoes_carreira,
                # Sementes de Canais p/ Fase 2
                "url_portal_sigaa": d["url_portal_sigaa"],
                "url_homepage_grupo_pesquisa": lab_homepages_by_docente.get(cid, ""),
            }
        )

    write_csv(
        SILVER_DIR / "silver_resumo_carreira_docente.csv",
        list(resumo_rows[0].keys()),
        resumo_rows,
    )

    # Grava relatório JSON de auditoria da Camada Silver
    tier_counts = Counter(d["metodo_unificacao_id"] for d in dim_docentes_rows)
    with_eval = sum(1 for r in resumo_rows if r["turmas_avaliadas_carreira"] > 0)
    with_proj = sum(1 for r in resumo_rows if r["total_projetos_abertos_carreira"] > 0)
    with_bolsas = sum(1 for r in resumo_rows if r["total_bolsas_remuneradas_carreira"] > 0)

    audit_summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "career_scope": "FULL_HISTORICAL_SERIES",
        "counts": {
            "dim_unidades": len(dim_unidades_rows),
            "dim_docentes_unicos": len(dim_docentes_rows),
            "fato_avaliacoes_semestre": len(fato_aval_rows),
            "fato_ensino_semestre": len(fato_ensino_rows),
            "fato_projetos_bolsas_carreira": len(projetos_bolsas_rows),
            "fato_orientacoes_carreira": len(orientacoes_all_rows),
            "resumo_carreira_docente": len(resumo_rows),
        },
        "crosswalk_resolution_tiers": dict(tier_counts),
        "coverage_active_faculty": {
            "with_classroom_evaluations": with_eval,
            "with_opened_projects": with_proj,
            "with_opened_scholarships": with_bolsas,
            "total_projects_opened_across_active_faculty": sum(
                r["total_projetos_abertos_carreira"] for r in resumo_rows
            ),
            "total_remunerated_scholarships_opened_across_active_faculty": sum(
                r["total_bolsas_remuneradas_carreira"] for r in resumo_rows
            ),
            "total_student_project_slots_across_active_faculty": sum(
                r["total_vagas_discentes_projetos_carreira"] for r in resumo_rows
            ),
        },
    }
    with open(SILVER_DIR / "manifest_silver_audit.json", "w", encoding="utf-8") as fh:
        json.dump(audit_summary, fh, ensure_ascii=False, indent=2)

    print("[Fase 1 -> Silver] CONCLUÍDO COM SUCESSO!")
    print(json.dumps(audit_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
