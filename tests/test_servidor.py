"""Tests del server contra una carpeta de datos de prueba.

Los endpoints son funciones comunes: se llaman directo, sin levantar HTTP.
Necesita fastapi (esta en requirements.txt); sin el, se saltean.

    python -m unittest discover tests
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "enganchado"))

DATOS = Path(tempfile.mkdtemp(prefix="enganchados-test-"))
_ENV_PREVIO = os.environ.get("ENGANCHADOS_DATOS")
os.environ["ENGANCHADOS_DATOS"] = str(DATOS)

# rutas.DATOS se calcula al importar: si otro test ya lo trajo, la carpeta
# de prueba no tendria efecto.
for _m in ("rutas", "orden", "renderizar", "servidor", "combinar", "huella"):
    sys.modules.pop(_m, None)

try:
    import huella
    import servidor
    from fastapi import HTTPException
except ImportError:                       # sin fastapi instalado
    servidor = None


def tearDownModule():
    for _m in ("rutas", "orden", "renderizar", "servidor", "combinar", "huella"):
        sys.modules.pop(_m, None)
    if _ENV_PREVIO is None:
        os.environ.pop("ENGANCHADOS_DATOS", None)
    else:
        os.environ["ENGANCHADOS_DATOS"] = _ENV_PREVIO
    shutil.rmtree(DATOS, ignore_errors=True)


def falso(vid, titulo, bpm=128.0, inicio=10.0, fin=70.0):
    return {"id": vid, "titulo": titulo, "bpm": bpm, "bpm_crudo": bpm,
            "duracion_total": 200.0, "inicio": inicio, "fin": fin,
            "crossfade_siguiente": None}


def crear_set(nombre, temas, cruce=4):
    """Un enganchado ya bajado y analizado, como lo dejaria el flujo normal."""
    carpeta = DATOS / "musica" / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    completos = []
    for t in temas:
        audio = carpeta / f"[{t['id']}] {t['titulo']}.m4a"
        audio.write_bytes(b"audio falso " + t["id"].encode())
        completos.append({**t, "archivo": f"musica/{nombre}/{audio.name}"})

    servidor.escribir_receta(nombre, {
        "set": nombre, "salida": f"salida/{nombre}.m4a", "crossfade_seg": cruce,
        "normalizar_volumen": True, "temas": completos,
    })
    servidor.aplicar(nombre, [f"# {nombre}"],
                     [f"https://youtu.be/{t['id']}" for t in temas],
                     [t["id"] for t in temas])


def armar_mezcla(nombre):
    """Simula un render: el m4a mas la huella de la receta con la que salio."""
    salida = servidor.ruta_salida(nombre)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_bytes(b"mezcla")
    receta = servidor.leer_receta(nombre)
    huella.anotar(salida, receta["temas"], receta["crossfade_seg"])


@unittest.skipUnless(servidor, "sin fastapi instalado")
class MezclaVieja(unittest.TestCase):
    """El bug: al quitar un tema, la mezcla en disco seguia pasando por actual."""

    def setUp(self):
        for sub in ("sets", "musica", "recetas", "salida"):
            shutil.rmtree(DATOS / sub, ignore_errors=True)
        crear_set("fiesta", [falso("aaaaaaaaaaa", "Uno"),
                             falso("bbbbbbbbbbb", "Dos"),
                             falso("ccccccccccc", "Tres")])

    def test_recien_armada_esta_al_dia(self):
        armar_mezcla("fiesta")
        self.assertTrue(servidor.estado_de("fiesta")["salida_al_dia"])

    def test_al_quitar_un_tema_la_mezcla_queda_vieja(self):
        armar_mezcla("fiesta")
        servidor.quitar_fila("fiesta", 2)
        e = servidor.estado_de("fiesta")
        self.assertTrue(e["tiene_salida"])        # se puede seguir escuchando
        self.assertFalse(e["salida_al_dia"])      # pero avisa que es vieja

    def test_al_mover_un_tema_la_mezcla_queda_vieja(self):
        armar_mezcla("fiesta")
        servidor.mover_fila("fiesta", servidor.Mover(desde=1, direccion=1))
        self.assertFalse(servidor.estado_de("fiesta")["salida_al_dia"])

    def test_al_mover_el_tramo_la_mezcla_queda_vieja(self):
        armar_mezcla("fiesta")
        receta = servidor.leer_receta("fiesta")
        receta["temas"][0]["fin"] = 50.0
        servidor.escribir_receta("fiesta", receta)
        self.assertFalse(servidor.estado_de("fiesta")["salida_al_dia"])

    def test_renombrar_un_tema_no_la_marca_vieja(self):
        armar_mezcla("fiesta")
        receta = servidor.leer_receta("fiesta")
        receta["temas"][0]["titulo"] = "Otro nombre"
        servidor.escribir_receta("fiesta", receta)
        self.assertTrue(servidor.estado_de("fiesta")["salida_al_dia"])

    def test_una_mezcla_sin_huella_se_pide_rearmar(self):
        salida = servidor.ruta_salida("fiesta")
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_bytes(b"mezcla de una version anterior")
        self.assertFalse(servidor.estado_de("fiesta")["salida_al_dia"])

    def test_borrar_el_enganchado_se_lleva_la_huella(self):
        armar_mezcla("fiesta")
        servidor.borrar_set("fiesta")
        self.assertFalse((DATOS / "salida" / "fiesta.huella.txt").exists())


@unittest.skipUnless(servidor, "sin fastapi instalado")
class CombinarEnganchados(unittest.TestCase):

    def setUp(self):
        for sub in ("sets", "musica", "recetas", "salida"):
            shutil.rmtree(DATOS / sub, ignore_errors=True)
        crear_set("carnaval", [falso("aaaaaaaaaaa", "Magalenha", inicio=12.0, fin=54.0),
                               falso("bbbbbbbbbbb", "Beija Flor")], cruce=6)
        crear_set("cumbia", [falso("ccccccccccc", "La del Rio", bpm=98.0)], cruce=3)

    def combinar(self, nombre, pares):
        return servidor.combinar_sets(servidor.Combinar(
            nombre=nombre,
            temas=[servidor.TemaDeOtro(set=s, id=i) for s, i in pares]))

    def test_ofrece_los_temas_analizados_de_cada_enganchado(self):
        d = {g["nombre"]: g for g in servidor.temas_analizados()}
        self.assertEqual(sorted(d), ["carnaval", "cumbia"])
        self.assertEqual([t["titulo"] for t in d["carnaval"]["temas"]],
                         ["Magalenha", "Beija Flor"])
        self.assertEqual(d["carnaval"]["temas"][0]["largo"], 42.0)

    def test_no_ofrece_un_enganchado_sin_analizar(self):
        servidor.crear_set(servidor.NuevoSet(nombre="vacio"))
        self.assertNotIn("vacio", [g["nombre"] for g in servidor.temas_analizados()])

    def test_el_combinado_queda_como_un_enganchado_normal(self):
        e = self.combinar("fiesta", [("cumbia", "ccccccccccc"),
                                     ("carnaval", "aaaaaaaaaaa")])
        self.assertEqual((e["en_lista"], e["descargados"], e["analizados"]), (2, 2, 2))
        self.assertFalse(e["tiene_salida"])

    def test_hereda_los_tramos_sin_volver_a_analizar(self):
        self.combinar("fiesta", [("carnaval", "aaaaaaaaaaa")])
        t = servidor.leer_receta("fiesta")["temas"][0]
        self.assertEqual((t["inicio"], t["fin"], t["bpm"]), (12.0, 54.0, 128.0))

    def test_lista_orden_y_receta_coinciden_en_el_orden_elegido(self):
        self.combinar("fiesta", [("cumbia", "ccccccccccc"),
                                 ("carnaval", "bbbbbbbbbbb"),
                                 ("carnaval", "aaaaaaaaaaa")])
        esperado = ["ccccccccccc", "bbbbbbbbbbb", "aaaaaaaaaaa"]
        self.assertEqual([t["id"] for t in servidor.leer_receta("fiesta")["temas"]], esperado)
        self.assertEqual([f["id"] for f in servidor.filas_de("fiesta")], esperado)
        self.assertEqual(list(servidor.leer_orden("fiesta").values()), esperado)

    def test_copia_el_audio_y_no_toca_el_del_origen(self):
        self.combinar("fiesta", [("carnaval", "aaaaaaaaaaa")])
        copia = DATOS / "musica" / "fiesta" / "[aaaaaaaaaaa] Magalenha.m4a"
        self.assertTrue(copia.exists())
        self.assertTrue((DATOS / "musica" / "carnaval" / "[aaaaaaaaaaa] Magalenha.m4a").exists())
        self.assertEqual(servidor.leer_receta("fiesta")["temas"][0]["archivo"],
                         "musica/fiesta/[aaaaaaaaaaa] Magalenha.m4a")

    def test_borrar_el_origen_no_rompe_el_combinado(self):
        # por esto el audio se copia en vez de apuntar al del origen
        self.combinar("fiesta", [("carnaval", "aaaaaaaaaaa"),
                                 ("cumbia", "ccccccccccc")])
        servidor.borrar_set("carnaval")
        e = servidor.estado_de("fiesta")
        self.assertEqual((e["en_lista"], e["descargados"], e["analizados"]), (2, 2, 2))

    def test_hereda_los_titulos_para_que_las_filas_no_salgan_peladas(self):
        self.combinar("fiesta", [("cumbia", "ccccccccccc")])
        self.assertEqual(servidor.leer_titulos("fiesta"), {"ccccccccccc": "La del Rio"})

    def test_deja_anotado_de_donde_salio(self):
        self.combinar("fiesta", [("cumbia", "ccccccccccc"), ("carnaval", "aaaaaaaaaaa")])
        texto = servidor.ruta_lista("fiesta").read_text(encoding="utf-8")
        self.assertIn("# Enganchado fiesta: temas de carnaval, cumbia", texto)

    def test_el_mismo_video_de_dos_enganchados_entra_una_sola_vez(self):
        crear_set("otro", [falso("aaaaaaaaaaa", "Magalenha")])
        e = self.combinar("fiesta", [("carnaval", "aaaaaaaaaaa"), ("otro", "aaaaaaaaaaa")])
        self.assertEqual((e["en_lista"], e["omitidos"]), (1, 1))

    def test_un_nombre_que_ya_existe_no_pisa_nada(self):
        with self.assertRaises(HTTPException) as c:
            self.combinar("carnaval", [("cumbia", "ccccccccccc")])
        self.assertEqual(c.exception.status_code, 409)
        self.assertEqual(len(servidor.leer_receta("carnaval")["temas"]), 2)

    def test_sin_ningun_tema_valido_no_crea_nada(self):
        with self.assertRaises(HTTPException) as c:
            self.combinar("fiesta", [("carnaval", "zzzzzzzzzzz")])
        self.assertEqual(c.exception.status_code, 400)
        self.assertFalse(servidor.ruta_lista("fiesta").exists())

    def test_un_nombre_invalido_no_escapa_de_la_carpeta(self):
        with self.assertRaises(HTTPException) as c:
            self.combinar("../afuera", [("cumbia", "ccccccccccc")])
        self.assertEqual(c.exception.status_code, 400)

    def test_el_combinado_arranca_pidiendo_que_lo_armes(self):
        self.combinar("fiesta", [("cumbia", "ccccccccccc"), ("carnaval", "aaaaaaaaaaa")])
        self.assertFalse(servidor.estado_de("fiesta")["salida_al_dia"])


if __name__ == "__main__":
    unittest.main()
