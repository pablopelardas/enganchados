"""Tests del plan para armar un enganchado con temas de otros.

    python -m unittest discover tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "enganchado"))

import combinar  # noqa: E402


def tema(vid, titulo, origen, bpm=128.0, inicio=10.0, fin=70.0):
    return {"id": vid, "archivo": f"musica/{origen}/[{vid}] {titulo}.m4a",
            "titulo": titulo, "bpm": bpm, "bpm_crudo": bpm,
            "duracion_total": 200.0, "inicio": inicio, "fin": fin,
            "crossfade_siguiente": None}


RECETAS = {
    "carnaval": {"crossfade_seg": 6, "temas": [
        tema("aaaaaaaaaaa", "Magalenha", "carnaval", bpm=128.0, inicio=12.0, fin=54.0),
        tema("bbbbbbbbbbb", "Beija Flor", "carnaval"),
    ]},
    "cumbia": {"crossfade_seg": 3, "temas": [
        tema("ccccccccccc", "La del Rio", "cumbia", bpm=98.0),
    ]},
}


class Plan(unittest.TestCase):

    def test_hereda_el_tramo_y_el_bpm_ya_ajustados(self):
        # el valor de combinar no es juntar links: es no volver a analizar
        p = combinar.plan(RECETAS, [("carnaval", "aaaaaaaaaaa")], "fiesta")
        t = p["receta"]["temas"][0]
        self.assertEqual((t["inicio"], t["fin"], t["bpm"]), (12.0, 54.0, 128.0))

    def test_reapunta_el_audio_a_la_carpeta_del_set_nuevo(self):
        p = combinar.plan(RECETAS, [("carnaval", "aaaaaaaaaaa")], "fiesta")
        self.assertEqual(p["receta"]["temas"][0]["archivo"],
                         "musica/fiesta/[aaaaaaaaaaa] Magalenha.m4a")
        self.assertEqual(p["copias"], [("musica/carnaval/[aaaaaaaaaaa] Magalenha.m4a",
                                        "musica/fiesta/[aaaaaaaaaaa] Magalenha.m4a")])

    def test_respeta_el_orden_elegido_y_no_el_de_los_origenes(self):
        p = combinar.plan(RECETAS, [("cumbia", "ccccccccccc"),
                                    ("carnaval", "bbbbbbbbbbb"),
                                    ("carnaval", "aaaaaaaaaaa")], "fiesta")
        self.assertEqual([t["titulo"] for t in p["receta"]["temas"]],
                         ["La del Rio", "Beija Flor", "Magalenha"])
        self.assertEqual(p["ids"], ["ccccccccccc", "bbbbbbbbbbb", "aaaaaaaaaaa"])

    def test_una_linea_por_tema_con_su_link(self):
        p = combinar.plan(RECETAS, [("cumbia", "ccccccccccc")], "fiesta")
        self.assertEqual(p["lineas"], ["https://youtu.be/ccccccccccc"])

    def test_el_mismo_video_elegido_dos_veces_entra_una_sola(self):
        p = combinar.plan(RECETAS, [("carnaval", "aaaaaaaaaaa"),
                                    ("carnaval", "aaaaaaaaaaa")], "fiesta")
        self.assertEqual(p["ids"], ["aaaaaaaaaaa"])
        self.assertEqual(p["omitidos"], [("carnaval", "aaaaaaaaaaa")])

    def test_omite_lo_que_no_existe_en_vez_de_fallar(self):
        p = combinar.plan(RECETAS, [("carnaval", "zzzzzzzzzzz"),
                                    ("fantasma", "aaaaaaaaaaa"),
                                    ("cumbia", "ccccccccccc")], "fiesta")
        self.assertEqual(p["ids"], ["ccccccccccc"])
        self.assertEqual(p["omitidos"], [("carnaval", "zzzzzzzzzzz"),
                                         ("fantasma", "aaaaaaaaaaa")])

    def test_los_titulos_se_heredan_para_que_las_filas_no_salgan_peladas(self):
        p = combinar.plan(RECETAS, [("cumbia", "ccccccccccc")], "fiesta")
        self.assertEqual(p["titulos"], {"ccccccccccc": "La del Rio"})

    def test_el_cruce_sale_del_origen_del_primer_tema(self):
        p = combinar.plan(RECETAS, [("cumbia", "ccccccccccc"),
                                    ("carnaval", "aaaaaaaaaaa")], "fiesta")
        self.assertEqual(p["receta"]["crossfade_seg"], 3)

    def test_la_receta_nueva_apunta_a_su_propia_salida(self):
        p = combinar.plan(RECETAS, [("cumbia", "ccccccccccc")], "fiesta")
        self.assertEqual(p["receta"]["set"], "fiesta")
        self.assertEqual(p["receta"]["salida"], "salida/fiesta.m4a")

    def test_sin_nada_elegido_no_hay_plan(self):
        p = combinar.plan(RECETAS, [], "fiesta")
        self.assertEqual(p["receta"]["temas"], [])
        self.assertEqual(p["copias"], [])


if __name__ == "__main__":
    unittest.main()
