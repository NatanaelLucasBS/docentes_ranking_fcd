# Ranking dos Docentes UFRN

| Identificação acadêmica | |
| --- | --- |
| Instituição | Universidade Federal do Rio Grande do Norte (UFRN) |
| Curso | TADS - Tecnólogo de Análise e Desenvolvimento de Sistemas (EAJ) |
| Disciplina | FUNDAMENTOS E TÉCNICAS EM CIÊNCIA DE DADOS |
| Professor | JOSENALDE BARBOSA DE OLIVEIRA |
| Trabalho acadêmico | Ranking dos Docentes UFRN |
| Integrantes | Pedro Davi, Natanael Lucas e Cleiton Mizael |
| Aplicação online (Deploy) | [https://docentes-ranking-fcd.onrender.com/](https://docentes-ranking-fcd.onrender.com/) |

Cleiton Mizael monta a apresentação com base no [roteiro de até 10 slides, demonstração ao vivo e divisão das falas](./docs/GUIA_SLIDES_APRESENTACAO.md).

Plataforma de **ranqueamento multidimensional e análise histórica da carreira docente** na **Universidade Federal do Rio Grande do Norte (UFRN)**, construída a partir das bases abertas oficiais do **[dados.ufrn.br](https://dados.ufrn.br/)** cruzadas com canais de comunicação ativos (GitHub, YouTube, LinkedIn, ORCID/OpenAlex e Portal Público SIGAA).

Inspirado na auditoria acumulada de atuação do **[Ranking dos Políticos](https://ranking.org.br/)** (existente desde 2011) e na simplicidade de acesso do **[Circular UFRN](https://circular-ufrn.netlify.app/home/rating)** — mantendo o foco estrito em **um Ranking de Docentes**, mas expandindo sua profundidade analítica para toda a trajetória universitária do professor.

---

## 1. Referências e escopo do ranking

- O Ranking dos Políticos publica as fontes, os critérios e a fórmula da pontuação parlamentar. Essa apresentação orientou a aba de metodologia e a consulta dos indicadores associados a cada docente. [Critérios e metodologia do Ranking dos Políticos](https://ranking.org.br/en/criteria-and-methodology)
- A Avaliação Institucional do Circular UFRN oferece buscas por professor, nome ou código do componente e unidade acadêmica. Seu painel informa dados de 2021.1, 2021.2 e 2022.1, com indicadores coloridos por nota e desvio padrão. Essa consulta orientou a busca direta e os filtros na interface. [Avaliação Institucional do Circular UFRN](https://circular-ufrn.netlify.app/home/rating)

O projeto combina a avaliação discente com registros históricos de ensino, pesquisa e extensão da UFRN. A aplicação oferece classificação geral, consultas por dimensão e por centro, dossiê do docente e comparação. O score resume os indicadores selecionados no recorte disponível.

---

## 2. Arquitetura do Projeto: Quais Melhores se Aplicam e Por Quê?

A justificativa completa das escolhas arquiteturais encontra-se em [`docs/architecture/ADR-001-arquitetura-dados-e-sistema.md`](./docs/architecture/ADR-001-arquitetura-dados-e-sistema.md). Em síntese:

### 2.1. Arquitetura de Dados: **Medallion (`Bronze → Silver → Gold`) + Star Schema**
- **Por que se aplica melhor ao `dados.ufrn.br`?** Para reconstruir **toda a carreira de cada professor na UFRN**, é preciso unir dezenas de arquivos CSV históricos de anos distintos (turmas, avaliações, projetos de pesquisa, ações de extensão, monitoria, bolsistas de IC e orientações) usando `id_servidor` e `siape`.
  - **Bronze (`data/bronze/`)**: guarda os CSVs brutos da API CKAN v3 e respostas JSON de canais externos sem alteração;
  - **Silver (`data/silver/`)**: limpa tipos, resolve chaves históricas e consolida a linha do tempo completa de cada servidor;
  - **Gold (`data/gold/` + SQLite 3 Star Schema)**: entrega a **Base Curada Final usada para os relatórios** (**Etapa a**) e popula o banco dimensional em **Esquema Estrela** (**Etapa d**) otimizado para ordenar o Ranking Geral ou qualquer dimensão instantaneamente (**Etapa c**), sem exigir Docker ou servidores pesados externos.

### 2.2. Arquitetura de Software: **Dois Planos Desacoplados (Batch Scoring Plane + API/PWA Plane)**
- **Por que supera uma SPA estática (como o Circular UFRN)?**
  1. Processar décadas de turmas, bolsas e projetos de ~2.860 docentes no navegador seria lento no mobile; pré-agregar no banco Star Schema via View indexada (`vw_ranking_carreira_docente`) garante resposta imediata localmente e no **Google Colab**.
  2. **Proteção da Regra de Negócio do Professor:** o cálculo do score roda exclusivamente no backend/batch em Python lendo `config/methodology.private.yaml` (ignorado no Git durante o desenvolvimento), evitando expor nossa fórmula antes da apresentação final.

```mermaid
flowchart TB
    subgraph Fontes["Bases Abertas Históricas & Canais"]
        F1["dados.ufrn.br (API CKAN v3 — Série Histórica)\nPessoas • Avaliação • Projetos • Bolsas • Orientações"]
        F2["Canais de Comunicação Ativos\nSIGAA Público • GitHub • YouTube • LinkedIn • OpenAlex"]
    end

    subgraph Plano1["Plano 1: Pipeline Medallion & Motor do Ranking (Python)"]
        B["Bronze\nCSVs Históricos Brutos"] --> S["Silver\nCarreira Unificada por id_servidor"]
        S --> M["Motor de Score & Estrelas\n(methodology.private.yaml)"]
        M --> G["Gold\nBase Curada Final p/ Relatórios (Etapa a)"]
    end

    subgraph Plano2["Plano 2: Banco Final Star Schema & Sistema Web/Mobile PWA + Colab"]
        DB[("SQLite 3 Star Schema\n9 Tabelas + vw_ranking_carreira_docente")]
        API["Backend API\n(Ranking Geral, Ranking por Dimensão & Dossiê de Carreira)"]
        PWA["Sistema Web / Mobile PWA + Notebooks Colab\n(Tabelas do Ranking, Estrelas, Gráficos de Carreira)"]
        DB --> API --> PWA
    end

    Fontes --> B
    G --> DB
```

---

## 3. Auditoria de Conformidade com o Enunciado e Regras do Professor

| Exigência do Professor | Implementação e Trava Arquitetural no Projeto |
| :--- | :--- |
| **Inspiração em `ranking.org.br` e `circular-ufrn`** | Une o modelo de pontuação acumulada, estrelas e dossiê auditável de carreira do *Ranking dos Políticos* com a consulta ágil mobile-first do *Circular UFRN*. |
| **Uso do `dados.ufrn.br` (Pessoas/Avaliação + Pesquisa, Ensino, Extensão + Canais)** | Mapeado integralmente em [`config/ufrn_datasets.yaml`](./config/ufrn_datasets.yaml), partindo de `docentes` e `avaliacoes-de-docencia` e cruzando projetos, bolsas abertas, orientações e redes ativas. |
| **Metodologia pública no produto final, mas NÃO compartilhada no desenvolvimento** | Parâmetros reais isolados em `config/methodology.private.yaml` e `docs/private/` (listados no [`.gitignore`](./.gitignore)). Na apresentação (**Etapa d**), `METHODOLOGY_VISIBILITY=public` publica a página aberta da metodologia. |
| **Item (a) — Preparação, junção de bases e Base Curada Final para relatórios** | Pipeline `etl/` gera a base curada consolidada da carreira docente em `data/gold/` pronta para relatórios estatísticos e analíticos. |
| **Item (b) — Fórmula do score justificada, faixas e categorização (Estrelas)** | Motor em [`etl/src/scoring/engine.py`](./etl/src/scoring/engine.py) com pontuação multidimensional de carreira, faixas classificatórias e conversão em Estrelas (`1★` a `5★`). |
| **Item (c) — Sistema Web/Mobile com consultas gerais ou por dimensão** | Índices dedicados em [`001_initial_star_schema.sql`](./database/migrations/001_initial_star_schema.sql) para consultar o Ranking Geral ou ordenar por *Avaliação*, *Pesquisa/Bolsas*, *Extensão/Bolsas*, *Ensino/Monitoria* e *Canais*, além de filtros por Centro e Departamento. |
| **Item (d) — Apresentar metodologia, modelagem do BD final e sistema funcionando** | DDL Star Schema, view [`vw_ranking_carreira_docente.sql`](./database/views/vw_ranking_carreira_docente.sql), aplicação Web/PWA, notebooks Google Colab e documentação unificada em [`docs/DOSSIE_TECNICO_COMPLETO_PROJETO.md`](./docs/DOSSIE_TECNICO_COMPLETO_PROJETO.md) e [`docs/GUIA_SLIDES_APRESENTACAO.md`](./docs/GUIA_SLIDES_APRESENTACAO.md). |

---

## 4. Estrutura de Diretórios do Projeto

```text
docentes/
├── config/
│   ├── ufrn_datasets.yaml                  # Catálogo CKAN (dados.ufrn.br) cobrindo toda a carreira e bolsas
│   ├── methodology.example.yaml            # Template público neutro (seguro para Git em desenvolvimento)
│   └── methodology.private.yaml            # [GITIGNORED EM DEV] Fórmula, pesos e faixas reais do grupo
├── data/
│   ├── bronze/                             # [GITIGNORED] Série histórica bruta do dados.ufrn.br + APIs
│   ├── silver/                             # [GITIGNORED] Histórico limpo e unificado por id_servidor
│   └── gold/                               # [GITIGNORED] Base Curada Final usada para os relatórios (Etapa a)
├── etl/
│   ├── pyproject.toml                      # Dependências Python do pipeline e motor estatístico
│   ├── src/
│   │   ├── extract/ckan_ufrn_client.py     # Extrator automatizado da API CKAN v3 (dados.ufrn.br)
│   │   ├── transform/                      # Junção histórica de avaliações, turmas, projetos e bolsas
│   │   ├── enrichment/                     # Verificação de canais ativos (GitHub, YouTube, LinkedIn, etc.)
│   │   ├── scoring/engine.py               # Cálculo do Score de Carreira, Faixas e Estrelas (Etapa b)
│   │   └── load/                           # Exportação para relatórios Gold e carga no PostgreSQL
│   ├── reports/                            # Geração dos relatórios sobre a Base Curada Final (Etapa a)
│   └── tests/                              # Testes de integridade e consistência do Ranking
├── database/
│   ├── migrations/
│   │   └── 001_initial_star_schema.sql     # Modelagem Star Schema do Banco de Dados Final (Etapa d)
│   └── views/
│       └── vw_ranking_carreira_docente.sql # View SQL de consulta rápida geral e por dimensão (Etapa c)
├── backend/
│   ├── app/                                # Repositório SQL Star Schema e servidor HTTP REST/Estático
│   └── run_server.py                       # Ponto de entrada local do Sistema Web + API
├── frontend/
│   └── public/                             # Aplicação Web / Mobile PWA responsiva (sem CDNs externos)
├── notebooks/
│   ├── 01_Pipeline_Medallion_Dados_UFRN.ipynb      # Etapa (a) completa no Google Colab
│   ├── 02_Banco_Star_Schema_e_Motor_Ranking.ipynb  # Etapas (b) e (d) no Google Colab
│   └── 03_Aplicacao_Web_Ranking_Colab.ipynb        # Mesma Aplicação Web rodando dentro do Google Colab
├── docs/
│   ├── DOSSIE_TECNICO_COMPLETO_PROJETO.md  # Dossiê técnico unificado de todas as fases p/ auditoria
│   ├── GUIA_SLIDES_APRESENTACAO.md         # Roteiro de até 10 slides + demo ao vivo
│   ├── architecture/                       # ADR-001, Auditoria e Mapeamentos das Fases 1 a 4
│   └── private/                            # [GITIGNORED EM DEV] Memorial matemático e pesos privados
├── .env.example                            # Variáveis de ambiente e flag METHODOLOGY_VISIBILITY
└── .gitignore                              # Blindagem de dados locais, chaves e segredo metodológico
```

---

## 5. Planejamento do Projeto Separado por Fases

### Fase 0 — Arquitetura, Auditoria de Escopo & Governança *(Concluída)*
- Definição da arquitetura **Medallion + Star Schema + Dois Planos (Batch Python + API/PWA)**;
- Blindagem de sigilo metodológico para desenvolvimento em equipe;
- Alinhamento estrito do escopo ao **Ranking de Carreira Docente**.

### Fase 1 — Extração Histórica `dados.ufrn.br` & Unificação de Carreira (`Etapa a — Parte 1`) *(Concluída)*
- Coleta automatizada de toda a série histórica via API CKAN (`19` pacotes oficiais, `99` arquivos CSV, `~366,7 MB` auditados em `data/bronze/manifest_bronze.json`);
- Unificação de **2.860 docentes da UFRN** na camada `data/silver/`, com `36.187` projetos, `46.166` bolsas remuneradas, `42.440` avaliações semestrais e `50.066` registros agregados de orientação. [Testes da extração e curadoria](./etl/tests/test_phase1_silver.py)

### Fase 2 — Cruzamento de Canais Ativos, Base Curada Gold & Relatórios (`Etapa a — Parte 2`) *(Concluída)*
- Identificação de **10.461 vínculos entre docentes e plataformas** em dez plataformas. A coleta consultou 2.860 portais SIGAA e encontrou 2.849 acessíveis.
- Consolidação da **Base Curada Final (`data/gold/gold_base_curada_docentes.csv`)** com `2.860` docentes × `67` variáveis de carreira (`2.669` elegíveis ao Ranking Principal) e geração dos `5` relatórios analíticos oficiais da **Etapa (a)** em `data/gold/relatorios/` — validada por `5/5` testes automatizados em [`etl/tests/test_phase2_gold.py`](./etl/tests/test_phase2_gold.py) e documentada em [`docs/architecture/FASE-02-mapeamento-execucao.md`](./docs/architecture/FASE-02-mapeamento-execucao.md).

### Fase 3 — Motor do Score, Faixas e Classificação por Estrelas (`Etapa b`) *(Concluída)*
- Implementação declarativa do motor parametrizado em [`etl/src/scoring/engine.py`](./etl/src/scoring/engine.py) e [`etl/src/scoring/run_phase3_scoring.py`](./etl/src/scoring/run_phase3_scoring.py), mantendo os parâmetros reais isolados em `config/methodology.private.yaml` e o memorial matemático completo em `docs/private/` durante o desenvolvimento (`RN01`);
- A proposta foi aplicada aos **2.669 docentes elegíveis**. O arquivo `data/gold/gold_ranking_docentes_score.csv` registra subnotas por dimensão, faixas de uma a cinco estrelas e posições por universidade, centro e unidade. [Testes do motor de pontuação](./etl/tests/test_phase3_scoring.py)

### Fase 4 — Banco de Dados Final, Sistema Web/PWA & Notebooks Google Colab (`Etapas c & d`) *(Concluída)*
- Carga das nove tabelas do esquema estrela e da view `vw_ranking_carreira_docente` em SQLite, com cerca de 21 MB na coleta de referência. [Carregador do banco](./etl/src/load/load_star_schema_db.py)
- API REST ([`backend/app/`](./backend/app/)) e [interface web responsiva](./frontend/public/) com ranking geral, cinco dimensões, filtros combinados, dossiê docente, ranking por centros e comparador.
- Três notebooks preparados para executar o pipeline e abrir a interface no Colab. A validação local cobre a sintaxe dos notebooks e o funcionamento da API com o SQLite. [Notebooks](./notebooks/)

### Fase 5 — Publicação da Metodologia, Validação & Apresentação Final (`Etapa d`)
- Virada da chave `METHODOLOGY_VISIBILITY=public` disponibilizando a página pública com toda a metodologia, fórmulas e critérios abertos;
- Revisão final da apresentação cobrindo os 3 pilares exigidos: **Metodologia + Modelagem do Banco Final + Sistema Funcionando**.

---

## 6. Como Executar Localmente ou no Google Colab

Os números das fases anteriores registram uma execução do projeto. Um clone do Git traz o código e a modelagem, pois os arquivos `data/bronze/`, `data/silver/` e `data/gold/` são gerados localmente. O ranking depende da base SQLite e da configuração final do grupo. Consulte o [diagrama do banco](./docs/DOSSIE_TECNICO_COMPLETO_PROJETO.md#41-diagrama-entidade-relacionamento-der-físico-executado) e o [roteiro de apresentação](./docs/GUIA_SLIDES_APRESENTACAO.md).

### A) Preparar a base e os relatórios

Execute na raiz com Python 3.11 ou superior.

```bash
python -m pip install "PyYAML>=6.0.1"
python etl/src/extract/run_phase1_extract.py --discover --download
python etl/src/transform/build_silver_career.py
python etl/src/enrichment/extract_channels_bronze.py --extract-all
python etl/src/enrichment/build_silver_channels.py
python etl/src/load/build_gold_curated.py
python etl/reports/generate_curated_reports.py
```

A saída é `data/gold/gold_base_curada_docentes.csv`. Os relatórios ficam em `data/gold/relatorios/`. Registre o recorte usado e a cobertura dos canais ao apresentar os resultados. A presença de um link público e o pareamento por nome indicam uma associação e têm margem de erro.

### B) Calcular o ranking e rodar a aplicação

Coloque o YAML final em `config/methodology.private.yaml` ou configure `METHODOLOGY_CONFIG_PATH` no ambiente. Use uma nova versão da metodologia ao alterar os parâmetros. O YAML de exemplo serve de referência para a estrutura e para os testes do motor.

```bash
python etl/src/scoring/run_phase3_scoring.py
python etl/src/load/load_star_schema_db.py
python -m unittest discover -s etl/tests -v
python backend/run_server.py --port 8000
```

Abra [o ranking local](http://127.0.0.1:8000). Se já tiver um SQLite pronto, use `python backend/run_server.py --db caminho/do/banco.db`. Na apresentação, inicie o servidor com a variável de ambiente `METHODOLOGY_VISIBILITY=public` e confira se a aba Metodologia identifica o ciclo, mostra a fórmula e libera os parâmetros correspondentes. No PowerShell, use `$env:METHODOLOGY_VISIBILITY = 'public'` antes de iniciar o servidor. Inclua no roteiro a justificativa dos pesos e faixas escolhidos pelo grupo.

### C) Rodar no Google Colab
1. **Etapa (a) — Pipeline Medallion & Relatórios:** [`notebooks/01_Pipeline_Medallion_Dados_UFRN.ipynb`](./notebooks/01_Pipeline_Medallion_Dados_UFRN.ipynb)
2. **Etapas (b) & (d) — Motor de Score & Banco Star Schema:** [`notebooks/02_Banco_Star_Schema_e_Motor_Ranking.ipynb`](./notebooks/02_Banco_Star_Schema_e_Motor_Ranking.ipynb)
3. **Etapa (c) — Mesma Aplicação Web Interativa no Colab:** [`notebooks/03_Aplicacao_Web_Ranking_Colab.ipynb`](./notebooks/03_Aplicacao_Web_Ranking_Colab.ipynb) *(usa o proxy nativo `google.colab.output.serve_kernel_port_as_window` e `serve_kernel_port_as_iframe`, sem exigir conta no ngrok)*.
