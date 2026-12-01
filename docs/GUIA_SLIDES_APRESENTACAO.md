# Guia Completo de Conteúdo para os Slides — Ranking dos Docentes UFRN

> **Como usar este documento:** Estrutura pronta em **14 slides** (com títulos, tópicos objetivos de tela, números reais auditados da UFRN, diagramas e fala sugerida dos apresentadores) cobrindo integralmente as etapas **(a)**, **(b)**, **(c)** e **(d)** exigidas pelo professor.
>
> **Nota de Sigilo (`RN01`):** Como este arquivo está no GitHub durante o desenvolvimento, os valores numéricos exatos dos pesos privados estão indicados como variáveis configuráveis (`config/methodology.private.yaml`), evitando expor a fórmula para outros grupos antes da banca. Na véspera da apresentação, consulte `docs/private/GUIA_SLIDES_COM_PESOS_PRIVADOS.md` (ou ative `METHODOLOGY_VISIBILITY=public`) para exibir a tabela numérica exata no Slide 9 e Slide 10.

---

## Slide 1 — Capa
- **Título:** Ranking dos Docentes UFRN
- **Subtítulo:** Análise Multidimensional da Carreira Acadêmica a partir de Dados Abertos (`dados.ufrn.br`) e Canais Ativos
- **Rodapé:** Disciplina de Fundamentos de Ciência de Dados • Equipe • Ciclo `2026.2`

---

## Slide 2 — Motivação & Referências de Inspiração
- **Inspiração 1 — Ranking dos Políticos (`ranking.org.br`, desde 2011):**
  - Pontuação acumulada objetiva ao longo da atuação;
  - Classificação visual imediata em **Estrelas (`1★` a `5★`)**;
  - **Dossiê Auditável**: o cidadão vê exatamente cada registro público que gerou a nota.
- **Inspiração 2 — Circular UFRN (`circular-ufrn.netlify.app/home/rating`) & A Lacuna Atual:**
  - Acerta na rapidez e simplicidade mobile, mas resume toda a carreira de um professor universitário a **apenas nome + nota média de turma**.
- **Fala do apresentador:** *"Nossa proposta não foge de um Ranking — nós não tentamos recriar o SIGAA para inscrição em bolsas. Nós expandimos o próprio Ranking para medir toda a carreira do docente na UFRN."*

---

## Slide 3 — Nossa Tese de Diferenciação no Ranking
- **Princípio Central:** *A aula de excelência é validada na prática pela carreira acadêmica que o professor constrói na universidade.*
- **O que faz um docente subir acima dos demais no nosso Ranking:**
  1. **Avaliação Histórica em Sala:** consistência de atuação didática e postura profissional perante centenas de alunos;
  2. **Projetos Coordenados na Carreira:** projetos de Ensino/Monitoria, Pesquisa Científica, Grupos de Pesquisa e Extensão;
  3. **Bolsas Abertas para Alunos:** total histórico e intensidade anual de bolsas remuneradas e vagas geradas (Monitoria, Iniciação Científica PIBIC/PIBITI e Extensão PROEX);
  4. **Orientações Formadas:** IC, TCC, Especialização, Mestrado e Doutorado;
  5. **Canais Públicos Ativos:** presença verificada fora da sala (`SIGAA Público`, `Lattes`, `ORCID`, `OpenAlex`, `YouTube`, `GitHub`, `LinkedIn`, `Scholar`).

---

## Slide 4 — Arquitetura Ponta a Ponta (Enxuta & Reprodutível)
- **Arquitetura de Dados:** **Medallion (`Bronze → Silver → Gold`)** + **Esquema Estrela (`Star Schema`)**.
- **Decisão de Engenharia Limpa (Zero Overengineering):**
  - Banco relacional **SQLite 3 nativo** (`ranking_docentes_ufrn.db`, `20,82 MB`) sem exigir Docker ou servidor pesado externo;
  - **Mesma aplicação Web/PWA** roda localmente (`localhost:8000`) e **dentro do Google Colab**!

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
   - **Solução:** Ponte determinística em 3 níveis (`projetos-de-ensino`, cruzamento exato por `id_turma` e nome completo único), alcançando **95,35% de vínculo exato** ao `id_servidor` oficial e mapeando **98,3%** dos docentes aos **18 Centros/Escolas da UFRN**.
