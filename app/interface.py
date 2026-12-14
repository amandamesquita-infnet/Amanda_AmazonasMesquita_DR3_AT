
import re
import streamlit as st
import pandas as pd
import plotly.express as px

from html import escape
from statsbombpy import sb
from app.dados import carregar_partida
from app.agente import responder_pergunta

from app.estatisticas import (
    eventos_principais,
    estatisticas_jogadores,
    perfil_jogador
)

from app.llm import gerar_resumo, gerar_narracao


# ==================================================
# 1. CONFIGURAÇÃO E IDENTIDADE VISUAL
# ==================================================

st.set_page_config(
    page_title="Copa em Dados",
    page_icon="⚽",
    layout="wide"
)

st.html("""
<style>

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}

.capa {
    background: #103E30;
    border-radius: 10px;
    padding: 22px 30px;
    margin-bottom: 20px;
}

.capa h1 {
    color: #FFFFFF;
    font-size: 36px;
    font-weight: 700;
    margin: 0;
    padding: 0;
}

.placar {
    background: #103E30;
    color: white;
    border-radius: 10px;
    padding: 24px;
    text-align: center;
    margin-bottom: 16px;
}

.identificacao {
    color: #C4DFCE;
    font-size: 14px;
    margin-bottom: 20px;
}

.linha-placar {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 24px;
}

.equipe {
    color: white;
    font-size: 25px;
    font-weight: 600;
}

.resultado {
    color: white;
    font-size: 48px;
    font-weight: 700;
    white-space: nowrap;
}

.penaltis {
    color: #E3C77B;
    font-size: 15px;
    margin-top: 20px;
}

div[data-testid="stMetric"] {
    border: 1px solid #647D70;
    border-radius: 8px;
    padding: 16px;
}

</style>

<div class="capa">
    <h1>Copa em Dados</h1>
</div>
""")


# ==================================================
# 2. TRADUÇÕES
# ==================================================

SELECOES = {
    "Argentina": "Argentina",
    "France": "França",
    "Brazil": "Brasil",
    "England": "Inglaterra",
    "Germany": "Alemanha",
    "Spain": "Espanha",
    "Portugal": "Portugal",
    "Morocco": "Marrocos",
    "Croatia": "Croácia",
    "Netherlands": "Países Baixos",
    "Belgium": "Bélgica",
    "Switzerland": "Suíça",
    "Denmark": "Dinamarca",
    "Poland": "Polônia",
    "Serbia": "Sérvia",
    "Wales": "País de Gales",
    "Australia": "Austrália",
    "Japan": "Japão",
    "South Korea": "Coreia do Sul",
    "Korea Republic": "Coreia do Sul",
    "Saudi Arabia": "Arábia Saudita",
    "Iran": "Irã",
    "Qatar": "Catar",
    "Senegal": "Senegal",
    "Tunisia": "Tunísia",
    "Cameroon": "Camarões",
    "Ghana": "Gana",
    "United States": "Estados Unidos",
    "USA": "Estados Unidos",
    "Mexico": "México",
    "Canada": "Canadá",
    "Costa Rica": "Costa Rica",
    "Ecuador": "Equador",
    "Uruguay": "Uruguai"
}

PERIODOS = {
    1: "Primeiro tempo",
    2: "Segundo tempo",
    3: "Prorrogação: primeiro tempo",
    4: "Prorrogação: segundo tempo",
    5: "Disputa de pênaltis"
}

DETALHES = {
    "Yellow Card": "Cartão amarelo",
    "Red Card": "Cartão vermelho",
    "Second Yellow": "Segundo cartão amarelo",
    "Goal": "Convertido",
    "Saved": "Defendido",
    "Saved To Post": "Defendido na trave",
    "Saved Off Target": "Defendido",
    "Off T": "Para fora",
    "Post": "Na trave",
    "Blocked": "Bloqueado",
    "Wayward": "Para fora"
}

INDICADORES = {
    "passes": "Passes",
    "passes_completos": "Passes completos",
    "precisao_passes": "Precisão dos passes (%)",
    "finalizacoes": "Finalizações",
    "gols": "Gols",
    "assistencias": "Assistências",
    "desarmes": "Desarmes",
    "desarmes_bem_sucedidos": "Desarmes bem-sucedidos",
    "minutos_jogados": "Minutos jogados"
}


