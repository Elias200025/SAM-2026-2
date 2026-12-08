"""Experimentos del examen 3: Kalman lineal frente a partículas bootstrap.

Flujo: (1) generar datos con el simulador de referencia, (2) R por propagación y
observabilidad, (3) ajuste de Q SOLO con semillas de desarrollo 101-105 y cierre
de la configuración en config.json, (4) evaluación en prueba 201-205, (5) figuras,
tablas y resumen.json.  Uso: python experimentos.py [--rapido]
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from estimacion import modelo as mo, filtros as fi, datos as da

RAIZ = Path(__file__).resolve().parent
RES = RAIZ / "resultados"; FIG = RES / "figuras"; TAB = RES / "tablas"
DES, PRU = range(101, 106), range(201, 206)
LIM_AUX = -24.0                       # límite auxiliar solo para ejercitar la lógica de alarma
RESUMEN = {}
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8.5, "legend.fontsize": 6.8, "figure.dpi": 150,
                     "axes.grid": True, "grid.alpha": 0.3, "savefig.bbox": "tight"})


def guardar(fig, n):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{n}.pdf"); fig.savefig(FIG / f"{n}.png", dpi=170); plt.close(fig)


def tabla(n, enc, filas):
    TAB.mkdir(parents=True, exist_ok=True)
    with open(TAB / f"{n}.csv", "w", encoding="utf-8") as f:
        f.write(",".join(enc) + "\n")
        for r in filas:
            f.write(",".join(str(x) for x in r) + "\n")
    with open(TAB / f"{n}.tex", "w", encoding="utf-8") as f:
        for r in filas:
            f.write(" & ".join(str(x) for x in r) + r" \\" + "\n")


def estable(puerta, minutos=10):
    """Puerta cerrada al menos 10 min (solo evaluación, usa la puerta real)."""
    n = int(minutos * 60 / mo.DT)
    abierta = puerta > 0
    ult = np.where(abierta, np.arange(abierta.size), -10 ** 9)
    ult = np.maximum.accumulate(ult)
    return (np.arange(abierta.size) - ult) > n


def info_base(R, cfg):
    return fi.Info(x0=mo.X0.copy(), P0=np.diag([0.25 ** 2] * 3), R=R["R"], Sigma_b=R["Sigma_b"], cfgQ=cfg)


def cfg_para(esc, ka, kp):
    return mo.ConfigQ(kappa_a=ka, kappa_param=kp, puerta_oculta=(esc == "puerta_oculta"))


# ----------------------------------------------------------------------
def preparar():
    t = time.time()
    for s, e in itertools.product(list(DES) + list(PRU), da.ESCENARIOS):
        da.generar(s, e)
    # Convergencia temporal del simulador: dt 1 s frente a 0,5 s
    da.generar(101, "nominal", dt=0.5, carpeta=da.DATOS / "dt05")
    v1, v05 = da.verdad(101, "nominal"), da.verdad(101, "nominal", carpeta=da.DATOS / "dt05")
    dif = {k: float(np.max(np.abs(v1[k] - v05[k]))) for k in ("T_aire_C", "T_producto_C", "T_pared_C")}
    rango, sv = mo.observabilidad()
    R = mo.propagar_R()
    F0, B0 = mo.discretizar(0.0)
    RESUMEN["preparacion"] = dict(dif_dt=dif, rango_O=rango, sv_O=sv.tolist(),
                                  R_sd=np.sqrt(np.diag(R["R"])).tolist(),
                                  sis_sd=np.sqrt(np.diag(R["Sigma_b"])).tolist(),
                                  F=F0.tolist(), Bd=B0.tolist(), var_conm=mo.var_conmutacion(),
                                  eig_F=np.sort(np.abs(np.linalg.eigvals(F0))).tolist(), t_s=time.time() - t)
    filas = [["RTD aire", f"{np.sqrt(R['R'][0,0]):.3f}", f"{np.sqrt(R['Sigma_b'][0,0]):.3f}", f"{np.sqrt(R['total'][0]):.3f}"],
             ["NTC aire", f"{np.sqrt(R['R'][1,1]):.3f}", f"{np.sqrt(R['Sigma_b'][1,1]):.3f}", f"{np.sqrt(R['total'][1]):.3f}"],
             ["Pared", f"{np.sqrt(R['R'][2,2]):.3f}", f"{np.sqrt(R['Sigma_b'][2,2]):.3f}", f"{np.sqrt(R['total'][2]):.3f}"]]
    tabla("t1_R", ["Canal", "Blanca (R)", "Sistemática", "Total"], filas)
    return R


def evaluar_kf(E, V, info):
    k = fi.kalman(E, info)
    tp = V["T_producto_C"]
    U = 1.96 * np.sqrt(k["Pdiag"][:, 1] + k["var_cons"])
    return k, k["x"][:, 1] - U, k["x"][:, 1] + U


def ajuste(R):
    """Selección de (kappa_a, kappa_p) con desarrollo: el menor kappa_a y luego el menor
    kappa_p con cobertura media >= 95 % y >= 90 % por semilla en los 4 escenarios."""
    datos = {(s, e): (da.mediciones(s, e), da.verdad(s, e)) for s in DES for e in da.ESCENARIOS}
    filas, cand = [], []
    for ka, kp in itertools.product([1, 1e2, 1e3, 1e4, 1e5], [1, 30, 300]):
        cov_min, cov_med, anchos, rm, nis_a = [], [], [], [], []
        for e in da.ESCENARIOS:
            c = []
            for s in DES:
                E, V = datos[(s, e)]
                k, lo, hi = evaluar_kf(E, V, info_base(R, cfg_para(e, ka, kp)))
                tp = V["T_producto_C"]
                c.append(np.mean((tp >= lo) & (tp <= hi))); anchos.append(np.mean(hi - lo))
                rm.append(np.mean((k["x"][:, 1] - tp) ** 2))
                nis_a.append(np.nanmean(k["innov"][:, 0] ** 2 / k["S"][:, 0]))
            cov_min.append(min(c)); cov_med.append(np.mean(c))
        ok = min(cov_med) >= 0.95 and min(cov_min) >= 0.90
        filas.append([f"{ka:g}", f"{kp:g}", f"{100*min(cov_med):.1f}", f"{100*min(cov_min):.1f}",
                      f"{np.mean(anchos):.2f}", f"{np.sqrt(np.mean(rm)):.3f}", f"{np.mean(nis_a):.2f}", "sí" if ok else "no"])
        if ok:
            cand.append((ka, kp))
    ka, kp = sorted(cand)[0]
    tabla("t2_ajuste_desarrollo", ["kappa_a", "kappa_p", "Cob. media mín. %", "Cob. semilla mín. %",
                                   "Ancho medio", "RMSE Tp", "NIS RTD", "Cumple"], filas)
    conf = dict(kappa_a=ka, kappa_param=kp, P0_sd=0.25, x0=mo.X0.tolist(), N_particulas=[200, 1000],
                umbral_log_verosimilitud=-50.0, criterio="menor kappa_a y kappa_p con cobertura media >= 95 % "
                "y >= 90 % por semilla en desarrollo", semillas_desarrollo=list(DES), semillas_prueba=list(PRU))
    with open(RAIZ / "config.json", "w", encoding="utf-8") as f:
        json.dump(conf, f, indent=1)
    RESUMEN["ajuste"] = conf
    return conf


def alarma(lo, hi, tp, limites):
    a, b = limites
    clase = np.where((lo >= a) & (hi <= b), 0, np.where((hi < a) | (lo > b), 2, 1))   # 0 dentro, 1 indet., 2 fuera
    fuera_v = (tp < a) | (tp > b)
    fa = int(np.sum((clase == 2) & ~fuera_v)); om = int(np.sum((clase == 0) & fuera_v))
    dem = None
    if fuera_v.any():
        k0 = int(np.argmax(fuera_v))
        k2 = np.where(clase[k0:] == 2)[0]
        dem = float(k2[0] * mo.DT / 60) if k2.size else float("nan")
    return dict(dentro=float(np.mean(clase == 0)), indet=float(np.mean(clase == 1)), fuera=float(np.mean(clase == 2)),
                falsas=fa, omisiones=om, demora_min=dem, n_fuera_verdad=int(fuera_v.sum()))


def metricas(xp, lo, hi, tp, est):
    e = xp - tp
    w = hi - lo
    cub = (tp >= lo) & (tp <= hi)
    out = dict(rmse=float(np.sqrt(np.mean(e ** 2))), sesgo=float(np.mean(e)), ancho=float(np.mean(w)),
               cobertura=float(np.mean(cub)), meta=float(np.mean(w[est] <= 2.0)))
    for n, m in (("est", est), ("per", ~est)):
        if m.any():
            out[f"cob_{n}"] = float(np.mean(cub[m])); out[f"ancho_{n}"] = float(np.mean(w[m]))
            out[f"rmse_{n}"] = float(np.sqrt(np.mean(e[m] ** 2)))
    return out


def prueba(R, conf, rapido=False):
    ka, kp = conf["kappa_a"], conf["kappa_param"]
    metodos = ["Ingenuo RTD", "KF", "PF 200", "PF 1000", "PF-R 1000"]
    M = {(m, e): [] for m in metodos for e in da.ESCENARIOS}
    extra = {}
    for e in da.ESCENARIOS:
        for s in PRU:
            E, V = da.mediciones(s, e), da.verdad(s, e)
            tp = V["T_producto_C"]; est = estable(V["puerta_real"])
            info = info_base(R, cfg_para(e, ka, kp))
            k, lo, hi = evaluar_kf(E, V, info)
            # ingenuo: lectura individual de aire (RTD) como aproximación de Tp
            u_rtd = np.sqrt(R["total"][0])
            zr = E.z[:, 0].copy()
            for j in range(1, zr.size):                 # en pérdida se sostiene la última lectura
                if np.isnan(zr[j]):
                    zr[j] = zr[j - 1]
            salidas = {"Ingenuo RTD": (zr, zr - 1.96 * u_rtd, zr + 1.96 * u_rtd, dict(costo=0.0, fallas=0)),
                       "KF": (k["x"][:, 1], lo, hi, k)}
            for etq, N, reg in (("PF 200", 200, False), ("PF 1000", 1000, False), ("PF-R 1000", 1000, True)):
                p = fi.particulas(E, info, N, semilla=1000 * s + N, var_cons=k["var_cons"], regularizar=reg)
                salidas[etq] = (p["x"][:, 1], p["lo"], p["hi"], p)
            for m, (xp, l, h, obj) in salidas.items():
                r = metricas(xp, l, h, tp, est)
                r.update(costo=obj.get("costo", 0.0), fallas=obj.get("fallas", 0),
                         sin_ver=obj.get("sin_verosimilitud", 0),
                         remu=float(obj["remuestreos"].mean()) if "remuestreos" in obj else None,
                         neff_med=float(np.median(obj["neff"])) if "neff" in obj else None,
                         alarma=alarma(l, h, tp, mo.LIMITES), alarma_aux=alarma(l, h, tp, (-50.0, LIM_AUX)))
                if m == "KF":
                    r["nis_canal"] = np.nanmean(k["innov"] ** 2 / k["S"], axis=0).tolist()
                    r["nis"] = float(np.nanmean(k["nis"]))
                    inn = k["innov"][:, 0]; ok = ~np.isnan(inn)
                    a = inn[ok] - inn[ok].mean()
                    r["acf1_rtd"] = float(np.sum(a[1:] * a[:-1]) / np.sum(a * a))
                M[(m, e)].append(r)
                if s == 201:
                    extra[(m, e)] = (xp, l, h)
            if s == 201:
                extra[("verdad", e)] = V
                extra[("kf", e)] = k
                extra[("pf", e)] = fi.particulas(E, info, 1000, semilla=1000 * s + 1000, var_cons=k["var_cons"])
                extra[("E", e)] = E
    return M, extra, metodos


def resumir(M, metodos):
    agg = {}
    for (m, e), lst in M.items():
        a = {}
        for key in ("rmse", "sesgo", "ancho", "cobertura", "meta", "costo", "cob_est", "cob_per", "ancho_est",
                    "ancho_per", "rmse_est", "rmse_per"):
            vals = [r[key] for r in lst if r.get(key) is not None]
            if vals:
                a[key] = float(np.sqrt(np.mean(np.square(vals)))) if key.startswith("rmse") else float(np.mean(vals))
        a["fallas"] = int(sum(r["fallas"] for r in lst)); a["sin_ver"] = int(sum(r["sin_ver"] for r in lst))
        if lst[0]["remu"] is not None:
            a["remu"] = float(np.mean([r["remu"] for r in lst])); a["neff_med"] = float(np.mean([r["neff_med"] for r in lst]))
        if m == "KF":
            a["nis_canal"] = np.mean([r["nis_canal"] for r in lst], axis=0).tolist()
            a["acf1_rtd"] = float(np.mean([r["acf1_rtd"] for r in lst]))
        for tipo in ("alarma", "alarma_aux"):
            al = [r[tipo] for r in lst]
            dem = [x["demora_min"] for x in al if x["demora_min"] is not None]
            a[tipo] = dict(dentro=float(np.mean([x["dentro"] for x in al])), indet=float(np.mean([x["indet"] for x in al])),
                           fuera=float(np.mean([x["fuera"] for x in al])), falsas=int(sum(x["falsas"] for x in al)),
                           omisiones=int(sum(x["omisiones"] for x in al)),
                           demora_min=float(np.nanmean(dem)) if dem else None,
                           n_tray_fuera=int(sum(x["n_fuera_verdad"] > 0 for x in al)))
        agg[f"{m}|{e}"] = a
    RESUMEN["prueba"] = agg
    nom = {"nominal": "Nominal", "puerta_oculta": "Puerta oculta", "perdida": "Pérdida", "falla": "Falla"}
    filas = []
    for e in da.ESCENARIOS:
        for m in metodos:
            a = agg[f"{m}|{e}"]
            filas.append([nom[e], m, f"{a['rmse']:.3f}", f"{a['sesgo']:+.3f}", f"{a['ancho']:.2f}",
                          f"{100*a['cobertura']:.1f}", f"{100*a.get('cob_est', np.nan):.1f}",
                          f"{100*a.get('cob_per', np.nan):.1f}", f"{1e3*a['costo']:.3f}",
                          f"{a['fallas']}/{a['sin_ver']}"])
    tabla("t3_comparacion", ["Escenario", "Método", "RMSE", "Sesgo", "Ancho", "Cob.", "Cob. est.", "Cob. pert.",
                             "ms/muestra", "Fallas/sin ver."], filas)
    filas = []
    for e in da.ESCENARIOS:
        for m in ("Ingenuo RTD", "KF", "PF 1000"):
            al, ax = agg[f"{m}|{e}"]["alarma"], agg[f"{m}|{e}"]["alarma_aux"]
            filas.append([nom[e], m, f"{100*al['dentro']:.1f}", f"{al['falsas']}", f"{al['omisiones']}",
                          f"{100*ax['indet']:.1f}", f"{ax['falsas']}", f"{ax['omisiones']}", f"{ax['n_tray_fuera']}",
                          "--" if ax["demora_min"] is None or np.isnan(ax["demora_min"]) else f"{ax['demora_min']:.1f}"])
    tabla("t4_alarmas", ["Escenario", "Método", "Dentro %", "FA", "Om.", "Indet. aux %", "FA aux", "Om. aux",
                         "Tray. fuera aux", "Demora aux min"], filas)


def figuras(extra):
    # Figura 1: falla, semilla 201
    e = "falla"; V = extra[("verdad", e)]; th = V["t_s"] / 3600
    k = extra[("kf", e)]; pf = extra[("pf", e)]
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.2))
    xk, lk, hk = extra[("KF", e)]; xp, lp, hp = extra[("PF 1000", e)]; xi = extra[("Ingenuo RTD", e)][0]
    ax[0].plot(th, xi, color="#c7c7c7", lw=0.4, label="RTD (ingenuo)")
    ax[0].fill_between(th, lk, hk, color="#1f77b4", alpha=0.25, lw=0, label="KF 95 %")
    ax[0].plot(th, xk, "#1f77b4", lw=1, label="KF")
    ax[0].plot(th, xp, "#d62728", lw=0.8, ls="--", label="PF 1000")
    ax[0].plot(th, V["T_producto_C"], "k", lw=1.1, label="$T_p$ verdadera")
    ax[0].axhline(LIM_AUX, color="#9467bd", ls=":", lw=0.9)
    ax[0].axvspan(4, 6, color="#999", alpha=0.15)
    ax[0].set(ylim=(-26.5, -18.5), title="(a) Falla h 4–6, semilla 201", xlabel="Tiempo (h)", ylabel="°C")
    ax[0].legend(loc="upper left", ncol=2, fontsize=6)
    inn = k["innov"]; S = k["S"]
    def movil(v, n=60):
        v = np.where(np.isnan(v), 0.0, v)
        return np.sqrt(np.convolve(v, np.ones(n) / n, mode="same"))
    ax[1].semilogy(th, movil(inn[:, 0] ** 2), "#1f77b4", lw=0.8, label="DE empírica innov. RTD")
    ax[1].semilogy(th, movil(S[:, 0]), "#1f77b4", lw=0.8, ls="--", label="$\\sqrt{S}$ RTD")
    ax[1].semilogy(th, movil(inn[:, 2] ** 2), "#7f7f7f", lw=0.8, label="DE innov. pared")
    ax[1].semilogy(th, movil(S[:, 2]), "#7f7f7f", lw=0.8, ls="--", label="$\\sqrt{S}$ pared")
    ax[1].semilogy(th, np.sqrt(k["Pdiag"][:, 1]), "#ff7f0e", lw=1.1, label="$\\sqrt{P_{pp}}$")
    ax[1].semilogy(th, np.sqrt(k["var_cons"]), "#2ca02c", lw=1.1, label="sistemática $T_p$")
    ax[1].set(title="(b) KF: innovaciones y covarianza", xlabel="Tiempo (h)", ylabel="°C (media móvil 10 min)")
    ax[1].legend(loc="lower center", ncol=2, fontsize=6)
    ax[2].plot(th, pf["neff"], color="#d62728", lw=0.3)
    ax[2].axhline(500, color="k", ls="--", lw=0.8)
    rr = np.where(pf["remuestreos"])[0]
    ax[2].set(title=f"(c) PF 1000: $N_{{eff}}$ ({rr.size} remuestreos)", xlabel="Tiempo (h)", ylabel="$N_{eff}$")
    fig.tight_layout(); guardar(fig, "f1_falla")

    # Figura 2: pérdida de datos y puerta oculta
    fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.1))
    e = "perdida"; V = extra[("verdad", e)]; th = V["t_s"] / 3600; k = extra[("kf", e)]
    s = (th > 5.7) & (th < 6.6)
    ax[0].plot(th[s], V["T_aire_C"][s], "k", lw=1, label="$T_a$ verdadera")
    ax[0].plot(th[s], k["x"][s, 0], "#1f77b4", lw=1, label="KF $\\hat T_a$")
    ax[0].fill_between(th[s], k["x"][s, 0] - 1.96 * np.sqrt(k["Pdiag"][s, 0]),
                       k["x"][s, 0] + 1.96 * np.sqrt(k["Pdiag"][s, 0]), color="#1f77b4", alpha=0.2, lw=0)
    ax[0].axvspan(6, 6 + 600 / 3600, color="#999", alpha=0.2)
    ax[0].set(ylim=(-32, -18), title="(a) Pérdida 10 min: aire", xlabel="Tiempo (h)", ylabel="°C"); ax[0].legend(loc="lower left")
    xk, lk, hk = extra[("KF", e)]; xp, lp, hp = extra[("PF 1000", e)]
    ax[1].fill_between(th[s], lk[s], hk[s], color="#1f77b4", alpha=0.25, lw=0, label="KF 95 %")
    ax[1].fill_between(th[s], lp[s], hp[s], color="#d62728", alpha=0.2, lw=0, label="PF 1000 95 %")
    ax[1].plot(th[s], V["T_producto_C"][s], "k", lw=1, label="$T_p$")
    ax[1].axvspan(6, 6 + 600 / 3600, color="#999", alpha=0.2)
    ax[1].set(title="(b) Pérdida: producto", xlabel="Tiempo (h)"); ax[1].legend(loc="lower left")
    e = "puerta_oculta"; V = extra[("verdad", e)]; th = V["t_s"] / 3600
    xk, lk, hk = extra[("KF", e)]; xp, lp, hp = extra[("PF 1000", e)]
    ax[2].fill_between(th, lk, hk, color="#1f77b4", alpha=0.25, lw=0, label="KF 95 %")
    ax[2].plot(th, xk, "#1f77b4", lw=1, label="KF")
    ax[2].plot(th, xp, "#d62728", lw=0.8, ls="--", label="PF 1000")
    ax[2].plot(th, V["T_producto_C"], "k", lw=1, label="$T_p$")
    for kk in np.where(np.diff(V["puerta_real"]) > 0)[0]:
        ax[2].axvline(th[kk], color="#999", lw=0.6)
    ax[2].set(title="(c) Puerta oculta (líneas: aperturas)", xlabel="Tiempo (h)"); ax[2].legend(loc="lower right")
    fig.tight_layout(); guardar(fig, "f2_perdida_puerta")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rapido", action="store_true"); a = ap.parse_args()
    t = time.time()
    R = preparar()
    conf = ajuste(R)
    M, extra, metodos = prueba(R, conf, a.rapido)
    resumir(M, metodos)
    figuras(extra)
    RESUMEN["tiempo_total_s"] = time.time() - t
    RES.mkdir(exist_ok=True)
    with open(RES / "resumen.json", "w", encoding="utf-8") as f:
        json.dump(RESUMEN, f, indent=1, ensure_ascii=False, default=float)
    print(f"Listo en {time.time()-t:.0f} s")


if __name__ == "__main__":
    main()
