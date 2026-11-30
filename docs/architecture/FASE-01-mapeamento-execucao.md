# Mapeamento de Execução — Fase 1: Ingestão `dados.ufrn.br` & Unificação de Carreira (`Bronze → Silver`)

- **Fase no Plano Mestre:** Fase 1 (`Etapa a — Parte 1`)
- **Status:** **Concluída e Validada por Testes Automatizados (`6/6 OK`)**
- **Objetivo:** Coletar programaticamente as séries históricas oficiais do Portal de Dados Abertos da UFRN (`https://dados.ufrn.br/api/3/action`), catalogar metadados de proveniência na **Camada Bronze (`data/bronze/`)** e unificar toda a trajetória de carreira de cada docente na **Camada Silver (`data/silver/`)** usando `id_servidor` e `siape`.

---

## 1. Checklist de Regras de Negócio Verificadas na Fase 1

| Código | Regra de Negócio | Status & Evidência Técnica |
| :--- | :--- | :--- |
| **RN01** | **Sigilo da metodologia no desenvolvimento** | **CUMPRIDA** — Validado por `test_06_business_rule_no_secret_methodology_leak`: nenhuma fórmula, peso ou estrela consta nos códigos/CSVs da Fase 1; dados e arquivo privado permanecem bloqueados no `.gitignore`. |
| **RN02** | **Âncora em Pessoas/Avaliação Docente + Ensino, Pesquisa e Extensão** | **CUMPRIDA** — 19 pacotes oficiais do `dados.ufrn.br` (99 arquivos CSV, `366,75 MB`) integrados ao redor do cadastro ativo de `docentes`. |
| **RN03** | **Foco 100% em Ranking Analítico de Carreira (sem invadir o SIGAA)** | **CUMPRIDA** — Projetos e bolsas (Monitoria/Ensino, IC/Pesquisa e Extensão) agregados exclusivamente como histórico de validação das aulas do docente, removendo rascunhos/cancelamentos (`REMOVIDA`, `PROJETO CANCELADO`, `NÃO APROVADA`). |
| **RN04** | **Série Histórica Integral (`FULL_HISTORICAL_SERIES`)** | **CUMPRIDA** — Cobertura histórica preservada integralmente: Turmas (`2000–2025`), Projetos de Pesquisa (`2000–2025`), Bolsas de IC (`2001–2026`), Extensão (`2002–2027`), Projetos de Ensino/Monitoria (`2005–2027`), TCCs (`1988–2026`) e Avaliações de Docência (`2013–2026`). |
| **RN05** | **Rastreabilidade de Dados (`Bronze → Silver`)** | **CUMPRIDA** — Manifesto `data/bronze/manifest_bronze.json` com hash `SHA-256` dos 99 CSVs e `data/silver/manifest_silver_audit.json` auditado por `etl/tests/test_phase1_silver.py`. |

---

## 2. Descobertas Técnicas de Engenharia nos Dados Reais da UFRN

Durante a inspeção real dos CSVs do `dados.ufrn.br`, três armadilhas críticas de dados abertos foram resolvidas no código de transformação ([`build_silver_career.py`](../../etl/src/transform/build_silver_career.py)):

1. **Ponte Determinística `SIAPE <-> id_servidor`:**
   - `docentes.csv`, `turmas`, `progressoes`, `projetos-de-ensino` e `indicadores-de-pesquisa` usam `siape`, enquanto `avaliacoes-de-docencia`, `projetos-de-pesquisa`, `bolsistas-de-iniciacao-cientifica`, `grupos-de-pesquisa` e `orientacoes-docentes` usam `id_servidor` (`id_docente` / `id_coordenador` / `id_orientador`).
   - Construímos uma ponte em 3 níveis (`projetos-de-ensino`, junção `turmas.id_turma == avaliacaodocencia.id_turma` e nome completo único normalizado), resolvendo **`95,35%` (`2.727` de `2.860`)** diretamente para o `id_servidor` oficial da UFRN (os `133` restantes são ingressantes/substitutos recentes sem histórico antigo, recebendo chave canônica sem perda).
2. **Unificação de Duplo Vínculo SIAPE:**
   - Identificados `5` docentes com dois registros `siape` ativos na mesma raiz funcional de 6 dígitos (`2.865` vínculos → **`2.860` docentes únicos**), evitando duplicar a mesma pessoa no Ranking.
3. **Higienização de Status e Centros Acadêmicos:**
   - Filtradas `4.095` ações de extensão com status inválido (`REMOVIDA`, `PROJETO CANCELADO`, `NÃO APROVADA`, `SUBMETIDA`) e aplicado controle de sanidade contra erros de digitação em `bolsas_concedidas`.
   - Mapeados **`98,3%`** dos docentes diretamente para as siglas oficiais dos Centros e Unidades Acadêmicas Especializadas (`CCS`, `CCHLA`, `CT`, `CCET`, `CCSA`, `CB`, `EAJ`, `FACISA`, `CERES`, `ECT`, `CE`, `EMCM`, `IMD`, `EMUFRN`, `NEI`, `FELCS`, `ESUFRN`, `ICE`).

---

## 3. Artefatos Produzidos e Métricas Reais Consolidadas (`data/silver/`)

| Tabela Gerada (`data/silver/`) | Linhas | Conteúdo Auditado |
| :--- | ---: | :--- |
| `silver_dim_unidades.csv` | `2.196` | Departamentos, escolas especializadas e vínculo ao Centro Acadêmico |
| `silver_dim_docentes.csv` | `2.860` | Cadastro único de docentes ativos da UFRN com `anos_carreira_ufrn` e regime |
| `silver_bridge_chaves_docente.csv` | `6.214` | Tabela ponte auditável entre `id_servidor` canônico e `siape`s |
| `silver_fato_avaliacoes_semestre.csv` | `42.440` | Série histórica semestral ponderada de atuação, postura e DP (`2013–2026`) |
| `silver_fato_ensino_semestre.csv` | `59.131` | Série histórica semestral dos 54 arquivos de turmas (`graduação`, `pós`, `CH`) |
| `silver_fato_projetos_bolsas_carreira.csv` | `36.452` | Todos os projetos válidos e bolsas abertas (Monitoria, Pesquisa/IC, Grupos e Extensão) |
| `silver_fato_orientacoes_carreira.csv` | `50.066` | Orientações históricas consolidadas (IC, TCC, Especialização, Mestrado e Doutorado) |
| `silver_resumo_carreira_docente.csv` | `2.860` | Visão analítica completa da carreira por docente (`36.187` projetos e `46.166` bolsas remuneradas abertas) |

---

## 4. Comandos de Reprodução da Fase 1

```bash
# 1. Descobrir catálogo CKAN atualizado e baixar os 99 CSVs para data/bronze/
python3 etl/src/extract/run_phase1_extract.py --discover --download

# 2. Construir todas as tabelas limpas e unificadas em data/silver/
python3 etl/src/transform/build_silver_career.py

# 3. Executar a suíte de 6 testes automatizados de auditoria e regras de negócio
python3 etl/tests/test_phase1_silver.py
```
