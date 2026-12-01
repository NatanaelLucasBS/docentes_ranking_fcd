-- =============================================================================
-- Ranking dos Docentes UFRN — Modelagem Física Final do Banco de Dados (Etapa d)
-- Arquitetura Dimensional: Esquema Estrela (Star Schema) Relacional SQL (SQLite 3)
-- Fonte Única da Verdade executada diretamente por `etl/src/load/load_star_schema_db.py`
-- =============================================================================

PRAGMA foreign_keys = OFF;

DROP VIEW IF EXISTS vw_ranking_carreira_docente;
DROP TABLE IF EXISTS fato_score_ranking;
DROP TABLE IF EXISTS dim_ciclo_ranking;
DROP TABLE IF EXISTS dim_canal_comunicacao;
DROP TABLE IF EXISTS fato_orientacao_carreira;
DROP TABLE IF EXISTS fato_projeto_bolsa_carreira;
DROP TABLE IF EXISTS fato_ensino_semestre;
DROP TABLE IF EXISTS fato_avaliacao_semestre;
DROP TABLE IF EXISTS dim_docente;
DROP TABLE IF EXISTS dim_unidade;

PRAGMA foreign_keys = ON;

-- 1. DIMENSÃO UNIDADE ACADÊMICA (Centros, Departamentos e Escolas Especializadas)
CREATE TABLE dim_unidade (
    id_unidade          INTEGER PRIMARY KEY,
    sigla_unidade       TEXT,
    nome_unidade        TEXT NOT NULL,
    sigla_centro        TEXT NOT NULL,
    nome_centro         TEXT NOT NULL,
    tipo_unidade        TEXT NOT NULL,
    municipio           TEXT
);

-- 2. DIMENSÃO DOCENTE & CARREIRA (Base Pessoas — dados.ufrn.br/dataset/docentes)
CREATE TABLE dim_docente (
    id_servidor               INTEGER PRIMARY KEY,
    siape                     TEXT UNIQUE,
    siapes_vinculados         TEXT,
    nome_completo             TEXT NOT NULL,
    nome_busca                TEXT NOT NULL,
    sexo                      TEXT,
    formacao                  TEXT,
    regime_trabalho           TEXT NOT NULL,
    vinculo                   TEXT,
    categoria                 TEXT,
    classe_funcional          TEXT,
    docente_quadro_permanente INTEGER NOT NULL DEFAULT 1,
    elegivel_ranking          INTEGER NOT NULL DEFAULT 1,
    data_admissao             TEXT,
    anos_carreira_ufrn        REAL,
    id_unidade                INTEGER REFERENCES dim_unidade(id_unidade),
    url_portal_sigaa          TEXT,
    metodo_unificacao_id      TEXT
);

CREATE INDEX idx_docente_nome_busca ON dim_docente (nome_busca);
CREATE INDEX idx_docente_unidade ON dim_docente (id_unidade);

-- 3. FATO HISTÓRICO DE AVALIAÇÃO DOCENTE EM SALA (2013–2026)
CREATE TABLE fato_avaliacao_semestre (
    id_avaliacao                INTEGER PRIMARY KEY AUTOINCREMENT,
    id_servidor                 INTEGER NOT NULL REFERENCES dim_docente(id_servidor),
    ano                         INTEGER NOT NULL,
    periodo                     INTEGER NOT NULL,
    qtd_turmas_avaliadas        INTEGER NOT NULL DEFAULT 0,
    total_discentes_avaliadores INTEGER NOT NULL DEFAULT 0,
    media_atuacao_profissional  REAL,
    dp_atuacao_profissional     REAL,
    media_postura_profissional  REAL,
    dp_postura_profissional     REAL,
    UNIQUE (id_servidor, ano, periodo)
);

CREATE INDEX idx_aval_servidor ON fato_avaliacao_semestre (id_servidor, ano, periodo);

-- 4. FATO HISTÓRICO DE ENSINO NA CARREIRA (54 semestres de turmas)
CREATE TABLE fato_ensino_semestre (
    id_ensino                 INTEGER PRIMARY KEY AUTOINCREMENT,
    id_servidor               INTEGER NOT NULL REFERENCES dim_docente(id_servidor),
    ano                       INTEGER NOT NULL,
    periodo                   INTEGER NOT NULL,
    qtd_turmas_graduacao      INTEGER NOT NULL DEFAULT 0,
    qtd_turmas_pos            INTEGER NOT NULL DEFAULT 0,
    qtd_turmas_outros         INTEGER NOT NULL DEFAULT 0,
    carga_horaria_dedicada    INTEGER NOT NULL DEFAULT 0,
    qtd_componentes_distintos INTEGER NOT NULL DEFAULT 0,
    UNIQUE (id_servidor, ano, periodo)
);

CREATE INDEX idx_ensino_servidor ON fato_ensino_semestre (id_servidor, ano, periodo);

