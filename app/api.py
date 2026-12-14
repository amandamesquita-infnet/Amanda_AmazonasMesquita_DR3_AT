
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from statsbombpy import sb
from requests.exceptions import HTTPError

from app.dados import carregar_partida

from app.estatisticas import (
    estatisticas_jogadores,
    perfil_jogador
)

from app.llm import (
    gerar_resumo,
    gerar_narracao
)

from app.schemas import (
    PartidaEntrada,
    JogadorEntrada,
    NarracaoEntrada,
    ResumoSaida,
    NarracaoSaida,
    PerfilJogadorSaida
)


# ==================================================
# 1. CONFIGURAÇÃO DA API
# ==================================================

app = FastAPI(
    title="Football Data-Driven API",
    description=(
        "API de análise de partidas de futebol com "
        "StatsBombPy, Pandas e modelos de linguagem. "
        "Projeto acadêmico desenvolvido para o "
        "Instituto Infnet."
    ),
    version="1.0.0"
)


# ==================================================
# 2. FUNÇÕES AUXILIARES
# ==================================================

def obter_eventos(match_id):
    """Recupera os eventos e trata falhas da fonte externa."""

    try:
        eventos = carregar_partida(match_id)

    except HTTPError as erro:

        if (
            erro.response is not None
            and erro.response.status_code == 404
        ):
            raise HTTPException(
                status_code=404,
                detail="Partida não encontrada."
            ) from erro

        raise HTTPException(
            status_code=502,
            detail="Falha na consulta à StatsBomb."
        ) from erro

    except Exception as erro:

        raise HTTPException(
            status_code=502,
            detail="Não foi possível recuperar os eventos."
        ) from erro

    if eventos.empty:

        raise HTTPException(
            status_code=404,
            detail="Nenhum evento encontrado para a partida."
        )

    return eventos


# ==================================================
# 3. ENDPOINT INICIAL
# ==================================================

@app.get("/")
def inicio():

    return {
        "aplicacao": "Football Data-Driven API",
        "status": "online",
        "documentacao": "/docs"
    }


# ==================================================
# 4. SUMARIZAÇÃO DA PARTIDA
# ==================================================

@app.get(
    "/match_summary",
    response_model=ResumoSaida,
    tags=["Partidas"]
)
def match_summary(
    entrada: Annotated[PartidaEntrada, Query()]
):
    """Gera uma sumarização textual da partida."""

    eventos = obter_eventos(entrada.match_id)

    try:

        resumo = gerar_resumo(eventos)

    except Exception as erro:

        raise HTTPException(
            status_code=502,
            detail="Não foi possível gerar o resumo com o LLM."
        ) from erro

    return ResumoSaida(
        match_id=entrada.match_id,
        resumo=resumo
    )


# ==================================================
# 5. PERFIL INDIVIDUAL DO JOGADOR
# ==================================================

@app.get(
    "/player_profile",
    response_model=PerfilJogadorSaida,
    tags=["Jogadores"]
)
def player_profile(
    entrada: Annotated[JogadorEntrada, Query()]
):
    """Retorna as estatísticas individuais do jogador."""

    eventos = obter_eventos(entrada.match_id)

    try:

        escalacoes = sb.lineups(
            match_id=entrada.match_id
        )

        estatisticas = estatisticas_jogadores(
            eventos,
            escalacoes
        )

    except Exception as erro:

        raise HTTPException(
            status_code=502,
            detail="Não foi possível obter as estatísticas."
        ) from erro

    try:

        perfil = perfil_jogador(
            estatisticas,
            entrada.player_id
        )

    except ValueError as erro:

        raise HTTPException(
            status_code=404,
            detail="Jogador não encontrado na partida."
        ) from erro

    return PerfilJogadorSaida(
        match_id=entrada.match_id,
        **perfil
    )


# ==================================================
# 6. NARRAÇÃO PERSONALIZADA
# ==================================================

@app.get(
    "/match_narration",
    response_model=NarracaoSaida,
    tags=["Partidas"]
)
def match_narration(
    entrada: Annotated[NarracaoEntrada, Query()]
):
    """Gera uma narração no estilo selecionado."""

    eventos = obter_eventos(entrada.match_id)

    try:

        narracao = gerar_narracao(
            eventos,
            entrada.estilo
        )

    except Exception as erro:

        raise HTTPException(
            status_code=502,
            detail="Não foi possível gerar a narração."
        ) from erro

    return NarracaoSaida(
        match_id=entrada.match_id,
        estilo=entrada.estilo,
        narracao=narracao
    )
