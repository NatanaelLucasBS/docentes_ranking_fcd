# Roteiro da apresentação — Ranking dos Docentes UFRN

## Formato e tempo

- **Até 10 slides**, contando a capa.
- **Demonstração ao vivo fora dos slides:** cerca de 3 minutos, dentro do limite total de 15 minutos.
- Sugestão: 9 minutos para os slides, 3 para a demonstração e 3 para perguntas e transições.
- Evite parágrafos e tabelas cheias. Use um diagrama do pipeline, uma figura do modelo e capturas reais da aplicação.

## Divisão entre integrantes

| Integrante | Parte | Conteúdo |
| --- | --- | --- |
| **Pedro Davi** | Slides 1 a 3 | Abertura, objetivo, referências e dimensões do ranking. |
| **Natanael Lucas** | Slides 4 a 6 | Preparação dos dados, base curada, resultados e metodologia do score. |
| **Cleiton Mizael** | Slides 7 a 10 e demonstração | Banco de dados, sistema, limites, conclusão e montagem dos slides. |

Pedro envia a Cleiton o diagrama do pipeline e as fontes. Natanael envia os resultados do ciclo e a metodologia aprovada pelo grupo. Cleiton monta os slides e ensaia a demonstração com todos.

Antes de apresentar, o grupo deve validar a fórmula, os pesos e as faixas; publicar a metodologia escolhida; conferir o banco SQLite no notebook da apresentação; e testar a aba Metodologia com `METHODOLOGY_VISIBILITY=public`. Os arquivos de metodologia em `config/methodology.private.yaml` e `docs/private/` são insumos internos do grupo durante o desenvolvimento.

---

## Slide 1 — Capa

- **Título:** Ranking dos Docentes UFRN
- **Subtítulo:** Carreira acadêmica a partir de dados abertos
- Universidade Federal do Rio Grande do Norte (UFRN)
- TADS - Tecnólogo de Análise e Desenvolvimento de Sistemas (EAJ)
- Disciplina: FUNDAMENTOS E TÉCNICAS EM CIÊNCIA DE DADOS
- Professor: JOSENALDE BARBOSA DE OLIVEIRA
- Integrantes: Pedro Davi, Natanael Lucas e Cleiton Mizael
- Ciclo analisado: confirmar com a base usada na apresentação.

**Fala — Pedro:** apresentar o grupo e o tema.

## Slide 2 — Objetivo e referências

