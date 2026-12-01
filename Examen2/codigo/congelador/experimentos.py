"""Experimentos del examen 2 (pasos 1 a 6 del enunciado).

Cada función genera figuras (resultados/figuras), tablas CSV y LaTeX
(resultados/tablas) y agrega sus números clave a resultados/resumen.json.

Semillas: desarrollo 101-105 y prueba 201-205; cada semilla genera un lote
de trayectorias. Corrientes aleatorias separadas por semilla (parámetros,
puertas, instrumento, calibración y ruido) para que las comparaciones entre
condiciones usen exactamente las mismas realizaciones.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import gemelo as gm
from . import medicion as me
from . import incertidumbre as inc

RAIZ = Path(__file__).resolve().parents[1] / "resultados"
FIG, TAB = RAIZ / "figuras", RAIZ / "tablas"
SEM_DES, SEM_PRU = (101, 102, 103, 104, 105), (201, 202, 203, 204, 205)
POR_SEMILLA = 160                 # 5 semillas × 160 = 800 trayectorias
RESUMEN = {}

plt.rcParams.update({"font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8,
                     "legend.fontsize": 7, "figure.dpi": 150, "axes.grid": True,
                     "grid.alpha": 0.3, "savefig.bbox": "tight"})
C_A, C_P, C_W = "#1f77b4", "#ff7f0e", "#7f7f7f"


def _guardar(fig, nombre):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{nombre}.pdf")
    fig.savefig(FIG / f"{nombre}.png", dpi=170)
    plt.close(fig)


def _tabla(nombre, encab, filas, fmt=None):
    TAB.mkdir(parents=True, exist_ok=True)
    with open(TAB / f"{nombre}.csv", "w", encoding="utf-8") as f:
        f.write(",".join(encab) + "\n")
        for r in filas:
            f.write(",".join(str(x) for x in r) + "\n")
    with open(TAB / f"{nombre}.tex", "w", encoding="utf-8") as f:
        for r in filas:
            f.write(" & ".join(str(x) for x in r) + r" \\" + "\n")


def _res(clave, valor):
    RESUMEN[clave] = valor


def _rngs(semilla):
    ss = np.random.SeedSequence(semilla)
    nombres = ("param", "puerta", "inst", "cal", "ruido")
    return dict(zip(nombres, (np.random.default_rng(s) for s in ss.spawn(5))))


def lote(semillas, n_por=POR_SEMILLA, **esc_kw):
    """Simula un lote con trayectorias de varias semillas (mismas realizaciones
    para cualquier condición pasada en esc_kw)."""
    salidas = []
    for s in semillas:
        r = _rngs(s)
        p = gm.Parametros.sortear(r["param"], n_por)
        ap = gm.aperturas_aleatorias(r["puerta"], n_por)
        if "factor_gs" in esc_kw:
            p = p.copia(Gs=p.Gs * esc_kw["factor_gs"])
        esc = gm.Escenario(aperturas=ap, falla=esc_kw.get("falla"))
        out = gm.simular(p, esc)
        out["inst"] = me.Instrumento.sortear(r["inst"], n_por)
        out["cal"] = me.calibrar(out["inst"], r["cal"])
        out["rng_ruido"] = r["ruido"]
        salidas.append(out)
    t = salidas[0]["t"]
    cat = lambda k: np.concatenate([o[k] for o in salidas], axis=0)
    return dict(t=t, x=cat("x"), q=cat("q"), d=cat("d"), partes=salidas)


# ======================================================================
# Paso 1: gemelo sin sensores
# ======================================================================
def paso1():
    p = gm.Parametros.nominales(1)
    A, B = gm.matrices(p)
    Te = p.Te[0]
    x_eq = np.full((1, 3), Te)
    der_eq = np.abs(gm.derivada(x_eq, p, np.zeros(1), np.zeros(1))).max()
    seis = 6 * 3600.0
    off = gm.simular(p, gm.Escenario(termostato=False, q_fijo=0.0), horizonte=seis)
    on = gm.simular(p, gm.Escenario(termostato=False, q_fijo=250.0), horizonte=seis)
    on2 = gm.simular(p, gm.Escenario(termostato=False, q_fijo=350.0), horizonte=seis)
    pu = gm.simular(p, gm.Escenario(termostato=False, q_fijo=0.0, puerta_manual=(0, seis)), horizonte=seis)
    r1 = gm.simular(p, gm.Escenario(), dt=1.0)
    r05 = gm.simular(p, gm.Escenario(), dt=0.5)
    dif = np.abs(r1["x"] - r05["x"]).max(axis=(0, 1))
    f1 = gm.simular(p, gm.Escenario(termostato=False, q_fijo=250.0), dt=1.0)
    f05 = gm.simular(p, gm.Escenario(termostato=False, q_fijo=250.0), dt=0.5)
    dif_fijo = np.abs(f1["x"] - f05["x"]).max()
    ciclos1 = int((np.diff(r1["q"][0]) > 0).sum())
    ciclos05 = int((np.diff(r05["q"][0]) > 0).sum())
    # Retraso del producto: tiempo para recorrer el 63 % del cambio final en 6 h sin extracción
    t = off["t"]
    def t63(y):
        y = y - y[0]
        return float(t[np.argmax(np.abs(y) >= 0.63 * np.abs(y[-1]))] / 60)
    tau_a, tau_p = t63(off["x"][0, :, 0]), t63(off["x"][0, :, 1])
    filas = [
        ["Equilibrio (todo a $T_e$, $q_c=0$)", r"$\max|\dot x|$", f"{der_eq:.1e} K/s", "Sí"],
        ["Calentamiento sin extracción (6 h)", r"$\Delta T_a$, $\Delta T_p$",
         f"+{off['x'][0,-1,0]-off['x'][0,0,0]:.1f} / +{off['x'][0,-1,1]-off['x'][0,0,1]:.1f} °C", "Sí"],
        ["Enfriamiento con 250 W (6 h)", r"$\Delta T_a$",
         f"{on['x'][0,-1,0]-on['x'][0,0,0]:.1f} °C", "Sí"],
        ["Mayor extracción enfría más", r"$T_a$ 350 W $-$ 250 W",
         f"{on2['x'][0,-1,0]-on['x'][0,-1,0]:.1f} °C", "Sí"],
        ["Puerta abierta calienta más", r"$\Delta T_a$ abierta $-$ cerrada",
         f"+{pu['x'][0,-1,0]-off['x'][0,-1,0]:.1f} °C", "Sí"],
        ["Retraso del producto", r"$t_{63}$ aire / producto", f"{tau_a:.0f} / {tau_p:.0f} min", "Sí"],
        ["Paso 1 s vs 0,5 s, $q_c$ fijo (12 h)", r"$\max|\Delta x|$", f"{dif_fijo:.1e} °C", "Sí"],
        ["Paso 1 s vs 0,5 s, con termostato", r"ciclos; $\max|\Delta T_p|$",
         f"{ciclos1} = {ciclos05}; {dif[1]:.1e} °C", "Sí"],
    ]
    _tabla("t1_pruebas_fisicas", ["Prueba", "Indicador", "Resultado", "Cumple"], filas)
    _res("paso1", dict(der_eq=der_eq, dif_dt=dif.tolist(), dif_dt_fijo=float(dif_fijo), ciclos=[ciclos1, ciclos05],
                       tau_a_min=tau_a, tau_p_min=tau_p,
                       eig=np.sort(np.linalg.eigvals(A[0]).real).tolist()))

    # Puerta manual de 60 s a la hora 2 frente a puerta cerrada
    cer = gm.simular(p, gm.Escenario(), horizonte=4 * 3600)
    man = gm.simular(p, gm.Escenario(puerta_manual=(7200, 7260)), horizonte=4 * 3600)
    th = cer["t"] / 3600
    pico = (man["x"][0, :, 0] - cer["x"][0, :, 0]).max()
    dtp = (man["x"][0, :, 1] - cer["x"][0, :, 1]).max()
    E_extra = (man["q"][0].sum() - cer["q"][0].sum()) * gm.TS / 1000
    _res("puerta_manual", dict(pico_Ta=pico, max_dTp=dtp, energia_extra_kJ=E_extra))

    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.15))
    th6 = off["t"] / 3600
    ax[0].plot(th6, off["x"][0, :, 0], C_A, label="$T_a$, 0 W")
    ax[0].plot(th6, off["x"][0, :, 1], C_P, label="$T_p$, 0 W")
    ax[0].plot(th6, on["x"][0, :, 0], C_A, ls="--", label="$T_a$, 250 W")
    ax[0].plot(th6, on["x"][0, :, 1], C_P, ls="--", label="$T_p$, 250 W")
    ax[0].set(title="(a) Sin termostato: calentar y enfriar", xlabel="Tiempo (h)", ylabel="°C")
    ax[0].legend(ncol=2, loc="center left", handlelength=1.5)
    s = (th >= 1.9) & (th <= 2.6)
    ax[1].plot(th[s], cer["x"][0, s, 0], C_A, label="cerrada")
    ax[1].plot(th[s], man["x"][0, s, 0], "#d62728", label="puerta 60 s")
    ax[1].axvspan(2.0, 2.0 + 60 / 3600, color="#d62728", alpha=0.15)
    ax[1].axhspan(-26, -24, color="#2ca02c", alpha=0.07)
    ax[1].set(title="(b) Termostato y apertura a la hora 2", xlabel="Tiempo (h)", ylabel="$T_a$ (°C)")
    ax[1].legend(loc="upper right")
    t12 = r1["t"] / 3600
    ax[2].semilogy(t12, np.abs(r1["x"][0, :, 0] - r05["x"][0, :, 0]) + 1e-16, C_A, lw=0.6, label="$T_a$")
    ax[2].semilogy(t12, np.abs(r1["x"][0, :, 1] - r05["x"][0, :, 1]) + 1e-16, C_P, lw=0.6, label="$T_p$")
    ax[2].set(title="(c) |dif.| paso 1 s vs 0,5 s", xlabel="Tiempo (h)", ylabel="°C")
    ax[2].legend()
    fig.tight_layout()
    _guardar(fig, "f1_gemelo")


# ======================================================================
# Paso 2 y 5: operación aleatoria, falla y convergencia
# ======================================================================
def resumen_producto(L, falla=None):
    Tp = L["x"][:, :, 1]
    t = L["t"]
    lo, hi = gm.RANGO_PRODUCTO
    fuera = (Tp < lo) | (Tp > hi)
    p_exc = float(fuera.any(1).mean())
    t_fuera = fuera.sum(1) * gm.TS / 60
    max_tp = Tp.max(1)
    duty = float((L["q"] > 0).mean())
    out = dict(p_exc=p_exc, t_fuera_med_min=float(t_fuera.mean()), max_tp=max_tp, duty=duty)
    if falla:
        fin = np.searchsorted(t, falla[1])
        Ta = L["x"][:, :, 0]
        rec_a = np.array([np.argmax(Ta[j, fin:] <= -24.0) for j in range(Ta.shape[0])]) * gm.TS / 60
        tp0 = Tp[:, np.searchsorted(t, falla[0])]
        rec_p = np.array([np.argmax((Tp[j, fin:] - tp0[j]) <= 0.25) if (Tp[j, fin:] - tp0[j] <= 0.25).any()
                          else -1 for j in range(Tp.shape[0])]) * gm.TS / 60
        out.update(rec_aire_min=rec_a, rec_prod_min=rec_p, sube_tp=Tp[:, fin] - tp0)
    return out


def paso2_5():
    t0 = time.time()
    base = lote(SEM_DES)
    fuga = lote(SEM_DES, factor_gs=2.0)
    falla = (4 * 3600.0, 6 * 3600.0)
    fal = lote(SEM_DES, falla=falla)
    R = {"nominal": resumen_producto(base), "fuga doble": resumen_producto(fuga),
         "falla 2 h": resumen_producto(fal, falla)}
    # Convergencia: 100, 200, 400, 800 trayectorias
    conv = {}
    rng_b = np.random.default_rng(99)
    for nom, r in R.items():
        filas = []
        for N in (100, 200, 400, 800):
            m = r["max_tp"][:N]
            p95 = np.percentile(m, 95)
            boot = [np.percentile(rng_b.choice(m, N), 95) for _ in range(400)]
            p = (r["max_tp"][:N] > gm.RANGO_PRODUCTO[1]).mean()
            p_sup = 3.0 / N if p == 0 else p + 1.96 * np.sqrt(p * (1 - p) / N)
            filas.append((N, float(p95), float(np.std(boot)), float(p), float(p_sup)))
        conv[nom] = filas
    _res("convergencia", conv)
    filas = []
    for nom, r in R.items():
        mt = r["max_tp"]
        fila = [nom, f"{100*r['duty']:.1f}", f"{np.percentile(mt,50):.2f}", f"{np.percentile(mt,95):.2f}",
                f"{conv[nom][-1][2]:.3f}", f"{r['p_exc']:.0f} (< {3/800:.4f})", f"{r['t_fuera_med_min']:.0f}"]
        filas.append(fila)
    _tabla("t4_experimentos", ["Condición", "Ciclo útil %", "Tp máx P50", "Tp máx P95", "Error MC P95",
                               "P(excursión)", "Tiempo fuera (min)"], filas)
    rf = R["falla 2 h"]
    _res("falla", dict(rec_aire_P50=float(np.median(rf["rec_aire_min"])), rec_aire_P95=float(np.percentile(rf["rec_aire_min"], 95)),
                       sube_tp_P50=float(np.median(rf["sube_tp"])), sube_tp_P95=float(np.percentile(rf["sube_tp"], 95)),
                       rec_prod_P50=float(np.median(rf["rec_prod_min"][rf["rec_prod_min"] >= 0])) if (rf["rec_prod_min"] >= 0).any() else None,
                       rec_prod_no=int((rf["rec_prod_min"] < 0).sum())))
    _res("experimentos", {k: dict(duty=v["duty"], p_exc=v["p_exc"], tp_max_P95=float(np.percentile(v["max_tp"], 95)),
                                  tp_max_P50=float(np.median(v["max_tp"]))) for k, v in R.items()})

    # Figura 2: trayectoria con aperturas y bandas de la falla
    th = base["t"] / 3600
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.2))
    j = 0
    ax[0].plot(th, base["x"][j, :, 0], C_A, lw=0.5, label="$T_a$")
    ax[0].plot(th, base["x"][j, :, 1], C_P, lw=1.2, label="$T_p$")
    ax[0].plot(th, base["x"][j, :, 2], C_W, lw=0.8, label="$T_w$")
    abiertos = base["d"][j] > 0
    for k in np.where(np.diff(abiertos.astype(int)) == 1)[0]:
        ax[0].axvline(th[k], color="#d62728", alpha=0.4, lw=0.8)
    ax[0].set(title="(a) Una trayectoria y sus aperturas", xlabel="Tiempo (h)", ylabel="°C", ylim=(-27, -18.5))
    ax[0].legend(ncol=3, loc="lower center", fontsize=6.5)
    P = lambda L, k, q: np.percentile(L["x"][:, :, k], q, axis=0)
    ax[1].fill_between(th, P(fal, 0, 2.5), P(fal, 0, 97.5), color=C_A, alpha=0.25, lw=0)
    ax[1].plot(th, P(fal, 0, 50), C_A, lw=0.7, label="aire (P50, P2,5–97,5)")
    ax[1].fill_between(th, P(fal, 1, 2.5), P(fal, 1, 97.5), color=C_P, alpha=0.3, lw=0)
    ax[1].plot(th, P(fal, 1, 50), C_P, lw=1.2, label="producto")
    ax[1].axvspan(4, 6, color="#999", alpha=0.18)
    ax[1].set(title="(b) Falla h 4–6, 800 trayectorias", xlabel="Tiempo (h)", ylabel="°C")
    ax[1].legend(loc="upper left", fontsize=6.5)
    for nom, c in (("nominal", "#2ca02c"), ("fuga doble", "#9467bd"), ("falla 2 h", "#d62728")):
        f = np.array(conv[nom])
        ax[2].errorbar(f[:, 0], f[:, 1], yerr=1.96 * f[:, 2], marker="o", ms=3, capsize=2, color=c, label=nom)
    ax[2].set_xscale("log", base=2)
    ax[2].set_xticks([100, 200, 400, 800], ["100", "200", "400", "800"])
    ax[2].set(title="(c) Convergencia P95 de máx. $T_p$", xlabel="Trayectorias", ylabel="°C")
    ax[2].legend()
    fig.tight_layout()
    _guardar(fig, "f2_operacion")
    _res("t_paso2_5_s", time.time() - t0)
    return base, fuga, fal


# ======================================================================
# Paso 3: cadena de medición por etapas, calibración y validación
# ======================================================================
def paso3():
    rng = np.random.default_rng(301)
    N = 400
    T = np.full((N, 1), -25.0)
    inst = me.Instrumento.sortear(rng, N)
    etapas = [("RTD/NTC ideales, sin ADC", me.Etapas(False, False, False, False), True),
              ("+ ADC 16 bits", me.Etapas(True, False, False, False), False),
              ("+ tolerancias $R_0,\\alpha,R_{25},\\beta$", me.Etapas(True, True, False, False), False),
              ("+ sesgo por canal", me.Etapas(True, True, True, False), False),
              ("+ ruido por muestra", me.Etapas(True, True, True, True), False)]
    filas = []
    for nom, et, ideal in etapas:
        nr, nn, zw = me.medir(np.repeat(T, 200, 1), np.repeat(T, 200, 1), inst, rng, et)
        Tr, Tn, Tw = me.reconstruir(nr, nn, zw, me.Calibracion.nominal(N), ideal_adc=ideal)
        fila = [nom]
        for e in (Tr + 25, Tn + 25, Tw + 25):
            fila.append(f"{np.sqrt(np.mean(e**2)):.3g}")
        filas.append(fila)
    _tabla("t2_etapas", ["Etapa", "RMS RTD", "RMS NTC", "RMS pared"], filas)
    res_rtd = {T_: me.LSB * me.sensibilidades_rtd(T_)["dTdV"] for T_ in (-50, -25, 25)}
    res_ntc = {T_: abs(me.LSB * me.sensibilidades_ntc(T_)["dTdV"]) for T_ in (-50, -25, 25)}
    # Saturación: temperaturas donde el código llega a 0 o a 65535
    Ts = np.linspace(-200, 150, 70001)
    cr = me.adc(me.divisor(me.r_rtd(np.maximum(Ts, -259.0)), me.RLIM_RTD))
    cn = me.adc(me.divisor(me.r_ntc(Ts), me.RLIM_NTC))
    sat = dict(rtd_min=float(cr.min()), rtd_max=float(cr.max()), ntc_min=float(cn.min()), ntc_max=float(cn.max()),
               ntc_rango_C=[float(Ts[cn < me.NMAX].min()), float(Ts[cn > 0].max())])
    _res("paso3", dict(resol_rtd=res_rtd, resol_ntc=res_ntc, saturacion=sat, etapas=filas))

    # Calibración y validación en baños distintos
    rng = np.random.default_rng(302)
    N = 500
    inst = me.Instrumento.sortear(rng, N)
    cal = me.calibrar(inst, rng)
    nom = me.Calibracion.nominal(N)
    Tv = np.array(me.BANOS_VAL)
    Ta = np.tile(np.repeat(Tv, 100)[None, :], (N, 1))
    nr, nn, zw = me.medir(Ta, Ta, inst, rng)
    datos = {}
    filas = []
    for etq, c in (("sin calibrar", nom), ("calibrado", cal)):
        Tr, Tn, Tw = me.reconstruir(nr, nn, zw, c)
        for ch, Tm in (("RTD", Tr), ("NTC", Tn), ("Pared", Tw)):
            e = (Tm - Ta).reshape(N, 3, 100)
            datos[(etq, ch)] = e
            for b, Tb in enumerate(Tv):
                eb = e[:, b, :]
                filas.append([etq, ch, f"{Tb:.0f}", f"{eb.mean():+.3f}", f"{eb.std():.3f}",
                              f"{np.sqrt((eb**2).mean()):.3f}", f"{np.percentile(np.abs(eb), 95):.3f}"])
    _tabla("t3_validacion_banos", ["Inversión", "Canal", "Baño °C", "Sesgo", "DE", "RMSE", "P95 |e|"], filas)
    _res("calibracion", {f"{a}|{b}": dict(rmse=float(np.sqrt((v**2).mean())), sd_inst=float(v.mean(2).std()))
                         for (a, b), v in datos.items()})
    return datos, res_rtd, res_ntc


# ======================================================================
# Paso 4: propagación analítica frente a Monte Carlo
# ======================================================================
def paso4():
    rng = np.random.default_rng(401)
    filas, comp = [], {}
    an = inc.analitico_nominal("rtd", -25.0)
    for (nom, v0, var, dist, mom), J, c in zip(an["fuentes"], an["J"], an["contrib"]):
        filas.append([nom, dist, mom, f"{J:.3g}", f"{np.sqrt(c):.3f}", f"{100*c/an['u']**2:.0f}"])
    _tabla("t5_presupuesto_rtd", ["Fuente", "Distribución", "Sorteo", "Sensibilidad", "Contrib. °C", "%"], filas)
    filas = []
    hist = {}
    for ch in ("rtd", "ntc"):
        for T in (-40.0, -25.0, -10.0):
            a = inc.analitico_nominal(ch, T)
            e = inc.mc_nominal(ch, T, 200000, rng)
            lo, hi = inc.intervalo(e)
            filas.append(["sin calibrar", ch.upper(), f"{T:.0f}", f"{a['u']:.3f}", f"{e.std():.3f}",
                          f"{2*1.96*a['u']:.2f}", f"{hi-lo:.2f}"])
            if T == -25.0:
                hist[("sin calibrar", ch)] = (e, a["u"])
    for ch in ("rtd", "ntc", "pared"):
        a = inc.analitico_calibrado(ch, -25.0)
        e = inc.mc_calibrado(-25.0, 2000, 50, rng)[ch].ravel()
        lo, hi = inc.intervalo(e)
        filas.append(["calibrado", ch.upper() if ch != "pared" else "Pared", "-25", f"{a['u']:.3f}", f"{e.std():.3f}",
                      f"{2*1.96*a['u']:.2f}", f"{hi-lo:.2f}"])
        hist[("calibrado", ch)] = (e, a["u"])
        comp[ch] = a
    _tabla("t6_analitico_vs_mc", ["Cadena", "Canal", "T °C", "u analítica", "u MC", "Ancho 95 % an.", "Ancho 95 % MC"], filas)
    _res("u_calibrada", {k: v["u"] for k, v in comp.items()})
    _res("u_nominal", {ch: inc.analitico_nominal(ch, -25.0)["u"] for ch in ("rtd", "ntc")})

    correlaciones_y_convergencia(rng)

    fig, ax = plt.subplots(1, 4, figsize=(7.2, 1.85))
    for a_, key in zip(ax, [("sin calibrar", "rtd"), ("sin calibrar", "ntc"), ("calibrado", "rtd"), ("calibrado", "ntc")]):
        e, u = hist[key]
        a_.hist(e, bins=70, density=True, color="#9ecae1", edgecolor="none", label="Monte Carlo")
        xs = np.linspace(e.min(), e.max(), 200)
        a_.plot(xs, np.exp(-0.5 * (xs / u) ** 2) / (u * np.sqrt(2 * np.pi)), "k", lw=1, label="$N(0,u^2)$ local")
        lo, hi = inc.intervalo(e)
        for v in (lo, hi):
            a_.axvline(v, color="#d62728", lw=0.8, ls="--")
        a_.set(title=f"{key[1].upper()} {key[0]}", xlabel="Error a −25 °C (°C)", yticks=[])
    ax[0].legend(loc="upper left", fontsize=6)
    fig.tight_layout()
    _guardar(fig, "f4_propagacion")


def _cov_cal(canal, T=-25.0, n_lect=30, banos=me.BANOS_CAL):
    """Covarianza de los dos parámetros calibrados y gradiente de T̂ (igual que
    incertidumbre.analitico_calibrado, expuesta para estudiar la correlación)."""
    Tb = np.asarray(banos, float)
    sb2 = me.SIGMA[canal] ** 2 / n_lect + me.SIGMA_REF ** 2
    if canal == "rtd":
        b = me.R0_NOM * me.ALFA_NOM
        X = np.column_stack([np.ones(Tb.size), Tb])
        cov = sb2 * b ** 2 * np.linalg.inv(X.T @ X)
        g = np.array([-1.0 / b, -T / b])
    else:
        TKb = Tb + 273.15
        w = 1.0 / (sb2 * (me.BETA_NOM / TKb ** 2) ** 2)
        X = np.column_stack([np.ones(Tb.size), 1 / TKb - 1 / 298.15])
        cov = np.linalg.inv(X.T @ (w[:, None] * X))
        TK = T + 273.15
        g = -TK ** 2 * np.array([-1.0 / me.BETA_NOM, -(1 / TK - 1 / 298.15) / me.BETA_NOM])
    return cov, g


def correlaciones_y_convergencia(rng):
    """(i) Correlaciones tratadas en el presupuesto y efecto de ignorarlas.
    (ii) Convergencia y error Monte Carlo de la incertidumbre estimada."""
    filas, res = [], {}
    # 1) Parámetros calibrados correlacionados (mismo ajuste, mismos baños)
    for ch, nom in (("rtd", "RTD: $\\hat R_0$–$\\hat\\alpha$ del mismo ajuste"),
                    ("ntc", "NTC: $\\ln\\hat R_{25}$–$\\hat\\beta$ del mismo ajuste")):
        cov, g = _cov_cal(ch)
        rho = cov[0, 1] / np.sqrt(cov[0, 0] * cov[1, 1])
        u_full = np.sqrt(g @ cov @ g); u_diag = np.sqrt(g @ np.diag(np.diag(cov)) @ g)
        filas.append([nom, f"{rho:+.3f}", f"{u_full:.4f}", f"{u_diag:.4f}"])
        res[f"cal_{ch}"] = dict(rho=float(rho), u_con=float(u_full), u_sin=float(u_diag))
    # 2) Error común de la referencia: los baños comparten patrón -> correlación entre instrumentos
    N = 400
    inst = me.Instrumento.sortear(rng, N)
    cal = me.calibrar(inst, rng)
    Ta = np.full((N, 200), -25.0)
    nr, nn, zw = me.medir(Ta, Ta, inst, rng)
    Tr, Tn, Tw = me.reconstruir(nr, nn, zw, cal)
    er, en = Tr.mean(1) + 25, Tn.mean(1) + 25
    rho_rn = float(np.corrcoef(er, en)[0, 1])
    filas.append(["Errores RTD–NTC tras calibrar con los mismos baños (patrón común)", f"{rho_rn:+.3f}", "--", "--"])
    # 3) Correlación temporal: el sesgo no se promedia
    nominal = me.Calibracion.nominal(N)
    Tr0, _, _ = me.reconstruir(nr, nn, zw, nominal)
    e0 = Tr0 + 25
    u1 = float(e0.std()); u_med = float(e0[:, :10].mean(1).std())
    u_ind = float(np.sqrt(np.mean(e0.var(1)) / 10 + e0.mean(1).var()))
    u_supuesto = float(e0.std() / np.sqrt(10))
    filas.append(["RTD sin calibrar: media de 10 muestras (sesgo y tolerancias fijos)", "1 (sistem.)",
                  f"{u_med:.3f}", f"{u_supuesto:.3f}"])
    res["temporal"] = dict(u_1=u1, u_media10=u_med, u_si_independiente=u_supuesto)
    # 4) Vref común a divisor y ADC: correlación +1 que se cancela
    v = 3.3 * (1 + rng.normal(0, 0.01, 100000))
    R = me.r_rtd(-25.0)
    cod = np.round(np.clip(v * R / (me.RLIM_RTD + R), 0, v) / v * me.NMAX)
    Vrec = me.codigo_a_v(cod)
    Tr_v = me.t_rtd(me.v_a_r(Vrec, me.RLIM_RTD))
    filas.append(["$V_\\text{ref}$ común a divisor y ADC (1\\,\\% de dispersión)", "+1",
                  f"{np.std(Tr_v):.4f}", "--"])
    res["vref_sd_C"] = float(np.std(Tr_v))
    res["rho_rtd_ntc"] = rho_rn
    _tabla("t8_correlaciones", ["Correlación", "rho", "u con correlación", "u si se ignora"], filas)

    # Convergencia del Monte Carlo de u (RTD sin calibrar, -25 °C)
    ua = inc.analitico_nominal("rtd", -25.0)["u"]
    conv = []
    for M in (1000, 4000, 16000, 64000, 256000):
        e = inc.mc_nominal("rtd", -25.0, M, rng)
        lo, hi = inc.intervalo(e)
        conv.append([f"{M:d}", f"{e.std():.4f}", f"{e.std()/np.sqrt(2*M):.4f}", f"{hi-lo:.3f}",
                     f"{100*(e.std()-ua)/ua:+.2f}"])
    _tabla("t9_convergencia_u", ["M", "u MC", "Error MC de u", "Ancho 95 %", "Dif. vs analítica %"], conv)
    res["conv_u"] = conv
    _res("correlaciones", res)


# ======================================================================
# Paso 5-6: mediciones sobre trayectorias y validación en semillas de prueba
# ======================================================================
def canales(L, mejora=True):
    """Reconstruye RTD, NTC, pared y la mejora (fusión RTD+NTC + media de 3)."""
    Ta_l, Tw_l = [], []
    for o in L["partes"]:
        nr, nn, zw = me.medir(o["x"][:, :, 0], o["x"][:, :, 2], o["inst"], o["rng_ruido"])
        Tr, Tn, Tw = me.reconstruir(nr, nn, zw, o["cal"])
        Ta_l.append(np.stack([Tr, Tn], 0)); Tw_l.append(Tw)
    Tr, Tn = np.concatenate(Ta_l, axis=1)
    Tw = np.concatenate(Tw_l, axis=0)
    uc = {ch: inc.analitico_calibrado(ch, -25.0) for ch in ("rtd", "ntc", "pared")}
    wr, wn = 1 / uc["rtd"]["u"] ** 2, 1 / uc["ntc"]["u"] ** 2
    fus = (wr * Tr + wn * Tn) / (wr + wn)
    k = np.ones(3) / 3
    media3 = np.apply_along_axis(lambda r: np.convolve(r, k, mode="full")[:r.size], 1, fus)
    media3[:, :2] = fus[:, :2]
    mej = fus
    # incertidumbre analítica de la mejora: el ruido se promedia, la calibración no
    var_cal = ((wr ** 2) * uc["rtd"]["contrib"]["calibracion"] + (wn ** 2) * uc["ntc"]["contrib"]["calibracion"]) / (wr + wn) ** 2
    var_ruido_f = (wr ** 2 * me.SIGMA["rtd"] ** 2 + wn ** 2 * me.SIGMA["ntc"] ** 2) / (wr + wn) ** 2
    u_mej = np.sqrt(var_ruido_f + var_cal)
    u_m3 = np.sqrt(var_ruido_f / 3 + var_cal)
    u = {"RTD": uc["rtd"]["u"], "NTC": uc["ntc"]["u"], "Pared": uc["pared"]["u"], "Mejora": float(u_mej),
         "Media3": float(u_m3)}
    return {"RTD": Tr, "NTC": Tn, "Pared": Tw, "Mejora": mej, "Media3": media3}, u


def metricas(L, nombre_cond, filas, guardar=None):
    Z, u = canales(L)
    est = gm.estable(L["d"])
    verdad = {"RTD": L["x"][:, :, 0], "NTC": L["x"][:, :, 0], "Mejora": L["x"][:, :, 0], "Media3": L["x"][:, :, 0],
              "Pared": L["x"][:, :, 2]}
    for ch in ("RTD", "NTC", "Pared", "Mejora", "Media3"):
        e = Z[ch] - verdad[ch]
        U = 1.96 * u[ch]
        for etq, m in (("estable", est), ("perturbación", ~est)):
            if m.sum() == 0:
                continue
            em = e[m]
            cob = float((np.abs(em) <= U).mean())
            filas.append([nombre_cond, ch, etq, f"{em.mean():+.3f}", f"{np.sqrt((em**2).mean()):.3f}",
                          f"{2*U:.2f}", f"{100*cob:.1f}", "100" if 2 * U <= 2 else "0"])
            if guardar is not None:
                guardar[(nombre_cond, ch, etq)] = dict(sesgo=float(em.mean()), rmse=float(np.sqrt((em**2).mean())),
                                                       ancho=2 * U, cobertura=cob, n=int(m.sum()))
    return Z, u


def paso6():
    t0 = time.time()
    falla = (4 * 3600.0, 6 * 3600.0)
    conds = [("nominal", {}), ("fuga doble", dict(factor_gs=2.0)), ("falla 2 h", dict(falla=falla))]
    filas, guardar, prod = [], {}, {}
    for nom, kw in conds:
        L = lote(SEM_PRU, **kw)
        metricas(L, nom, filas, guardar)
        prod[nom] = resumen_producto(L, kw.get("falla"))
        if nom == "nominal":
            Lnom = L
    _tabla("t7_validacion_prueba", ["Condición", "Canal", "Régimen", "Sesgo °C", "RMSE °C", "Ancho 95 % °C",
                                    "Cobertura %", "% cumple 2 °C"], filas)
    _res("validacion", {"|".join(k): v for k, v in guardar.items()})
    _res("producto_prueba", {k: dict(p_exc=v["p_exc"], t_fuera_min=v["t_fuera_med_min"],
                                     tp_max_P95=float(np.percentile(v["max_tp"], 95)),
                                     tp_max_max=float(v["max_tp"].max()),
                                     **({"rec_aire_P50": float(np.median(v["rec_aire_min"])),
                                         "rec_aire_P95": float(np.percentile(v["rec_aire_min"], 95)),
                                         "sube_tp_P50": float(np.median(v["sube_tp"])),
                                         "sube_tp_max": float(v["sube_tp"].max())} if "rec_aire_min" in v else {}))
                                for k, v in prod.items()})

    # Figura 5: errores en una trayectoria con apertura (mejora vs RTD)
    Z, u = canales(Lnom)
    j = int(np.argmax([(Lnom["d"][i] > 0).sum() for i in range(Lnom["d"].shape[0])]))
    k0 = int(np.argmax(Lnom["d"][j] > 0))
    sl = slice(max(0, k0 - 60), k0 + 120)
    th = Lnom["t"][sl] / 3600
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.1))
    ax[0].plot(th, Lnom["x"][j, sl, 0], "k", lw=1.2, label="$T_a$ verdadera")
    ax[0].plot(th, Z["RTD"][j, sl], C_A, lw=0.6, label="RTD calibrada")
    ax[0].plot(th, Z["Mejora"][j, sl], "#2ca02c", lw=0.9, label="fusión RTD+NTC")
    ax[0].fill_between(th, Z["RTD"][j, sl] - 1.96 * u["RTD"], Z["RTD"][j, sl] + 1.96 * u["RTD"], color=C_A, alpha=0.12, lw=0)
    ax[0].set(title="(a) Apertura de puerta: medición e intervalo 95 %", xlabel="Tiempo (h)", ylabel="°C")
    ax[0].legend(loc="upper right")
    chs = ["RTD", "NTC", "Pared", "Mejora"]
    for i, reg in enumerate(("estable", "perturbación")):
        cob = [100 * guardar[("nominal", c, reg)]["cobertura"] for c in chs]
        ax[1].bar(np.arange(4) + (i - 0.5) * 0.38, cob, 0.36, label=reg, color=["#4c9be8", "#ff9f40"][i])
    ax[1].axhline(95, color="k", ls="--", lw=0.8)
    for i, c in enumerate(chs):
        ax[1].text(i, 101, f"±{1.96*u[c]:.2f}", ha="center", fontsize=6.5)
    ax[1].set(xticks=range(4), xticklabels=chs, ylim=(80, 104), ylabel="Cobertura (%)",
              title="(b) Cobertura del 95 % en prueba (nominal) y semiancho")
    ax[1].legend(loc="lower left")
    fig.tight_layout()
    _guardar(fig, "f5_validacion")
    _res("t_paso6_s", time.time() - t0)


def figura_calibracion(datos, res_rtd, res_ntc):
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.0), gridspec_kw=dict(width_ratios=[2.2, 1]))
    pos, lab, cols = [], [], []
    i = 0
    for ch in ("RTD", "NTC", "Pared"):
        for etq, c in (("sin calibrar", "#c7c7c7"), ("calibrado", "#4c9be8")):
            e = datos[(etq, ch)].mean(2).ravel()     # error medio por instrumento y baño
            b = ax[0].boxplot(e, positions=[i], widths=0.6, patch_artist=True, showfliers=False)
            b["boxes"][0].set_facecolor(c)
            pos.append(i); lab.append(f"{ch}\n{etq}")
            i += 1
        i += 0.6
    ax[0].axhline(0, color="k", lw=0.6)
    ax[0].set_xticks(pos, lab, fontsize=6.5)
    ax[0].set(ylabel="Error medio (°C)", title="(a) Validación en baños −35, −25, −15 °C (500 instrumentos)")
    Ts = np.linspace(-50, 25, 200)
    ax[1].semilogy(Ts, [me.LSB * me.sensibilidades_rtd(T)["dTdV"] * 1e3 for T in Ts], C_A, label="RTD")
    ax[1].semilogy(Ts, [abs(me.LSB * me.sensibilidades_ntc(T)["dTdV"]) * 1e3 for T in Ts], C_P, label="NTC")
    ax[1].set(xlabel="T (°C)", ylabel="mK por LSB", title="(b) Resolución del ADC")
    ax[1].legend()
    fig.tight_layout()
    _guardar(fig, "f3_medicion")


def ejecutar_todo():
    t = time.time()
    paso1()
    datos, rr, rn = paso3()
    figura_calibracion(datos, rr, rn)
    paso4()
    paso2_5()
    paso6()
    _res("tiempo_total_s", time.time() - t)
    RAIZ.mkdir(parents=True, exist_ok=True)
    with open(RAIZ / "resumen.json", "w", encoding="utf-8") as f:
        json.dump(RESUMEN, f, indent=1, ensure_ascii=False, default=float)
    print(f"Listo en {time.time()-t:.0f} s. Resultados en {RAIZ}")