def traduzir_equipe(nome):
    return SELECOES.get(nome, nome)


def traduzir_detalhe(valor):
    if pd.isna(valor):
        return ""

    return DETALHES.get(valor, valor)


def formatar_numero(valor):
    return f"{int(valor):,}".replace(",", ".")


def formatar_texto(texto):

    for original, traducao in SELECOES.items():

        texto = re.sub(
            rf"\b{re.escape(original)}\b",
            traducao,
            texto
        )

    texto = re.sub(
        r"(?<=\d)[\u2010-\u2015-](?=\d)",
        " x ",
        texto
    )

    return texto.replace("—", ", ").replace("–", ", ")


# ==================================================
# 3. CARREGAMENTO DOS DADOS
# ==================================================

@st.cache_data(ttl=3600, max_entries=10)
def carregar_dados(match_id):

    eventos = carregar_partida(match_id)

    if eventos.empty:
        raise ValueError("Partida sem eventos disponíveis.")

    escalacoes = sb.lineups(match_id=match_id)

    principais = eventos_principais(eventos)

    estatisticas = estatisticas_jogadores(
        eventos,
        escalacoes
    )

    return eventos, principais, estatisticas


# ==================================================
# 4. SELEÇÃO DA PARTIDA
# ==================================================

@st.cache_data(ttl=86400)
def listar_partidas_copa():

    partidas = sb.matches(
        competition_id=43,
        season_id=106
    )

    return partidas.sort_values(
        "match_date",
        ascending=False
    ).reset_index(drop=True)


if "partida_atual" not in st.session_state:
    st.session_state["partida_atual"] = 3869685

if "textos" not in st.session_state:
    st.session_state["textos"] = {}


# Recupera as partidas disponíveis da Copa de 2022.

partidas_copa = {}

try:

    lista_partidas = listar_partidas_copa()

    for _, partida in lista_partidas.iterrows():

        identificador = int(partida["match_id"])

        equipe_a = traduzir_equipe(
            partida["home_team"]
        )

        equipe_b = traduzir_equipe(
            partida["away_team"]
        )

        data = pd.to_datetime(
            partida["match_date"]
        ).strftime("%d/%m/%Y")

        partidas_copa[identificador] = (
            f"{equipe_a} x {equipe_b} ({data})"
        )

except Exception as erro:

    print(erro)


# Barra lateral

with st.sidebar:

    st.header("Seleção da partida")

    if partidas_copa:

        modo = st.radio(
            "Forma de seleção",
            [
                "Copa do Mundo de 2022",
                "Consulta por identificador"
            ]
        )

    else:

        st.warning(
            "A lista de partidas está indisponível. "
            "Utilize a consulta por identificador."
        )

        modo = "Consulta por identificador"

    with st.form("selecionar_partida"):

        if modo == "Copa do Mundo de 2022":

            opcoes = list(partidas_copa)

            atual = st.session_state["partida_atual"]

            indice = (
                opcoes.index(atual)
                if atual in opcoes else 0
            )

            match_id = st.selectbox(
                "Partida",
                options=opcoes,
                index=indice,
                format_func=lambda x: partidas_copa[x]
            )

            st.caption(
                f"Identificador: {match_id}"
            )

        else:

            match_id = st.number_input(
                "Identificador da partida",
                min_value=1,
                value=st.session_state["partida_atual"],
                step=1
            )

        carregar = st.form_submit_button(
            "Carregar partida",
            width="stretch"
        )

    if partidas_copa:

        st.caption(
            f"{len(partidas_copa)} partidas disponíveis "
            "da Copa do Mundo de 2022."
        )

    st.markdown(
        "[Fonte dos dados]"
        "(https://github.com/statsbomb/open-data)"
    )

    st.divider()

    st.caption("Amanda Amazonas Mesquita")
    st.caption("Instituto Infnet")
    st.caption("AT DR3")


if carregar:

    st.session_state["partida_atual"] = int(match_id)
    st.session_state["textos"] = {}

match_id = st.session_state["partida_atual"]


try:

    with st.spinner("Carregando partida..."):

        eventos, principais, estatisticas = carregar_dados(
            match_id
        )

except Exception as erro:

    print(erro)

    st.error(
        "Não foi possível carregar a partida. "
        "Confira se os dados estão disponíveis."
    )

    st.stop()


if estatisticas.empty:

    st.warning("Nenhum jogador encontrado.")
    st.stop()





