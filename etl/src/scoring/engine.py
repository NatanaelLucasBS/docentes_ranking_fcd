"""
Motor Parametrizado de Pontuação do Ranking dos Docentes UFRN — Etapa (b).

Observação de Governança:
Todos os pesos, fórmulas específicas, parâmetros de normalização e cortes de faixas
são carregados dinamicamente de `config/methodology.private.yaml` (não versionado
durante o desenvolvimento, conforme regra da disciplina para preservar variedade
entre os grupos). Na Etapa (d), a configuração oficial passa a pública.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import yaml


@dataclass(frozen=True)
class CareerScoreBreakdown:
    id_servidor: int
    anos_carreira_ufrn: float
    total_projetos_carreira: int
    total_bolsas_abertas_carreira: int
    score_avaliacao_aulas: float
    score_ensino_monitoria: float
    score_pesquisa_bolsas: float
    score_extensao_bolsas: float
    score_canais_ativos: float
    bonus_carreira_completa: float
    score_final_ranking: float
    estrelas: float
    selos_carreira: list[str]


def load_methodology_config(config_path: Path) -> dict[str, Any]:
    """Carrega o arquivo YAML com os parâmetros da metodologia do grupo."""
    if not config_path.exists():
        raise FileNotFoundError(
            f"Arquivo de metodologia não encontrado em {config_path}. "
            "Copie config/methodology.example.yaml para config/methodology.private.yaml."
        )
    with open(config_path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)
