
import pandas as pd
from statsbombpy import sb
from app.dados import carregar_partida


# ==================================================
# 1. FUNÇÕES AUXILIARES
# ==================================================

def coluna(df, nome):
    """Retorna uma coluna, mesmo quando ausente na base."""
    return df.get(nome, pd.Series(index=df.index, dtype=object))


def eventos_validos(eventos):
    """Inclui tempo regulamentar e prorrogação."""
    return eventos[eventos["period"].isin([1, 2, 3, 4])].copy()


# ==================================================
# 2. EVENTOS PRINCIPAIS DA PARTIDA
# ==================================================

def eventos_principais(eventos):
    """Identifica gols, assistências, cartões e pênaltis."""

    dados = eventos_validos(eventos)
    partes = []

    def adicionar(mascara, categoria, detalhe=""):
        selecionados = dados.loc[
            mascara,
            ["index", "period", "minute", "second", "team", "player"]
        ].copy()

        selecionados["evento"] = categoria
        selecionados["detalhe"] = detalhe
        partes.append(selecionados)

    adicionar(
        (dados["type"] == "Shot") &
        coluna(dados, "shot_outcome").eq("Goal"),
        "Gol"
    )

    adicionar(
        dados["type"].eq("Own Goal Against"),
        "Gol contra",
        "Gol a favor da equipe adversária"
    )

    adicionar(
        coluna(dados, "pass_goal_assist").eq(True),
        "Assistência"
    )

    for campo in ["foul_committed_card", "bad_behaviour_card"]:
        for cartao in coluna(dados, campo).dropna().unique():
            adicionar(
                coluna(dados, campo).eq(cartao),
                "Cartão",
                cartao
            )

    adicionar(
        dados["type"].eq("Substitution"),
        "Substituição",
        coluna(dados, "substitution_replacement")
    )

    # Disputa de pênaltis registrada separadamente.
    penaltis = eventos.loc[
        eventos["period"].eq(5) & eventos["type"].eq("Shot"),
        ["index", "period", "minute", "second", "team", "player"]
    ].copy()

    penaltis["evento"] = "Disputa de pênaltis"
    penaltis["detalhe"] = coluna(eventos, "shot_outcome")
    partes.append(penaltis)

    return (
        pd.concat(partes, ignore_index=True)
        .sort_values("index")
        .reset_index(drop=True)
    )


# ==================================================
# 3. CÁLCULO DOS MINUTOS JOGADOS
# ==================================================

LIMITES_PERIODOS = {
    1: (0, 45),
    2: (45, 90),
    3: (90, 105),
    4: (105, 120)
}


def tempo_em_minutos(tempo):
    minutos, segundos = map(float, tempo.split(":"))
    return minutos + segundos / 60


def calcular_minutos(posicoes, ultimo_periodo, limite_saida=None):
    """Calcula o tempo nominal de participação, sem acréscimos."""

    limites = LIMITES_PERIODOS
    fim_partida = limites[ultimo_periodo][1]

    # Valida o fim da participação com o evento de substituição.
    if limite_saida is not None:
        fim_partida = min(fim_partida, limite_saida)

    intervalos = []

    for posicao in posicoes:

        periodo_inicio = posicao.get("from_period")

        if periodo_inicio not in limites:
            continue

        inicio = tempo_em_minutos(posicao["from"])
        minimo, maximo = limites[periodo_inicio]
        inicio = max(minimo, min(inicio, maximo))

        if posicao.get("to") is None:
            fim = fim_partida
        else:
            fim = tempo_em_minutos(posicao["to"])
            periodo_fim = posicao.get("to_period")

            if periodo_fim in limites:
                minimo, maximo = limites[periodo_fim]
                fim = max(minimo, min(fim, maximo))

        fim = min(fim, fim_partida)

        if fim > inicio:
            intervalos.append((inicio, fim))

    # Evita duplicidade em mudanças de posição.
    unidos = []

    for inicio, fim in sorted(intervalos):
        if unidos and inicio <= unidos[-1][1]:
            unidos[-1][1] = max(unidos[-1][1], fim)
        else:
            unidos.append([inicio, fim])

    return round(sum(fim - inicio for inicio, fim in unidos), 1)


