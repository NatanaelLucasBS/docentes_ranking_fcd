# Guia Completo de Conteúdo para os Slides — Ranking dos Docentes UFRN

## Divisão da apresentação

| Integrante | Slides | Parte da apresentação |
| --- | --- | --- |
| **Pedro Davi** | 1 a 5 | Abre a apresentação, explica o objetivo e as referências, mostra a arquitetura e apresenta as fontes da UFRN. |
| **Natanael Lucas** | 6 a 10 | Explica a junção dos dados, apresenta os relatórios e defende a fórmula, as faixas e a análise de sensibilidade. |
| **Cleiton Mizael** | 11 a 14 | Apresenta o modelo SQLite, conduz a demonstração e encerra. Monta e revisa os 14 slides. |

Pedro envia o diagrama e a lista de fontes a Cleiton. Natanael envia os resultados do ciclo e a tabela de pesos e faixas pelo canal privado do grupo. Cleiton reúne o material e ensaia a demonstração com os três integrantes.

Antes da apresentação, o grupo valida a proposta de pontuação, confere o SQLite na máquina da demo e testa a aba Metodologia com `METHODOLOGY_VISIBILITY=public`. Os insumos para os slides 9 e 10 estão em `config/methodology.private.yaml`, `docs/private/MEMORIAL_METODOLOGIA_ETAPA_B.md` e `docs/private/ANALISE_SENSIBILIDADE_RANKING.md`. Os pesos e as faixas ficam reservados ao grupo durante o desenvolvimento.

---

## Slide 1 — Capa
- **Título:** Ranking dos Docentes UFRN
- **Subtítulo:** Análise Multidimensional da Carreira Acadêmica a partir de Dados Abertos (`dados.ufrn.br`) e Canais Ativos
- **Instituição** — Universidade Federal do Rio Grande do Norte (UFRN)
- **Curso** — TADS - Tecnólogo de Análise e Desenvolvimento de Sistemas (EAJ)
- **Disciplina** — FUNDAMENTOS E TÉCNICAS EM CIÊNCIA DE DADOS
- **Professor** — JOSENALDE BARBOSA DE OLIVEIRA
- **Integrantes** — Pedro Davi, Natanael Lucas e Cleiton Mizael
- **Ciclo do ranking** — 2026.2

---

