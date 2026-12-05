"""Tests de la huella: que la mezcla en disco se sepa vieja.

    python -m unittest discover tests
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "enganchado"))

import huella  # noqa: E402


def tema(vid, inicio=10.0, fin=70.0, **extra):
    return {"id": vid, "titulo": f"Tema {vid}", "bpm": 128.0,
            "archivo": f"musica/set/[{vid}] Tema.m4a",
            "inicio": inicio, "fin": fin, **extra}


TRES = [tema("aaa"), tema("bbb"), tema("ccc")]


class Calcular(unittest.TestCase):

    def test_la_misma_receta_da_la_misma_huella(self):
        self.assertEqual(huella.calcular(TRES, 4), huella.calcular(TRES, 4))

    def test_cambia_si_se_quita_un_tema(self):
        self.assertNotEqual(huella.calcular(TRES, 4), huella.calcular(TRES[:2], 4))

    def test_cambia_si_se_reordena(self):
        self.assertNotEqual(huella.calcular(TRES, 4),
                            huella.calcular([TRES[1], TRES[0], TRES[2]], 4))

    def test_cambia_si_se_mueve_el_tramo(self):
        movido = [tema("aaa", inicio=12.0), TRES[1], TRES[2]]
        self.assertNotEqual(huella.calcular(TRES, 4), huella.calcular(movido, 4))

    def test_cambia_si_cambia_el_cruce(self):
        self.assertNotEqual(huella.calcular(TRES, 4), huella.calcular(TRES, 6))

    def test_no_cambia_por_el_titulo_ni_el_bpm(self):
        # retocarlos no cambia un byte del audio: marcar la mezcla vieja
        # por eso seria una falsa alarma
        retocados = [{**t, "titulo": "otro nombre", "bpm": 99.9} for t in TRES]
        self.assertEqual(huella.calcular(TRES, 4), huella.calcular(retocados, 4))

    def test_el_entero_y_el_decimal_son_el_mismo_cruce(self):
        self.assertEqual(huella.calcular(TRES, 4), huella.calcular(TRES, 4.0))


class AlDia(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.salida = Path(self.tmp.name) / "fiesta.m4a"
        self.salida.write_bytes(b"audio")
        self.addCleanup(self.tmp.cleanup)

    def test_recien_anotada_esta_al_dia(self):
        huella.anotar(self.salida, TRES, 4)
        self.assertTrue(huella.al_dia(self.salida, TRES, 4))

    def test_al_quitar_un_tema_deja_de_estar_al_dia(self):
        huella.anotar(self.salida, TRES, 4)
        self.assertFalse(huella.al_dia(self.salida, TRES[:2], 4))

    def test_una_mezcla_sin_huella_no_se_puede_verificar(self):
        # mezclas de una version anterior: prometer que estan al dia es
        # exactamente el bug que esto arregla
        self.assertFalse(huella.al_dia(self.salida, TRES, 4))

    def test_sin_mezcla_no_hay_nada_al_dia(self):
        huella.anotar(self.salida, TRES, 4)
        self.salida.unlink()
        self.assertFalse(huella.al_dia(self.salida, TRES, 4))

    def test_la_huella_va_al_lado_de_la_mezcla(self):
        self.assertEqual(huella.archivo(self.salida).name, "fiesta.huella.txt")


if __name__ == "__main__":
    unittest.main()