2. **Unificação de Duplo Vínculo Funcional:**
   - `2.865` vínculos em `docentes.csv` consolidados em **2.860 docentes únicos** (5 professores possuíam duas matrículas SIAPE na mesma raiz de 6 dígitos).
3. **Limpeza Rigorosa de Ruído:**
   - Removidas **4.095 propostas canceladas/reprovadas/removidas** da Extensão e tratados *outliers* de digitação em bolsas.

---

## Slide 7 — Etapa (a): Canais Ativos, Base Curada `Gold` e Relatórios
- **Enriquecimento Multi-Fonte (`Bronze → Silver`):**
  - Verificados os **2.860 portais públicos do SIGAA**, **9.000 autores UFRN na OpenAlex** e perfis **GitHub**.
  - **10.476 canais ativos validados** em 10 plataformas: `SIGAA` (`2.851`), `OPENALEX` (`1.919`), `LATTES` (`1.909`), `ORCID` (`1.715`), `PORTAL_ACADEMICO` (`1.259`), `YOUTUBE` (`729`), `GITHUB` (`40`), `RESEARCHGATE` (`21`), `SCHOLAR` (`20`) e `LINKEDIN` (`13`).
- **Base Curada Final (`gold_base_curada_docentes.csv`):**
  - `2.860` docentes × `67` variáveis auditadas (`2.669` elegíveis ao Ranking Principal; `36.187` projetos abertos; `46.166` bolsas remuneradas geradas; `218.234` orientações).

---

## Slide 8 — Evidências Empíricas dos Relatórios da Base Curada
Os relatórios gerados sobre a Base Curada (`data/gold/relatorios/`) provaram dois fenômenos reais da UFRN que guiaram nossa fórmula na Etapa `(b)`:
1. **Assimetria Contratual de Regime (`DE` vs `40H` vs `20H`):**
   - Docentes `DE` (`2.169`) abrem em média **9,25 bolsas de IC** na carreira, contra **1,14** em `40H` (`363`) e **0,09** em `20H` (`328`, que têm média `9,43` em sala!). Cobrar pesquisa igual de `20H` e `DE` seria estatisticamente injusto.
2. **Diferença Estrutural de Notas entre Centros Acadêmicos:**
   - Centros de cálculo/base exata têm médias históricas menores (`ECT = 8,68`; `CCET = 8,73`) do que unidades clínicas (`CCS = 9,50`; `EMCM = 9,75`).

---

## Slide 9 — Etapa (b): Metodologia Matemática do Score (`0` a `100`)
Nossa metodologia resolve 4 problemas clássicos de rankings universitários:
1. **Suavização de Amostras Pequenas (Encolhimento Empírico):** impede que 1 turma de 3 alunos com nota 10 supere um docente avaliado por 500 alunos com nota 9,8.
2. **Ancoragem pelo Centro Acadêmico:** combina desempenho absoluto com o percentil dentro do próprio Centro, permitindo que professores de `ECT`/`CCET` disputem o topo em igualdade com `CCS`/`CCHLA`.
3. **Equilíbrio Veteranos vs. Jovens Docentes:** nos pilares de Projetos e Bolsas, combina **volume acumulado na carreira (`log1p`)** + **intensidade anualizada por anos de UFRN**.
4. **Pesos Adaptativos por Regime (`DE`, `40H`, `20H`) + Bônus de Consistência na Tríade** (*Ensino + Pesquisa + Extensão*).
   - *(Inserir na apresentação final a tabela de pesos exatos de `config/methodology.private.yaml`)*.

---

## Slide 10 — Etapa (b): Sistema de Estrelas (`1★–5★`), Faixas e Selos
- **Categorias Qualitativas e Estrelas:** de `1.0 ★` (*Atividade Inicial/Restrita*) até `5.0 ★` (*Excelência de Carreira*), com precisão de meia-estrela (`1.0, 1.5, ..., 5.0`).
- **Selos Automáticos de Carreira:**
  - *Excelência em Sala* • *Líder Pesquisa & IC* • *Destaque Monitoria & Orientação* • *Impacto Extensão & Bolsas* • *Canais Abertos Ativos* • *Tríade Completa*.
