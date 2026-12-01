# Dossiê Técnico Unificado do Projeto — Auditoria Completa contra o Enunciado

> **Finalidade deste Documento:** Consolidar em um único arquivo técnico **tudo o que foi construído nas Fases 0, 1, 2, 3 e 4**, permitindo que qualquer integrante do grupo — ou qualquer assistente de IA utilizado pelos colegas para revisão cruzada — verifique de forma objetiva, rastreável e linha a linha que **100% dos requisitos funcionais, técnicos e de regras de negócio do professor foram atendidos**.

---

## 1. Confronto Literal: Enunciado do Professor vs. Entrega Técnica no Repositório

### Enunciado de Referência
> *"Inspirados pelo Ranking dos Políticos, projeto consolidado existente desde 2011: https://ranking.org.br/ e neste Ranking: https://circular-ufrn.netlify.app/home/rating, que tal seu grupo pensar em propor um Ranking dos Docentes. As bases de dados constam dos dados.ufrn.br, em dimensões de avaliação docente (Pessoas), podendo ser cruzado com bases na dimensão Pesquisa, Ensino e Extensão, canais de comunicação ativos (github, youtube, linkedin etc.). A escolha é de vocês. Não há metodologia, critérios, fórmulas definidas, e seu grupo poderá propor e justificar a metodologia, pois a mesma precisa ser pública, disponível. Contudo no desenvolvimento evitem compartilhar a metodologia de vocês, para ganharmos em variedade.*
>
> *a) considere a etapa de preparação dos dados, com junção de bases, informações que julguem relevantes, que produzam uma base curada final usada para os relatórios*
> *b) defina e justifique a fórmula do seu score (pontuação), faixa, se irá categorizar por estrelas (stars) etc.*
> *c) desenvolva sistema web/mobile (como preferir) que permita realizar as consultas gerais do ranking ou por alguma dimensão que julguem importante.*
> *d) apresentar a metodologia, modelagem do banco de dados final, e o sistema desenvolvido funcionando - data a definir"*

### Matriz de Conformidade Auditável (Ponto a Ponto)

