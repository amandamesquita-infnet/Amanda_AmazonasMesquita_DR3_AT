
import unicodedata

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.output_parsers import StrOutputParser

from app.llm import carregar_modelo

from app.estatisticas import (
    coluna,
    eventos_validos,
    eventos_principais
)


# ==================================================
# 1. FUNÇÕES AUXILIARES
# ==================================================

def normalizar(texto):
    """Facilita a busca de nomes sem distinguir acentos."""

    texto = unicodedata.normalize("NFKD", str(texto))

    return "".join(
        letra for letra in texto
        if not unicodedata.combining(letra)
    ).lower().strip()


def filtrar_periodo(dados, periodo):

    if periodo == 0:
        return dados

    return dados[dados["period"].eq(periodo)]


def filtrar_indicador(dados, indicador):

    if indicador == "passes":
        return dados[dados["type"].eq("Pass")]

    if indicador == "finalizacoes":
        return dados[dados["type"].eq("Shot")]

    if indicador == "gols":
        return dados[
            dados["type"].eq("Shot") &
            coluna(dados, "shot_outcome").eq("Goal")
        ]

    if indicador == "desarmes":
        return dados[
            dados["type"].eq("Duel") &
            coluna(dados, "duel_type").eq("Tackle")
        ]

    if indicador == "assistencias":
        return dados[
            coluna(dados, "pass_goal_assist").eq(True)
        ]

    raise ValueError("Indicador não reconhecido.")


# ==================================================
# 2. FERRAMENTAS DO AGENTE
# ==================================================

def criar_ferramentas(eventos, estatisticas):

    dados = eventos_validos(eventos)
    principais = eventos_principais(eventos)

    @tool
    def consultar_eventos(
        evento: str,
        periodo: int = 0
    ) -> str:
        """
        Consulta acontecimentos específicos da partida.

        Evento: gol, assistencia, cartao, substituicao,
        penaltis, passes, finalizacoes, desarmes ou todos.

        Período: 0 para partida completa, 1 para primeiro
        tempo, 2 para segundo tempo, 3 e 4 para prorrogação
        e 5 para disputa de pênaltis.

        Retorna a quantidade e até 25 registros.
        """

        evento = normalizar(evento)

        categorias = {
            "gol": "Gol",
            "assistencia": "Assistência",
            "cartao": "Cartão",
            "substituicao": "Substituição",
            "penaltis": "Disputa de pênaltis"
        }

        if periodo not in range(6):
            return "Período inválido."

        if evento == "todos":

            resultado = principais.copy()

        elif evento in categorias:

            resultado = principais[
                principais["evento"].eq(categorias[evento])
            ].copy()

            if evento == "gol":

                resultado = principais[
                    principais["evento"].isin(
                        ["Gol", "Gol contra"]
                    )
                ].copy()

        elif evento in [
            "passes", "finalizacoes", "desarmes"
        ]:

            resultado = filtrar_indicador(
                dados, evento
            ).copy()

        else:

            return "Tipo de evento não reconhecido."

        resultado = filtrar_periodo(
            resultado, periodo
        )

        resultado = resultado.sort_values("index")

        campos = [
            "minute", "period", "team",
            "player", "evento", "detalhe"
        ]

        campos = [
            campo for campo in campos
            if campo in resultado.columns
        ]

        quantidade = len(resultado)

        registros = resultado[campos].head(25).rename(
            columns={
                "minute": "minuto",
                "period": "periodo",
                "team": "equipe",
                "player": "jogador"
            }
        )

        return (
            f"Total de eventos: {quantidade}. "
            f"Registros exibidos: {len(registros)}.\n"
            + registros.to_json(
                orient="records",
                force_ascii=False
            )
        )


    @tool
    def classificar_jogadores(
        indicador: str,
        periodo: int = 0
    ) -> str:
        """
        Identifica os jogadores com maior quantidade de
        determinado indicador.

        Indicadores: passes, finalizacoes, gols,
        desarmes ou assistencias.

        Período: 0 para partida completa sem disputa
        de pênaltis, 1 para primeiro tempo,
        2 para segundo tempo, 3 e 4 para prorrogação.

        Use para perguntas como quem deu mais passes
        ou quem mais finalizou no primeiro tempo.
        """

        indicador = normalizar(indicador)

        if periodo not in range(5):
            return "Período inválido para estatísticas."

        selecionados = filtrar_periodo(
            dados, periodo
        )

        try:

            selecionados = filtrar_indicador(
                selecionados, indicador
            )

        except ValueError:

            return "Indicador não reconhecido."

        ranking = (
            selecionados
            .dropna(subset=["player_id"])
            .groupby(["player_id", "player", "team"])
            .size()
            .reset_index(name="quantidade")
            .sort_values(
                "quantidade",
                ascending=False
            )
        )

        if ranking.empty:

            return (
                "Nenhum evento desse indicador "
                "foi registrado no período."
            )

        ranking = ranking.nlargest(
            5, "quantidade", keep="all"
        ).rename(columns={
            "player": "jogador",
            "team": "equipe"
        })

        return (
            f"Indicador: {indicador}. "
            f"Período: {periodo}.\n"
            + ranking.to_json(
                orient="records",
                force_ascii=False
            )
        )


    @tool
    def comparar_jogadores(
        jogador_a: str,
        jogador_b: str
    ) -> str:
        """
        Compara dois jogadores pelos seus nomes.

        Retorna passes, precisão dos passes,
        finalizações, gols, assistências, desarmes
        e minutos jogados na partida completa.

        Não inclui a disputa de pênaltis.
        """

        nomes = estatisticas["jogador"].map(normalizar)

        resultados = []

        for nome in [jogador_a, jogador_b]:

            busca = nomes.str.contains(
                normalizar(nome),
                regex=False
            )

            encontrados = estatisticas.loc[busca]

            if encontrados.empty:

                return f"Jogador não encontrado: {nome}."

            if len(encontrados) > 1:

                return (
                    f"Nome ambíguo: {nome}. "
                    "Jogadores encontrados: "
                    + ", ".join(encontrados["jogador"])
                )

            resultados.append(
                encontrados.iloc[0].to_dict()
            )

        if (
            resultados[0]["player_id"]
            == resultados[1]["player_id"]
        ):

            return "Selecione dois jogadores diferentes."

        import json

        return json.dumps(
            resultados,
            ensure_ascii=False,
            default=str
        )


    return [
        consultar_eventos,
        classificar_jogadores,
        comparar_jogadores
    ]


