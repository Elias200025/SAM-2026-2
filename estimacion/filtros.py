"""Kalman lineal (forma de Joseph) y filtro de partículas bootstrap.

Ambos reciben exactamente la misma `Entrada`, el mismo modelo discreto, la misma
Q_k y la misma R. Ninguno lee la verdad del simulador.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from . import modelo as mo


@dataclass
class Info:
    """Información inicial común a ambos filtros."""
    x0: np.ndarray
    P0: np.ndarray
    R: np.ndarray
    Sigma_b: np.ndarray      # covarianza del error sistemático de medición (consider)
    cfgQ: mo.ConfigQ


def _filas(z):
    return np.where(~np.isnan(z))[0]


def kalman(E: mo.Entrada, info: Info):
    K_ = E.t.size
    disc = mo.Discretizador()
    x, P = info.x0.copy(), info.P0.copy()
    D = np.zeros((3, 3))                 # sensibilidad del estado estimado al sesgo
    X = np.zeros((K_, 3)); Pd = np.zeros((K_, 3)); Vc = np.zeros(K_)
    inn = np.full((K_, 3), np.nan); S_d = np.full((K_, 3), np.nan); nis = np.full(K_, np.nan)
    fallas = 0
    t0 = time.perf_counter()
    for k in range(K_):
        if k > 0:
            u, d, conm = mo.entrada_intervalo(E, k)
            F, Bd = disc(d)
            Q = mo.Q_k(x, u, d, conm, info.cfgQ)
            x = F @ x + Bd @ u
            P = F @ P @ F.T + Q
            D = F @ D
        idx = _filas(E.z[k])
        if idx.size:
            Hk, Rk = mo.H[idx], info.R[np.ix_(idx, idx)]
            e = E.z[k, idx] - Hk @ x
            S = Hk @ P @ Hk.T + Rk
            S = 0.5 * (S + S.T)
            Kg = np.linalg.solve(S, Hk @ P).T          # K = P Hᵀ S⁻¹ sin invertir
            x = x + Kg @ e
            IKH = np.eye(3) - Kg @ Hk
            P = IKH @ P @ IKH.T + Kg @ Rk @ Kg.T       # Joseph
            Emat = np.zeros((idx.size, 3)); Emat[np.arange(idx.size), idx] = 1.0
            D = IKH @ D + Kg @ Emat
            inn[k, idx] = e
            S_d[k, idx] = np.diag(S)
            nis[k] = float(e @ np.linalg.solve(S, e)) / idx.size
        if not np.all(np.isfinite(P)) or np.min(np.linalg.eigvalsh(P)) <= 0:
            fallas += 1
            P = 0.5 * (P + P.T) + 1e-9 * np.eye(3)
        X[k], Pd[k] = x, np.diag(P)
        Vc[k] = D[1] @ info.Sigma_b @ D[1]
    costo = (time.perf_counter() - t0) / K_
    return dict(x=X, Pdiag=Pd, var_cons=Vc, innov=inn, S=S_d, nis=nis, fallas=fallas, costo=costo)


def _pct_ponderado(v, w, qs):
    o = np.argsort(v)
    c = np.cumsum(w[o]); c /= c[-1]
    return np.interp(qs, c, v[o])


def _sistematico(w, rng):
    N = w.size
    pos = (rng.random() + np.arange(N)) / N
    c = np.cumsum(w); c[-1] = 1.0
    return np.searchsorted(c, pos)


def particulas(E: mo.Entrada, info: Info, N: int, semilla: int, var_cons=None, umbral_log=-50.0,
               regularizar=False):
    """PF bootstrap. var_cons: varianza consider de Tp (del KF, mismo modelo y
    mismas ganancias en el caso lineal) para sumar el error sistemático.
    regularizar: tras remuestrear, núcleo de Liu-West (conserva media y covarianza
    ponderadas) para evitar el empobrecimiento en estados con Q muy pequeña."""
    h2 = (4.0 / ((3 + 2) * N)) ** (2.0 / (3 + 4))          # ancho de Silverman, d = 3
    a_lw = np.sqrt(1.0 - h2)
    rng = np.random.default_rng(semilla)
    K_ = E.t.size
    disc = mo.Discretizador()
    L0 = np.linalg.cholesky(info.P0)
    Xp = info.x0 + rng.standard_normal((N, 3)) @ L0.T
    logw = np.full(N, -np.log(N))
    X = np.zeros((K_, 3)); lo = np.zeros(K_); hi = np.zeros(K_)
    neff = np.full(K_, float(N)); remu = np.zeros(K_, bool)
    sin_ver = 0; fallas = 0
    t0 = time.perf_counter()
    for k in range(K_):
        if k > 0:
            u, d, conm = mo.entrada_intervalo(E, k)
            F, Bd = disc(d)
            xm = np.exp(logw - logw.max()); xm /= xm.sum()
            Q = mo.Q_k(xm @ Xp, u, d, conm, info.cfgQ)    # misma Q_k que el KF (en la media)
            Xp = Xp @ F.T + Bd @ u + rng.standard_normal((N, 3)) * np.sqrt(np.diag(Q))
        idx = _filas(E.z[k])
        if idx.size:
            e = E.z[k, idx][None, :] - Xp @ mo.H[idx].T          # (N, m)
            r = np.diag(info.R)[idx]
            ll = -0.5 * np.sum(e ** 2 / r, axis=1)
            if ll.max() < umbral_log:
                # Todas las verosimilitudes son prácticamente nulas: el dato es
                # incompatible con todas las partículas. Se omite la actualización
                # (se conservan los pesos) y se registra el evento.
                sin_ver += 1
            else:
                logw = logw + ll
                logw -= logw.max()
                w = np.exp(logw); w /= w.sum()
                logw = np.log(np.maximum(w, 1e-300))
        w = np.exp(logw - logw.max()); w /= w.sum()
        if not np.all(np.isfinite(w)):
            fallas += 1
            w = np.full(N, 1.0 / N); logw = np.log(w)
        neff[k] = 1.0 / np.sum(w ** 2)
        X[k] = w @ Xp
        lo[k], hi[k] = _pct_ponderado(Xp[:, 1], w, [0.025, 0.975])     # antes de remuestrear
        if idx.size and neff[k] < N / 2:
            if regularizar:
                mu = w @ Xp
                C = (Xp - mu).T @ ((Xp - mu) * w[:, None]) + 1e-12 * np.eye(3)
                Xp = Xp[_sistematico(w, rng)]
                Xp = a_lw * Xp + (1 - a_lw) * mu + rng.standard_normal((N, 3)) @ (np.sqrt(h2) * np.linalg.cholesky(C)).T
            else:
                Xp = Xp[_sistematico(w, rng)]
            logw = np.full(N, -np.log(N))
            remu[k] = True
    costo = (time.perf_counter() - t0) / K_
    if var_cons is not None:                       # ensanchar con el error sistemático
        c = X[:, 1]
        hl, hh = c - lo, hi - c
        hc2 = (1.96 ** 2) * var_cons
        lo, hi = c - np.sqrt(hl ** 2 + hc2), c + np.sqrt(hh ** 2 + hc2)
    return dict(x=X, lo=lo, hi=hi, neff=neff, remuestreos=remu, sin_verosimilitud=sin_ver,
                fallas=fallas, costo=costo)