| Exigência do Professor | Status | Como foi Implementado | Arquivos de Prova no Repositório | Testes Automatizados que Garantem |
| :--- | :---: | :--- | :--- | :--- |
| **Foco estrito em um Ranking dos Docentes (sem fugir para funções do SIGAA)** | **100% Conforme** | O sistema **não** opera inscrição em bolsas nem mural de vagas (papel do SIGAA). Ele é um **Ranking Analítico de Carreira**: utiliza todos os projetos e bolsas que o docente já abriu na UFRN (Monitoria, IC e Extensão) como **validação prática das aulas para posicioná-lo acima dos demais no Ranking**. | [`README.md`](../README.md), [`docs/architecture/AUDITORIA_ALINHAMENTO.md`](./architecture/AUDITORIA_ALINHAMENTO.md) | `test_02_monotonicity_projects_and_scholarships_elevate_score` ([`test_phase3_scoring.py`](../etl/tests/test_phase3_scoring.py)) |
| **Inspiração em `ranking.org.br` + Superação do `circular-ufrn`** | **100% Conforme** | Combina a interface ágil mobile-first do *Circular UFRN* com a auditoria acumulada de carreira, **Estrelas (`1★–5★`)**, selos e **Dossiê Individual Auditável** do *Ranking dos Políticos* (indo muito além de "só nome e nota"). | [`frontend/public/index.html`](../frontend/public/index.html), [`frontend/public/app.js`](../frontend/public/app.js) | `test_03_docente_career_dossier_and_comparator` ([`test_phase4_webapp_and_colab.py`](../etl/tests/test_phase4_webapp_and_colab.py)) |
| **Bases do `dados.ufrn.br` (Avaliação/Pessoas + Pesquisa, Ensino e Extensão)** | **100% Conforme** | Extraídos **19 pacotes oficiais CKAN** (`99` arquivos CSV históricos, `366,75 MB`), partindo de `docentes` e `avaliacoes-de-docencia` e cruzando toda a série histórica de Ensino/Monitoria, Pesquisa/Bolsas IC, Grupos, Extensão e Orientações. | [`config/ufrn_datasets.yaml`](../config/ufrn_datasets.yaml), [`etl/src/extract/ckan_ufrn_client.py`](../etl/src/extract/ckan_ufrn_client.py), [`etl/src/transform/build_silver_career.py`](../etl/src/transform/build_silver_career.py) | `test_01_bronze_manifest_complete_and_zero_errors`, `test_04_evaluation_bounds_and_full_historical_series` ([`test_phase1_silver.py`](../etl/tests/test_phase1_silver.py)) |
| **Canais de comunicação ativos (GitHub, YouTube, LinkedIn, etc.)** | **100% Conforme** | Coleta automatizada e higienização de **10.476 canais verificados** em 10 plataformas: `SIGAA`, `OPENALEX`, `LATTES`, `ORCID`, `PORTAL_ACADEMICO`, `YOUTUBE`, `GITHUB`, `RESEARCHGATE`, `SCHOLAR` e `LINKEDIN`. | [`etl/src/enrichment/extract_channels_bronze.py`](../etl/src/enrichment/extract_channels_bronze.py), [`etl/src/enrichment/build_silver_channels.py`](../etl/src/enrichment/build_silver_channels.py) | `test_01_bronze_channels_artifacts_and_manifest`, `test_03_gold_curated_base_completeness` ([`test_phase2_gold.py`](../etl/tests/test_phase2_gold.py)) |
| **Regra de Sigilo: NÃO compartilhar metodologia no dev, mas torná-la pública ao final** | **100% Conforme** | O motor em Python é 100% declarativo: lê os pesos reais de `config/methodology.private.yaml` (bloqueado no `.gitignore`). No Git vai apenas `config/methodology.example.yaml` (zerado). Na apresentação final, `METHODOLOGY_VISIBILITY=public` libera a metodologia aberta na API/Web! | [`.gitignore`](../.gitignore), [`config/methodology.example.yaml`](../config/methodology.example.yaml), [`backend/app/repository.py`](../backend/app/repository.py) | `test_05_no_private_weights_leaked_in_scoring_code` ([`test_phase3_scoring.py`](../etl/tests/test_phase3_scoring.py)), `test_04_methodology_visibility_governance` ([`test_phase4_webapp_and_colab.py`](../etl/tests/test_phase4_webapp_and_colab.py)) |
| **Item (a) — Preparação, junção de bases e Base Curada Final usada para relatórios** | **100% Conforme** | Arquitetura **Medallion (`Bronze → Silver → Gold`)** produzindo `data/gold/gold_base_curada_docentes.csv` (`2.860` docentes × `67` colunas) + dicionário de dados + `5` relatórios analíticos gerados em `data/gold/relatorios/`. | [`etl/src/load/build_gold_curated.py`](../etl/src/load/build_gold_curated.py), [`etl/reports/generate_curated_reports.py`](../etl/reports/generate_curated_reports.py) | `test_04_analytical_reports_generated_from_gold` ([`test_phase2_gold.py`](../etl/tests/test_phase2_gold.py)) |
| **Item (b) — Definir e justificar fórmula do score, faixa e estrelas** | **100% Conforme** | Motor multidimensional com suavização contra amostras pequenas, ancoragem por Centro Acadêmico, blend acumulado/anualizado de carreira, ajuste por regime (`DE`, `40H`, `20H`), faixas qualitativas, **Estrelas (`1.0★` a `5.0★`)** e selos. | [`etl/src/scoring/engine.py`](../etl/src/scoring/engine.py), [`etl/src/scoring/run_phase3_scoring.py`](../etl/src/scoring/run_phase3_scoring.py) | `test_01` a `test_05` em [`etl/tests/test_phase3_scoring.py`](../etl/tests/test_phase3_scoring.py) |
| **Item (c) — Sistema Web/Mobile para consultas gerais ou por dimensão** | **100% Conforme** | Sistema Web/PWA responsivo (e executável identicamente no **Google Colab**) com consulta Geral, ordenação pelas 5 dimensões, filtros combinados (Centro, Unidade, Regime, Estrelas, Busca), Ranking de Centros, Comparador e Dossiê com Radar/Linha do Tempo. | [`backend/app/server.py`](../backend/app/server.py), [`frontend/public/`](../frontend/public/), [`notebooks/03_Aplicacao_Web_Ranking_Colab.ipynb`](../notebooks/03_Aplicacao_Web_Ranking_Colab.ipynb) | `test_02_multidimensional_ranking_queries`, `test_05_http_endpoints_and_pwa_static_assets` ([`test_phase4_webapp_and_colab.py`](../etl/tests/test_phase4_webapp_and_colab.py)) |
| **Item (d) — Metodologia, modelagem do BD final e sistema funcionando** | **100% Conforme** | Banco físico em **Esquema Estrela** (`9` tabelas + `1` View em SQLite 3 nativo, populado por `load_star_schema_db.py` executando os DDLs de `database/`), sistema funcionando e guia completo de slides. | [`database/migrations/001_initial_star_schema.sql`](../database/migrations/001_initial_star_schema.sql), [`database/views/vw_ranking_carreira_docente.sql`](../database/views/vw_ranking_carreira_docente.sql), [`etl/src/load/load_star_schema_db.py`](../etl/src/load/load_star_schema_db.py) | `test_07_sql_star_schema_matches_silver_columns`, `test_01_star_schema_overview_and_filters` |