# ==================================================
# 3. AGENTE REACT
# ==================================================

def criar_agente(eventos, estatisticas):

    ferramentas = criar_ferramentas(
        eventos,
        estatisticas
    )

    modelo = carregar_modelo()

    agente = create_agent(
        model=modelo,
        tools=ferramentas,
        system_prompt="""
Você é o assistente de análise do Copa em Dados.

Responda exclusivamente sobre a partida selecionada.

REGRAS:

- Consulte as ferramentas antes de responder.
- Utilize somente os resultados das ferramentas.
- Nunca invente jogadores, eventos ou estatísticas.
- Não realize estimativas de valores ausentes.
- Respeite o período solicitado pelo usuário.
- Diferencie finalizações da disputa de pênaltis.
- Em caso de empate entre jogadores, informe o empate.
- Caso não encontre informações, explique a limitação.
- Responda em português brasileiro.
- Utilize linguagem clara e objetiva.
- Não utilize travessões.
- Traduza os nomes das seleções quando necessário.
- Não apresente raciocínio interno.
"""
    )

    return agente


# ==================================================
# 4. EXECUÇÃO DO AGENTE
# ==================================================

def responder_pergunta(
    pergunta,
    eventos,
    estatisticas
):

    if not pergunta.strip():
        raise ValueError("Informe uma pergunta.")

    agente = criar_agente(
        eventos,
        estatisticas
    )

    resultado = agente.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": pergunta
                }
            ]
        },
        config={"recursion_limit": 12}
    )

    mensagens = resultado["messages"]

    ferramentas_utilizadas = [
        mensagem.name
        for mensagem in mensagens
        if mensagem.type == "tool"
    ]

    texto = StrOutputParser().invoke(
        mensagens[-1]
    ).strip()

    if not texto:
        raise RuntimeError(
            "O agente não retornou uma resposta textual."
        )

    if not ferramentas_utilizadas:
        raise RuntimeError(
            "O agente não consultou os dados da partida."
        )

    return texto, ferramentas_utilizadas
