
import os
import pandas as pd

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.dados import carregar_partida
from app.estatisticas import eventos_principais, coluna


# ==================================================
# 1. CONFIGURAÇÃO DO MODELO
# ==================================================

load_dotenv()


def carregar_modelo():
    """Configura o modelo de linguagem via Groq."""

    chave = os.getenv("GROQ_API_KEY")

    if not chave:
        raise ValueError(
            "Configure GROQ_API_KEY no arquivo .env."
        )

    return ChatOpenAI(
        model="openai/gpt-oss-20b",
        api_key=chave,
        base_url="https://api.groq.com/openai/v1",
        temperature=0,
        use_responses_api=False,
        reasoning_effort="low",
        max_tokens=4096,
        timeout=60,
        max_retries=2
    )


# ==================================================
# 2. PREPARAÇÃO DO CONTEXTO
# ==================================================

def preparar_contexto(eventos):
    """Transforma os eventos em fatos textuais verificáveis."""

    principais = eventos_principais(eventos)
    equipes = eventos["team"].dropna().unique().tolist()

    placar = {equipe: 0 for equipe in equipes}
    regulamentar = {equipe: 0 for equipe in equipes}
    penaltis = {equipe: 0 for equipe in equipes}

    periodos = {
        1: "primeiro tempo",
        2: "segundo tempo",
        3: "primeiro tempo da prorrogação",
        4: "segundo tempo da prorrogação"
    }

    def formatar_placar(resultado):
        return " x ".join(
            f"{equipe} {resultado[equipe]}"
            for equipe in equipes
        )

    # Relaciona cada assistência à finalização correspondente.
    assistencias = {}

    passes = eventos[
        coluna(eventos, "pass_goal_assist").eq(True)
    ]

    for _, passe in passes.iterrows():

        id_finalizacao = passe.get("pass_assisted_shot_id")

        if pd.notna(id_finalizacao):
            assistencias[id_finalizacao] = passe["player"]

    fatos = []
    cobrancas = []
    cartoes = []

    for _, linha in principais.iterrows():

        equipe = linha["team"]
        jogador = linha["player"]
        evento = linha["evento"]
        minuto = int(linha["minute"])
        periodo = int(linha["period"])

        if evento in ["Gol", "Gol contra"]:

            beneficiada = equipe

            if evento == "Gol contra":

                adversarios = [
                    time for time in equipes if time != equipe
                ]

                if len(adversarios) != 1:
                    continue

                beneficiada = adversarios[0]

            placar[beneficiada] += 1

            if periodo in [1, 2]:
                regulamentar[beneficiada] += 1

            adversario = next(
                time for time in equipes
                if time != beneficiada
            )

            diferenca = (
                placar[beneficiada] - placar[adversario]
            )

            if diferenca == 0:
                situacao = "empatou a partida"

            elif diferenca == 1 and placar[beneficiada] == 1:
                situacao = "abriu o placar"

            elif diferenca == 1:
                situacao = "passou à frente no placar"

            elif diferenca > 1:
                situacao = "ampliou a vantagem"

            else:
                situacao = "reduziu a desvantagem"

            if evento == "Gol contra":

                fato = (
                    f"No minuto {minuto}, durante o "
                    f"{periodos[periodo]}, {jogador} marcou "
                    f"um gol contra, beneficiando {beneficiada}. "
                )

            else:

                fato = (
                    f"No minuto {minuto}, durante o "
                    f"{periodos[periodo]}, {jogador}, "
                    f"da equipe {equipe}, marcou um gol. "
                )

                original = eventos[
                    eventos["index"].eq(linha["index"])
                ]

                if not original.empty:

                    id_gol = original.iloc[0]["id"]
                    assistente = assistencias.get(id_gol)

                    if assistente:
                        fato += (
                            f"A assistência para esse gol "
                            f"foi de {assistente}. "
                        )

            fato += (
                f"{beneficiada} {situacao}. "
                f"Placar após o gol: "
                f"{formatar_placar(placar)}."
            )

            fatos.append(fato)

        elif evento == "Cartão":

            cartoes.append(
                f"{jogador} ({equipe}): "
                f"{linha['detalhe']}, minuto {minuto}."
            )

        elif evento == "Disputa de pênaltis":

            convertido = linha["detalhe"] == "Goal"

            if convertido:
                penaltis[equipe] += 1

            resultado = (
                "converteu a cobrança"
                if convertido
                else "não converteu a cobrança"
            )

            cobrancas.append(
                f"{jogador} ({equipe}) {resultado}."
            )

    contexto = [
        f"Equipes: {' e '.join(equipes)}.",
        (
            "Resultado do tempo regulamentar: "
            f"{formatar_placar(regulamentar)}."
        ),
        (
            "Resultado final da partida, sem contar "
            "a disputa de pênaltis: "
            f"{formatar_placar(placar)}."
        )
    ]

    if cobrancas:

        vencedor = max(penaltis, key=penaltis.get)

        contexto.append(
            "Disputa de pênaltis: "
            f"{formatar_placar(penaltis)}. "
            f"Vencedor da disputa: {vencedor}."
        )

    contexto.append("\nGOLS EM ORDEM CRONOLÓGICA:")
    contexto.extend(fatos or ["Não houve gols."])

    if cartoes:
        contexto.append("\nCARTÕES:")
        contexto.extend(cartoes)

    if cobrancas:
        contexto.append("\nCOBRANÇAS DA DISPUTA DE PÊNALTIS:")
        contexto.extend(cobrancas)

    return "\n".join(contexto)


