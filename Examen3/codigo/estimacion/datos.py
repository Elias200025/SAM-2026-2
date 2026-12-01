"""Generación y lectura de datos. El generador (simulador de referencia) se ejecuta
como proceso aparte: los estimadores solo ven los CSV de mediciones."""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import numpy as np

from . import modelo as mo

RAIZ = Path(__file__).resolve().parents[1]
SIM = RAIZ / "simulador" / "simulador_referencia_examen_3.py"
DATOS = RAIZ / "datos"
ESCENARIOS = ("nominal", "puerta_oculta", "perdida", "falla")


def generar(semilla, escenario, dt=1.0, carpeta=DATOS):
    carpeta = Path(carpeta)
    m = carpeta / f"{escenario}_{semilla}_mediciones.csv"
    if not m.exists():
        subprocess.run([sys.executable, str(SIM), "--seed", str(semilla), "--scenario", escenario,
                        "--out", str(carpeta), "--dt", str(dt)], check=True, capture_output=True)
    return m, carpeta / f"{escenario}_{semilla}_verdad.csv"


def _leer(path):
    with open(path, newline="") as f:
        r = csv.reader(f)
        enc = next(r)
        filas = [[float(v) if v != "" else np.nan for v in fila] for fila in r]
    return enc, np.array(filas)


def mediciones(semilla, escenario, carpeta=DATOS):
    """Entrada para los filtros: SOLO el archivo de mediciones."""
    m, _ = generar(semilla, escenario, carpeta=carpeta)
    enc, a = _leer(m)
    c = {n: a[:, i] for i, n in enumerate(enc)}
    z = np.column_stack([c["T_RTD_C"], c["T_NTC_C"], c["T_pared_C"]])
    puerta = c["puerta_conocida"] if escenario == "nominal" else None
    return mo.Entrada(t=c["t_s"], q=c["q_frio_W"], Te=c["T_amb_C"], z=z, puerta=puerta)


def verdad(semilla, escenario, carpeta=DATOS):
    """Solo para evaluación."""
    _, v = generar(semilla, escenario, carpeta=carpeta)
    enc, a = _leer(v)
    return {n: a[:, i] for i, n in enumerate(enc)}
