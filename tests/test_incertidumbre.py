"""Pruebas unitarias para `congelador.incertidumbre` (Paso 4)."""

import unittest
import numpy as np

from congelador import incertidumbre as inc


class TestIncertidumbre(unittest.TestCase):
    def test_calibracion_reduce_incertidumbre(self) -> None:
        for ch in ("rtd", "ntc"):
            u_nom = inc.analitico_nominal(ch, -25.0)["u"]
            u_cal = inc.analitico_calibrado(ch, -25.0)["u"]
            self.assertLess(u_cal, u_nom)

    def test_analitico_vs_mc_nominal(self) -> None:
        rng = np.random.default_rng(401)
        for ch in ("rtd", "ntc"):
            u_an = inc.analitico_nominal(ch, -25.0)["u"]
            u_mc = float(inc.mc_nominal(ch, -25.0, 20000, rng).std())
            self.assertAlmostEqual(u_an, u_mc, delta=0.03)

    def test_analitico_vs_mc_calibrado(self) -> None:
        rng = np.random.default_rng(402)
        mc = inc.mc_calibrado(-25.0, 400, 25, rng)
        for ch in ("rtd", "ntc", "pared"):
            u_an = inc.analitico_calibrado(ch, -25.0)["u"]
            u_mc = float(mc[ch].std())
            self.assertAlmostEqual(u_an, u_mc, delta=0.04)


if __name__ == "__main__":
    unittest.main()