- Reunir dados públicos para consultar indicadores da carreira docente da UFRN.
- O Ranking dos Políticos inspirou a publicação de critérios e pontuação: [metodologia](https://ranking.org.br/en/criteria-and-methodology).
- O Circular UFRN inspirou a busca por docente, componente e unidade: [avaliação institucional](https://circular-ufrn.netlify.app/home/rating).
- O projeto tem critérios próprios; não reproduz os rankings de referência.

**Fala — Pedro:** explicar em poucas frases o problema e a proposta.

## Slide 3 — Fontes e dimensões

- Bases abertas da UFRN: pessoas, avaliação docente, ensino, pesquisa e extensão.
- Complementos: canais públicos identificados, como SIGAA, GitHub e OpenAlex.
- Dimensões da consulta: avaliação, ensino, pesquisa, extensão e canais.
- Informe o período analisado e a cobertura real da coleta.

**Fala — Pedro:** mostrar de onde vêm os dados e o que o sistema permite consultar.

## Slide 4 — Preparação e integração dos dados

Use um diagrama simples: **fontes → Bronze → Silver → Gold → relatórios e ranking**.

- Bronze preserva os arquivos de origem; Silver limpa e integra registros; Gold reúne a base curada.
- As fontes usam identificadores diferentes. O pareamento por nome tem incerteza e deve ser informado.
- Mostre apenas os volumes confirmados no manifesto da execução apresentada.

**Fala — Natanael:** descrever a preparação e um desafio real de integração.

## Slide 5 — Base curada e resultados

- Apresente a quantidade de docentes na base e quantos são elegíveis ao ranking.
- Mostre um relatório ou gráfico real, com período, unidade de análise e fonte.
- Explique que diferenças observadas são descritivas e não provam, sozinhas, qualidade docente.

**Fala — Natanael:** apresentar um achado relevante sem sobrecarregar o slide.

## Slide 6 — Score e estrelas

- Apresente a fórmula e a justificativa dos pesos definidos pelo grupo.
- Explique a escala de 0 a 100 e como as faixas viram uma a cinco estrelas.
- Declare limitações: cobertura desigual, dados ausentes, diferenças de contexto e incerteza de identificação.
- Deixe a metodologia completa acessível no sistema durante a apresentação.

**Fala — Natanael:** explicar como interpretar a pontuação e evitar tratá-la como medida absoluta de qualidade.

## Slide 7 — Modelagem, banco de dados e JOINs

- **Banco:** SQLite local (`ranking_docentes_ufrn.db`) modelado em **Star Schema (Esquema Estrela)**.
- **JOINs principais:** todas as tabelas fato (avaliações, turmas, projetos, bolsas, orientações) e `dim_canais_comunicacao` conectam-se à dimensão central `dim_docentes` pela chave **`id_servidor`**, além do vínculo de unidades por **`sigla_centro`**.
- **Camada de consumo:** a view `vw_ranking_carreira_docente` consolida os JOINs por docente e ciclo para alimentar a API.

```mermaid
flowchart LR
    D["dim_docentes (id_servidor, sigla_centro)"]
    C["dim_canais_comunicacao (id_servidor)"]
    F1["fato_avaliacoes (id_servidor)"]
    F2["fato_projetos_pesquisa_extensao (id_servidor)"]
    F3["fato_ensino_orientacoes (id_servidor)"]
    V["vw_ranking_carreira_docente"]

    D ---|JOIN id_servidor| C
    D ---|JOIN id_servidor| F1
    D ---|JOIN id_servidor| F2
    D ---|JOIN id_servidor| F3
    D --> V
```

**Fala — Cleiton:** apresentar a modelagem em estrela, o papel do SQLite e como os JOINs por `id_servidor` unificam o histórico do docente.

## Slide 8 — Sistema desenvolvido e comunicação

- **Comunicação:** **Frontend (HTML/JS/PWA)** ↔ **API REST (Python HTTP Server)** ↔ **SQLite** (leitura via views e queries parametrizadas).
- **Fluxo:** a interface envia requisições JSON para os endpoints da API (ranking, filtros, dossiê, comparação e metodologia com governança `METHODOLOGY_VISIBILITY=public`), que consulta o SQLite e retorna os dados em tempo real.
- Use uma captura da interface real (ou o link em produção no Render).

```mermaid
flowchart LR
    U["Navegador / PWA (frontend/public)"] <-->|"HTTP / JSON (API REST)"| B["Backend Python (backend/run_server.py)"]
    B <-->|"SQL (Star Schema / Views)"| DB["SQLite (ranking_docentes_ufrn.db)"]
```

**Fala — Cleiton:** explicar a comunicação entre frontend, API Python e SQLite, dando contexto para a demonstração ao vivo.

## Demonstração ao vivo — fora dos slides (cerca de 3 minutos)

1. Mostrar o ranking geral e um filtro por dimensão ou unidade.
2. Abrir o dossiê de um docente e apontar os indicadores disponíveis.
3. Abrir a metodologia publicada e explicar brevemente como ler a pontuação.

Deixe o sistema aberto e o servidor iniciado no notebook antes de começar. Se houver falha de rede ou do servidor, use as capturas do slide 8.

## Slide 9 — Limites e próximos passos

- Informe o recorte temporal e a data da coleta.
- Discuta cobertura e qualidade dos dados e limites dos vínculos entre canais e docentes.
- Próximos passos possíveis: revisar os critérios com o grupo, ampliar validação e atualizar as bases.

**Fala — Cleiton:** deixar claros os limites do protótipo e o que ainda pode melhorar.

## Slide 10 — Conclusão e fontes

- Retome o que foi entregue: base curada, metodologia, modelo de dados e sistema consultável.
- Reforce que o score organiza indicadores disponíveis e não substitui avaliação contextualizada.
- Liste dados.ufrn.br, Ranking dos Políticos e Circular UFRN como fontes e referências.
- Agradeça e abra para perguntas.

**Fala — Cleiton:** encerrar e conduzir as perguntas.

## Ensaio final

- Cronometrar a apresentação completa: no máximo 15 minutos, incluindo a demonstração.
- Conferir que ciclo, quantidades, gráficos, fórmula e faixas correspondem à mesma execução.
- Confirmar que o notebook tem o SQLite e a configuração final da metodologia.
- Dividir as transições entre os integrantes e deixar as capturas de tela prontas como contingência.
