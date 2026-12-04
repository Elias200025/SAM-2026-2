"""Pruebas unitarias para `congelador.experimentos` (Pasos 5 y 6)."""

import unittest

from congelador import experimentos as exp


class TestExperimentos(unittest.TestCase):
    def test_rutas_planas(self) -> None:
        self.assertEqual(exp.FIG.name, "figuras")
        self.assertEqual(exp.TAB.name, "tablas")
        self.assertEqual(exp.FIG.parent, exp.RAIZ)
        self.assertEqual(exp.TAB.parent, exp.RAIZ)

    def test_lote_canales_y_metricas(self) -> None:
        L = exp.lote((101,), n_por=4)
        prod = exp.resumen_producto(L)
        self.assertEqual(prod["max_tp"].size, 4)
        self.assertGreaterEqual(prod["duty"], 0.0)
        self.assertLessEqual(prod["duty"], 1.0)

        guardar = {}
        Z, u = exp.metricas(L, "nominal", [], guardar)
        for ch in ("RTD", "NTC", "Pared", "Mejora", "Media3"):
            self.assertIn(ch, Z)
            self.assertGreater(u[ch], 0.0)
            self.assertIn(("nominal", ch, "estable"), guardar)


if __name__ == "__main__":
    unittest.main()
