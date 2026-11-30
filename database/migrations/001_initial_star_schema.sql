-- =============================================================================
-- Ranking dos Docentes UFRN — Modelagem do Banco de Dados Final (Etapa d)
-- Arquitetura de Dados: Modelo Dimensional Estrela (Star Schema) sobre PostgreSQL
-- Foco Exclusivo: RANKING ANALÍTICO DE TODA A CARREIRA DO DOCENTE NA UFRN
-- (Validação das aulas por histórico acumulado de projetos, bolsas abertas,
--  orientações, avaliações discentes e canais de comunicação ativos)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. DIMENSÃO UNIDADE ACADÊMICA (Centros, Departamentos, Unidades Especializadas)
CREATE TABLE IF NOT EXISTS dim_unidade (
    id_unidade          INTEGER PRIMARY KEY,
    sigla_unidade       VARCHAR(40),
    nome_unidade        VARCHAR(255) NOT NULL,  -- Ex: Departamento de Informática e Matemática Aplicada
    sigla_centro        VARCHAR(20) NOT NULL,   -- Ex: CCET, CT, CCS, CCHLA, CCSA, IMD, CERES
    nome_centro         VARCHAR(255) NOT NULL,
    tipo_unidade        VARCHAR(60) NOT NULL,   -- CENTRO | DEPARTAMENTO | UNIDADE_ESPECIALIZADA
    municipio           VARCHAR(80)
);