- **Validação Empírica nos `2.669` Docentes Ranqueados:**
  - Curva normal equilibrada (sem empates em 100), com diversidade real de Centros (`CCS`, `CCSA`, `ECT`, `CT`, `CB`, `CCHLA`, `CERES`) e de regimes no Top 15 da UFRN!

---

## Slide 11 — Etapa (d): Modelagem do Banco de Dados Final (Esquema Estrela)
Banco físico relacional `ranking_docentes_ufrn.db` (`20,82 MB`, `9` tabelas + `1` View):
- **Dimensões:** `dim_unidade` (`2.196`), `dim_docente` (`2.860`), `dim_canal_comunicacao` (`10.476`), `dim_ciclo_ranking` (`1`).
- **Fatos Históricos de Carreira:** `fato_avaliacao_semestre` (`42.440`), `fato_ensino_semestre` (`59.131`), `fato_projeto_bolsa_carreira` (`36.452`), `fato_orientacao_carreira` (`50.066`).
- **Fato Curado do Ranking & View:** `fato_score_ranking` (`2.669` com 6 índices dimensionais) + `vw_ranking_carreira_docente`.

---

## Slide 12 — Etapa (c): Sistema Web / Mobile PWA Funcionando
- **Consultas Gerais & por Dimensão (1 clique):** *Ranking Geral*, *Avaliação em Sala*, *Pesquisa & Bolsas IC*, *Ensino & Monitoria*, *Extensão & Bolsas* e *Canais Ativos*.
- **Filtros Combinados Instantâneos:** Busca por nome/SIAPE/departamento + Centro + Unidade + Regime + Estrelas mínimas + Pódio Top 3 dinâmico.
- **Dossiê Completo de Carreira Docente (estilo `ranking.org.br`):**
  - Gráfico **Radar SVG** (Docente vs. Média do seu Centro);
  - Gráfico **Linha do Tempo Semestral** (`2013–2026`);
  - Tabela auditável de **todos os projetos e bolsas abertas na carreira** + links clicáveis pros canais verificados.
- **Extras Analíticos:** *Ranking Agregado por Centros* e *Comparador Lado-a-Lado de até 4 Docentes*.

---

## Slide 13 — Execução Reprodutível no Google Colab (Mesma Aplicação!)
Três notebooks integrados na pasta `notebooks/`:
1. `01_Pipeline_Medallion_Dados_UFRN.ipynb` — Roda o ETL `Bronze → Silver → Gold` e plota os relatórios da Etapa `(a)`;
2. `02_Banco_Star_Schema_e_Motor_Ranking.ipynb` — Executa o Score (`Etapa b`), popula o banco Star Schema e roda consultas SQL (`Etapa d`);
3. `03_Aplicacao_Web_Ranking_Colab.ipynb` — Sobe o servidor `backend/` dentro da VM do Colab e abre **a exata mesma aplicação Web** via proxy oficial do Google Colab (`serve_kernel_port_as_window` e `serve_kernel_port_as_iframe`).

---

## Slide 14 — Qualidade de Engenharia (`23/23` Testes) & Roteiro da Demo ao Vivo
- **Confiabilidade:** `23` testes automatizados cobrindo proveniência `SHA-256`, integridade referencial, monotonicidade matemática, compatibilidade SQL, rotas HTTP e sintaxe dos notebooks.
- **Roteiro de 4 Minutos para a Demonstração ao Vivo:**
  1. Mostrar o Ranking Geral e o Pódio Top 3 da UFRN;
  2. Alternar entre as dimensões (*Pesquisa & Bolsas IC*, *Extensão*, *Canais Ativos*) e filtrar por um Centro (ex.: `IMD`, `CCET` ou `CT`);
  3. Clicar em um docente para abrir o **Dossiê Completo de Carreira** (mostrar Radar, série histórica, bolsas/projetos abertos e abrir o Lattes/GitHub/YouTube dele);
  4. Selecionar 2 docentes e abrir o **Comparador de Carreiras** + exibir a aba **Metodologia Pública** aberta (`METHODOLOGY_VISIBILITY=public`).
