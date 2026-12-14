import pandas as pd
from statsbombpy import sb


def carregar_partida(match_id: int) -> pd.DataFrame:
    """Retorna os dados brutos dos eventos de uma partida."""
    return sb.events(match_id=match_id)


# Teste da integração com StatsBombPy
if __name__ == "__main__":

    eventos = carregar_partida(3869685)

    print("Dimensões da base:", eventos.shape)
    print("\nEquipes:", eventos["team"].dropna().unique())

    print("\nPrimeiros eventos:")
    print(eventos[["minute", "team", "player", "type"]].head(10))

    print("\nTipos de eventos:")
    print(eventos["type"].value_counts())