# Football Data-Driven App

## Sobre o projeto

Projeto desenvolvido para o Assessment (AT) da disciplina Desenvolvimento de Data-Driven Apps com Python do Instituto Infnet.

**Autora:** Amanda Amazonas Mesquita

**Professor:** Tiago Xavier

## Objetivo

Desenvolver uma aplicação de análise de partidas de futebol utilizando dados da StatsBomb, processamento estatístico com Pandas e modelos de linguagem de grande escala (LLMs).

O projeto contempla duas abordagens independentes:

- FastAPI com integração a LLM.
- Streamlit com LangChain, agente ReAct e ferramentas personalizadas.

## Fonte dos dados

StatsBomb Open Data, acessada por meio da biblioteca StatsBombPy.

https://github.com/statsbomb/open-data

## Ambiente de desenvolvimento

- Python 3.12.13
- Visual Studio Code
- Git e GitHub
- Ambiente virtual gerenciado com uv

## Configuração inicial

```bash
uv venv --python 3.12
uv pip install -r requirements.txt
```

## Teste inicial da integração

```bash
python -m app.dados
```

A partida utilizada para validação inicial foi Argentina x França, final da Copa do Mundo de 2022 (ID: 3869685).

A consulta retornou 4.407 registros de eventos e 94 colunas.

## Status do desenvolvimento

Projeto em desenvolvimento incremental.