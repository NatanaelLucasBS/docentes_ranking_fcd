# Mapeamento de Execução — Fase 4: Banco Final Star Schema, Sistema Web/PWA & Notebooks Google Colab (`Etapas c & d`)

- **Fase no Plano Mestre:** Fase 4 (`Etapas c & d` do enunciado do professor)
- **Status:** **Concluída e Validada por Testes Automatizados (`6/6 OK` na Fase 4; `23/23 OK` acumulados)**
- **Objetivo:**
  1. Popular fisicamente o **Banco de Dados Final em Esquema Estrela** (`dim_unidade`, `dim_docente`, `fato_avaliacao_semestre`, `fato_ensino_semestre`, `fato_projeto_bolsa_carreira`, `fato_orientacao_carreira`, `dim_canal_comunicacao`, `dim_ciclo_ranking`, `fato_score_ranking` + view `vw_ranking_carreira_docente`);
  2. Desenvolver o **Sistema Web / Mobile-First PWA** de consultas gerais, consultas por dimensão, comparador de carreiras e **Dossiê Completo da Carreira Docente** (estilo `ranking.org.br`);
  3. Entregar os **Notebooks Google Colab (`notebooks/`)** capazes de executar desde o pipeline Medallion até **subir e abrir a exata mesma aplicação Web dentro do próprio Google Colab**.

---

## 1. Arquitetura Portátil (Execução Idêntica Local + Google Colab + Produção)

Para que **exatamente a mesma aplicação Web** rode tanto localmente quanto em uma sessão limpa do **Google Colab** (sem depender de container Docker ou build Node.js pesado na máquina virtual do Colab):

- **Camada de Banco Enxuta (`SQLite 3 Star Schema` nativo, sem Docker):**
  - `etl/src/load/load_star_schema_db.py` executa diretamente `database/migrations/001_initial_star_schema.sql` e `database/views/vw_ranking_carreira_docente.sql`, populando `data/gold/ranking_docentes_ufrn.db` com as **9 tabelas exatas do Esquema Estrela**, chaves estrangeiras ativas (`PRAGMA foreign_keys = ON`) e 6 índices por dimensão.
- **Backend API + Servidor Web Integrado (`backend/`):**
  - Servidor HTTP multithread leve em Python 3.12 (`backend/app/server.py` + `backend/run_server.py`) servindo tanto a API REST (`/api/v1/summary`, `/api/v1/ranking`, `/api/v1/docentes/{id_servidor}`, `/api/v1/centros`, `/api/v1/comparar`, `/api/v1/metodologia`) quanto os ativos estáticos da aplicação Web/PWA (`frontend/`).
  - Respeita `METHODOLOGY_VISIBILITY=private|public` (**RN01**): em modo `private` durante o desenvolvimento, o endpoint `/api/v1/metodologia` protege os coeficientes numéricos secretos; em modo `public` (apresentação final), libera automaticamente a fórmula completa e os pesos auditáveis!
- **Frontend Web / Mobile-First PWA (`frontend/`):**
  - Interface rica, escura/clara moderna inspirada na clareza executiva do `ranking.org.br` e na velocidade do `circular-ufrn`:
    1. Ranking geral com pontuação e classificação por estrelas.
    2. **Seletor Rápido de Dimensão** (*Ranking Geral*, *Avaliação em Sala*, *Pesquisa & Bolsas IC*, *Ensino & Monitoria*, *Extensão & Bolsas*, *Canais Ativos*) + filtros combinados por Centro Acadêmico, Departamento, Regime (`DE`, `40H`, `20H`), Estrelas e Busca instantânea;
    3. **Modal / Página de Dossiê Completo da Carreira Docente** com Gráfico Radar SVG dos 5 pilares vs. média do Centro, Gráfico de Evolução Semestral das Avaliações (`2013–2026`), lista completa auditável de **todos os projetos e bolsas que o docente já abriu na UFRN** e botões diretos para seus canais verificados (`SIGAA`, `Lattes`, `ORCID`, `GitHub`, `YouTube`, `LinkedIn`, `OpenAlex`);
    4. **Comparador Lado-a-Lado de Carreiras** (até 3 docentes);
    5. **Ranking Agregado por Centros Acadêmicos**.
- **Notebooks Google Colab (`notebooks/`):**
  1. `01_Pipeline_Medallion_Dados_UFRN.ipynb` — Execução e inspeção da Etapa `(a)` (`Bronze → Silver → Gold` + Relatórios);
  2. `02_Banco_Star_Schema_e_Motor_Ranking.ipynb` — Upload privado seguro do YAML (`RN01`), execução do Motor de Score (`Etapa b`), carga do Banco Star Schema e consultas SQL demonstrativas (`Etapa d`);
  3. `03_Aplicacao_Web_Ranking_Colab.ipynb` — Inicia o servidor `backend/run_server.py` dentro da VM do Google Colab e expõe **a mesma aplicação Web completa** via `google.colab.output.serve_kernel_port_as_window` e `serve_kernel_port_as_iframe` (`Etapa c`).