# ==================================================
# 4. ESTATÍSTICAS INDIVIDUAIS
# ==================================================

def estatisticas_jogadores(eventos, escalacoes):
    """Constrói uma tabela com os indicadores dos jogadores."""

    dados = eventos_validos(eventos)
    ultimo_periodo = int(dados["period"].max())
    registros = []

    for equipe, jogadores in escalacoes.items():

        for _, jogador in jogadores.iterrows():

            jogador_id = int(jogador["player_id"])
            posicoes = jogador["positions"]

            # Desconsidera jogadores que não entraram em campo.
            if not isinstance(posicoes, list) or not posicoes:
                continue

            individuais = dados[
                dados["player_id"].eq(jogador_id)
            ]

            passes = individuais[
                individuais["type"].eq("Pass")
            ]

            finalizacoes = individuais[
                individuais["type"].eq("Shot")
            ]

            desarmes = individuais[
                individuais["type"].eq("Duel") &
                coluna(individuais, "duel_type").eq("Tackle")
            ]

            passes_completos = int(
                coluna(passes, "pass_outcome").isna().sum()
            )

            aproveitamento = (
                round(passes_completos / len(passes) * 100, 1)
                if len(passes) else 0.0
            )

            # Confere a saída do jogador pelos eventos de substituição.
            substituicoes = individuais[
                individuais["type"].eq("Substitution")
            ]

            limite_saida = None

            if not substituicoes.empty:
                saida = substituicoes.sort_values("index").iloc[0]
                limite_saida = saida["minute"] + saida["second"] / 60

                minimo, maximo = LIMITES_PERIODOS[int(saida["period"])]
                limite_saida = max(minimo, min(limite_saida, maximo))

            registros.append({
                "player_id": jogador_id,
                "jogador": jogador["player_name"],
                "equipe": equipe,
                "minutos_jogados": calcular_minutos(
                    posicoes, ultimo_periodo, limite_saida
                ),
                "passes": len(passes),
                "passes_completos": passes_completos,
                "precisao_passes": aproveitamento,
                "finalizacoes": len(finalizacoes),
                "gols": int(
                    coluna(finalizacoes, "shot_outcome")
                    .eq("Goal").sum()
                ),
                "assistencias": int(
                    coluna(passes, "pass_goal_assist")
                    .eq(True).sum()
                ),
                "desarmes": len(desarmes),
                "desarmes_bem_sucedidos": int(
                    coluna(desarmes, "duel_outcome")
                    .isin(["Won", "Success In Play", "Success Out"])
                    .sum()
                )
            })

    return pd.DataFrame(registros)


# ==================================================
# 5. PERFIL INDIVIDUAL
# ==================================================

def perfil_jogador(estatisticas, player_id):
    """Retorna o perfil de um jogador pelo identificador."""

    perfil = estatisticas[
        estatisticas["player_id"].eq(player_id)
    ]

    if perfil.empty:
        raise ValueError("Jogador não encontrado na partida.")

    return perfil.to_dict(orient="records")[0]


# ==================================================
# 6. TESTE DAS FUNCIONALIDADES
# ==================================================

if __name__ == "__main__":

    match_id = 3869685

    eventos = carregar_partida(match_id)
    escalacoes = sb.lineups(match_id=match_id)

    principais = eventos_principais(eventos)
    estatisticas = estatisticas_jogadores(eventos, escalacoes)

    print("\nEVENTOS PRINCIPAIS:")
    print(principais.to_string(index=False))

    print("\nESTATÍSTICAS DOS JOGADORES:")
    print(estatisticas.to_string(index=False))

    print("\nPERFIL INDIVIDUAL — DI MARÍA:")
    print(perfil_jogador(estatisticas, 2995))

    print("\nTOTAL DE JOGADORES:", len(estatisticas))

    print("\nTOTAL DE GOLS:", estatisticas["gols"].sum())

    print("\nTOTAL DE PASSES:", estatisticas["passes"].sum())
