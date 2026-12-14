
# Copa em Dados

## Identificação

**Instituição:** Instituto Infnet  
**Disciplina:** Desenvolvimento de Data-Driven Apps com Python  
**Professor:** Tiago Xavier  
**Aluna:** Amanda Amazonas Mesquita  
**Avaliação:** Assessment (AT) DR3  

## 1. Apresentação do projeto

Copa em Dados é uma aplicação de análise de partidas de futebol que integra dados esportivos, processamento estatístico e inteligência artificial, tendo a Copa do Mundo de 2022 como recorte temático.

O projeto foi desenvolvido a partir de duas abordagens independentes:

- FastAPI com integração a um modelo de linguagem (LLM).
- Streamlit com LangChain, agente ReAct e ferramentas personalizadas.

As duas aplicações compartilham as funções de recuperação, processamento e análise dos dados.

## 2. Objetivos

- Recuperar dados de partidas por meio da StatsBombPy.
- Identificar os principais acontecimentos de uma partida.
- Produzir perfis estatísticos individuais.
- Gerar resumos e narrações personalizadas utilizando um LLM.
- Comparar o desempenho de jogadores.
- Permitir consultas em linguagem natural por meio de um agente ReAct.
- Apresentar informações esportivas em uma interface interativa.

## 3. Tecnologias utilizadas

| Tecnologia | Finalidade |
|---|---|
| Python 3.12.13 | Linguagem de programação |
| StatsBombPy | Recuperação dos dados esportivos |
| Pandas | Processamento e análise dos dados |
| FastAPI | Desenvolvimento da API REST |
| Pydantic | Validação das entradas e saídas |
| Streamlit | Desenvolvimento da interface |
| Plotly | Visualizações gráficas |
| LangChain | Chains, ferramentas e agente ReAct |
| Groq | Integração com o modelo de linguagem |
| GPT-OSS 20B | Sumarização, narração e respostas |
| Python-dotenv | Gerenciamento de variáveis de ambiente |
| uv | Gerenciamento do ambiente virtual |
| Git e GitHub | Controle de versões |

## 4. Fonte dos dados

Os dados são provenientes da StatsBomb Open Data, acessados por meio da biblioteca StatsBombPy.

https://github.com/statsbomb/open-data

A aplicação disponibiliza um seletor de partidas da Copa do Mundo de 2022 e permite consultar outros jogos disponíveis mediante seus identificadores.

A partida utilizada como principal referência para os testes foi a final da Copa do Mundo de 2022 entre Argentina e França, realizada em 18 de dezembro de 2022.

Identificador StatsBomb: 3869685.

## 5. Estrutura do projeto

```text
Amanda_AmazonasMesquita_DR3_AT/
    app/
        __init__.py
        dados.py
        estatisticas.py
        llm.py
        schemas.py
        api.py
        interface.py
        agente.py
    .env.example
    .gitignore
    requirements.txt
    README.md
```

| Arquivo | Responsabilidade |
|---|---|
| dados.py | Recuperação dos eventos das partidas |
| estatisticas.py | Extração de eventos e cálculo de indicadores |
| llm.py | Configuração do LLM, sumarização e narração |
| schemas.py | Modelos de validação Pydantic |
| api.py | Endpoints da FastAPI |
| interface.py | Interface interativa em Streamlit |
| agente.py | Agente ReAct e ferramentas de consulta |

## 6. Configuração do ambiente

Clone o repositório:

```bash
git clone https://github.com/amandamesquita-infnet/Amanda_AmazonasMesquita_DR3_AT.git
cd Amanda_AmazonasMesquita_DR3_AT
```

Crie o ambiente virtual utilizando uv:

```bash
uv python install 3.12
uv venv --python 3.12
uv pip install -r requirements.txt
```

Ative o ambiente virtual no Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Crie um arquivo .env na raiz do projeto, utilizando o arquivo .env.example como referência:

```text
GROQ_API_KEY=sua_chave_aqui
```

A chave pode ser obtida em:

https://console.groq.com/

O arquivo .env não deve ser publicado no GitHub. Sua inclusão no repositório é impedida pelas regras do .gitignore.

## 7. Execução da FastAPI

Execute:

```bash
python -m uvicorn app.api:app --reload
```

Acesse a documentação interativa:

http://127.0.0.1:8000/docs

### Endpoints disponíveis

| Método | Endpoint | Funcionalidade |
|---|---|---|
| GET | / | Verificação do servidor |
| GET | /match_summary | Sumarização da partida |
| GET | /player_profile | Perfil individual |
| GET | /match_narration | Narração personalizada |

### Exemplo de perfil individual

Entrada:

```text
/player_profile?match_id=3869685&player_id=2995
```

Saída:

```json
{
  "match_id": 3869685,
  "player_id": 2995,
  "jogador": "Ángel Fabián Di María Hernández",
  "equipe": "Argentina",
  "minutos_jogados": 63.9,
  "passes": 29,
  "passes_completos": 25,
  "precisao_passes": 86.2,
  "finalizacoes": 2,
  "gols": 1,
  "assistencias": 0,
  "desarmes": 0,
  "desarmes_bem_sucedidos": 0
}
```

### Exemplo de sumarização

Entrada:

```text
/match_summary?match_id=3869685
```

A API retorna um objeto JSON contendo o identificador da partida e o resumo textual gerado pelo LLM.

### Exemplo de narração personalizada

Entrada:

```text
/match_narration?match_id=3869685&estilo=humoristico
```

Estilos disponíveis:

- formal
- humoristico
- tecnico

