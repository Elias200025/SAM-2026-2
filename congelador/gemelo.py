"""Gemelo digital térmico del congelador de medicamentos (separata, ecs. 1-3).

Estados x = [Ta, Tp, Tw] (°C), entradas u = [qc (W térmicos), Te (°C)],
puerta d(t) ∈ {0, 1}. La integración es RK4 vectorizada: N trayectorias
(con parámetros distintos) avanzan a la vez.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

# ----------------------------------------------------------------------
# Parámetros nominales (separata, tabla "Parámetros nominales")
# ----------------------------------------------------------------------
NOMINAL = dict(Ca=6000.0, Cp=60000.0, Cw=30000.0,      # J/K
               Gaw=8.0, Gap=3.0, Gwe=0.8,               # W/K
               Gs=0.15, Gd=12.0)                        # W/K
TE_NOM = 25.0                                           # °C
X0 = np.array([-25.0, -25.0, -20.45])                   # °C
Q_ON = 250.0                                            # W térmicos
T_ON, T_OFF = -24.0, -26.0                              # termostato
HORIZONTE = 12 * 3600.0                                 # s
TS = 10.0                                               # adquisición (s)
RANGO_PRODUCTO = (-50.0, -15.0)


@dataclass
class Parametros:
    """Parámetros térmicos de N trayectorias (arreglos de forma (N,))."""
    Ca: np.ndarray
    Cp: np.ndarray
    Cw: np.ndarray
    Gaw: np.ndarray
    Gap: np.ndarray
    Gwe: np.ndarray
    Gs: np.ndarray
    Gd: np.ndarray
    Te: np.ndarray

    @property
    def n(self) -> int:
        return self.Ca.size

    @classmethod
    def nominales(cls, n: int = 1, Te: float = TE_NOM) -> "Parametros":
        return cls(**{k: np.full(n, v) for k, v in NOMINAL.items()}, Te=np.full(n, Te))

    @classmethod
    def sortear(cls, rng: np.random.Generator, n: int) -> "Parametros":
        """Una vez por trayectoria: C y G uniformes ±10 %, Te uniforme [23, 27] °C."""
        d = {k: v * rng.uniform(0.9, 1.1, n) for k, v in NOMINAL.items()}
        return cls(**d, Te=rng.uniform(23.0, 27.0, n))

    def copia(self, **cambios) -> "Parametros":
        d = {k: np.array(getattr(self, k), copy=True) for k in self.__dataclass_fields__}
        for k, v in cambios.items():
            d[k] = v
        return Parametros(**d)


def matrices(p: Parametros, d: float = 0.0):
    """A(d) (N,3,3) y B(d) (N,3,2) de la separata (ec. 4)."""
    g = p.Gs + p.Gd * d
    n = p.n
    A = np.zeros((n, 3, 3))
    A[:, 0, 0] = -(p.Gaw + p.Gap + g) / p.Ca
    A[:, 0, 1] = p.Gap / p.Ca
    A[:, 0, 2] = p.Gaw / p.Ca
    A[:, 1, 0] = p.Gap / p.Cp
    A[:, 1, 1] = -p.Gap / p.Cp
    A[:, 2, 0] = p.Gaw / p.Cw
    A[:, 2, 2] = -(p.Gwe + p.Gaw) / p.Cw
    B = np.zeros((n, 3, 2))
    B[:, 0, 0] = -1.0 / p.Ca
    B[:, 0, 1] = g / p.Ca
    B[:, 2, 1] = p.Gwe / p.Cw
    return A, B


def derivada(x, p: Parametros, q, d):
    """ẋ para estados x (N,3), extracción q (N,), puerta d (N,)."""
    Ta, Tp, Tw = x[:, 0], x[:, 1], x[:, 2]
    g = p.Gs + p.Gd * d
    dTa = (p.Gaw * (Tw - Ta) + p.Gap * (Tp - Ta) + g * (p.Te - Ta) - q) / p.Ca
    dTp = p.Gap * (Ta - Tp) / p.Cp
    dTw = (p.Gwe * (p.Te - Tw) + p.Gaw * (Ta - Tw)) / p.Cw
    return np.stack([dTa, dTp, dTw], axis=1)


# ----------------------------------------------------------------------
# Aperturas de puerta
# ----------------------------------------------------------------------
def aperturas_aleatorias(rng: np.random.Generator, n: int, horizonte=HORIZONTE,
                         tasa_h=0.5, dur=(20.0, 90.0)) -> list[list[tuple]]:
    """Esperas exponenciales (0,5 aperturas/h); la siguiente espera empieza al cerrar."""
    out = []
    for _ in range(n):
        lst, t = [], rng.exponential(3600.0 / tasa_h)
        while t < horizonte:
            fin = t + rng.uniform(*dur)
            lst.append((t, fin))
            t = fin + rng.exponential(3600.0 / tasa_h)
        out.append(lst)
    return out


@dataclass
class Escenario:
    termostato: bool = True
    q_fijo: float | None = None          # si no hay termostato
    puerta_manual: tuple | None = None   # (inicio_s, fin_s) para todas
    aperturas: list | None = None        # lista por trayectoria
    falla: tuple | None = None           # (inicio_s, fin_s) sin refrigeración
    estado_inicial: np.ndarray | None = None
    q_inicial_on: bool = False


def _puerta_en(t, esc: Escenario, n):
    d = np.zeros(n)
    if esc.puerta_manual and esc.puerta_manual[0] <= t < esc.puerta_manual[1]:
        d[:] = 1.0
    if esc.aperturas is not None:
        for j, lst in enumerate(esc.aperturas):
            for a, b in lst:
                if a <= t < b:
                    d[j] = 1.0
                    break
                if a > t:
                    break
    return d


def simular(p: Parametros, esc: Escenario = Escenario(), dt: float = 1.0,
            horizonte: float = HORIZONTE, ts: float = TS):
    """Integra N trayectorias con RK4 y devuelve muestras cada `ts` segundos.

    Devuelve dict con t (M,), x (N, M, 3), q (N, M), d (N, M).
    La puerta y la extracción se mantienen constantes dentro de cada paso.
    """
    n = p.n
    pasos = int(round(horizonte / dt))
    cada = int(round(ts / dt))
    x = np.tile(X0 if esc.estado_inicial is None else esc.estado_inicial, (n, 1)).astype(float)
    on = np.full(n, esc.q_inicial_on)
    # Puerta precalculada por paso (más rápido que buscar en cada evaluación)
    puerta = _tabla_puerta(esc, n, pasos, dt)
    M = pasos // cada + 1
    T, X, Q, D = np.zeros(M), np.zeros((n, M, 3)), np.zeros((n, M)), np.zeros((n, M))
    m = 0
    for k in range(pasos + 1):
        t = k * dt
        if esc.termostato:
            on = np.where(x[:, 0] >= T_ON, True, np.where(x[:, 0] <= T_OFF, False, on))
            q = np.where(on, Q_ON, 0.0)
        else:
            q = np.full(n, esc.q_fijo if esc.q_fijo is not None else 0.0)
        if esc.falla and esc.falla[0] <= t < esc.falla[1]:
            q = np.zeros(n)
        d = puerta[k] if puerta is not None else np.zeros(n)
        if k % cada == 0:
            T[m], X[:, m], Q[:, m], D[:, m] = t, x, q, d
            m += 1
        if k == pasos:
            break
        k1 = derivada(x, p, q, d)
        k2 = derivada(x + 0.5 * dt * k1, p, q, d)
        k3 = derivada(x + 0.5 * dt * k2, p, q, d)
        k4 = derivada(x + dt * k3, p, q, d)
        x = x + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
    return dict(t=T, x=X, q=Q, d=D)


def _tabla_puerta(esc: Escenario, n, pasos, dt):
    if esc.puerta_manual is None and esc.aperturas is None:
        return None
    tabla = np.zeros((pasos + 1, n), dtype=np.float32)
    if esc.puerta_manual:
        a, b = esc.puerta_manual
        tabla[int(np.ceil(a / dt)):int(np.ceil(b / dt)), :] = 1.0
    if esc.aperturas is not None:
        for j, lst in enumerate(esc.aperturas):
            for a, b in lst:
                tabla[int(np.ceil(a / dt)):min(pasos + 1, int(np.ceil(b / dt))), j] = 1.0
    return tabla


def estable(d: np.ndarray, ts: float = TS, minutos: float = 10.0) -> np.ndarray:
    """Máscara de operación estable: puerta cerrada al menos `minutos` (separata).

    Antes de la primera apertura se cuenta desde t = 0.
    """
    M = d.shape[1]
    idx = np.arange(M)[None, :]
    ultima = np.where(d > 0, idx, -10**9)
    ultima = np.maximum.accumulate(ultima, axis=1)
    ultima = np.where(ultima < 0, -int(round(minutos * 60 / ts)) - 1, ultima)
    return (idx - ultima) * ts > minutos * 60
