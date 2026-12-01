-- =============================================================================
-- View Principal de Consulta Rápida do Ranking dos Docentes UFRN (Etapa c)
-- Executada diretamente na criação do banco por `etl/src/load/load_star_schema_db.py`
-- =============================================================================

CREATE VIEW vw_ranking_carreira_docente AS
SELECT
    d.id_servidor,
    d.siape,
    d.nome_completo,
    d.nome_busca,
    d.formacao,
    d.regime_trabalho,
    d.classe_funcional,
    d.vinculo,
    d.data_admissao,
    d.anos_carreira_ufrn,
    u.id_unidade,
    COALESCE(u.sigla_centro, 'UFRN') AS sigla_centro,
    COALESCE(u.nome_centro, 'UFRN') AS nome_centro,
    COALESCE(u.nome_unidade, 'Não informada') AS nome_unidade,
    c.codigo_ciclo,
    c.versao_metodologia,
    s.score_final_ranking,
    s.estrelas,
    s.faixa_classificacao,
    s.posicao_geral,
    s.posicao_centro,
    s.posicao_unidade,
    s.score_avaliacao_aulas,
    s.score_ensino_monitoria,
    s.score_pesquisa_bolsas,
    s.score_extensao_bolsas,
    s.score_canais_ativos,
    s.bonus_carreira_completa,
    s.total_turmas_carreira,
    s.total_projetos_abertos_carreira,
    s.total_bolsas_geradas_carreira,
    s.total_orientacoes_carreira,
    s.selos_carreira
FROM fato_score_ranking s
JOIN dim_ciclo_ranking c ON c.id_ciclo = s.id_ciclo
JOIN dim_docente d ON d.id_servidor = s.id_servidor
LEFT JOIN dim_unidade u ON u.id_unidade = d.id_unidade
WHERE d.elegivel_ranking = 1;