-- 5. FATO PROJETOS & BOLSAS ABERTAS NA CARREIRA (Monitoria, Pesquisa/IC, Grupos e Extensão)
CREATE TABLE fato_projeto_bolsa_carreira (
    id_registro               INTEGER PRIMARY KEY AUTOINCREMENT,
    id_servidor               INTEGER NOT NULL REFERENCES dim_docente(id_servidor),
    dimensao                  TEXT NOT NULL,
    codigo_oficial            TEXT,
    titulo                    TEXT NOT NULL,
    papel_docente             TEXT NOT NULL,
    situacao                  TEXT,
    qtd_bolsas_remuneradas    INTEGER NOT NULL DEFAULT 0,
    qtd_discentes_voluntarios INTEGER NOT NULL DEFAULT 0,
    publico_atendido          INTEGER DEFAULT 0,
    ano_inicio                INTEGER,
    ano_fim                   INTEGER
);

CREATE INDEX idx_proj_bolsa_servidor ON fato_projeto_bolsa_carreira (id_servidor, dimensao);

-- 6. FATO HISTÓRICO DE ORIENTAÇÕES NA CARREIRA (IC, TCC, Especialização, Mestrado e Doutorado)
CREATE TABLE fato_orientacao_carreira (
    id_orientacao    INTEGER PRIMARY KEY AUTOINCREMENT,
    id_servidor      INTEGER NOT NULL REFERENCES dim_docente(id_servidor),
    nivel_orientacao TEXT NOT NULL,
    modalidade_bolsa TEXT,
    bolsa_remunerada INTEGER NOT NULL DEFAULT 0,
    ano              INTEGER NOT NULL,
    qtd_orientacoes  INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX idx_orientacao_servidor ON fato_orientacao_carreira (id_servidor, nivel_orientacao);

-- 7. DIMENSÃO CANAIS DE COMUNICAÇÃO ATIVOS (SIGAA, Lattes, ORCID, OpenAlex, YouTube, GitHub, LinkedIn...)
CREATE TABLE dim_canal_comunicacao (
    id_canal          INTEGER PRIMARY KEY AUTOINCREMENT,
    id_servidor       INTEGER NOT NULL REFERENCES dim_docente(id_servidor),
    plataforma        TEXT NOT NULL,
    url_canal         TEXT NOT NULL,
    verificado_ativo  INTEGER NOT NULL DEFAULT 1,
    metrica_principal INTEGER DEFAULT 0,
    descricao_curta   TEXT,
    ultima_coleta     TEXT,
    UNIQUE (id_servidor, plataforma)
);

CREATE INDEX idx_canal_servidor ON dim_canal_comunicacao (id_servidor);

-- 8. DIMENSÃO DE CONTROLE DE CICLO DO RANKING
CREATE TABLE dim_ciclo_ranking (
    id_ciclo           INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_ciclo       TEXT UNIQUE NOT NULL,
    versao_metodologia TEXT NOT NULL,
    publicado_aberto   INTEGER NOT NULL DEFAULT 0,
    processado_em      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 9. FATO TABELA CURADA DE SCORES, FAIXAS E ESTRELAS DO RANKING (Etapas b & c)
CREATE TABLE fato_score_ranking (
    id_score                        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_ciclo                        INTEGER NOT NULL REFERENCES dim_ciclo_ranking(id_ciclo),
    id_servidor                     INTEGER NOT NULL REFERENCES dim_docente(id_servidor),
    score_avaliacao_aulas           REAL NOT NULL,
    score_ensino_monitoria          REAL NOT NULL,
    score_pesquisa_bolsas           REAL NOT NULL,
    score_extensao_bolsas           REAL NOT NULL,
    score_canais_ativos             REAL NOT NULL,
    bonus_carreira_completa         REAL NOT NULL DEFAULT 0.0,
    score_final_ranking             REAL NOT NULL,
    estrelas                        REAL NOT NULL,
    faixa_classificacao             TEXT NOT NULL,
    posicao_geral                   INTEGER,
    posicao_centro                  INTEGER,
    posicao_unidade                 INTEGER,
    total_turmas_carreira           INTEGER NOT NULL DEFAULT 0,
    total_projetos_abertos_carreira INTEGER NOT NULL DEFAULT 0,
    total_bolsas_geradas_carreira   INTEGER NOT NULL DEFAULT 0,
    total_orientacoes_carreira      INTEGER NOT NULL DEFAULT 0,
    selos_carreira                  TEXT NOT NULL DEFAULT '[]',
    UNIQUE (id_ciclo, id_servidor)
);

CREATE INDEX idx_ranking_geral ON fato_score_ranking (id_ciclo, score_final_ranking DESC);
CREATE INDEX idx_ranking_avaliacao ON fato_score_ranking (id_ciclo, score_avaliacao_aulas DESC);
CREATE INDEX idx_ranking_pesquisa ON fato_score_ranking (id_ciclo, score_pesquisa_bolsas DESC);
CREATE INDEX idx_ranking_extensao ON fato_score_ranking (id_ciclo, score_extensao_bolsas DESC);
CREATE INDEX idx_ranking_ensino ON fato_score_ranking (id_ciclo, score_ensino_monitoria DESC);
CREATE INDEX idx_ranking_canais ON fato_score_ranking (id_ciclo, score_canais_ativos DESC);
