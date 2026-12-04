"""Pruebas unitarias para `congelador.gemelo` (Pasos 1 y 2)."""

import unittest
import numpy as np

from congelador import gemelo as gm


class TestGemelo(unittest.TestCase):
    def test_equilibrio_termico(self) -> None:
        p = gm.Parametros.nominales(1, Te=25.0)
        x_eq = np.full((1, 3), 25.0)
        dx = gm.derivada(x_eq, p, np.zeros(1), np.zeros(1))
        self.assertLess(np.abs(dx).max(), 1e-12)

    def test_calentamiento_y_enfriamiento(self) -> None:
        p = gm.Parametros.nominales(1)
        h = 1800.0
        off = gm.simular(p, gm.Escenario(termostato=False, q_fijo=0.0), horizonte=h)
        on = gm.simular(p, gm.Escenario(termostato=False, q_fijo=250.0), horizonte=h)
        self.assertGreater(off["x"][0, -1, 0], off["x"][0, 0, 0])
        self.assertLess(on["x"][0, -1, 0], off["x"][0, -1, 0])

    def test_retraso_producto(self) -> None:
        p = gm.Parametros.nominales(1)
        x0 = np.array([-25.0, -25.0, -25.0])
        dx = gm.derivada(x0[None, :], p, np.array([250.0]), np.array([0.0]))
        self.assertLess(dx[0, 0], 0.0)
        self.assertAlmostEqual(float(dx[0, 1]), 0.0, places=12)

    def test_termostato_y_puerta_manual(self) -> None:
        p = gm.Parametros.nominales(1)
        cer = gm.simular(p, gm.Escenario(), horizonte=4 * 3600.0)
        man = gm.simular(p, gm.Escenario(puerta_manual=(7200.0, 7260.0)), horizonte=4 * 3600.0)
        self.assertGreater(man["x"][0, :, 0].max(), cer["x"][0, :, 0].max())
        self.assertTrue(((cer["q"] == 0.0) | (cer["q"] == gm.Q_ON)).all())

    def test_aperturas_aleatorias_sin_solapamiento(self) -> None:
        rng = np.random.default_rng(101)
        ap = gm.aperturas_aleatorias(rng, 5, horizonte=12 * 3600.0)
        self.assertEqual(len(ap), 5)
        for lst in ap:
            for i in range(len(lst) - 1):
                self.assertLessEqual(lst[i][1], lst[i + 1][0])

    def test_estable_mascara(self) -> None:
        d = np.zeros((1, 200))
        d[0, 50:55] = 1.0
        est = gm.estable(d, ts=10.0, minutos=10.0)
        self.assertTrue(est[0, 10])
        self.assertFalse(est[0, 52])
        self.assertFalse(est[0, 80])
        self.assertTrue(est[0, 130])


if __name__ == "__main__":
    unittest.main()
