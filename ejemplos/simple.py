def resumir_sondajes(sondajes, ley_corte):
    """Resume los sondajes cuya ley de mineral alcanza la ley de corte.

    sondajes: lista de dicts con clave "ley" (puede faltar o ser None).
    ley_corte: umbral mínimo de ley para que el sondaje cuente como mineral.
    """
    # Filtramos en un paso. El "or 0" trata ley ausente o nula como bajo corte,
    # así no hace falta anidar validaciones para cada caso especial.
    leyes = [s["ley"] for s in sondajes if (s.get("ley") or 0) >= ley_corte]

    return {
        "cantidad": len(leyes),
        # max/sum sobre lista vacía rompen, por eso el guardia con "or [0]".
        "promedio": round(sum(leyes) / len(leyes), 2) if leyes else 0,
        "maximo": max(leyes or [0]),
    }