# ==================================================
# 5. PLACAR
# ==================================================

equipes = eventos["team"].dropna().unique().tolist()

placar = {equipe: 0 for equipe in equipes}

for _, linha in principais.iterrows():

    if linha["evento"] == "Gol":

        placar[linha["team"]] += 1

    elif linha["evento"] == "Gol contra":

        for equipe in equipes:

            if equipe != linha["team"]:
                placar[equipe] += 1


if match_id == 3869685:

    identificacao = "Final da Copa do Mundo de 2022 | 18/12/2022"

elif match_id in partidas_copa:

    identificacao = (
        "Copa do Mundo de 2022 | "
        + partidas_copa[match_id]
    )

else:

    identificacao = f"Partida {match_id}"


cobrancas = principais[
    principais["evento"].eq("Disputa de pênaltis")
]

texto_penaltis = ""

if not cobrancas.empty:

    convertidos = cobrancas[
        cobrancas["detalhe"].eq("Goal")
    ]

    resultado_penaltis = " x ".join(
        f"{traduzir_equipe(equipe)} "
        f"{int(convertidos['team'].eq(equipe).sum())}"
        for equipe in equipes
    )

    texto_penaltis = (
        "Disputa de pênaltis: " + resultado_penaltis
    )


if len(equipes) == 2:

    equipe_a, equipe_b = equipes

    st.html(f"""
    <div class="placar">

        <div class="identificacao">
            {escape(identificacao)}
        </div>

        <div class="linha-placar">

            <div class="equipe">
                {escape(traduzir_equipe(equipe_a))}
            </div>

            <div class="resultado">
                {placar[equipe_a]} x {placar[equipe_b]}
            </div>

            <div class="equipe">
                {escape(traduzir_equipe(equipe_b))}
            </div>

        </div>

        <div class="penaltis">
            {escape(texto_penaltis)}
        </div>

    </div>
    """)

else:

    st.write(placar)


# ==================================================
# 6. INDICADORES GERAIS
# ==================================================

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Eventos",
    formatar_numero(len(eventos))
)

c2.metric(
    "Jogadores",
    len(estatisticas)
)

c3.metric(
    "Passes",
    formatar_numero(estatisticas["passes"].sum())
)

c4.metric(
    "Finalizações",
    int(estatisticas["finalizacoes"].sum())
)


# ==================================================
# 7. PREPARAÇÃO DOS DADOS
# ==================================================

estatisticas = estatisticas.copy()

estatisticas["equipe"] = (
    estatisticas["equipe"].map(traduzir_equipe)
)

nomes = {
    int(linha["player_id"]):
    f"{linha['jogador']} ({linha['equipe']})"
    for _, linha in estatisticas.iterrows()
}

ids = sorted(
    nomes,
    key=lambda identificador: nomes[identificador]
)

CORES = [
    "#21634A",
    "#C89B3C",
    "#568DAB"
]

CONFIG_GRAFICOS = {
    "displayModeBar": False,
    "locale": "pt-br"
}


# ==================================================
# 8. NAVEGAÇÃO
# ==================================================

aba_eventos, aba_perfil, aba_comparacao, aba_ia, aba_assistente = st.tabs([
    "Eventos da partida",
    "Perfil dos jogadores",
    "Comparação de desempenho",
    "Resumo e narração",
    "Assistente de análise"
])


# ==================================================
# 9. EVENTOS E FILTROS
# ==================================================

with aba_eventos:

    tipos = principais["evento"].unique().tolist()

    f1, f2 = st.columns(2)

    with f1:

        filtros = st.multiselect(
            "Tipos de eventos",
            options=tipos,
            default=tipos,
            key=f"eventos_{match_id}"
        )

    with f2:

        filtro_equipes = st.multiselect(
            "Equipes",
            options=equipes,
            default=equipes,
            format_func=traduzir_equipe,
            key=f"equipes_{match_id}"
        )

    filtrados = principais[
        principais["evento"].isin(filtros)
        & principais["team"].isin(filtro_equipes)
    ].copy()

    filtrados["team"] = (
        filtrados["team"].map(traduzir_equipe)
    )

    filtrados["period"] = (
        filtrados["period"].map(PERIODOS)
    )

    filtrados["detalhe"] = (
        filtrados["detalhe"].map(traduzir_detalhe)
    )

    st.write(
        f"Eventos encontrados: {len(filtrados)}"
    )

    tabela_eventos = filtrados[
        [
            "period",
            "minute",
            "second",
            "team",
            "player",
            "evento",
            "detalhe"
        ]
    ].rename(columns={
        "period": "Período",
        "minute": "Minuto",
        "second": "Segundo",
        "team": "Equipe",
        "player": "Jogador",
        "evento": "Evento",
        "detalhe": "Detalhe"
    })

    st.dataframe(
        tabela_eventos,
        hide_index=True,
        width="stretch"
    )


