"""Pruebas unitarias para `congelador.medicion` (Paso 3)."""

import unittest
import numpy as np

from congelador import medicion as me


class TestMedicion(unittest.TestCase):
    def test_inversion_exacta_ideal(self) -> None:
        rng = np.random.default_rng(1)
        inst = me.Instrumento.nominal(1)
        Ta = np.array([[-40.0, -25.0, -10.0, 5.0]])
        et = me.Etapas(adc=False, tolerancias=False, sesgos=False, ruido=False)
        nr, nn, zw = me.medir(Ta, Ta, inst, rng, et)
        Tr, Tn, Tw = me.reconstruir(nr, nn, zw, me.Calibracion.nominal(1), ideal_adc=True)
        self.assertTrue(np.allclose(Tr, Ta, atol=1e-9))
        self.assertTrue(np.allclose(Tn, Ta, atol=1e-9))
        self.assertTrue(np.allclose(Tw, Ta, atol=1e-9))

    def test_adc_rango_16_bits(self) -> None:
        cod = me.adc(np.array([-1.0, 0.0, 1.65, 3.3, 5.0]))
        self.assertEqual(int(cod[0]), 0)
        self.assertEqual(int(cod[-1]), me.NMAX)
        self.assertTrue((cod >= 0).all() and (cod <= me.NMAX).all())

    def test_calibracion_reduce_rmse(self) -> None:
        rng = np.random.default_rng(302)
        N = 40
        inst = me.Instrumento.sortear(rng, N)
        cal = me.calibrar(inst, rng, n_lect=30)
        Tv = np.array(me.BANOS_VAL)
        Ta = np.tile(np.repeat(Tv, 40)[None, :], (N, 1))
        nr, nn, zw = me.medir(Ta, Ta, inst, rng)
        Tr_nom, Tn_nom, Tw_nom = me.reconstruir(nr, nn, zw, me.Calibracion.nominal(N))
        Tr_cal, Tn_cal, Tw_cal = me.reconstruir(nr, nn, zw, cal)
        rmse = lambda x: float(np.sqrt(np.mean((x - Ta) ** 2)))
        self.assertLess(rmse(Tr_cal), rmse(Tr_nom))
        self.assertLess(rmse(Tn_cal), rmse(Tn_nom))
        self.assertLess(rmse(Tw_cal), rmse(Tw_nom))


if __name__ == "__main__":
    unittest.main()