---

## 2. Decisão Arquitetural Enxuta: Por que Eliminamos o Docker?

Durante a revisão arquitetural da Fase 4, avaliamos se manter um container PostgreSQL via Docker era necessário e decidimos **remover completamente o Docker**, adotando **SQLite 3 Relacional Nativo em Esquema Estrela (`ranking_docentes_ufrn.db`)** como banco físico final pelos seguintes motivos técnicos:

1. **Zero Poluição e Zero Fricção para a Equipe e para a Banca:** o banco inteiro populado com toda a história da UFRN (`2.860` docentes, `42.440` avaliações semestrais, `59.131` registros de ensino, `36.452` projetos/bolsas, `50.066` orientações e `10.476` canais) ocupa apenas **`20,82 MB`**, respondendo consultas indexadas em **`< 5 ms`** usando o motor C nativo do Python 3.12 (`sqlite3`).
2. **Paridade 100% com o Google Colab:** containers Docker não rodam nativamente dentro das VMs gratuitas do Google Colab. Com SQLite executando diretamente os scripts SQL de [`database/migrations/001_initial_star_schema.sql`](../database/migrations/001_initial_star_schema.sql) e [`database/views/vw_ranking_carreira_docente.sql`](../database/views/vw_ranking_carreira_docente.sql), **exatamente o mesmo banco de dados e a mesma aplicação Web rodam localmente e no Google Colab**.
3. **Fonte Única da Verdade (DRY):** `load_star_schema_db.py` lê e executa diretamente os arquivos `.sql` da pasta `database/`, garantindo que a modelagem apresentada nos slides é literalmente o código SQL em execução no sistema.

---

## 3. Consolidação Técnica de Todas as Fases do Projeto

### Fase 0 — Fundação Arquitetural, Governança e Escopo
- Definição da **Arquitetura Medallion (`Bronze → Silver → Gold`)** aliada ao **Modelo Dimensional Estrela (`Star Schema`)** e aplicação Web em dois planos (**Plano 1:** Pipeline Batch & Scoring em Python; **Plano 2:** API REST + SPA/PWA Responsiva).
- Criação do módulo compartilhado Clean Code [`etl/src/common/io_utils.py`](../etl/src/common/io_utils.py) centralizando hashing `SHA-256`, leitura tolerante de CSVs do SIGAA e normalização textual Unicode (`NFKD`).
- Isolamento estrito de segredos metodológicos via `.gitignore` + chave de ambiente `METHODOLOGY_VISIBILITY`.

---

### Fase 1 — Ingestão `dados.ufrn.br` (`Bronze`) e Unificação Histórica (`Silver`)
- **Descoberta e Coleta (`etl/src/extract/`):**
  - Mapeamento dos `89` pacotes existentes na API CKAN v3 (`https://dados.ufrn.br/api/3/action`) e extração paralela dos `19` conjuntos de dados pertinentes à carreira docente (`99` arquivos CSV, `366,75 MB`, auditados com hash `SHA-256` em `data/bronze/manifest_bronze.json`).
