# ADR-001 — Escolha de Arquitetura de Dados e de Sistema para o Ranking dos Docentes UFRN

- **Status:** Aprovado e Auditado (Fase 0 — Fundação Arquitetural)
- **Contexto:** Construção do **Ranking dos Docentes da UFRN** inspirado no *Ranking dos Políticos* (`ranking.org.br`) e na agilidade do *Circular UFRN* (`circular-ufrn.netlify.app/home/rating`), utilizando toda a série histórica do portal `https://dados.ufrn.br/` (Pessoas/Avaliação Docente cruzada com Pesquisa, Ensino, Extensão e canais de comunicação ativos) para ranquear e analisar toda a carreira do docente na universidade, respeitando o sigilo metodológico durante o desenvolvimento.

---

## 1. Diretriz de Escopo do Produto: Expandir o Ranking sem Desviar dele

- **O que o sistema NÃO faz:** Não é um mural de inscrição em bolsas nem um sistema transacional de matrícula/seleção — esse papel operacional já pertence ao **SIGAA**.
- **O que o sistema FAZ:** É estritamente um **Ranking Analítico de Carreira Docente**. Enquanto o *Circular UFRN* olha apenas para `nome + nota isolada de turma`, nosso Ranking valida a qualidade das aulas do professor cruzando **toda a trajetória dele na UFRN**: quantos projetos ele abriu e coordenou, quantas bolsas gerou para alunos (Monitoria/Ensino, Iniciação Científica/Pesquisa e Extensão), quantas orientações conduziu e quais canais ativos (GitHub, YouTube, LinkedIn, etc.) mantém. **Quanto mais consistente e produtiva a carreira acadêmica que sustenta suas aulas, mais alto o docente se posiciona no Ranking.**

---

## 2. Análise de Alternativas: Arquitetura de Dados

As bases do `dados.ufrn.br` (CKAN) abrangem anos de séries históricas separadas em múltiplos CSVs por semestre/ano, com chaves variadas (`id_servidor`, `id_docente`, `id_coordenador`, `siape`).

| Arquitetura Avaliada | Prós | Contras | Veredito |
| :--- | :--- | :--- | :---: |
| **1. Ingestão Direta (CSV → Tabela Única da App)** | Rápida no primeiro dia | Mistura dado bruto com regra de cálculo; impede auditoria histórica da carreira; não entrega a **Base Curada Final para relatórios** exigida na Etapa `(a)`. | Rejeitada |
| **2. Big Data Distribuído (Spark + Airflow + Cluster)** | Escala massiva | Custo e complexidade desnecessários para o porte da UFRN (~2.500 docentes ativos e histórico completo na casa de centenas de milhares de registros). | Rejeitada |
| **3. Arquitetura Medallion (Bronze → Silver → Gold) + Star Schema (Escolhida)** | Rastreabilidade ponta a ponta em Python (`Polars`), consolida toda a carreira histórica do docente na **Base Curada Final (`Gold`)** para relatórios e abastece o **Star Schema** no PostgreSQL para consultas rápidas do Ranking. | Exige contratos claros entre as camadas. | **Adotada** |

---

## 3. Análise de Alternativas: Arquitetura de Software / Aplicação

| Arquitetura Avaliada | Prós | Contras | Veredito |
| :--- | :--- | :--- | :---: |
| **1. SPA Estática com JSON no Navegador (modelo Circular UFRN)** | Hospedagem simples | Trava ao processar toda a série histórica da carreira (projetos, bolsas e turmas de todos os anos) no celular; **expõe a fórmula de pontuação no JS do cliente durante o desenvolvimento**, ferindo a regra do professor. | Rejeitada |
| **2. Microsserviços Distribuídos** | Isolamento fino | Sobrecarga operacional desproporcional para equipe acadêmica. | Rejeitada |
| **3. Monólito Modular em Dois Planos: Batch Data Plane + API/PWA Serving Plane (Escolhida)** | Separa a mineração histórica pesada (Python) da consulta rápida do Ranking (Web/Mobile PWA); blinda a fórmula no backend em desenvolvimento e publica a metodologia aberta na entrega final (`Etapa d`). | Requer controle de versão de ciclo (`dim_ciclo_ranking`). | **Adotada** |
