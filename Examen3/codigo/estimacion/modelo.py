"""Modelo discreto del congelador para los estimadores (solo información disponible).

Usa únicamente valores nominales de la separata, las distribuciones declaradas y
las señales que entrega la adquisición (t, q_frio, T_amb, mediciones, puerta
conocida en el escenario nominal). Nunca usa la verdad ni los parámetros sorteados
por el simulador.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import expm

NOM = dict(Ca=6000.0, Cp=60000.0, Cw=30000.0, Gaw=8.0, Gap=3.0, Gwe=0.8, Gs=0.15, Gd=12.0)
X0 = np.array([-25.0, -25.0, -20.45])
H = np.array([[1.0, 0, 0], [1.0, 0, 0], [0, 0, 1.0]])
DT = 10.0
Q_ON = 250.0
SIGMA_RUIDO = np.array([0.15, 0.35, 0.20])        # ruido blanco por muestra (separata)
LIMITES = (-50.0, -15.0)


def matrices(d: float, p=NOM):
    """A(d) y B(d) con u = [q_frio, T_e]."""
    g = p["Gs"] + p["Gd"] * d
    A = np.array([[-(p["Gaw"] + p["Gap"] + g) / p["Ca"], p["Gap"] / p["Ca"], p["Gaw"] / p["Ca"]],
                  [p["Gap"] / p["Cp"], -p["Gap"] / p["Cp"], 0.0],
                  [p["Gaw"] / p["Cw"], 0.0, -(p["Gwe"] + p["Gaw"]) / p["Cw"]]])
    B = np.array([[-1.0 / p["Ca"], g / p["Ca"]], [0.0, 0.0], [0.0, p["Gwe"] / p["Cw"]]])
    return A, B


def discretizar(d: float, dt: float = DT, p=NOM):
    """Discretización exacta por bloque aumentado: no requiere invertir A.
    expm([[A, B], [0, 0]] dt) = [[F, B_delta], [0, I]]."""
    A, B = matrices(d, p)
    M = np.zeros((5, 5))
    M[:3, :3], M[:3, 3:] = A, B
    E = expm(M * dt)
    return E[:3, :3], E[:3, 3:]


class Discretizador:
    """Caché de (F, B_delta) por valor de apertura efectiva (0, 0.5, 1)."""
    def __init__(self, dt=DT):
        self.dt, self._c = dt, {}

    def __call__(self, d):
        d = round(float(d), 3)
        if d not in self._c:
            self._c[d] = discretizar(d, self.dt)
        return self._c[d]


def observabilidad():
    F, _ = discretizar(0.0)
    O = np.vstack([H, H @ F, H @ F @ F])
    s = np.linalg.svd(O, compute_uv=False)
    return int(np.linalg.matrix_rank(O)), s


# ----------------------------------------------------------------------
# R por propagación de la cadena nominal (distribuciones de la separata)
# ----------------------------------------------------------------------
def _cadena(T, R0, alfa, R25, beta, b, ruido):
    """Error de reconstrucción nominal (°C) de RTD y NTC para temperatura real T."""
    ar, an = T + b[0] + ruido[0], T + b[1] + ruido[1]
    rr = R0 * (1 + alfa * ar)
    rn = R25 * np.exp(beta * (1 / (an + 273.15) - 1 / 298.15))
    adc = lambda v: np.round(np.clip(v, 0, 3.3) / 3.3 * 65535) * 3.3 / 65535
    vr, vn = adc(3.3 * rr / (100 + rr)), adc(3.3 * rn / (100000 + rn))
    tr = (100 * vr / (3.3 - vr) / 100 - 1) / 0.00385
    tn = 1 / (1 / 298.15 + np.log(100000 * vn / (3.3 - vn) / 10000) / 3950) - 273.15
    return tr - T, tn - T


def propagar_R(T=-25.0, n=200000, semilla=7):
    """Separa la incertidumbre de medición en parte blanca (por muestra) y parte
    sistemática (constante en cada trayectoria: sesgos y tolerancias)."""
    rng = np.random.default_rng(semilla)
    u = lambda a: rng.uniform(1 - a, 1 + a, n)
    R0, alfa, R25, beta = 100 * u(.001), .00385 * u(.005), 10000 * u(.001), 3950 * u(.005)
    b = rng.uniform(-.3, .3, (3, n))
    cero = np.zeros((2, n))
    sis_r, sis_n = _cadena(T, R0, alfa, R25, beta, b, cero)           # sin ruido: parte sistemática
    ruido = rng.normal(0, 1, (2, n)) * SIGMA_RUIDO[:2, None]
    tot_r, tot_n = _cadena(T, R0, alfa, R25, beta, b, ruido)
    blanca = np.array([np.var(tot_r - sis_r), np.var(tot_n - sis_n), SIGMA_RUIDO[2] ** 2])
    sistem = np.array([np.var(sis_r), np.var(sis_n), np.var(b[2])])
    return dict(R=np.diag(blanca), Sigma_b=np.diag(sistem),
                total=blanca + sistem, cov_sis_rn=float(np.cov(sis_r, sis_n)[0, 1]))


# ----------------------------------------------------------------------
# Q por propagación: parámetros ±10 %, conmutación del termostato y puerta oculta
# ----------------------------------------------------------------------
@dataclass
class ConfigQ:
    kappa_a: float = 1.0          # factores por correlación temporal del error paramétrico
    kappa_param: float = 1.0      # (aire; producto y pared)
    q_piso: tuple = (1e-4, 1e-7, 1e-6)
    puerta_oculta: bool = False
    tasa_puerta_h: float = 0.5
    dur_puerta: tuple = (20.0, 90.0)


def var_conmutacion(p=NOM):
    """Si q cambia entre muestras, el cambio ocurrió en un segundo uniforme 1..10:
    se usa la entrada media y la varianza residual de la energía va a Q_aa."""
    j = np.arange(1, 11)
    return (Q_ON * np.std(j)) ** 2 / p["Ca"] ** 2


def var_puerta(Te, Ta, cfg: ConfigQ, p=NOM):
    """Ruido equivalente por muestra de aperturas no informadas (proceso de Poisson)."""
    a, b = cfg.dur_puerta
    E_D2 = (b ** 3 - a ** 3) / (3 * (b - a))
    dT2 = (p["Gd"] * (Te - Ta) / p["Ca"]) ** 2 * E_D2
    return cfg.tasa_puerta_h / 3600 * DT * dT2


def Q_k(x, u, d, conmuta, cfg: ConfigQ, p=NOM):
    """Q dependiente del punto de operación estimado (la matriz sigue siendo lineal
    en el estado para el filtro; solo cambia su valor de muestra a muestra)."""
    A, B = matrices(d, p)
    f = A @ x + B @ u
    r2 = 2 * (0.1 / math.sqrt(3)) ** 2                  # C y G uniformes ±10 %
    q = r2 * (f * DT) ** 2 * np.array([cfg.kappa_a, cfg.kappa_param, cfg.kappa_param])
    q += np.array(cfg.q_piso)
    if conmuta:
        q[0] += var_conmutacion(p)
    if cfg.puerta_oculta:
        q[0] += var_puerta(u[1], x[0], cfg, p)
    return np.diag(q)


@dataclass
class Entrada:
    """Señales que recibe cualquier estimador en el instante k."""
    t: np.ndarray
    q: np.ndarray
    Te: np.ndarray
    z: np.ndarray            # (K, 3) con NaN si falta
    puerta: np.ndarray | None  # (K,) o None si oculta


def entrada_intervalo(E: Entrada, k):
    """u efectiva y apertura efectiva en el intervalo (k-1, k]."""
    q0, q1 = E.q[k - 1], E.q[k]
    conmuta = q0 != q1
    q_ef = q0 * 0.55 + q1 * 0.45 if conmuta else q0
    d = 0.0 if E.puerta is None else 0.5 * (E.puerta[k - 1] + E.puerta[k])
    return np.array([q_ef, E.Te[k - 1]]), d, conmuta