-- 2. DIMENSÃO DOCENTE & CARREIRA (Base Pessoas — dados.ufrn.br/dataset/docentes)
CREATE TABLE IF NOT EXISTS dim_docente (
    id_servidor               BIGINT PRIMARY KEY,     -- Chave mestra oficial em dados.ufrn.br
    siape                     VARCHAR(20) UNIQUE,
    siapes_vinculados         VARCHAR(80),            -- Consolida duplo vínculo SIAPE da mesma pessoa
    nome_completo             VARCHAR(255) NOT NULL,
    nome_busca                VARCHAR(255) NOT NULL,  -- Normalizado sem acentos p/ consulta no Ranking
    sexo                      VARCHAR(4),
    formacao                  VARCHAR(80),            -- DOUTORADO | MESTRADO | ESPECIALIZACAO | GRADUACAO
    regime_trabalho           VARCHAR(20) NOT NULL,   -- DE | 40H | 20H
    vinculo                   VARCHAR(80),
    categoria                 VARCHAR(100),
    classe_funcional          VARCHAR(80),            -- Ex: Titular, Associado, Adjunto, Assistente
    docente_quadro_permanente BOOLEAN NOT NULL DEFAULT TRUE,
    vinculo_ativo             BOOLEAN NOT NULL DEFAULT TRUE,
    elegivel_ranking          BOOLEAN NOT NULL DEFAULT TRUE,
    data_admissao             DATE,
    anos_carreira_ufrn        NUMERIC(5,2),           -- Tempo acumulado de carreira na instituição
    id_unidade                INTEGER REFERENCES dim_unidade(id_unidade),
    url_portal_sigaa          TEXT,
    metodo_unificacao_id      VARCHAR(40),
    atualizado_em             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_docente_nome_trgm ON dim_docente USING GIN (nome_busca gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_docente_unidade ON dim_docente (id_unidade);

-- 3. FATO HISTÓRICO DE AVALIAÇÃO DOCENTE (Série histórica em sala de aula)
CREATE TABLE IF NOT EXISTS fato_avaliacao_semestre (
    id_avaliacao                BIGSERIAL PRIMARY KEY,
    id_servidor                 BIGINT NOT NULL REFERENCES dim_docente(id_servidor),
    ano                         SMALLINT NOT NULL,
    periodo                     SMALLINT NOT NULL,
    qtd_turmas_avaliadas        INTEGER NOT NULL DEFAULT 0,
    total_discentes_avaliadores INTEGER NOT NULL DEFAULT 0,
    media_atuacao_profissional  NUMERIC(5,2),
    dp_atuacao_profissional     NUMERIC(5,2),
    media_postura_profissional  NUMERIC(5,2),
    dp_postura_profissional     NUMERIC(5,2),
    UNIQUE (id_servidor, ano, periodo)
);

-- 4. FATO HISTÓRICO DE ENSINO NA CARREIRA (Turmas, carga horária e diversidade de componentes)
CREATE TABLE IF NOT EXISTS fato_ensino_semestre (
    id_ensino                   BIGSERIAL PRIMARY KEY,
    id_servidor                 BIGINT NOT NULL REFERENCES dim_docente(id_servidor),
    ano                         SMALLINT NOT NULL,
    periodo                     SMALLINT NOT NULL,
    qtd_turmas_graduacao        INTEGER NOT NULL DEFAULT 0,
    qtd_turmas_pos              INTEGER NOT NULL DEFAULT 0,
    qtd_turmas_outros           INTEGER NOT NULL DEFAULT 0,
    carga_horaria_dedicada      INTEGER NOT NULL DEFAULT 0,
    qtd_componentes_distintos   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (id_servidor, ano, periodo)
);

-- 5. FATO HISTÓRICO DE PROJETOS & BOLSAS ABERTAS NA CARREIRA
-- Critério central de expansão do Ranking: valida as aulas pelo histórico real de projetos
-- e bolsas que o docente abriu em Ensino/Monitoria, Pesquisa/IC e Extensão.
CREATE TABLE IF NOT EXISTS fato_projeto_bolsa_carreira (
    id_registro         BIGSERIAL PRIMARY KEY,
    id_servidor         BIGINT NOT NULL REFERENCES dim_docente(id_servidor),
    dimensao            VARCHAR(30) NOT NULL,   -- ENSINO_MONITORIA | PESQUISA | EXTENSAO | GRUPO_PESQUISA
    codigo_oficial      VARCHAR(60),
    titulo              TEXT NOT NULL,
    papel_docente       VARCHAR(40) NOT NULL,   -- COORDENADOR | LIDER | COLABORADOR
    situacao            VARCHAR(40),            -- CONCLUIDO | EM_ANDAMENTO | RENOVADO
    qtd_bolsas_remuneradas INTEGER NOT NULL DEFAULT 0, -- PIBIC, PIBITI, Monitoria, PROEX etc.
    qtd_discentes_voluntarios INTEGER NOT NULL DEFAULT 0,
    publico_atendido    INTEGER DEFAULT 0,
    ano_inicio          SMALLINT,
    ano_fim             SMALLINT
);

CREATE INDEX IF NOT EXISTS idx_proj_bolsa_servidor ON fato_projeto_bolsa_carreira (id_servidor, dimensao);

-- 6. FATO HISTÓRICO DE ORIENTAÇÕES CONCLUÍDAS/ATIVAS NA CARREIRA
CREATE TABLE IF NOT EXISTS fato_orientacao_carreira (
    id_orientacao       BIGSERIAL PRIMARY KEY,
    id_servidor         BIGINT NOT NULL REFERENCES dim_docente(id_servidor),
    nivel_orientacao    VARCHAR(30) NOT NULL,   -- INICIACAO_CIENTIFICA | TCC_GRADUACAO | ESPECIALIZACAO | MESTRADO | DOUTORADO
    modalidade_bolsa    VARCHAR(60),
    bolsa_remunerada    BOOLEAN NOT NULL DEFAULT FALSE,
    ano                 SMALLINT NOT NULL,
    qtd_orientacoes     INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_orientacao_servidor ON fato_orientacao_carreira (id_servidor, nivel_orientacao);

-- 7. DIMENSÃO CANAIS DE COMUNICAÇÃO ATIVOS (GitHub, YouTube, LinkedIn, etc.)
CREATE TABLE IF NOT EXISTS dim_canal_comunicacao (
    id_canal            BIGSERIAL PRIMARY KEY,
    id_servidor         BIGINT NOT NULL REFERENCES dim_docente(id_servidor),
    plataforma          VARCHAR(30) NOT NULL,   -- GITHUB | YOUTUBE | LINKEDIN | OPENALEX | ORCID | SIGAA
    url_canal           TEXT NOT NULL,
    verificado_ativo    BOOLEAN NOT NULL DEFAULT TRUE,
    metrica_principal   INTEGER DEFAULT 0,
    descricao_curta     VARCHAR(255),
    ultima_coleta       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (id_servidor, plataforma)
);

-- 8. CONTROLE DE CICLO E TABELA CURADA FINAL DO RANKING (CAMADA GOLD)
CREATE TABLE IF NOT EXISTS dim_ciclo_ranking (
    id_ciclo            SERIAL PRIMARY KEY,
    codigo_ciclo        VARCHAR(20) UNIQUE NOT NULL, -- Ex: "2026.2"
    versao_metodologia  VARCHAR(30) NOT NULL,
    publicado_aberto    BOOLEAN NOT NULL DEFAULT FALSE,
    processado_em       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fato_score_ranking (
    id_score                        BIGSERIAL PRIMARY KEY,
    id_ciclo                        INTEGER NOT NULL REFERENCES dim_ciclo_ranking(id_ciclo),
    id_servidor                     BIGINT NOT NULL REFERENCES dim_docente(id_servidor),
    -- Sub-scores padronizados (0 a 100) para consulta do Ranking por Dimensão
    score_avaliacao_aulas           NUMERIC(5,2) NOT NULL,
    score_ensino_monitoria          NUMERIC(5,2) NOT NULL,
    score_pesquisa_bolsas           NUMERIC(5,2) NOT NULL,
    score_extensao_bolsas           NUMERIC(5,2) NOT NULL,
    score_canais_ativos             NUMERIC(5,2) NOT NULL,
    bonus_carreira_completa         NUMERIC(4,2) NOT NULL DEFAULT 0.00,
    -- Pontuação Global, Faixa e Estrelas (Etapa b)
    score_final_ranking             NUMERIC(5,2) NOT NULL,
    estrelas                        NUMERIC(2,1) NOT NULL, -- 1.0 a 5.0
    faixa_classificacao             VARCHAR(40) NOT NULL,
    -- Posições pré-calculadas no Ranking
    posicao_geral                   INTEGER,
    posicao_centro                  INTEGER,
    posicao_unidade                 INTEGER,
    -- Totais auditáveis de carreira que justificam a posição acima dos demais
    total_turmas_carreira           INTEGER NOT NULL DEFAULT 0,
    total_projetos_abertos_carreira INTEGER NOT NULL DEFAULT 0,
    total_bolsas_geradas_carreira   INTEGER NOT NULL DEFAULT 0,
    total_orientacoes_carreira      INTEGER NOT NULL DEFAULT 0,
    selos_carreira                  JSONB NOT NULL DEFAULT '[]'::jsonb,
    UNIQUE (id_ciclo, id_servidor)
);

CREATE INDEX IF NOT EXISTS idx_ranking_geral ON fato_score_ranking (id_ciclo, score_final_ranking DESC);
CREATE INDEX IF NOT EXISTS idx_ranking_avaliacao ON fato_score_ranking (id_ciclo, score_avaliacao_aulas DESC);
CREATE INDEX IF NOT EXISTS idx_ranking_pesquisa ON fato_score_ranking (id_ciclo, score_pesquisa_bolsas DESC);
CREATE INDEX IF NOT EXISTS idx_ranking_extensao ON fato_score_ranking (id_ciclo, score_extensao_bolsas DESC);
CREATE INDEX IF NOT EXISTS idx_ranking_ensino ON fato_score_ranking (id_ciclo, score_ensino_monitoria DESC);
CREATE INDEX IF NOT EXISTS idx_ranking_canais ON fato_score_ranking (id_ciclo, score_canais_ativos DESC);
