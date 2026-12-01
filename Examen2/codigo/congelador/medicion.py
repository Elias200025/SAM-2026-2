"""Cadena de medición: sensor → acondicionamiento → ADC → reconstrucción.

RTD:  R(T) = R0 (1 + α T)                      R0 = 100 Ω,  α = 0,00385 /K
NTC:  R(T) = R25 exp[β (1/(T+273,15) − 1/298,15)]   R25 = 10 kΩ, β = 3950 K
Divisor: V = Vref · R / (Rlim + R)     Rlim = 100 Ω (RTD), 100 kΩ (NTC)
ADC ideal de 16 bits con saturación, Vref = 3,3 V (la misma referencia en
divisor y ADC: su error se cancela y no se cuenta).
Pared: z_w = Tw + b_w + v_w.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

VREF = 3.3
NBITS = 16
NMAX = 2 ** NBITS - 1
LSB = VREF / NMAX
RLIM_RTD, RLIM_NTC = 100.0, 100e3
R0_NOM, ALFA_NOM = 100.0, 0.00385
R25_NOM, BETA_NOM = 10e3, 3950.0
SIGMA = dict(rtd=0.15, ntc=0.35, pared=0.20)    # ruido por muestra, °C
SESGO_MAX = 0.3                                  # uniforme ±0,3 °C por canal
SIGMA_REF = 0.05                                 # error común por baño
BANOS_CAL = (-40.0, -30.0, -20.0, -10.0)
BANOS_VAL = (-35.0, -25.0, -15.0)
CANALES = ("rtd", "ntc", "pared")


# ---------------- modelos físicos ----------------
def r_rtd(T, R0=R0_NOM, a=ALFA_NOM):
    return R0 * (1.0 + a * T)


def r_ntc(T, R25=R25_NOM, b=BETA_NOM):
    return R25 * np.exp(b * (1.0 / (T + 273.15) - 1.0 / 298.15))


def divisor(R, Rlim):
    return VREF * R / (Rlim + R)


def adc(V, ideal=False):
    """Código entero con saturación (o voltaje continuo si ideal)."""
    if ideal:
        return V
    return np.clip(np.round(np.clip(V, 0.0, VREF) / VREF * NMAX), 0, NMAX)


def codigo_a_v(n, ideal=False):
    return n if ideal else n * LSB


def v_a_r(V, Rlim):
    return Rlim * V / (VREF - V)


def t_rtd(R, R0=R0_NOM, a=ALFA_NOM):
    return (R / R0 - 1.0) / a


def t_ntc(R, R25=R25_NOM, b=BETA_NOM):
    return 1.0 / (1.0 / 298.15 + np.log(R / R25) / b) - 273.15


# ---------------- instrumento (sensores reales sorteados) ----------------
@dataclass
class Instrumento:
    """Parámetros verdaderos de N instrumentos (uno por trayectoria)."""
    R0: np.ndarray
    alfa: np.ndarray
    R25: np.ndarray
    beta: np.ndarray
    sesgo: np.ndarray          # (N, 3) en °C: rtd, ntc, pared

    @classmethod
    def sortear(cls, rng, n):
        return cls(R0=R0_NOM * rng.uniform(0.999, 1.001, n),
                   alfa=ALFA_NOM * rng.uniform(0.995, 1.005, n),
                   R25=R25_NOM * rng.uniform(0.999, 1.001, n),
                   beta=BETA_NOM * rng.uniform(0.995, 1.005, n),
                   sesgo=rng.uniform(-SESGO_MAX, SESGO_MAX, (n, 3)))

    @classmethod
    def nominal(cls, n=1):
        return cls(np.full(n, R0_NOM), np.full(n, ALFA_NOM), np.full(n, R25_NOM),
                   np.full(n, BETA_NOM), np.zeros((n, 3)))


@dataclass
class Etapas:
    """Permite construir la cadena de uno en uno (paso 3 del enunciado)."""
    adc: bool = True
    tolerancias: bool = True
    sesgos: bool = True
    ruido: bool = True


def medir(Ta, Tw, inst: Instrumento, rng, et: Etapas = Etapas()):
    """Señales crudas para temperaturas verdaderas Ta, Tw de forma (N, M).

    El ruido de los sensores resistivos se aplica en temperatura antes de la
    conversión eléctrica (separata). Devuelve códigos (o voltajes si el ADC es
    ideal) de RTD y NTC y la lectura de pared en °C.
    """
    N = inst.R0.size
    # Corrección: la forma del ruido debe ser (N, M) aunque Ta llegue como (1, M);
    # antes todas las trayectorias compartían el mismo ruido.
    forma = (N, np.shape(Ta)[-1])
    Ta = np.broadcast_to(Ta, forma)
    Tw = np.broadcast_to(Tw, forma)
    s = inst.sesgo if et.sesgos else np.zeros((N, 3))
    nz = (lambda sd: rng.normal(0.0, sd, forma)) if et.ruido else (lambda sd: 0.0)
    T_r = Ta + s[:, [0]] + nz(SIGMA["rtd"])
    T_n = Ta + s[:, [1]] + nz(SIGMA["ntc"])
    if et.tolerancias:
        R_r = r_rtd(T_r, inst.R0[:, None], inst.alfa[:, None])
        R_n = r_ntc(T_n, inst.R25[:, None], inst.beta[:, None])
    else:
        R_r, R_n = r_rtd(T_r), r_ntc(T_n)
    n_r = adc(divisor(R_r, RLIM_RTD), ideal=not et.adc)
    n_n = adc(divisor(R_n, RLIM_NTC), ideal=not et.adc)
    z_w = Tw + s[:, [2]] + nz(SIGMA["pared"])
    return n_r, n_n, z_w


@dataclass
class Calibracion:
    """Parámetros estimados por instrumento (N,)."""
    R0: np.ndarray
    alfa: np.ndarray
    R25: np.ndarray
    beta: np.ndarray
    b_w: np.ndarray
    cov_rtd: np.ndarray | None = None   # (N,2,2) de (a=R0, b=R0·α)
    cov_ntc: np.ndarray | None = None   # (N,2,2) de (lnR25, β)
    var_bw: np.ndarray | None = None

    @classmethod
    def nominal(cls, n=1):
        return cls(np.full(n, R0_NOM), np.full(n, ALFA_NOM), np.full(n, R25_NOM),
                   np.full(n, BETA_NOM), np.zeros(n))


def reconstruir(n_r, n_n, z_w, cal: Calibracion, ideal_adc=False):
    """Temperaturas reconstruidas (°C) por canal, forma (N, M)."""
    V_r = codigo_a_v(n_r, ideal_adc)
    V_n = codigo_a_v(n_n, ideal_adc)
    T_r = t_rtd(v_a_r(V_r, RLIM_RTD), cal.R0[:, None], cal.alfa[:, None])
    T_n = t_ntc(v_a_r(V_n, RLIM_NTC), cal.R25[:, None], cal.beta[:, None])
    return T_r, T_n, z_w - cal.b_w[:, None]


def calibrar(inst: Instrumento, rng, n_lect: int = 30, banos=BANOS_CAL):
    """Calibración en baños virtuales.

    En cada baño el termómetro de referencia tiene un error común
    e_ref ~ N(0, 0,05 °C) (igual para todas las lecturas de ese baño) y cada
    lectura del sensor tiene su ruido. Se ajusta por mínimos cuadrados:
      RTD: R = a + b·T_ref  →  R0 = a, α = b/a
      NTC: ln R = ln R25 + β·(1/(T_ref+273,15) − 1/298,15)
      Pared: b_w = media(z_w − T_ref)
    """
    N = inst.R0.size
    Tb = np.array(banos)
    t_ref = Tb[None, :] + rng.normal(0, SIGMA_REF, (N, Tb.size))     # lo que lee la referencia
    Ta = np.repeat(Tb[None, :], n_lect, axis=1)                        # verdad (N, B*n)
    n_r, n_n, z_w = medir(Ta, Ta, inst, rng)
    R_r = v_a_r(codigo_a_v(n_r), RLIM_RTD).reshape(N, Tb.size, n_lect).mean(2)
    lnR_n = np.log(v_a_r(codigo_a_v(n_n), RLIM_NTC)).reshape(N, Tb.size, n_lect).mean(2)
    z_m = z_w.reshape(N, Tb.size, n_lect).mean(2)
    R0, alfa, R25, beta = (np.zeros(N) for _ in range(4))
    cov_r, cov_n = np.zeros((N, 2, 2)), np.zeros((N, 2, 2))
    for j in range(N):
        X = np.column_stack([np.ones(Tb.size), t_ref[j]])
        coef, res, *_ = np.linalg.lstsq(X, R_r[j], rcond=None)
        R0[j], alfa[j] = coef[0], coef[1] / coef[0]
        s2 = float(res[0]) / (Tb.size - 2) if res.size else 0.0
        cov_r[j] = s2 * np.linalg.inv(X.T @ X)
        Xn = np.column_stack([np.ones(Tb.size), 1.0 / (t_ref[j] + 273.15) - 1.0 / 298.15])
        cn, resn, *_ = np.linalg.lstsq(Xn, lnR_n[j], rcond=None)
        R25[j], beta[j] = np.exp(cn[0]), cn[1]
        s2n = float(resn[0]) / (Tb.size - 2) if resn.size else 0.0
        cov_n[j] = s2n * np.linalg.inv(Xn.T @ Xn)
    b_w = (z_m - t_ref).mean(1)
    var_bw = (SIGMA["pared"] ** 2 / n_lect + SIGMA_REF ** 2) / Tb.size
    return Calibracion(R0, alfa, R25, beta, b_w, cov_r, cov_n, np.full(N, var_bw))


# ---------------- presupuesto analítico (paso 4) ----------------
def sensibilidades_rtd(T, R0=R0_NOM, a=ALFA_NOM):
    """dT_rec/d(entradas) para la RTD en T (°C), evaluadas en el punto nominal."""
    R = r_rtd(T, R0, a)
    dVdR = VREF * RLIM_RTD / (RLIM_RTD + R) ** 2
    return dict(R=R, dVdR=dVdR, dTdV=1.0 / (dVdR * R0 * a))


def sensibilidades_ntc(T, R25=R25_NOM, b=BETA_NOM):
    R = r_ntc(T, R25, b)
    TK = T + 273.15
    dRdT = -b / TK ** 2 * R
    dVdR = VREF * RLIM_NTC / (RLIM_NTC + R) ** 2
    return dict(R=R, dVdR=dVdR, dTdV=1.0 / (dVdR * dRdT))
