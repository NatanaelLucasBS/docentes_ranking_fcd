# Mapeamento de Execução — Fase 3: Motor do Score de Carreira, Faixas, Estrelas e Selos (`Etapa b`)

- **Fase no Plano Mestre:** Fase 3 (`Etapa b` do enunciado do professor)
- **Status:** **Concluída e Validada por Testes Automatizados (`5/5 OK` na Fase 3; `17/17 OK` acumulados)**
- **Objetivo:** Implementar e executar o motor parametrizado de pontuação sobre a **Base Curada Final (`data/gold/gold_base_curada_docentes.csv`)**, produzindo os sub-scores padronizados (`0–100`) de cada dimensão, o **Score Final do Ranking**, as **Faixas Qualitativas**, a categorização em **Estrelas (`1★` a `5★`)**, as posições pré-calculadas (Geral, por Centro e por Unidade) e os **Selos Analíticos de Carreira**.

---

## 1. Blindagem das Regras de Negócio na Fase 3

| Código | Regra de Negócio | Implementação Arquitetural na Fase 3 |
| :--- | :--- | :--- |
| **RN01** | **Sigilo da metodologia no desenvolvimento, mas 100% pública na entrega final** | O código rastreado no Git ([`engine.py`](../../etl/src/scoring/engine.py) e [`run_phase3_scoring.py`](../../etl/src/scoring/run_phase3_scoring.py)) é **100% declarativo e orientado por configuração**, lendo todos os coeficientes, pesos, expoentes e cortes de estrelas de `config/methodology.private.yaml` (ignorado no `.gitignore`). O memorial matemático completo com as fórmulas e justificativas empíricas é gerado automaticamente em `docs/private/MEMORIAL_METODOLOGIA_ETAPA_B.md`, pronto para publicação na Fase 5 (`METHODOLOGY_VISIBILITY=public`). |
| **RN03** | **Foco Estrito no Ranking de Carreira (Bolsas e Projetos como Validação das Aulas)** | Cada dimensão transforma o histórico acumulado e a intensidade anual de projetos e bolsas abertas (Monitoria/Ensino, IC/Pesquisa e Extensão) em pontuação auditável que eleva o docente no Ranking. |
| **RN04** | **Compatibilidade 1-para-1 com `fato_score_ranking` (PostgreSQL Star Schema)** | O artefato `data/gold/gold_ranking_docentes_score.csv` exporta exatamente os campos modelados em `database/migrations/001_initial_star_schema.sql` para carga imediata na Fase 4. |

---

## 2. Ações Mapeadas da Fase 3

1. **Ação 3.1 — Motor Parametrizado (`etl/src/scoring/engine.py`):**
   - Cálculo vetorial/modular dos 5 pilares (`score_avaliacao_aulas`, `score_ensino_monitoria`, `score_pesquisa_bolsas`, `score_extensao_bolsas`, `score_canais_ativos`) em `[0, 100]`, ajuste por regime contratual, bônus de consistência na tríade universitária, mapeamento em faixas e Estrelas (`1.0` a `5.0`) e atribuição de selos analíticos.
2. **Ação 3.2 — Execução sobre a Base Curada Gold & Calibração Empírica (`etl/src/scoring/run_phase3_scoring.py`):**
   - Processamento dos `2.669` docentes elegíveis da UFRN, cálculo de posições (`posicao_geral`, `posicao_centro`, `posicao_unidade`), exportação de `data/gold/gold_ranking_docentes_score.csv` e geração do memorial privado completo (`docs/private/MEMORIAL_METODOLOGIA_ETAPA_B.md`).
3. **Ação 3.3 — Bateria de Testes Invariantes do Score (`etl/tests/test_phase3_scoring.py`):**
   - Testes automatizados de limites (`[0, 100]`), monotonicidade (mais projetos/bolsas abertas nunca reduz o score!), proteção contra turmas minúsculas, equidade entre regimes/centros, compatibilidade SQL e zero vazamento de segredos no código versionado.
