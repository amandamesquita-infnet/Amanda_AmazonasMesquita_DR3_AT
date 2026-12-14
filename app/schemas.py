
from typing import Literal
from pydantic import BaseModel, Field


# ==================================================
# 1. MODELOS DE ENTRADA
# ==================================================

class PartidaEntrada(BaseModel):

    match_id: int = Field(
        gt=0,
        description="Identificador da partida na StatsBomb"
    )


class JogadorEntrada(PartidaEntrada):

    player_id: int = Field(
        gt=0,
        description="Identificador do jogador na StatsBomb"
    )


class NarracaoEntrada(PartidaEntrada):

    estilo: Literal[
        "formal",
        "humoristico",
        "tecnico"
    ] = "formal"


# ==================================================
# 2. MODELOS DE SAÍDA
# ==================================================

class ResumoSaida(BaseModel):

    match_id: int
    resumo: str = Field(min_length=1)


class NarracaoSaida(BaseModel):

    match_id: int

    estilo: Literal[
        "formal",
        "humoristico",
        "tecnico"
    ]

    narracao: str = Field(min_length=1)


class PerfilJogadorSaida(BaseModel):

    match_id: int
    player_id: int
    jogador: str
    equipe: str

    minutos_jogados: float = Field(ge=0)
    passes: int = Field(ge=0)
    passes_completos: int = Field(ge=0)
    precisao_passes: float = Field(ge=0, le=100)

    finalizacoes: int = Field(ge=0)
    gols: int = Field(ge=0)
    assistencias: int = Field(ge=0)
    desarmes: int = Field(ge=0)
    desarmes_bem_sucedidos: int = Field(ge=0)
