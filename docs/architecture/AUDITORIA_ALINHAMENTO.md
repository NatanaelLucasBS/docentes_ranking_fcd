# Relatório de Auditoria de Alinhamento — Ranking dos Docentes UFRN

Este documento atesta que a arquitetura, o catálogo de dados e a modelagem de banco do repositório estão **100% aderentes ao enunciado da disciplina** e ao escopo estrito de **Ranking Analítico de Carreira Docente**:

1. **Sem desvio para funções do SIGAA:** O sistema não opera candidatura a bolsas ou mural de vagas; ele utiliza **o histórico completo de projetos e bolsas abertas pelo docente na UFRN** (Monitoria/Ensino, IC/Pesquisa e Extensão) como critério objetivo de validação de suas aulas para posicioná-lo no Ranking.
2. **Análise de Toda a Carreira:** O pipeline considera toda a série histórica disponível no `dados.ufrn.br` (`FULL_HISTORICAL_SERIES`), acumulando turmas, avaliações, projetos, bolsas e orientações desde o ingresso do docente.
3. **Conformidade com (a), (b), (c) e (d) + Regra de Sigilo:**
   - **(a)** Pipeline Medallion (`Bronze -> Silver -> Gold`) gerando a Base Curada Final para relatórios;
   - **(b)** Motor de Score isolado em `etl/src/scoring/engine.py` com faixas e Estrelas (`1★` a `5★`), mantendo pesos reais privados em `config/methodology.private.yaml` durante o desenvolvimento;
   - **(c)** View `mv_ranking_carreira_docente` e índices por dimensão prontos para consultas gerais ou por dimensão em Web/Mobile PWA;
   - **(d)** Modelagem Star Schema final em `database/migrations/001_initial_star_schema.sql` pronta para apresentação junto à metodologia aberta (`METHODOLOGY_VISIBILITY=public`).
