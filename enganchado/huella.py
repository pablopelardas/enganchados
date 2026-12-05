"""
La huella de lo que se mezclo: ata el m4a de salida a la receta que lo armo.

El m4a es un DERIVADO y nada lo ataba a su origen: al quitar un tema la
mezcla vieja seguia en disco y el reproductor la ofrecia como la actual, asi
que se escuchaba el tema borrado en su lugar hasta que alguien rearmaba a
mano. Con la huella al lado del archivo se puede comparar lo que suena con
lo que la receta pide hoy.

Solo stdlib a proposito: la importan el server y el render, y el server no
tiene por que cargar numpy para saber si una mezcla quedo vieja.
"""
import hashlib
import json
from pathlib import Path


def calcular(temas: list[dict], crossfade: float) -> str:
    """Resume lo que el render usa, y nada mas.

    Entra lo que cambia el audio: que temas, en que orden, que tramo de cada
    uno y cuanto cruce. El titulo y el BPM quedan afuera porque retocarlos no
    cambia un solo byte de la mezcla, y marcarla vieja por eso seria una
    falsa alarma que ensenia a ignorar el aviso.
    """
    partes = [[t.get("id") or t.get("archivo"),
               round(float(t["inicio"]), 3), round(float(t["fin"]), 3)]
              for t in temas]
    crudo = json.dumps([round(float(crossfade), 3), partes], ensure_ascii=False)
    return hashlib.sha1(crudo.encode("utf-8")).hexdigest()


def archivo(salida: Path) -> Path:
    return salida.with_suffix(".huella.txt")


def anotar(salida: Path, temas: list[dict], crossfade: float) -> None:
    archivo(salida).write_text(calcular(temas, crossfade), encoding="utf-8")


def al_dia(salida: Path, temas: list[dict], crossfade: float) -> bool:
    """Si lo que hay en disco es la mezcla que la receta pide hoy.

    Una mezcla sin huella (armada por una version anterior) da False: no se
    puede verificar, y prometer que esta al dia es justo el bug de antes.
    """
    p = archivo(salida)
    if not salida.exists() or not p.exists():
        return False
    return p.read_text(encoding="utf-8").strip() == calcular(temas, crossfade)
