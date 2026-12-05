"""
Un enganchado nuevo armado con temas de los que ya hay.

Lo que vale no es juntar links: es HEREDAR LOS TRAMOS. Un tema ya analizado
y ajustado a mano trae su inicio, su fin y su BPM, asi que el enganchado
nuevo nace listo para armar sin volver a analizar nada.

El audio se copia a la carpeta del set nuevo en vez de apuntar al del
origen: borrar un enganchado se lleva su carpeta de musica entera (ver
borrar_set), y el derivado quedaria mudo sin aviso.

Aca vive solo la decision. Copiar archivos y escribir los tres archivos del
set es del server, que ya sabe hacerlo por un solo camino (ver aplicar).
"""
import posixpath

CRUCE_POR_DEFECTO = 4.0


def plan(recetas: dict[str, dict], elegidos: list[tuple[str, str]], nombre: str) -> dict:
    """Que escribir para que `nombre` sea un enganchado normal y corriente.

    `recetas` es, por set de origen, su receta con los temas que de verdad
    tienen audio en disco. `elegidos` son pares (set, id) EN EL ORDEN del
    enganchado nuevo. Lo que no exista o repita un video ya elegido sale por
    `omitidos`: una fila por video es un invariante del modelo.
    """
    por_clave = {(s, t["id"]): t
                 for s, r in recetas.items()
                 for t in r.get("temas", []) if t.get("id")}

    temas, copias, lineas, ids, titulos, omitidos = [], [], [], [], {}, []
    vistos: set[str] = set()
    cruce = None

    for clave in elegidos:
        origen, vid = clave
        t = por_clave.get(clave)
        if t is None or vid in vistos:
            omitidos.append(clave)
            continue
        vistos.add(vid)
        if cruce is None:
            cruce = recetas[origen].get("crossfade_seg", CRUCE_POR_DEFECTO)

        destino = f"musica/{nombre}/{posixpath.basename(t['archivo'])}"
        copias.append((t["archivo"], destino))
        temas.append({**t, "archivo": destino})
        lineas.append(f"https://youtu.be/{vid}")
        ids.append(vid)
        titulos[vid] = t["titulo"]

    return {
        "receta": {
            "set": nombre,
            "salida": f"salida/{nombre}.m4a",
            "crossfade_seg": CRUCE_POR_DEFECTO if cruce is None else cruce,
            "normalizar_volumen": True,
            "temas": temas,
        },
        "copias": copias,
        "lineas": lineas,
        "ids": ids,
        "titulos": titulos,
        "omitidos": omitidos,
    }