### Validação das entradas

Os modelos Pydantic validam os identificadores e os estilos de narração.

Durante os testes, a consulta com match_id igual a -1 foi rejeitada pela validação da API.

## 8. Execução do Streamlit

Execute:

```bash
python -m streamlit run app/interface.py
```

Acesse:

http://localhost:8501

A interface funciona independentemente da FastAPI.

### Funcionalidades

- Seleção de partidas da Copa do Mundo de 2022.
- Consulta manual por identificador.
- Exibição do placar e dos indicadores gerais.
- Filtragem de acontecimentos por categoria e equipe.
- Consulta ao perfil estatístico dos jogadores.
- Visualizações gráficas dos indicadores.
- Comparação entre dois jogadores.
- Sumarização automática.
- Narração formal, humorística e técnica.
- Assistente de análise com agente ReAct.

## 9. Metodologia

### Processamento estatístico

Os indicadores são calculados diretamente em Python e Pandas, sem delegar os cálculos ao modelo de linguagem.

As estatísticas individuais incluem o tempo regulamentar e a prorrogação, excluindo as cobranças da disputa de pênaltis.

Os minutos jogados são calculados a partir dos intervalos de participação registrados nas escalações e dos eventos de substituição, considerando o tempo nominal, sem acréscimos.

Os desarmes são identificados pelos eventos do tipo Duel classificados como Tackle.

### Sumarização com LLM

Foi utilizada a técnica Stuff, apresentada durante a disciplina.

Os acontecimentos relevantes são selecionados e organizados em um contexto textual enviado ao modelo em uma única chamada.

O placar e sua evolução são calculados previamente em Python. As assistências são relacionadas às respectivas finalizações por meio dos identificadores presentes na base.

### Narração personalizada

A narração utiliza instruções específicas de acordo com o estilo selecionado pelo usuário.

O estilo formal prioriza objetividade. O humorístico utiliza linguagem descontraída e recursos figurativos. O técnico enfatiza a evolução do placar e os acontecimentos esportivos.

### Agente ReAct

O agente foi desenvolvido com a função create_agent do LangChain e ferramentas personalizadas definidas com o decorador @tool.

| Ferramenta | Responsabilidade |
|---|---|
| consultar_eventos | Recuperar acontecimentos específicos |
| classificar_jogadores | Identificar destaques por indicador e período |
| comparar_jogadores | Comparar estatísticas individuais |

O agente seleciona as ferramentas conforme a pergunta recebida, consulta os resultados e produz uma resposta em linguagem natural.

A interface permite visualizar quais ferramentas foram utilizadas.

## 10. Resultados dos testes

A consulta inicial à partida Argentina x França retornou:

| Indicador | Resultado |
|---|---:|
| Eventos registrados | 4407 |
| Colunas da base | 94 |
| Jogadores participantes | 35 |
| Passes | 1263 |
| Finalizações sem disputa de pênaltis | 30 |
| Gols da partida | 6 |

O resultado do tempo regulamentar foi 2 a 2. Após a prorrogação, o placar foi 3 a 3, com vitória argentina por 4 a 2 na disputa de pênaltis.

### Testes do agente ReAct

**Pergunta:** Quem deu mais passes na partida?

**Resposta:** Enzo Fernández, com 94 passes.

**Pergunta:** Qual jogador teve mais finalizações no primeiro tempo?

**Resposta:** Alexis Mac Allister e Ángel Di María, com duas finalizações cada.

Os resultados dessas perguntas foram conferidos diretamente com os dados processados em Pandas.

### Comparação entre jogadores

| Indicador | Messi | Mbappé |
|---|---:|---:|
| Minutos jogados | 120 | 120 |
| Passes | 60 | 27 |
| Passes completos | 49 | 19 |
| Precisão dos passes | 81,7% | 70,4% |
| Finalizações | 5 | 6 |
| Gols | 2 | 3 |
| Desarmes | 2 | 0 |

Também foram realizados testes de consulta aos cartões amarelos e de utilização das ferramentas do agente.

## 11. Limitações

- A disponibilidade das partidas depende da base StatsBomb Open Data.
- A geração textual depende da disponibilidade da API Groq.
- Os textos produzidos pelo LLM podem apresentar imprecisões, mesmo quando fundamentados em dados estruturados.
- Os minutos jogados não incluem os acréscimos.
- A ferramenta de consulta de eventos informa a quantidade total e apresenta até 25 registros por consulta.
- O agente responde a perguntas independentes, sem memória conversacional persistente.
- Os testes detalhados apresentados neste documento concentram-se na final da Copa do Mundo de 2022.

## 12. Considerações finais

O projeto integra processamento de dados esportivos, desenvolvimento de APIs, visualização de informações e inteligência artificial generativa.

A separação entre os cálculos estatísticos e a geração textual permite utilizar os modelos de linguagem como instrumentos de comunicação e exploração dos dados, preservando a responsabilidade do código Python pela produção dos indicadores.

O desenvolvimento foi realizado de maneira incremental, com registro das etapas por meio de commits no GitHub.

## 13. Referências

- StatsBomb Open Data: https://github.com/statsbomb/open-data
- StatsBombPy: https://github.com/statsbomb/statsbombpy
- FastAPI: https://fastapi.tiangolo.com/
- Streamlit: https://docs.streamlit.io/
- LangChain: https://docs.langchain.com/
- Groq: https://console.groq.com/docs
- Materiais didáticos e aulas da disciplina Desenvolvimento de Data-Driven Apps com Python, Instituto Infnet, professor Tiago Xavier, 2026.