# ==================================================
# 10. PERFIL DOS JOGADORES
# ==================================================

with aba_perfil:

    jogador_id = st.selectbox(
        "Selecione um jogador",
        options=ids,
        format_func=lambda x: nomes[x],
        key=f"perfil_{match_id}"
    )

    perfil = perfil_jogador(
        estatisticas,
        jogador_id
    )

    st.subheader(perfil["jogador"])

    st.write(f"Equipe: {perfil['equipe']}")

    p1, p2, p3, p4 = st.columns(4)

    p1.metric("Passes", perfil["passes"])
    p2.metric("Finalizações", perfil["finalizacoes"])
    p3.metric("Gols", perfil["gols"])
    p4.metric("Desarmes", perfil["desarmes"])

    tabela_perfil = pd.DataFrame([
        {
            "Indicador": rotulo,
            "Valor": perfil[campo]
        }
        for campo, rotulo in INDICADORES.items()
    ])

    st.dataframe(
        tabela_perfil,
        hide_index=True,
        width="stretch"
    )

    st.caption(
        "Minutos nominais de participação, "
        "sem contabilizar os acréscimos."
    )

    st.divider()

    st.subheader("Classificação dos jogadores")

    indicador = st.selectbox(
        "Indicador",
        options=list(INDICADORES),
        format_func=lambda x: INDICADORES[x]
    )

    ranking = estatisticas.nlargest(
        10,
        indicador
    )

    grafico = px.bar(
        ranking,
        x=indicador,
        y="jogador",
        color="equipe",
        orientation="h",
        color_discrete_sequence=CORES,
        labels={
            indicador: INDICADORES[indicador],
            "jogador": "Jogador",
            "equipe": "Equipe"
        }
    )

    grafico.update_layout(
        yaxis={"categoryorder": "total ascending"},
        legend_title_text="Equipe"
    )

    st.plotly_chart(
        grafico,
        width="stretch",
        config=CONFIG_GRAFICOS
    )


# ==================================================
# 11. COMPARAÇÃO DE DESEMPENHO
# ==================================================

with aba_comparacao:

    lado1, lado2 = st.columns(2)

    with lado1:

        jogador_a = st.selectbox(
            "Primeiro jogador",
            options=ids,
            format_func=lambda x: nomes[x],
            key=f"comparacao_a_{match_id}"
        )

    with lado2:

        jogador_b = st.selectbox(
            "Segundo jogador",
            options=ids,
            index=min(1, len(ids) - 1),
            format_func=lambda x: nomes[x],
            key=f"comparacao_b_{match_id}"
        )

    if jogador_a == jogador_b:

        st.warning(
            "Selecione dois jogadores diferentes."
        )

    else:

        comparacao = estatisticas[
            estatisticas["player_id"].isin(
                [jogador_a, jogador_b]
            )
        ].copy()

        tabela = comparacao[
            ["jogador", "equipe"] + list(INDICADORES)
        ].rename(columns={
            "jogador": "Jogador",
            "equipe": "Equipe",
            **INDICADORES
        })

        st.dataframe(
            tabela,
            hide_index=True,
            width="stretch"
        )

        metrica = st.selectbox(
            "Indicador para comparação",
            options=list(INDICADORES),
            format_func=lambda x: INDICADORES[x],
            key="metrica_comparacao"
        )

        grafico_comparacao = px.bar(
            comparacao,
            x="jogador",
            y=metrica,
            color="jogador",
            text_auto=True,
            color_discrete_sequence=CORES,
            labels={
                "jogador": "Jogador",
                metrica: INDICADORES[metrica]
            }
        )

        grafico_comparacao.update_layout(
            showlegend=False
        )

        st.plotly_chart(
            grafico_comparacao,
            width="stretch",
            config=CONFIG_GRAFICOS
        )