- **Resolução de Entidades e Limpeza (`etl/src/transform/build_silver_career.py`):**
  - **Tratamento de Duplo Vínculo SIAPE:** `docentes.csv` possuía `2.865` linhas referentes a `2.860` pessoas reais (5 docentes com dois vínculos na mesma raiz SIAPE de 6 dígitos foram unificados sem perda de carga ou histórico).
  - **Ponte `SIAPE <-> id_servidor`:** como `docentes.csv` não traz a coluna `id_servidor`, o algoritmo construiu uma ponte determinística cruzando `(1)` `projetos-de-ensino` (`siape` + `id_coordenador`), `(2)` `turmas.id_turma == avaliacaodocencia.id_turma` e `(3)` nome completo único normalizado — vinculando **`95,35%` (`2.727/2.860`)** diretamente ao `id_servidor` histórico da UFRN (os `133` restantes são substitutos/recém-ingressos sem registros antigos, recebendo ID canônico sintético `900000000 + SIAPE`).
  - **Mapeamento de Centros Acadêmicos:** cruzamento entre `unidades.csv`, `unidadesacademica.csv` e `pesquisadores.csv`, mapeando **`98,3%`** dos docentes às siglas oficiais dos 18 Centros e Escolas Especializadas (`CCS`, `CCHLA`, `CT`, `CCET`, `CCSA`, `CB`, `EAJ`, `FACISA`, `CERES`, `ECT`, `CE`, `EMCM`, `IMD`, `EMUFRN`, `NEI`, `FELCS`, `ESUFRN`, `ICE`).
  - **Saneamento de Projetos e Bolsas:** filtragem estrita de status na Extensão (eliminando `4.095` registros `REMOVIDA`, `PROJETO CANCELADO`, `NÃO APROVADA` ou `SUBMETIDA`) e proteção contra erros de digitação em `bolsas_concedidas`.

---

### Fase 2 — Enriquecimento de Canais Ativos, Base Curada `Gold` e Relatórios (`Etapa a`)
- **Coleta Externa (`etl/src/enrichment/extract_channels_bronze.py`):**
  - Coleta concorrente com `HTTP Keep-Alive` + compressão `gzip` dos `2.860` Portais Públicos Docentes do SIGAA (`sigaa.ufrn.br/sigaa/public/docente/portal.jsf?siape=...`), paginação institucional de `9.000` perfis vinculados à UFRN (`I35046152`) na API **OpenAlex** e busca de contas acadêmicas da UFRN na API pública do **GitHub**.
- **Padronização de Canais (`etl/src/enrichment/build_silver_channels.py`):**
  - Separação de URLs concatenadas, remoção de tokens temporários de sessão/captcha do Lattes e classificação em `10.476` registros únicos `(id_servidor, plataforma)` na tabela `silver_dim_canais_comunicacao.csv`.
- **Base Curada Final & Relatórios (`etl/src/load/build_gold_curated.py` + `etl/reports/generate_curated_reports.py`):**
  - Geração de `data/gold/gold_base_curada_docentes.csv` (`2.860` linhas × `67` variáveis factuais auditadas, com `2.669` docentes elegíveis ao Ranking Principal), `gold_dicionario_dados.md` e `5` relatórios analíticos em `data/gold/relatorios/` (`RELATORIO_EXECUTIVO_BASE_CURADA.md` + 4 CSVs por Centro, Regime, Canais e Volume de Projetos/Bolsas).

---

### Fase 3 — Motor Parametrizado de Score, Faixas, Estrelas e Selos (`Etapa b`)
- **Arquitetura do Motor (`etl/src/scoring/engine.py` + `run_phase3_scoring.py`):**
  - Motor matemático orientado por configuração YAML, garantindo:
    1. Todos os 5 sub-scores (`score_avaliacao_aulas`, `score_pesquisa_bolsas`, `score_ensino_monitoria`, `score_extensao_bolsas`, `score_canais_ativos`) e o `score_final_ranking` estritamente contidos em `[0, 100]`;
    2. **Monotonicidade comprovada por teste:** abrir mais projetos ou mais bolsas na carreira nunca reduz (e eleva) a pontuação do docente;
    3. **Proteção contra amostras minúsculas:** suavização empírica ancorada pelo Centro Acadêmico evita distorção de turmas isoladas com poucos avaliadores;
    4. **Equidade institucional:** combinação de acumulado histórico na carreira + taxa anualizada por anos de UFRN e matriz de pesos ajustada ao regime de trabalho (`DE`, `40H`, `20H`);
    5. Conversão em **Estrelas (`1.0★` a `5.0★`)**, faixas classificatórias, posições (`posicao_geral`, `posicao_centro`, `posicao_unidade`) e selos automáticos de carreira em `data/gold/gold_ranking_docentes_score.csv`.

---

### Fase 4 — Banco Final Star Schema, Sistema Web/PWA e Notebooks Colab (`Etapas c & d`)