## Slide 2 — Motivação & Referências de Inspiração
- Use o Ranking dos Políticos como referência para mostrar fontes, critérios e fórmula de pontuação. [Critérios e metodologia](https://ranking.org.br/en/criteria-and-methodology)
- Use a Avaliação Institucional do Circular UFRN como referência de consulta por docente, componente e unidade acadêmica. [Circular UFRN](https://circular-ufrn.netlify.app/home/rating)
- Apresente o objetivo do projeto. O ranking reúne avaliações e registros da carreira de docentes da UFRN em uma consulta com dimensões e critérios próprios.

---

## Slide 3 — Dimensões do ranking
- A classificação geral combina avaliação discente com indicadores de ensino, pesquisa e extensão.
- Mostre exemplos dos registros usados, como avaliações de atuação e postura, turmas, projetos, bolsas e orientações.
- A consulta por canais mostra os perfis públicos identificados e complementa o dossiê docente.

---

## Slide 4 — Arquitetura Ponta a Ponta (Enxuta & Reprodutível)
- **Arquitetura de Dados:** **Medallion (`Bronze → Silver → Gold`)** + **Esquema Estrela (`Star Schema`)**.
- **Decisão de Engenharia Limpa (Zero Overengineering):**
  - Banco SQLite (`ranking_docentes_ufrn.db`, cerca de 21 MB na coleta de referência).
  - Demonstração local pelo navegador. Os notebooks incluem uma opção de execução no Colab.

```mermaid
flowchart LR
    A["dados.ufrn.br (19 bases)\n+ SIGAA / OpenAlex / GitHub"] --> B["Camada Bronze\n99 CSVs + JSONs (SHA-256)"]
    B --> C["Camada Silver\nCarreira Unificada (2.860 docentes)"]
    C --> D["Camada Gold\nBase Curada + Relatórios (Etapa a)"]
    D --> E["Motor de Score & Estrelas\n(Etapa b)"]
    E --> F[("Banco Star Schema SQL\n9 Tabelas + View (Etapa d)")]
    F --> G["Sistema Web/PWA + Google Colab\nConsultas Gerais & Dimensões (Etapa c)"]
```

---

## Slide 5 — Etapa (a): Ingestão Histórica Integral (`dados.ufrn.br`)
- **Escopo Temporal:** Série histórica completa da carreira na UFRN (sem cortar apenas semestres recentes):
  - **Pessoas & Carreira:** `docentes`, `unidades`, `unidades-academicas`, `progressoes`;
  - **Avaliação Docente:** `avaliacoes-de-docencia` (`2013–2026`, `205.908` avaliações de turmas) + `avaliacoes-de-desempenho-de-docentes`;
  - **Ensino & Monitoria:** `turmas` (`54` semestres históricos, `2000–2025`), `componentes-curriculares`, `projetos-de-ensino` (`5.589` projetos), `orientacoes-docentes` (`16` anos) e `tccs` (`1988–2026`);
  - **Pesquisa & Bolsas IC:** `projetos-de-pesquisa` (`21.385`), `bolsistas-de-iniciacao-cientifica` (`51.871`), `grupos-de-pesquisa`, `pesquisadores` e `indicadores-de-pesquisa`;
  - **Extensão & Bolsas:** `atividades-de-extensao` (`56.140`) e `produtos-de-extensao`.
- **Volume Bruto Auditado (`Bronze`):** `99` arquivos CSV oficiais (`366,75 MB`).

---

## Slide 6 — Etapa (a): Desafios Reais de Engenharia Resolvidos na `Silver`
1. **Descoberta Crítica de Chaves (`SIAPE` vs `id_servidor`):**
   - `docentes.csv` e `turmas` usam `siape`, enquanto `avaliacoes-de-docencia`, `pesquisa` e `bolsistas-ic` usam `id_servidor`!
   - O manifesto Silver registra 2.454 vínculos por chaves institucionais, 273 por nome completo único e 133 com identificador local derivado do SIAPE. Explique essas diferenças na confiabilidade do pareamento.
2. **Unificação de Duplo Vínculo Funcional:**
   - `2.865` vínculos em `docentes.csv` consolidados em **2.860 docentes únicos** (5 professores possuíam duas matrículas SIAPE na mesma raiz de 6 dígitos).
3. **Limpeza Rigorosa de Ruído:**
   - Removidas **4.095 propostas canceladas/reprovadas/removidas** da Extensão e tratados *outliers* de digitação em bolsas.

---

## Slide 7 — Etapa (a): Canais Ativos, Base Curada `Gold` e Relatórios
- **Enriquecimento Multi-Fonte (`Bronze → Silver`):**
  - Foram consultados 2.860 portais SIGAA, dos quais 2.849 estavam acessíveis. Houve coleta complementar em OpenAlex e GitHub.
  - A base registrou **10.461 vínculos entre docentes e plataformas** em dez plataformas. Mostre a cobertura usando o relatório executivo da base curada.
- **Base Curada Final (`gold_base_curada_docentes.csv`):**
  - `2.860` docentes × `67` variáveis auditadas (`2.669` elegíveis ao Ranking Principal; `36.187` projetos abertos; `46.166` bolsas remuneradas geradas; `218.234` orientações).

---

## Slide 8 — Evidências Empíricas dos Relatórios da Base Curada
Os relatórios da base curada (`data/gold/relatorios/`) mostram diferenças descritivas entre regimes e centros.
1. **Assimetria Contratual de Regime (`DE` vs `40H` vs `20H`):**
   - A base registra média de 9,25 bolsas de IC acumuladas em `DE`, 1,14 em `40H` e 0,09 em `20H`. Use o filtro de regime na demo para contextualizar essa diferença.
2. **Diferença Estrutural de Notas entre Centros Acadêmicos:**
   - Centros de cálculo/base exata têm médias históricas menores (`ECT = 8,68`; `CCET = 8,73`) do que unidades clínicas (`CCS = 9,50`; `EMCM = 9,75`).

---

## Slide 9 — Etapa (b): Metodologia Matemática do Score (`0` a `100`)
1. Mostre como as médias de atuação e postura são suavizadas em direção à média de referência quando há poucos avaliadores.
2. Explique como os indicadores de ensino, pesquisa e extensão equilibram volume acumulado e intensidade anual de carreira.
3. Apresente a fórmula e os pesos da versão usada na demonstração. Relacione cada escolha ao objetivo do ranking.
4. Explique as diferenças de oportunidade entre regimes e os limites da cobertura de canais e das avaliações.

---

## Slide 10 — Etapa (b): Sistema de Estrelas (`1★–5★`), Faixas e Selos
- Apresente os cortes que convertem a nota em estrelas e a quantidade de docentes em cada faixa no ciclo demonstrado. Consulte `data/gold/manifest_gold_scoring.json`.
- Use as médias por regime e a análise de sensibilidade para contextualizar a comparação e discutir a estabilidade das posições.

---

## Slide 11 — Etapa (d): Modelagem do Banco de Dados Final (Esquema Estrela)
O banco SQLite `ranking_docentes_ufrn.db` tem nove tabelas e uma view.
- **Dimensões:** `dim_unidade`, `dim_docente`, `dim_canal_comunicacao` e `dim_ciclo_ranking`. Atualize as contagens com os resultados da coleta usada na demonstração.
- **Fatos Históricos de Carreira:** `fato_avaliacao_semestre` (`42.440`), `fato_ensino_semestre` (`59.131`), `fato_projeto_bolsa_carreira` (`36.452`), `fato_orientacao_carreira` (`50.066`).
- **Fato Curado do Ranking & View:** `fato_score_ranking` (`2.669` com 6 índices dimensionais) + `vw_ranking_carreira_docente`.

---

## Slide 12 — Etapa (c): Sistema Web / Mobile PWA Funcionando
- **Consultas Gerais & por Dimensão (1 clique):** *Ranking Geral*, *Avaliação em Sala*, *Pesquisa & Bolsas IC*, *Ensino & Monitoria*, *Extensão & Bolsas* e *Canais Ativos*.
- Busca por nome, SIAPE ou unidade, com filtros por centro, unidade, regime e mínimo de estrelas.
- **Dossiê Completo de Carreira Docente (estilo `ranking.org.br`):**
  - Gráfico **Radar SVG** (Docente vs. Média do seu Centro);
  - Gráfico **Linha do Tempo Semestral** (`2013–2026`);
  - Até 30 registros recentes de projetos e bolsas, com links para os canais identificados.
- **Extras Analíticos:** *Ranking Agregado por Centros* e *Comparador Lado-a-Lado de até 4 Docentes*.

---

## Slide 13 — Execução Reprodutível no Google Colab (Mesma Aplicação!)
Três notebooks integrados na pasta `notebooks/`:
1. `01_Pipeline_Medallion_Dados_UFRN.ipynb` — Roda o ETL `Bronze → Silver → Gold` e plota os relatórios da Etapa `(a)`;
2. `02_Banco_Star_Schema_e_Motor_Ranking.ipynb` — Executa o Score (`Etapa b`), popula o banco Star Schema e roda consultas SQL (`Etapa d`);
3. `03_Aplicacao_Web_Ranking_Colab.ipynb` — Sobe o servidor `backend/` dentro da VM do Colab e abre **a exata mesma aplicação Web** via proxy oficial do Google Colab (`serve_kernel_port_as_window` e `serve_kernel_port_as_iframe`).

---

## Slide 14 — Verificação e roteiro da demo
- Registre o resultado da suíte no mesmo ciclo que será apresentado. Confirme os manifestos, abra o banco SQLite usado na demo e confira a versão na aba Metodologia.
- Use a análise de sensibilidade para mostrar quanto as posições e as faixas mudam com diferentes pesos. A análise também verifica a estabilidade da nota geral na ausência dos dados de canais. [Manual de indicadores compostos da OCDE e do JRC](https://doi.org/10.1787/9789264043466-en)
- **Roteiro de 4 Minutos para a Demonstração ao Vivo:**
  1. Mostrar o ranking geral e informar quantos dos docentes da base entraram na classificação.
  2. Alternar entre as dimensões (*Pesquisa & Bolsas IC*, *Extensão*, *Canais Ativos*) e filtrar por um Centro (ex.: `IMD`, `CCET` ou `CT`);
  3. Clicar em um docente para abrir o **Dossiê Completo de Carreira** (mostrar Radar, série histórica, bolsas/projetos abertos e abrir o Lattes/GitHub/YouTube dele);
  4. Comparar dois docentes e abrir a metodologia pública. Justificar o peso de cada dimensão, os cortes de estrelas e as limitações da base.
