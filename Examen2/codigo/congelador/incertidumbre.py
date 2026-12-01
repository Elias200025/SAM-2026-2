"""Propagación de incertidumbre: analítica local (J Σ Jᵀ) frente a Monte Carlo.

Se evalúa la temperatura de aire reconstruida en una condición estable
(T verdadera fija). Dos casos:
  * cadena sin calibrar (parámetros nominales en la inversión);
  * cadena calibrada en baños virtuales.
"""
from __future__ import annotations

import numpy as np
from . import medicion as me

U = lambda a: a ** 2 / 3.0          # varianza de una uniforme ±a


# ------------------------------------------------------------------
# Cadena sin calibrar: f(θ) con θ = [sesgo, ruido, R0|R25, α|β, q_V]
# ------------------------------------------------------------------
def _f_rtd(T, th):
    s, v, R0, a, q = th
    V = me.divisor(me.r_rtd(T + s + v, R0, a), me.RLIM_RTD) + q
    return me.t_rtd(me.v_a_r(V, me.RLIM_RTD))


def _f_ntc(T, th):
    s, v, R25, b, q = th
    V = me.divisor(me.r_ntc(T + s + v, R25, b), me.RLIM_NTC) + q
    return me.t_ntc(me.v_a_r(V, me.RLIM_NTC))


def fuentes_nominal(canal):
    """Lista (nombre, valor0, varianza, distribución, momento de sorteo)."""
    if canal == "rtd":
        return [("sesgo del canal", 0.0, U(me.SESGO_MAX), "U ±0,3 °C", "por trayectoria"),
                ("ruido por muestra", 0.0, me.SIGMA["rtd"] ** 2, "N(0; 0,15 °C)", "por muestra"),
                ("R0", me.R0_NOM, U(0.001 * me.R0_NOM), "U ±0,1 %", "por trayectoria"),
                ("α", me.ALFA_NOM, U(0.005 * me.ALFA_NOM), "U ±0,5 %", "por trayectoria"),
                ("cuantización", 0.0, me.LSB ** 2 / 12, "U ±LSB/2", "por muestra")]
    if canal == "ntc":
        return [("sesgo del canal", 0.0, U(me.SESGO_MAX), "U ±0,3 °C", "por trayectoria"),
                ("ruido por muestra", 0.0, me.SIGMA["ntc"] ** 2, "N(0; 0,35 °C)", "por muestra"),
                ("R25", me.R25_NOM, U(0.001 * me.R25_NOM), "U ±0,1 %", "por trayectoria"),
                ("β", me.BETA_NOM, U(0.005 * me.BETA_NOM), "U ±0,5 %", "por trayectoria"),
                ("cuantización", 0.0, me.LSB ** 2 / 12, "U ±LSB/2", "por muestra")]
    raise ValueError(canal)


def analitico_nominal(canal, T):
    """u(T_rec) por J Σ Jᵀ; devuelve u y la contribución de cada fuente."""
    f = _f_rtd if canal == "rtd" else _f_ntc
    fu = fuentes_nominal(canal)
    th0 = np.array([x[1] for x in fu])
    var = np.array([x[2] for x in fu])
    J = np.zeros(len(fu))
    for i in range(len(fu)):
        h = np.sqrt(var[i]) * 1e-3 if var[i] > 0 else 1e-9
        tp, tm = th0.copy(), th0.copy()
        tp[i] += h; tm[i] -= h
        J[i] = (f(T, tp) - f(T, tm)) / (2 * h)
    contrib = J ** 2 * var
    sesgo0 = f(T, th0) - T
    return dict(u=float(np.sqrt(contrib.sum())), J=J, contrib=contrib, fuentes=fu, sesgo=float(sesgo0))


def mc_nominal(canal, T, M, rng):
    """Monte Carlo de la cadena real (ADC con redondeo, no linealizado)."""
    inst = me.Instrumento.sortear(rng, M)
    Ta = np.full((M, 1), T)
    n_r, n_n, z_w = me.medir(Ta, Ta, inst, rng)
    Tr, Tn, Tw = me.reconstruir(n_r, n_n, z_w, me.Calibracion.nominal(M))
    return {"rtd": Tr, "ntc": Tn, "pared": Tw}[canal][:, 0] - T


# ------------------------------------------------------------------
# Cadena calibrada
# ------------------------------------------------------------------
def analitico_calibrado(canal, T, n_lect=30, banos=me.BANOS_CAL):
    """Incertidumbre local tras calibrar (el sesgo queda absorbido).

    Fuentes: ruido por muestra, cuantización y la covarianza de los
    parámetros estimados (ruido promediado en cada baño + error común de
    la referencia σ = 0,05 °C).
    """
    Tb = np.asarray(banos, float)
    sv = me.SIGMA[canal]
    sb2 = sv ** 2 / n_lect + me.SIGMA_REF ** 2          # varianza por baño, en °C²
    if canal == "rtd":
        b = me.R0_NOM * me.ALFA_NOM
        X = np.column_stack([np.ones(Tb.size), Tb])
        cov = sb2 * b ** 2 * np.linalg.inv(X.T @ X)          # de (a, b) en Ω
        g = np.array([-1.0 / b, -T / b])                     # ∂T̂/∂(â, b̂)
        u_cal2 = g @ cov @ g
        u_q2 = me.LSB ** 2 / 12 * me.sensibilidades_rtd(T)["dTdV"] ** 2
    elif canal == "ntc":
        TKb = Tb + 273.15
        w = 1.0 / (sb2 * (me.BETA_NOM / TKb ** 2) ** 2)       # varianza de ln R por baño
        X = np.column_stack([np.ones(Tb.size), 1 / TKb - 1 / 298.15])
        cov = np.linalg.inv(X.T @ (w[:, None] * X))           # de (ln R25, β)
        TK = T + 273.15
        x = 1 / TK - 1 / 298.15
        dTdx = -TK ** 2
        g = dTdx * np.array([-1.0 / me.BETA_NOM, -x / me.BETA_NOM])
        u_cal2 = g @ cov @ g
        u_q2 = me.LSB ** 2 / 12 * me.sensibilidades_ntc(T)["dTdV"] ** 2
    else:
        u_cal2 = sb2 / Tb.size
        u_q2 = 0.0
    contrib = dict(ruido=sv ** 2, calibracion=float(u_cal2), cuantizacion=float(u_q2))
    return dict(u=float(np.sqrt(sum(contrib.values()))), contrib=contrib)


def mc_calibrado(T, n_inst, n_mues, rng, n_lect=30):
    """Errores de reconstrucción tras calibrar: n_inst instrumentos × n_mues lecturas."""
    inst = me.Instrumento.sortear(rng, n_inst)
    cal = me.calibrar(inst, rng, n_lect)
    Ta = np.full((n_inst, n_mues), T)
    n_r, n_n, z_w = me.medir(Ta, Ta, inst, rng)
    Tr, Tn, Tw = me.reconstruir(n_r, n_n, z_w, cal)
    return {"rtd": Tr - T, "ntc": Tn - T, "pared": Tw - T}


def intervalo(e):
    lo, hi = np.percentile(e, [2.5, 97.5])
    return float(lo), float(hi)