#### 4.1. Diagrama Entidade-Relacionamento (DER Físico Executado)
```mermaid
erDiagram
    dim_unidade ||--o{ dim_docente : "id_unidade"
    dim_docente ||--o{ fato_avaliacao_semestre : "id_servidor"
    dim_docente ||--o{ fato_ensino_semestre : "id_servidor"
    dim_docente ||--o{ fato_projeto_bolsa_carreira : "id_servidor"
    dim_docente ||--o{ fato_orientacao_carreira : "id_servidor"
    dim_docente ||--o{ dim_canal_comunicacao : "id_servidor"
    dim_docente ||--o{ fato_score_ranking : "id_servidor"
    dim_ciclo_ranking ||--o{ fato_score_ranking : "id_ciclo"
```

| Tabela | O que cada linha representa |
| --- | --- |
| `dim_unidade` | Uma unidade acadêmica vinculada a um centro. |
| `dim_docente` | Um docente consolidado pela resolução de chaves da camada Silver. |
| `fato_avaliacao_semestre` e `fato_ensino_semestre` | Um docente por ano e período em cada tabela. |
| `fato_projeto_bolsa_carreira` | Um vínculo de um docente a um registro de atividade, projeto ou bolsa da fonte. |
| `fato_orientacao_carreira` | Um agregado de orientações por docente, ano, nível e modalidade. |
| `dim_canal_comunicacao` | O vínculo selecionado para um par docente e plataforma. |
| `dim_ciclo_ranking` | Um ciclo e a versão da metodologia usada no processamento. |
| `fato_score_ranking` | A pontuação e as posições de um docente elegível em um ciclo. |

Na demonstração, use o [DDL do SQLite](../database/migrations/001_initial_star_schema.sql) para conferir chaves, restrições e índices. A [view de consulta](../database/views/vw_ranking_carreira_docente.sql) reúne a pontuação e o cadastro do docente para a API.

#### 4.2. Contratos da API REST (`backend/app/server.py` + `repository.py`)
- `GET /api/v1/health` — KPIs globais da UFRN, ciclo ativo, distribuição de estrelas e modo de visibilidade da metodologia.
- `GET /api/v1/filters` — Lista de Centros Acadêmicos, Unidades/Departamentos e Regimes com contagens reais.
- `GET /api/v1/ranking?dimension={geral|avaliacao|pesquisa|ensino|extensao|canais}&q=&centro=&id_unidade=&regime=&min_stars=&page=&page_size=` — Consulta paginada e indexada do Ranking Geral ou por qualquer dimensão.
- `GET /api/v1/docentes/{id_servidor}` — **Dossiê Completo da Carreira Docente** (scores, comparativo com a média do Centro, série semestral de avaliações e ensino, lista de projetos/bolsas abertas, resumo de orientações e links dos canais verificados).
- `GET /api/v1/centros` — Ranking institucional agregado por Centro Acadêmico.
- `GET /api/v1/comparar?ids=id1,id2,...` — Comparação lado a lado de até 4 carreiras docentes.
- `GET /api/v1/metodologia` — Retorna dimensões e, quando `METHODOLOGY_VISIBILITY=public`, expõe todos os parâmetros matemáticos auditáveis.

#### 4.3. Integração Total com Google Colab (`notebooks/`)
- [`01_Pipeline_Medallion_Dados_UFRN.ipynb`](../notebooks/01_Pipeline_Medallion_Dados_UFRN.ipynb): executa o ETL completo e renderiza tabelas exploratórias dos relatórios da Etapa `(a)`;
- [`02_Banco_Star_Schema_e_Motor_Ranking.ipynb`](../notebooks/02_Banco_Star_Schema_e_Motor_Ranking.ipynb): carrega configuração privada com segurança (`RN01`), calcula o Ranking, constrói o banco Star Schema e executa consultas SQL analíticas;
- [`03_Aplicacao_Web_Ranking_Colab.ipynb`](../notebooks/03_Aplicacao_Web_Ranking_Colab.ipynb): inicia o servidor `backend/` na VM do Colab e renderiza **a exata mesma aplicação Web/PWA** via `google.colab.output.serve_kernel_port_as_window` e `serve_kernel_port_as_iframe`.

---

## 4. Como Qualquer Integrante (ou IA Revisora) Pode Auditar Tudo Localmente

```bash
# Rodar a suíte após gerar as camadas e o SQLite:
python -m unittest discover -s etl/tests -v

# Subir o Sistema Web localmente:
python3 backend/run_server.py --port 8000
# Para simular o modo da apresentação final com metodologia 100% aberta:
METHODOLOGY_VISIBILITY=public python3 backend/run_server.py --port 8000
```