# ==================================================
# 3. EXECUÇÃO DA CHAIN
# ==================================================

def executar_chain(prompt, entradas):
    """Executa a chain e verifica a resposta textual."""

    modelo = carregar_modelo()

    chain = prompt | modelo

    resposta = chain.invoke(entradas)

    texto = StrOutputParser().invoke(resposta).strip()

    if not texto:

        motivo = resposta.response_metadata.get(
            "finish_reason", "desconhecido"
        )

        raise RuntimeError(
            f"O modelo retornou uma resposta vazia. "
            f"Motivo: {motivo}"
        )

    return texto


# ==================================================
# 4. SUMARIZAÇÃO — STUFF
# ==================================================

def gerar_resumo(eventos):
    """Gera um resumo descritivo da partida."""

    prompt = PromptTemplate.from_template("""
Você é um analista de futebol especializado em dados esportivos.

Transforme os fatos abaixo em um resumo fluido,
claro e objetivo, em português brasileiro.

REGRAS:
- Preserve os resultados já calculados.
- Identifique corretamente os autores dos gols.
- Não confunda o autor do gol com o autor da assistência.
- Preserve a evolução do placar descrita nos fatos.
- Diferencie tempo regulamentar e prorrogação.
- A disputa de pênaltis não integra o placar da partida.
- Não invente acontecimentos ou interpretações.
- Não é necessário mencionar todos os cartões ou cobranças.
- Escreva entre 80 e 150 palavras.

FATOS VERIFICADOS:

{contexto}

Retorne somente o resumo.
""")

    return executar_chain(
        prompt,
        {"contexto": preparar_contexto(eventos)}
    )


# ==================================================
# 5. ESTILOS DE NARRAÇÃO
# ==================================================

ESTILOS = {

    "formal": (
        "Escreva como uma reportagem esportiva profissional. "
        "Utilize linguagem objetiva, sóbria e clara. "
        "Evite expressões coloquiais e exageros."
    ),

    "humoristico": (
        "Escreva como um comentarista esportivo brasileiro "
        "irreverente e espirituoso. "
        "Utilize humor inteligente, trocadilhos, ironia leve "
        "e expressões populares brasileiras. "
        "Explore a tensão, as mudanças no placar e as "
        "reviravoltas que realmente aconteceram. "
        "O humor deve surgir naturalmente dos acontecimentos. "
        "Evite metáforas aleatórias, comparações sem sentido "
        "e piadas repetitivas. "
        "Seja criativo e divertido, sem inventar fatos "
        "ou ofender jogadores e torcedores."
    ),

    "tecnico": (
        "Escreva como um analista de desempenho esportivo. "
        "Analise a evolução do placar, a distribuição temporal "
        "dos gols, as assistências e os eventos decisivos. "
        "Utilize terminologia especializada em futebol. "
        "Não invente indicadores ou interpretações táticas."
    )
}


# ==================================================
# 6. NARRAÇÃO PERSONALIZADA
# ==================================================

def gerar_narracao(eventos, estilo="formal"):
    """Gera uma narrativa no estilo escolhido."""

    estilo = estilo.strip().lower()

    if estilo not in ESTILOS:
        raise ValueError(
            "Estilo inválido. Escolha formal, "
            "humoristico ou tecnico."
        )

    prompt = PromptTemplate.from_template("""
Você é um narrador de futebol brasileiro.

ESTILO:

{instrucao_estilo}

REGRAS:
- Utilize exclusivamente os fatos fornecidos.
- Preserve os autores dos gols e das assistências.
- Preserve a evolução do placar.
- Não confunda redução da desvantagem com empate.
- Diferencie tempo regulamentar e prorrogação.
- Apresente a disputa de pênaltis separadamente.
- Não atribua minutos às cobranças da disputa.
- Não invente jogadas, reações ou acontecimentos.
- Comparações figurativas são permitidas no estilo humorístico.
- Adapte efetivamente a linguagem ao estilo solicitado.
- Escreva entre 100 e 180 palavras.

FATOS VERIFICADOS:

{contexto}

Retorne somente a narração.
""")

    return executar_chain(
        prompt,
        {
            "contexto": preparar_contexto(eventos),
            "instrucao_estilo": ESTILOS[estilo]
        }
    )


# ==================================================
# 7. TESTE DAS FUNCIONALIDADES
# ==================================================

if __name__ == "__main__":

    eventos = carregar_partida(3869685)

    print("\n===== SUMARIZAÇÃO =====\n")
    print(gerar_resumo(eventos))

    print("\n===== NARRAÇÃO HUMORÍSTICA =====\n")
    print(gerar_narracao(eventos, "humoristico"))