# ==================================================
# 12. RESUMO E NARRAÇÃO
# ==================================================

with aba_ia:

    st.subheader("Resumo da partida")

    chave_resumo = (match_id, "resumo")

    if st.button("Gerar resumo"):

        try:

            with st.spinner("Gerando resumo..."):

                texto = gerar_resumo(eventos)

                st.session_state["textos"][chave_resumo] = (
                    formatar_texto(texto)
                )

        except Exception as erro:

            print(erro)

            st.error(
                "Não foi possível gerar o resumo."
            )

    if chave_resumo in st.session_state["textos"]:

        with st.container(border=True):

            st.write(
                st.session_state["textos"][chave_resumo]
            )

    st.divider()

    st.subheader("Narração personalizada")

    estilos = {
        "formal": "Formal",
        "humoristico": "Humorístico",
        "tecnico": "Técnico"
    }

    estilo = st.radio(
        "Estilo",
        options=list(estilos),
        format_func=lambda x: estilos[x],
        horizontal=True
    )

    chave_narracao = (match_id, estilo)

    if st.button("Gerar narração"):

        try:

            with st.spinner("Gerando narração..."):

                texto = gerar_narracao(eventos, estilo)

                st.session_state["textos"][chave_narracao] = (
                    formatar_texto(texto)
                )

        except Exception as erro:

            print(erro)

            st.error(
                "Não foi possível gerar a narração."
            )

    if chave_narracao in st.session_state["textos"]:

        with st.container(border=True):

            st.write(
                st.session_state["textos"][chave_narracao]
            )

    st.caption(
        "Textos gerados por inteligência artificial "
        "podem apresentar imprecisões."
    )


# ==================================================
# ASSISTENTE DE ANÁLISE COM REACT
# ==================================================

with aba_assistente:

    st.subheader("Assistente de análise")

    st.write(
        "Faça perguntas sobre os acontecimentos "
        "e as estatísticas da partida selecionada."
    )

    exemplos = [
        "Digite sua própria pergunta",
        "Quem deu mais passes na partida?",
        "Qual jogador teve mais finalizações no primeiro tempo?",
        "Quais jogadores receberam cartões?",
        "Compare Messi e Mbappé."
    ]

    exemplo = st.selectbox(
        "Sugestões de perguntas",
        exemplos,
        key=f"exemplo_{match_id}"
    )

    with st.form(f"formulario_agente_{match_id}"):

        pergunta = st.text_area(
            "Sua pergunta",
            value=(
                "" if exemplo == exemplos[0]
                else exemplo
            ),
            key=f"pergunta_{match_id}_{exemplos.index(exemplo)}",
            height=100
        )

        enviar = st.form_submit_button(
            "Consultar dados"
        )

    chave_agente = (match_id, "assistente")

    if enviar:

        if not pergunta.strip():

            st.warning("Digite uma pergunta.")

        else:

            st.session_state["textos"].pop(
                chave_agente, None
            )

            try:

                with st.spinner("Analisando os dados..."):

                    resposta, ferramentas = responder_pergunta(
                        pergunta,
                        eventos,
                        estatisticas
                    )

                    st.session_state["textos"][chave_agente] = {
                        "pergunta": pergunta,
                        "resposta": formatar_texto(resposta),
                        "ferramentas": ferramentas
                    }

            except Exception as erro:

                print(erro)

                st.error(
                    "Não foi possível concluir a análise."
                )

    if chave_agente in st.session_state["textos"]:

        resultado = st.session_state["textos"][chave_agente]

        with st.container(border=True):

            st.markdown("**Pergunta**")
            st.write(resultado["pergunta"])

            st.markdown("**Resposta**")
            st.write(resultado["resposta"])

        with st.expander("Ferramentas utilizadas"):

            rotulos = {
                "consultar_eventos": "Consulta de eventos",
                "classificar_jogadores": "Classificação de jogadores",
                "comparar_jogadores": "Comparação de jogadores"
            }

            for ferramenta in resultado["ferramentas"]:

                st.write(
                    rotulos.get(
                        ferramenta,
                        "Consulta de dados"
                    )
                )

    st.caption(
        "As respostas são elaboradas com LangChain "
        "e um agente ReAct a partir dos dados da partida."
    )

# ==================================================
# 13. RODAPÉ
# ==================================================

st.divider()

st.caption(
    "Fonte: StatsBomb | Instituto Infnet"
)
