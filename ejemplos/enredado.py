import numpy as np


def procesar(datos, umbral):
    # crear lista
    resultado = []
    # recorrer datos
    for i in range(len(datos)):
        # revisar si tiene ley
        if "ley" in datos[i]:
            # revisar si la ley no es nula
            if datos[i]["ley"] is not None:
                # revisar si la ley supera el umbral
                if datos[i]["ley"] >= umbral:
                    # revisar si tiene profundidad
                    if "profundidad" in datos[i]:
                        resultado.append(datos[i])
                    else:
                        resultado.append(datos[i])
    # extraer las leyes en una lista
    leyes = []
    for j in range(len(resultado)):
        leyes.append(resultado[j]["ley"])
    # convertir a arreglo de numpy para sacar estadisticas
    arreglo = np.array(leyes)
    if len(arreglo) > 0:
        promedio = float(np.mean(arreglo))
        maximo = float(np.max(arreglo))
    else:
        promedio = 0
        maximo = 0
    # armar diccionario de salida
    salida = {}
    salida["cantidad"] = len(resultado)
    salida["promedio"] = promedio
    salida["maximo"] = maximo
    return salida
