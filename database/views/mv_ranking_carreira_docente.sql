-- =============================================================================
-- View Materializada Principal de Consulta do Ranking dos Docentes UFRN (Etapa c)
-- Permite consultar o Ranking Geral ou por qualquer Dimensão de Carreira
-- (Avaliação, Projetos/Bolsas de Pesquisa, Extensão, Ensino/Monitoria e Canais)
-- =============================================================================

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_ranking_carreira_docente AS
SELECT
    d.id_servidor,
    d.siape,
    d.nome_completo,
    d.nome_busca,
    d.formacao,
    d.regime_trabalho,
    d.classe_funcional,
    d.data_admissao,
    d.anos_carreira_ufrn,
    u.id_unidade,
    u.sigla_centro,
    u.nome_unidade,
    c.codigo_ciclo,
    -- Ranking Global & Estrelas
    s.score_final_ranking,
    s.estrelas,
    s.faixa_classificacao,
    s.posicao_geral,
    s.posicao_centro,
    s.posicao_unidade,
    -- Sub-scores por Dimensão
    s.score_avaliacao_aulas,
    s.score_ensino_monitoria,
    s.score_pesquisa_bolsas,
    s.score_extensao_bolsas,
    s.score_canais_ativos,
    s.bonus_carreira_completa,
    -- Acumulado de Carreira (Evidências que elevam o docente no Ranking)
    s.total_turmas_carreira,
    s.total_projetos_abertos_carreira,
    s.total_bolsas_geradas_carreira,
    s.total_orientacoes_carreira,
    s.selos_carreira,
    COALESCE(
        (
            SELECT jsonb_agg(
                jsonb_build_object(
                    'plataforma', cn.plataforma,
                    'url', cn.url_canal,
                    'metrica', cn.metrica_principal
                )
            )
            FROM dim_canal_comunicacao cn
            WHERE cn.id_servidor = d.id_servidor AND cn.verificado_ativo = TRUE
        ),
        '[]'::jsonb
    ) AS canais_ativos
FROM fato_score_ranking s
JOIN dim_ciclo_ranking c ON c.id_ciclo = s.id_ciclo
JOIN dim_docente d ON d.id_servidor = s.id_servidor
LEFT JOIN dim_unidade u ON u.id_unidade = d.id_unidade
WHERE d.elegivel_ranking = TRUE;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_ranking_pk
    ON mv_ranking_carreira_docente (codigo_ciclo, id_servidor);
