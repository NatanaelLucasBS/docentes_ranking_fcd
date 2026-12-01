# Mapeamento de Execução — Fase 2: Canais Ativos, Base Curada Final (`Gold`) & Relatórios

- **Fase no Plano Mestre:** Fase 2 (`Etapa a — Parte 2`, concluindo integralmente o **Item `a`** do enunciado do professor)
- **Status:** **Concluída e Validada por Testes Automatizados (`5/5 OK` na Fase 2 + `7/7 OK` na Fase 1)**
- **Objetivo:** Enriquecer a trajetória dos **2.860 docentes ativos da UFRN** com canais públicos e ativos de comunicação acadêmica/científica, respeitando rigorosamente a **Arquitetura Medallion (`Bronze → Silver → Gold`)**, e produzir a **Base Curada Final (`data/gold/`)** acompanhada dos **Relatórios Analíticos** exigidos no Item `(a)`.

---

## 1. Auditoria de Conformidade com o Enunciado e Regras de Negócio

| Código | Regra do Professor / Arquitetura | Status & Evidência Verificada |
| :--- | :--- | :--- |
| **RN01** | **Sigilo da metodologia no desenvolvimento** | **CUMPRIDA** — Validado por `test_05_business_rules_no_secret_methodology_in_gold_stage_a`: `gold_base_curada_docentes.csv` e todos os scripts/relatórios da Etapa `(a)` consolidam apenas variáveis factuais auditadas, sem expor pesos, constantes ou estrelas da Fase 3. |
| **RN02** | **Cruzamento `dados.ufrn.br` + Canais de Comunicação Ativos (GitHub, YouTube, LinkedIn, etc.)** | **CUMPRIDA** — **10.476 canais verificados** integrados em 10 plataformas: `SIGAA` (`2.851`), `OPENALEX` (`1.919`), `LATTES` (`1.909`), `ORCID` (`1.715`), `PORTAL_ACADEMICO` (`1.259`), `YOUTUBE` (`729`), `GITHUB` (`40`), `RESEARCHGATE` (`21`), `SCHOLAR` (`20`) e `LINKEDIN` (`13`). |
| **RN03** | **Foco 100% em Ranking de Carreira Docente (sem substituir o SIGAA)** | **CUMPRIDA** — A Base Curada estrutura toda a carreira do docente (`67` variáveis factuais cobrindo aulas, projetos abertos, bolsas geradas em Monitoria/IC/Extensão, orientações e canais ativos). |
| **RN04** | **Arquitetura Medallion Estrita (`Bronze → Silver → Gold`)** | **CUMPRIDA** — Respostas brutas isoladas em `data/bronze/canais-externos/` (com manifesto `SHA-256`), higienizadas e deduplicadas em `data/silver/silver_dim_canais_comunicacao.csv` e curadas em `data/gold/gold_base_curada_docentes.csv`. |
| **RN05** | **Base Curada Final usada para os Relatórios (Item `a`)** | **CUMPRIDA** — `etl/reports/generate_curated_reports.py` lê exclusivamente `data/gold/` e gera 5 relatórios analíticos (`RELATORIO_EXECUTIVO_BASE_CURADA.md` + 4 tabelas CSV analíticas em `data/gold/relatorios/`). |

---

## 2. Artefatos Produzidos na Camada `Gold` (`data/gold/`)

| Artefato | Volume / Estrutura | Papel no Projeto |
| :--- | :--- | :--- |
| `gold_base_curada_docentes.csv` | `2.860` docentes × `67` variáveis (`1,41 MB`) | **Base Curada Final oficial da Etapa `(a)`** (`2.669` elegíveis ao Ranking Principal e `191` recém-ingressos/substitutos em consolidação inicial) |
| `gold_canais_docentes.csv` | `10.476` registros (`1,74 MB`) | Catálogo limpo de URLs e métricas de atividade por `(id_servidor, plataforma)` |
| `gold_dicionario_dados.md` | `67` variáveis documentadas | Dicionário formal das colunas da Base Curada Final |
| `manifest_gold.json` | Checksums `SHA-256` | Manifesto de integridade e auditoria da Camada `Gold` |
| `relatorios/RELATORIO_EXECUTIVO_BASE_CURADA.md` (+ 4 CSVs) | 5 relatórios analíticos | Evidências estatísticas reais por Centro Acadêmico, Regime de Trabalho, Canais Ativos e Volume de Projetos/Bolsas Abertas |

---

## 3. Comandos de Reprodução da Fase 2

```bash
# 1. Extrair canais externos brutos para data/bronze/canais-externos/
python3 etl/src/enrichment/extract_channels_bronze.py --extract-all

# 2. Higienizar e classificar canais na Camada Silver
python3 etl/src/enrichment/build_silver_channels.py

# 3. Construir a Base Curada Final na Camada Gold (Etapa a)
python3 etl/src/load/build_gold_curated.py

# 4. Gerar os 5 relatórios analíticos sobre a Base Curada Final
python3 etl/reports/generate_curated_reports.py

# 5. Executar todos os testes automatizados (Fase 1 + Fase 2)
python3 etl/tests/test_phase1_silver.py && python3 etl/tests/test_phase2_gold.py
```
