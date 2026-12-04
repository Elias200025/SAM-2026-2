"""Interfaz gráfica interactiva por pasos (Paso 1 a Paso 6) para `congelador`.

Enlazada exclusivamente a los módulos de `SAM-2026-2/Examen2/codigo/congelador`.
Cada paso tiene su propia pestaña (tab) y todas las gráficas permiten hacer clic
sobre la etiqueta de cualquier señal en la leyenda para mostrarla u ocultarla.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np
import sv_ttk

from . import experimentos as exp
from . import gemelo as gm
from . import incertidumbre as inc
from . import medicion as me


def _vincular_leyenda_interactiva(
    fig: Figure,
    canvas: FigureCanvasTkAgg,
    on_toggle_cb=None,
) -> None:
    """Permite hacer clic en las etiquetas de la leyenda para mostrar/ocultar señales."""
    mapa: dict[object, tuple[str, list[object], object, object]] = {}

    for ax in fig.axes:
        leg = ax.get_legend()
        if leg is None:
            continue
        handles = getattr(leg, "legend_handles", getattr(leg, "legendHandles", []))
        texts = leg.get_texts()

        artistas_por_etiqueta: dict[str, list[object]] = {}
        for art in [*ax.lines, *ax.collections, *ax.patches]:
            lbl = art.get_label()
            if lbl and not lbl.startswith("_"):
                artistas_por_etiqueta.setdefault(lbl, []).append(art)
            elif lbl and lbl.startswith("_band_"):
                artistas_por_etiqueta.setdefault(lbl[6:], []).append(art)

        for handle, text in zip(handles, texts):
            lbl = text.get_text()
            asociados = artistas_por_etiqueta.get(lbl, [])
            if not asociados:
                continue
            handle.set_picker(True)
            if hasattr(handle, "set_pickradius"):
                handle.set_pickradius(6)
            text.set_picker(True)
            visible_actual = asociados[0].get_visible()
            alpha_ini = 1.0 if visible_actual else 0.25
            handle.set_alpha(alpha_ini)
            text.set_alpha(alpha_ini)
            entry = (lbl, asociados, handle, text)
            mapa[handle] = entry
            mapa[text] = entry

    def on_pick(event) -> None:
        entry = mapa.get(event.artist)
        if entry is None:
            return
        lbl, asociados, handle, text = entry
        nuevo_estado = not asociados[0].get_visible()
        for art in asociados:
            art.set_visible(nuevo_estado)
        alpha = 1.0 if nuevo_estado else 0.25
        handle.set_alpha(alpha)
        text.set_alpha(alpha)
        if on_toggle_cb is not None:
            on_toggle_cb(lbl, nuevo_estado)
        canvas.draw_idle()

    prev_cid = getattr(canvas, "_legend_pick_cid", None)
    if prev_cid is not None:
        canvas.mpl_disconnect(prev_cid)
    canvas._legend_pick_cid = canvas.mpl_connect("pick_event", on_pick)


class CongeladorApp(ttk.Frame):
    """Ventana principal con 6 pestañas (una por paso del proyecto)."""

    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=14)
        self.master = master
        self.grid(sticky="nsew")
        self.master.columnconfigure(0, weight=1)
        self.master.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_header()

        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=1, column=0, sticky="nsew")

        self.tabs = [ttk.Frame(self.notebook, padding=10) for _ in range(6)]
        titulos = (
            "Paso 1 · Gemelo básico",
            "Paso 2 · Operación",
            "Paso 3 · Medición",
            "Paso 4 · Incertidumbre",
            "Paso 5 · Experimentos",
            "Paso 6 · Validación",
        )
        for tab, titulo in zip(self.tabs, titulos):
            self.notebook.add(tab, text=titulo)

        self._init_paso1()
        self._init_paso2()
        self._init_paso3()
        self._init_paso4()
        self._init_paso5()
        self._init_paso6()

        # Ejecutar los pasos rápidos al iniciar; Pasos 5 y 6 quedan listos bajo demanda
        self.run_paso1()
        self.run_paso2()
        self.run_paso3()
        self.run_paso4()

    def _build_header(self) -> None:
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(
            header,
            text="Gemelo Digital del Congelador (SAM-2026-2)",
            style="Title.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Tip: haz clic en cualquier etiqueta de la leyenda para mostrar u ocultar esa señal.",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    # ==================================================================
    # Paso 1: Gemelo térmico básico (sin termostato, puerta cerrada)
    # ==================================================================
    def _init_paso1(self) -> None:
        tab = self.tabs[0]
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        self.p1_vars = {
            "ta0": tk.StringVar(value="-25.0"),
            "tp0": tk.StringVar(value="-25.0"),
            "tw0": tk.StringVar(value="-20.45"),
            "te": tk.StringVar(value="25.0"),
            "qc": tk.StringVar(value="0.0"),
            "horizonte_h": tk.StringVar(value="6.0"),
            "dt": tk.StringVar(value="1.0"),
        }
        self.p1_resumen = tk.StringVar(value="Listo para simular.")

        ctrl = ttk.LabelFrame(tab, text="Parámetros Paso 1", padding=12)
        ctrl.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        campos = (
            ("Ta inicial (°C)", "ta0"),
            ("Tp inicial (°C)", "tp0"),
            ("Tw inicial (°C)", "tw0"),
            ("Ambiente Te (°C)", "te"),
            ("Extracción qc (W)", "qc"),
            ("Horizonte (h)", "horizonte_h"),
            ("Paso dt (s)", "dt"),
        )
        for r, (lbl, k) in enumerate(campos):
            ttk.Label(ctrl, text=lbl).grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(ctrl, textvariable=self.p1_vars[k], width=10).grid(
                row=r, column=1, sticky="ew", padx=(10, 0), pady=4
            )

        btns = ttk.Frame(ctrl)
        btns.grid(row=len(campos), column=0, columnspan=2, sticky="ew", pady=(14, 0))
        ttk.Button(btns, text="Simular", command=self.run_paso1, style="Accent.TButton").pack(side="left")
        ttk.Button(btns, text="Restablecer", command=self.reset_paso1).pack(side="left", padx=8)

        plot_frame = ttk.LabelFrame(
            tab, text="Dinámica térmica determinista (clic en leyenda para mostrar/ocultar)", padding=6
        )
        plot_frame.grid(row=0, column=1, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.fig_p1 = Figure(figsize=(8.6, 5.2), dpi=100)
        self.ax_p1 = self.fig_p1.subplots(1, 1)
        self.canvas_p1 = FigureCanvasTkAgg(self.fig_p1, master=plot_frame)
        self.canvas_p1.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        res = ttk.LabelFrame(tab, text="Resumen Paso 1", padding=10)
        res.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(res, textvariable=self.p1_resumen, justify="left").grid(row=0, column=0, sticky="w")

    def reset_paso1(self) -> None:
        defaults = {"ta0": "-25.0", "tp0": "-25.0", "tw0": "-20.45", "te": "25.0", "qc": "0.0", "horizonte_h": "6.0", "dt": "1.0"}
        for k, v in defaults.items():
            self.p1_vars[k].set(v)
        self.run_paso1()

    def run_paso1(self) -> None:
        try:
            ta0 = float(self.p1_vars["ta0"].get())
            tp0 = float(self.p1_vars["tp0"].get())
            tw0 = float(self.p1_vars["tw0"].get())
            te = float(self.p1_vars["te"].get())
            qc = float(self.p1_vars["qc"].get())
            horizonte_s = float(self.p1_vars["horizonte_h"].get()) * 3600.0
            dt = float(self.p1_vars["dt"].get())
            if qc < 0 or horizonte_s <= 0 or dt <= 0:
                raise ValueError("qc >= 0, horizonte > 0 y dt > 0 son obligatorios.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros inválidos", str(exc), parent=self.master)
            return

        p = gm.Parametros.nominales(1, Te=te)
        esc = gm.Escenario(termostato=False, q_fijo=qc, estado_inicial=np.array([ta0, tp0, tw0]))
        ts = max(dt, min(10.0, horizonte_s))
        out = gm.simular(p, esc, dt=dt, horizonte=horizonte_s, ts=ts)
        th = out["t"] / 3600.0
        Ta, Tp, Tw = out["x"][0, :, 0], out["x"][0, :, 1], out["x"][0, :, 2]

        self.ax_p1.clear()
        self.ax_p1.plot(th, Ta, color="#1f77b4", lw=1.8, label="Aire (Ta)")
        self.ax_p1.plot(th, Tp, color="#ff7f0e", lw=2.0, label="Producto (Tp)")
        self.ax_p1.plot(th, Tw, color="#7f7f7f", lw=1.6, ls="--", label="Pared (Tw)")
        self.ax_p1.set_title(f"Paso 1 · Sin termostato, puerta cerrada (qc={qc:.0f} W, Te={te:.1f} °C)")
        self.ax_p1.set_xlabel("Tiempo (h)")
        self.ax_p1.set_ylabel("Temperatura (°C)")
        self.ax_p1.grid(True, alpha=0.25)
        self.ax_p1.legend(loc="best", fontsize=8.5)

        self.fig_p1.tight_layout()
        _vincular_leyenda_interactiva(self.fig_p1, self.canvas_p1)
        self.canvas_p1.draw()

        self.p1_resumen.set(
            f"Final -> Ta = {Ta[-1]:.8g} °C  |  Tp = {Tp[-1]:.8g} °C  |  Tw = {Tw[-1]:.8g} °C  |  "
            f"Máx |Ta - Tp| = {np.abs(Ta - Tp).max():.8g} °C"
        )

    # ==================================================================
    # Paso 2: Operación térmica (termostato + puerta + falla opcional)
    # ==================================================================
    def _init_paso2(self) -> None:
        tab = self.tabs[1]
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        self.p2_vars = {
            "seed": tk.StringVar(value="101"),
            "horizonte_h": tk.StringVar(value="12.0"),
            "te": tk.StringVar(value="25.0"),
        }
        self.p2_puerta = tk.StringVar(value="aleatoria")
        self.p2_comparar = tk.BooleanVar(value=True)
        self.p2_falla = tk.BooleanVar(value=False)
        self.p2_visibles = {
            "Ta (cerrada)": tk.BooleanVar(value=True),
            "Tp (cerrada)": tk.BooleanVar(value=True),
            "Ta (aire)": tk.BooleanVar(value=True),
            "Tp (producto)": tk.BooleanVar(value=True),
            "Tw (pared)": tk.BooleanVar(value=True),
        }
        self.p2_resumen = tk.StringVar(value="Listo para simular.")

        ctrl = ttk.LabelFrame(tab, text="Configuración Paso 2", padding=12)
        ctrl.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        for r, (lbl, k) in enumerate((
            ("Semilla aperturas", "seed"),
            ("Horizonte (h)", "horizonte_h"),
            ("Ambiente Te (°C)", "te"),
        )):
            ttk.Label(ctrl, text=lbl).grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(ctrl, textvariable=self.p2_vars[k], width=10).grid(
                row=r, column=1, sticky="ew", padx=(10, 0), pady=4
            )

        ttk.Separator(ctrl).grid(row=3, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Escenario de puerta").grid(row=4, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((
            ("Puerta cerrada", "cerrada"),
            ("Manual (60 s @ 2 h)", "manual"),
            ("Aleatorias (0.5/h)", "aleatoria"),
        )):
            ttk.Radiobutton(
                ctrl, text=lbl, value=val, variable=self.p2_puerta, command=self.run_paso2
            ).grid(row=5 + i, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Checkbutton(
            ctrl, text="Comparar vs puerta cerrada", variable=self.p2_comparar, command=self.run_paso2
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Checkbutton(
            ctrl, text="Falla 2 h (h 4–6)", variable=self.p2_falla, command=self.run_paso2
        ).grid(row=9, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Separator(ctrl).grid(row=10, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Variables visibles (clic para mostrar/ocultar)").grid(
            row=11, column=0, columnspan=2, sticky="w"
        )
        for i, lbl in enumerate(self.p2_visibles):
            ttk.Checkbutton(
                ctrl,
                text=lbl,
                variable=self.p2_visibles[lbl],
                command=lambda nombre=lbl: self._aplicar_visibilidad_p2(nombre),
            ).grid(row=12 + i, column=0, columnspan=2, sticky="w", pady=1)

        ttk.Button(ctrl, text="Simular", command=self.run_paso2, style="Accent.TButton").grid(
            row=17, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        plot_frame = ttk.LabelFrame(
            tab, text="Operación en lazo cerrado (clic en leyenda para mostrar/ocultar)", padding=6
        )
        plot_frame.grid(row=0, column=1, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.fig_p2 = Figure(figsize=(8.6, 5.4), dpi=100)
        self.ax_p2_t, self.ax_p2_q = self.fig_p2.subplots(
            2, 1, sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]}
        )
        self.canvas_p2 = FigureCanvasTkAgg(self.fig_p2, master=plot_frame)
        self.canvas_p2.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        toolbar_frame_p2 = ttk.Frame(plot_frame)
        toolbar_frame_p2.grid(row=1, column=0, sticky="ew")
        self.toolbar_p2 = NavigationToolbar2Tk(self.canvas_p2, toolbar_frame_p2)
        self.toolbar_p2.update()

        res = ttk.LabelFrame(tab, text="Resumen Paso 2", padding=10)
        res.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(res, textvariable=self.p2_resumen, justify="left").grid(row=0, column=0, sticky="w")

    def run_paso2(self) -> None:
        try:
            seed = int(self.p2_vars["seed"].get())
            horizonte_s = float(self.p2_vars["horizonte_h"].get()) * 3600.0
            te = float(self.p2_vars["te"].get())
            if horizonte_s <= 0:
                raise ValueError("El horizonte debe ser positivo.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros inválidos", str(exc), parent=self.master)
            return

        p = gm.Parametros.nominales(1, Te=te)
        rng = np.random.default_rng(seed)
        modo = self.p2_puerta.get()
        puerta_manual = (7200.0, 7260.0) if modo == "manual" else None
        ap = gm.aperturas_aleatorias(rng, 1, horizonte=horizonte_s) if modo == "aleatoria" else None
        falla = (4 * 3600.0, 6 * 3600.0) if self.p2_falla.get() else None

        esc = gm.Escenario(puerta_manual=puerta_manual, aperturas=ap, falla=falla)
        out = gm.simular(p, esc, dt=1.0, horizonte=horizonte_s, ts=gm.TS)
        th = out["t"] / 3600.0
        Ta, Tp, Tw = out["x"][0, :, 0], out["x"][0, :, 1], out["x"][0, :, 2]

        self.ax_p2_t.clear()
        self.ax_p2_q.clear()

        if self.p2_comparar.get() and modo != "cerrada":
            cer = gm.simular(p, gm.Escenario(falla=falla), dt=1.0, horizonte=horizonte_s, ts=gm.TS)
            l1, = self.ax_p2_t.plot(th, cer["x"][0, :, 0], color="#aec7e8", ls=":", lw=1.2, label="Ta (cerrada)")
            l2, = self.ax_p2_t.plot(th, cer["x"][0, :, 1], color="#ffbb78", ls=":", lw=1.3, label="Tp (cerrada)")
            l1.set_visible(self.p2_visibles["Ta (cerrada)"].get())
            l2.set_visible(self.p2_visibles["Tp (cerrada)"].get())

        la, = self.ax_p2_t.plot(th, Ta, color="#1f77b4", lw=1.5, label="Ta (aire)")
        lp, = self.ax_p2_t.plot(th, Tp, color="#ff7f0e", lw=1.9, label="Tp (producto)")
        lw, = self.ax_p2_t.plot(th, Tw, color="#7f7f7f", lw=1.2, ls="--", label="Tw (pared)")
        la.set_visible(self.p2_visibles["Ta (aire)"].get())
        lp.set_visible(self.p2_visibles["Tp (producto)"].get())
        lw.set_visible(self.p2_visibles["Tw (pared)"].get())
        self.ax_p2_t.axhspan(gm.T_OFF, gm.T_ON, color="#2ca02c", alpha=0.07)
        if falla is not None:
            self.ax_p2_t.axvspan(4, 6, color="#d62728", alpha=0.10)
        self.ax_p2_t.set_title("Paso 2 · Termostato [-26, -24] °C y apertura de puerta")
        self.ax_p2_t.set_ylabel("Temperatura (°C)")
        self.ax_p2_t.grid(True, alpha=0.25)
        self.ax_p2_t.legend(loc="upper right", ncol=3, fontsize=8)

        self.ax_p2_q.step(th, out["q"][0], where="post", color="#2ca02c", lw=1.2, label="Extracción qc (W)")
        self.ax_p2_q.step(th, out["d"][0] * 250.0, where="post", color="#d62728", lw=1.1, label="Puerta d(t) (×250)")
        self.ax_p2_q.set_xlabel("Tiempo (h)")
        self.ax_p2_q.set_ylabel("W / estado")
        self.ax_p2_q.grid(True, alpha=0.25)
        self.ax_p2_q.legend(loc="upper right", ncol=2, fontsize=8)

        self.fig_p2.tight_layout()
        _vincular_leyenda_interactiva(self.fig_p2, self.canvas_p2, on_toggle_cb=self._on_legend_toggle_p2)
        self.canvas_p2.draw()

        duty = float((out["q"][0] > 0).mean()) * 100.0
        t_abierta = float(out["d"][0].sum() * gm.TS)
        self.p2_resumen.set(
            f"Ciclo útil: {duty:.1f}%  |  Ta ∈ [{Ta.min():.2f}, {Ta.max():.2f}] °C  |  "
            f"Tp ∈ [{Tp.min():.2f}, {Tp.max():.2f}] °C  |  Tiempo puerta abierta: {t_abierta:.0f} s"
        )

    def _on_legend_toggle_p2(self, lbl: str, visible: bool) -> None:
        if lbl in self.p2_visibles:
            self.p2_visibles[lbl].set(visible)

    def _aplicar_visibilidad_p2(self, lbl: str) -> None:
        vis = self.p2_visibles[lbl].get()
        for line in self.ax_p2_t.lines:
            if line.get_label() == lbl:
                line.set_visible(vis)
        leg = self.ax_p2_t.get_legend()
        if leg is not None:
            handles = getattr(leg, "legend_handles", getattr(leg, "legendHandles", []))
            for handle, text in zip(handles, leg.get_texts()):
                if text.get_text() == lbl:
                    alpha = 1.0 if vis else 0.25
                    handle.set_alpha(alpha)
                    text.set_alpha(alpha)
        self.canvas_p2.draw_idle()

    # ==================================================================
    # Paso 3: Cadena de medición, calibración y validación en baños
    # ==================================================================
    def _init_paso3(self) -> None:
        tab = self.tabs[2]
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        self.p3_vars = {
            "seed": tk.StringVar(value="101"),
            "n_lect": tk.StringVar(value="30"),
            "horizonte_h": tk.StringVar(value="12.0"),
            "ts_s": tk.StringVar(value="10.0"),
        }
        self.p3_puerta = tk.StringVar(value="aleatoria")
        self.p3_modo_cal = tk.StringVar(value="ambas")
        self.p3_resumen = tk.StringVar(value="Listo para simular.")

        ctrl = ttk.LabelFrame(tab, text="Configuración Paso 3", padding=12)
        ctrl.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        for r, (lbl, k) in enumerate((
            ("Semilla", "seed"),
            ("Lecturas / baño", "n_lect"),
            ("Horizonte (h)", "horizonte_h"),
            ("Muestreo ts (s)", "ts_s"),
        )):
            ttk.Label(ctrl, text=lbl).grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(ctrl, textvariable=self.p3_vars[k], width=10).grid(
                row=r, column=1, sticky="ew", padx=(10, 0), pady=4
            )

        ttk.Separator(ctrl).grid(row=4, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Escenario de puerta").grid(row=5, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((
            ("Puerta cerrada", "cerrada"),
            ("Manual (60 s @ 2 h)", "manual"),
            ("Aleatorias (0.5/h)", "aleatoria"),
        )):
            ttk.Radiobutton(
                ctrl, text=lbl, value=val, variable=self.p3_puerta, command=self.run_paso3
            ).grid(row=6 + i, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Separator(ctrl).grid(row=9, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Vista de cadena").grid(row=10, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((
            ("Ambas (lado a lado)", "ambas"),
            ("Calibrada en baños", "calibrada"),
            ("Sin calibrar (nominal)", "nominal"),
        )):
            ttk.Radiobutton(
                ctrl, text=lbl, value=val, variable=self.p3_modo_cal, command=self.run_paso3
            ).grid(row=11 + i, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Button(ctrl, text="Simular", command=self.run_paso3, style="Accent.TButton").grid(
            row=14, column=0, columnspan=2, sticky="ew", pady=(14, 0)
        )

        plot_frame = ttk.LabelFrame(
            tab, text="Verdad física vs medición reconstruida (clic en leyenda para mostrar/ocultar)", padding=6
        )
        plot_frame.grid(row=0, column=1, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.fig_p3 = Figure(figsize=(8.8, 5.4), dpi=100)
        self.canvas_p3 = FigureCanvasTkAgg(self.fig_p3, master=plot_frame)
        self.canvas_p3.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        toolbar_frame_p3 = ttk.Frame(plot_frame)
        toolbar_frame_p3.grid(row=1, column=0, sticky="ew")
        self.toolbar_p3 = NavigationToolbar2Tk(self.canvas_p3, toolbar_frame_p3)
        self.toolbar_p3.update()

        res = ttk.LabelFrame(tab, text="Resolución ADC y validación en baños [-35, -25, -15] °C", padding=10)
        res.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(res, textvariable=self.p3_resumen, justify="left").grid(row=0, column=0, sticky="w")

    def run_paso3(self) -> None:
        try:
            seed = int(self.p3_vars["seed"].get())
            n_lect = int(self.p3_vars["n_lect"].get())
            horizonte_s = float(self.p3_vars["horizonte_h"].get()) * 3600.0
            ts_s = float(self.p3_vars["ts_s"].get())
            if n_lect < 1 or horizonte_s <= 0 or ts_s <= 0:
                raise ValueError("Valores inválidos en Paso 3.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros inválidos", str(exc), parent=self.master)
            return

        r = exp._rngs(seed)
        p = gm.Parametros.nominales(1)
        modo = self.p3_puerta.get()
        puerta_manual = (7200.0, 7260.0) if modo == "manual" else None
        ap = gm.aperturas_aleatorias(r["puerta"], 1, horizonte=horizonte_s) if modo == "aleatoria" else None
        out = gm.simular(p, gm.Escenario(puerta_manual=puerta_manual, aperturas=ap), dt=1.0, horizonte=horizonte_s, ts=ts_s)

        inst = me.Instrumento.sortear(r["inst"], 1)
        cal_si = me.calibrar(inst, r["cal"], n_lect=n_lect)
        cal_no = me.Calibracion.nominal(1)
        nr, nn, zw = me.medir(out["x"][:, :, 0], out["x"][:, :, 2], inst, r["ruido"])

        Tv = np.array(me.BANOS_VAL)
        Ta_val = np.repeat(Tv, 100)[None, :]
        nr_v, nn_v, zw_v = me.medir(Ta_val, Ta_val, inst, r["ruido"])
        rmse = lambda arr: float(np.sqrt(np.mean((arr - Ta_val) ** 2)))
        sesgo = lambda arr: float(np.mean(arr - Ta_val))

        th = out["t"] / 3600.0
        Ta, Tp, Tw = out["x"][0, :, 0], out["x"][0, :, 1], out["x"][0, :, 2]

        vista = self.p3_modo_cal.get()
        if vista == "ambas":
            casos = [("sin calibrar", cal_no), ("calibrada", cal_si)]
        elif vista == "calibrada":
            casos = [("calibrada", cal_si)]
        else:
            casos = [("sin calibrar", cal_no)]

        self.fig_p3.clear()
        axes = self.fig_p3.subplots(
            2, len(casos), sharex=True, sharey="row", squeeze=False,
            gridspec_kw={"height_ratios": [2.1, 1.1]},
        )

        resumen_val = []
        for col_idx, (titulo_c, cal_c) in enumerate(casos):
            Tr, Tn, Tw_med = me.reconstruir(nr, nn, zw, cal_c)
            Tr_v, Tn_v, Tw_v = me.reconstruir(nr_v, nn_v, zw_v, cal_c)
            ax_t, ax_e = axes[0, col_idx], axes[1, col_idx]

            ax_t.plot(th, Tn[0], color="#9467bd", alpha=0.5, lw=0.9, label="NTC (aire)")
            ax_t.plot(th, Tr[0], color="#17becf", alpha=0.75, lw=1.0, label="RTD (aire)")
            ax_t.plot(th, Tw_med[0], color="#8c564b", alpha=0.6, lw=0.9, label="Pared (med.)")
            ax_t.plot(th, Ta, color="#1f77b4", lw=1.5, label="Ta verdadera")
            ax_t.plot(th, Tp, color="#ff7f0e", lw=1.8, label="Tp verdadera")
            ax_t.plot(th, Tw, color="#7f7f7f", ls="--", lw=1.2, label="Tw verdadera")
            ax_t.set_title(f"Paso 3 · Cadena {titulo_c}")
            if col_idx == 0:
                ax_t.set_ylabel("Temperatura (°C)")
            ax_t.grid(True, alpha=0.25)
            ax_t.legend(loc="upper right", ncol=2 if len(casos) == 2 else 3, fontsize=7.5)

            ax_e.axhline(0.0, color="#333333", ls="--", lw=0.8)
            ax_e.plot(th, Tn[0] - Ta, color="#9467bd", alpha=0.6, lw=0.9, label="Error NTC")
            ax_e.plot(th, Tr[0] - Ta, color="#17becf", alpha=0.8, lw=1.0, label="Error RTD")
            ax_e.plot(th, Tw_med[0] - Tw, color="#8c564b", alpha=0.7, lw=0.9, label="Error Pared")
            ax_e.set_xlabel("Tiempo (h)")
            if col_idx == 0:
                ax_e.set_ylabel("Error (°C)")
            ax_e.grid(True, alpha=0.25)
            ax_e.legend(loc="upper right", ncol=3, fontsize=7.5)

            resumen_val.append(
                f"Validación ({titulo_c}) -> RTD: sesgo={sesgo(Tr_v):+.3f}, RMSE={rmse(Tr_v):.3f} °C  |  "
                f"NTC: sesgo={sesgo(Tn_v):+.3f}, RMSE={rmse(Tn_v):.3f} °C  |  "
                f"Pared: sesgo={sesgo(Tw_v):+.3f}, RMSE={rmse(Tw_v):.3f} °C"
            )

        self.fig_p3.tight_layout()
        _vincular_leyenda_interactiva(self.fig_p3, self.canvas_p3)
        self.canvas_p3.draw()

        res_rtd = me.LSB * me.sensibilidades_rtd(-25.0)["dTdV"]
        res_ntc = abs(me.LSB * me.sensibilidades_ntc(-25.0)["dTdV"])
        self.p3_resumen.set(
            f"ADC: {me.LSB*1e6:.2f} µV/LSB  |  Resolución @ -25 °C: RTD={res_rtd:.5f} °C, NTC={res_ntc:.5f} °C\n"
            + "\n".join(resumen_val)
        )

    # ==================================================================
    # Paso 4: Propagación de incertidumbre (Analítica JΣJᵀ vs Monte Carlo)
    # ==================================================================
    def _init_paso4(self) -> None:
        tab = self.tabs[3]
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        self.p4_vars = {
            "T": tk.StringVar(value="-25.0"),
            "M": tk.StringVar(value="20000"),
            "seed": tk.StringVar(value="401"),
        }
        self.p4_canal = tk.StringVar(value="rtd")
        self.p4_cadena = tk.StringVar(value="ambas")
        self.p4_resumen = tk.StringVar(value="Listo para calcular.")

        ctrl = ttk.LabelFrame(tab, text="Configuración Paso 4", padding=12)
        ctrl.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        for r, (lbl, k) in enumerate((
            ("Temperatura T (°C)", "T"),
            ("Muestras MC (M)", "M"),
            ("Semilla", "seed"),
        )):
            ttk.Label(ctrl, text=lbl).grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(ctrl, textvariable=self.p4_vars[k], width=10).grid(
                row=r, column=1, sticky="ew", padx=(10, 0), pady=4
            )

        ttk.Separator(ctrl).grid(row=3, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Canal").grid(row=4, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((("RTD", "rtd"), ("NTC", "ntc"), ("Pared", "pared"))):
            ttk.Radiobutton(
                ctrl, text=lbl, value=val, variable=self.p4_canal, command=self.run_paso4
            ).grid(row=5 + i, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Separator(ctrl).grid(row=8, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Cadena de medición").grid(row=9, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((
            ("Ambas (lado a lado)", "ambas"),
            ("Calibrada en baños", "calibrado"),
            ("Sin calibrar (nominal)", "nominal"),
        )):
            ttk.Radiobutton(
                ctrl, text=lbl, value=val, variable=self.p4_cadena, command=self.run_paso4
            ).grid(row=10 + i, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Button(ctrl, text="Calcular", command=self.run_paso4, style="Accent.TButton").grid(
            row=13, column=0, columnspan=2, sticky="ew", pady=(14, 0)
        )

        plot_frame = ttk.LabelFrame(
            tab, text="Distribución de error: Analítica vs Monte Carlo (clic en leyenda para mostrar/ocultar)", padding=6
        )
        plot_frame.grid(row=0, column=1, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.fig_p4 = Figure(figsize=(8.8, 5.2), dpi=100)
        self.canvas_p4 = FigureCanvasTkAgg(self.fig_p4, master=plot_frame)
        self.canvas_p4.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        res = ttk.LabelFrame(tab, text="Presupuesto de incertidumbre", padding=10)
        res.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(res, textvariable=self.p4_resumen, justify="left").grid(row=0, column=0, sticky="w")

    def run_paso4(self) -> None:
        try:
            T = float(self.p4_vars["T"].get())
            M = int(self.p4_vars["M"].get())
            seed = int(self.p4_vars["seed"].get())
            if M < 100:
                raise ValueError("M debe ser al menos 100.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros inválidos", str(exc), parent=self.master)
            return

        rng = np.random.default_rng(seed)
        ch = self.p4_canal.get()
        cadena = self.p4_cadena.get()
        cadenas = ["nominal", "calibrado"] if cadena == "ambas" else [cadena]

        self.fig_p4.clear()
        axes = self.fig_p4.subplots(1, len(cadenas), sharex=True, sharey=True, squeeze=False)[0]
        res_lineas = []

        for ax, cad in zip(axes, cadenas):
            if cad == "nominal" and ch == "pared":
                u_an = float(np.sqrt(me.SIGMA["pared"] ** 2 + inc.U(me.SESGO_MAX)))
                e_mc = inc.mc_nominal("pared", T, M, rng)
                detalle = f"Sesgo ±0.3 °C ({inc.U(me.SESGO_MAX):.4f} °C²) + Ruido ({me.SIGMA['pared']**2:.4f} °C²)"
            elif cad == "nominal":
                an = inc.analitico_nominal(ch, T)
                u_an = an["u"]
                e_mc = inc.mc_nominal(ch, T, M, rng)
                partes = [f"{f[0]}: {100*c/u_an**2:.1f}%" for f, c in zip(an["fuentes"], an["contrib"])]
                detalle = " | ".join(partes)
            else:
                ac = inc.analitico_calibrado(ch, T)
                u_an = ac["u"]
                n_inst = max(200, M // 25)
                e_mc = inc.mc_calibrado(T, n_inst, 25, rng)[ch].ravel()
                partes = [f"{k}: {100*v/u_an**2:.1f}%" for k, v in ac["contrib"].items()]
                detalle = " | ".join(partes)

            lo, hi = inc.intervalo(e_mc)
            u_mc = float(e_mc.std())

            ax.hist(e_mc, bins=70, density=True, color="#9ecae1", edgecolor="none", label="Histograma MC")
            xs = np.linspace(min(e_mc.min(), -3.5 * u_an), max(e_mc.max(), 3.5 * u_an), 300)
            pdf = np.exp(-0.5 * (xs / u_an) ** 2) / (u_an * np.sqrt(2 * np.pi))
            ax.plot(xs, pdf, color="#111111", lw=1.6, label="N(0, u²) analítica")
            ax.axvline(lo, color="#d62728", ls="--", lw=1.3, label="Percentiles 2.5% / 97.5% (MC)")
            ax.axvline(hi, color="#d62728", ls="--", lw=1.3)
            ax.axvline(-1.96 * u_an, color="#2ca02c", ls=":", lw=1.3, label="±1.96·u (analítico)")
            ax.axvline(1.96 * u_an, color="#2ca02c", ls=":", lw=1.3)

            titulo_cad = "Sin calibrar" if cad == "nominal" else "Calibrada"
            ax.set_title(f"Paso 4 · {ch.upper()} ({titulo_cad}) @ {T:.1f} °C")
            ax.set_xlabel("Error de reconstrucción (°C)")
            ax.set_ylabel("Densidad")
            ax.grid(True, alpha=0.25)
            ax.legend(loc="upper right", fontsize=7.5)
            res_lineas.append(
                f"{titulo_cad}: u_an={u_an:.4f} °C, u_MC={u_mc:.4f} °C, ancho95={2*1.96*u_an:.3f} vs {hi-lo:.3f} °C ({detalle})"
            )

        self.fig_p4.tight_layout()
        _vincular_leyenda_interactiva(self.fig_p4, self.canvas_p4)
        self.canvas_p4.draw()
        self.p4_resumen.set("\n".join(res_lineas))

    # ==================================================================
    # Paso 5: Experimentos por lotes (nominal, fuga doble, falla 2 h)
    # ==================================================================
    def _init_paso5(self) -> None:
        tab = self.tabs[4]
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        self.p5_npor = tk.StringVar(value="40")
        self.p5_semillas = tk.StringVar(value="desarrollo")
        self.p5_cond = tk.StringVar(value="nominal")
        self.p5_resumen = tk.StringVar(
            value="Pulsa 'Ejecutar experimento' para simular el lote (5 semillas × N/semilla trayectorias)."
        )

        ctrl = ttk.LabelFrame(tab, text="Configuración Paso 5", padding=12)
        ctrl.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        ttk.Label(ctrl, text="Trayectorias / semilla").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(ctrl, textvariable=self.p5_npor, width=8).grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=4)

        ttk.Separator(ctrl).grid(row=1, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Semillas").grid(row=2, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((("Desarrollo (101–105)", "desarrollo"), ("Prueba (201–205)", "prueba"))):
            ttk.Radiobutton(ctrl, text=lbl, value=val, variable=self.p5_semillas).grid(
                row=3 + i, column=0, columnspan=2, sticky="w", pady=2
            )

        ttk.Separator(ctrl).grid(row=5, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Condición").grid(row=6, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((("Nominal (Gs)", "nominal"), ("Fuga doble (2·Gs)", "fuga"), ("Falla 2 h (h 4–6)", "falla"))):
            ttk.Radiobutton(ctrl, text=lbl, value=val, variable=self.p5_cond).grid(
                row=7 + i, column=0, columnspan=2, sticky="w", pady=2
            )

        ttk.Button(ctrl, text="Ejecutar experimento", command=self.run_paso5, style="Accent.TButton").grid(
            row=10, column=0, columnspan=2, sticky="ew", pady=(14, 0)
        )

        plot_frame = ttk.LabelFrame(
            tab, text="Bandas P2.5–P97.5 y convergencia de Tp máx (clic en leyenda para mostrar/ocultar)", padding=6
        )
        plot_frame.grid(row=0, column=1, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.fig_p5 = Figure(figsize=(8.6, 5.4), dpi=100)
        self.ax_p5_b, self.ax_p5_c = self.fig_p5.subplots(
            2, 1, gridspec_kw={"height_ratios": [1.5, 1.1]}
        )
        self.canvas_p5 = FigureCanvasTkAgg(self.fig_p5, master=plot_frame)
        self.canvas_p5.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        toolbar_frame = ttk.Frame(plot_frame)
        toolbar_frame.grid(row=1, column=0, sticky="ew")
        self.toolbar_p5 = NavigationToolbar2Tk(self.canvas_p5, toolbar_frame)
        self.toolbar_p5.update()

        res = ttk.LabelFrame(tab, text="Resumen Paso 5", padding=10)
        res.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(res, textvariable=self.p5_resumen, justify="left").grid(row=0, column=0, sticky="w")

    def run_paso5(self) -> None:
        try:
            n_por = int(self.p5_npor.get())
            if n_por < 4:
                raise ValueError("Trayectorias por semilla debe ser >= 4.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros inválidos", str(exc), parent=self.master)
            return

        semillas = exp.SEM_DES if self.p5_semillas.get() == "desarrollo" else exp.SEM_PRU
        cond = self.p5_cond.get()
        kw: dict[str, object] = {}
        falla = None
        if cond == "fuga":
            kw["factor_gs"] = 2.0
        elif cond == "falla":
            falla = (4 * 3600.0, 6 * 3600.0)
            kw["falla"] = falla

        L = exp.lote(semillas, n_por=n_por, **kw)
        prod = exp.resumen_producto(L, falla)
        th = L["t"] / 3600.0

        self.ax_p5_b.clear()
        self.ax_p5_c.clear()

        for k, nom, col in ((0, "Ta (aire)", "#1f77b4"), (1, "Tp (producto)", "#ff7f0e"), (2, "Tw (pared)", "#7f7f7f")):
            p02 = np.percentile(L["x"][:, :, k], 2.5, axis=0)
            p50 = np.percentile(L["x"][:, :, k], 50.0, axis=0)
            p97 = np.percentile(L["x"][:, :, k], 97.5, axis=0)
            self.ax_p5_b.fill_between(th, p02, p97, color=col, alpha=0.22, lw=0, label=f"_band_{nom}")
            self.ax_p5_b.plot(th, p50, color=col, lw=1.4, label=nom)
        if falla is not None:
            self.ax_p5_b.axvspan(4, 6, color="#d62728", alpha=0.10)
        self.ax_p5_b.set_title(f"Paso 5 · Lote {cond} (N={5*n_por} trayectorias): P50 y P2.5–97.5")
        self.ax_p5_b.set_xlabel("Tiempo (h)")
        self.ax_p5_b.set_ylabel("°C")
        self.ax_p5_b.grid(True, alpha=0.25)
        self.ax_p5_b.legend(loc="upper left", ncol=3, fontsize=8)

        # Convergencia P50 y P95 de Tp máx frente a N
        mt = prod["max_tp"]
        n_tot = mt.size
        ns = sorted({max(10, n_tot // 8), max(20, n_tot // 4), max(40, n_tot // 2), n_tot})
        rng_b = np.random.default_rng(99)
        p50s, p95s, errs = [], [], []
        for N in ns:
            m = mt[:N]
            p50s.append(np.percentile(m, 50))
            p95s.append(np.percentile(m, 95))
            boot = [np.percentile(rng_b.choice(m, N), 95) for _ in range(250)]
            errs.append(1.96 * np.std(boot))
        self.ax_p5_c.plot(ns, p50s, marker="s", color="#1f77b4", label="Tp máx P50")
        self.ax_p5_c.errorbar(ns, p95s, yerr=errs, marker="o", capsize=3, color="#d62728", label="Tp máx P95 (±1.96·EE)")
        self.ax_p5_c.set_xlabel("Número de trayectorias (N)")
        self.ax_p5_c.set_ylabel("°C")
        self.ax_p5_c.set_title("Convergencia Monte Carlo de Tp máx")
        self.ax_p5_c.grid(True, alpha=0.25)
        self.ax_p5_c.legend(loc="best", fontsize=8)

        self.fig_p5.tight_layout()
        _vincular_leyenda_interactiva(self.fig_p5, self.canvas_p5)
        self.canvas_p5.draw()

        extra = ""
        if falla is not None:
            extra = (
                f"\nRecuperación tras falla -> Aire P50={np.median(prod['rec_aire_min']):.1f} min  |  "
                f"Sube Tp P50={np.median(prod['sube_tp']):.2f} °C (P95={np.percentile(prod['sube_tp'], 95):.2f} °C)"
            )
        self.p5_resumen.set(
            f"Ciclo útil: {100*prod['duty']:.1f}%  |  Tp máx P50: {np.percentile(mt, 50):.2f} °C  |  "
            f"Tp máx P95: {np.percentile(mt, 95):.2f} °C  |  P(excursión Tp): {prod['p_exc']:.4f}  |  "
            f"Tiempo fuera medio: {prod['t_fuera_med_min']:.2f} min{extra}"
        )

    # ==================================================================
    # Paso 6: Validación fuera de muestra y decisión (fusión + Media3)
    # ==================================================================
    def _init_paso6(self) -> None:
        tab = self.tabs[5]
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        self.p6_npor = tk.StringVar(value="40")
        self.p6_semillas = tk.StringVar(value="prueba")
        self.p6_cond = tk.StringVar(value="nominal")
        self.p6_resumen = tk.StringVar(
            value="Pulsa 'Validar' para evaluar canales (RTD, NTC, Pared, Fusión, Media3) en régimen estable y perturbación."
        )

        ctrl = ttk.LabelFrame(tab, text="Configuración Paso 6", padding=12)
        ctrl.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        ttk.Label(ctrl, text="Trayectorias / semilla").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(ctrl, textvariable=self.p6_npor, width=8).grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=4)

        ttk.Separator(ctrl).grid(row=1, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Semillas").grid(row=2, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((("Prueba (201–205)", "prueba"), ("Desarrollo (101–105)", "desarrollo"))):
            ttk.Radiobutton(ctrl, text=lbl, value=val, variable=self.p6_semillas).grid(
                row=3 + i, column=0, columnspan=2, sticky="w", pady=2
            )

        ttk.Separator(ctrl).grid(row=5, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Condición").grid(row=6, column=0, columnspan=2, sticky="w")
        for i, (lbl, val) in enumerate((("Nominal (Gs)", "nominal"), ("Fuga doble (2·Gs)", "fuga"), ("Falla 2 h (h 4–6)", "falla"))):
            ttk.Radiobutton(ctrl, text=lbl, value=val, variable=self.p6_cond).grid(
                row=7 + i, column=0, columnspan=2, sticky="w", pady=2
            )

        ttk.Button(ctrl, text="Validar", command=self.run_paso6, style="Accent.TButton").grid(
            row=10, column=0, columnspan=2, sticky="ew", pady=(14, 0)
        )

        plot_frame = ttk.LabelFrame(
            tab, text="Detalle de apertura y cobertura del 95% (clic en leyenda para mostrar/ocultar)", padding=6
        )
        plot_frame.grid(row=0, column=1, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.fig_p6 = Figure(figsize=(8.6, 5.4), dpi=100)
        self.ax_p6_a, self.ax_p6_c = self.fig_p6.subplots(
            2, 1, gridspec_kw={"height_ratios": [1.3, 1.2]}
        )
        self.canvas_p6 = FigureCanvasTkAgg(self.fig_p6, master=plot_frame)
        self.canvas_p6.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        res = ttk.LabelFrame(tab, text="Métricas de validación (Paso 6)", padding=10)
        res.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(res, textvariable=self.p6_resumen, justify="left").grid(row=0, column=0, sticky="w")

    def run_paso6(self) -> None:
        try:
            n_por = int(self.p6_npor.get())
            if n_por < 2:
                raise ValueError("Trayectorias por semilla debe ser >= 2.")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Parámetros inválidos", str(exc), parent=self.master)
            return

        semillas = exp.SEM_PRU if self.p6_semillas.get() == "prueba" else exp.SEM_DES
        cond = self.p6_cond.get()
        kw: dict[str, object] = {}
        if cond == "fuga":
            kw["factor_gs"] = 2.0
        elif cond == "falla":
            kw["falla"] = (4 * 3600.0, 6 * 3600.0)

        L = exp.lote(semillas, n_por=n_por, **kw)
        guardar: dict[tuple[str, str, str], dict[str, float]] = {}
        Z, u = exp.metricas(L, cond, [], guardar)

        # Ventana alrededor de la primera apertura de la trayectoria con más aperturas
        j = int(np.argmax([(L["d"][i] > 0).sum() for i in range(L["d"].shape[0])]))
        k0 = int(np.argmax(L["d"][j] > 0))
        sl = slice(max(0, k0 - 60), min(L["t"].size, k0 + 120))
        th = L["t"][sl] / 3600.0

        self.ax_p6_a.clear()
        self.ax_p6_c.clear()

        self.ax_p6_a.plot(th, L["x"][j, sl, 0], "k", lw=1.4, label="Ta verdadera")
        self.ax_p6_a.plot(th, Z["NTC"][j, sl], color="#9467bd", alpha=0.55, lw=0.8, label="NTC calibrada")
        self.ax_p6_a.plot(th, Z["RTD"][j, sl], color="#17becf", alpha=0.75, lw=0.9, label="RTD calibrada")
        self.ax_p6_a.plot(th, Z["Mejora"][j, sl], color="#2ca02c", lw=1.1, label="Fusión RTD+NTC")
        self.ax_p6_a.plot(th, Z["Media3"][j, sl], color="#bcbd22", lw=1.1, label="Media3")
        self.ax_p6_a.set_title(f"Paso 6 · Apertura de puerta ({self.p6_semillas.get()}, {cond})")
        self.ax_p6_a.set_xlabel("Tiempo (h)")
        self.ax_p6_a.set_ylabel("°C")
        self.ax_p6_a.grid(True, alpha=0.25)
        self.ax_p6_a.legend(loc="upper right", ncol=3, fontsize=8)

        chs = ["RTD", "NTC", "Pared", "Mejora", "Media3"]
        x_idx = np.arange(len(chs))
        for i, (reg, col) in enumerate((("estable", "#4c9be8"), ("perturbación", "#ff9f40"))):
            vals = [100.0 * guardar[(cond, c, reg)]["cobertura"] if (cond, c, reg) in guardar else 0.0 for c in chs]
            self.ax_p6_c.bar(x_idx + (i - 0.5) * 0.36, vals, 0.34, color=col, label=f"Régimen {reg}")
        self.ax_p6_c.axhline(95.0, color="#111111", ls="--", lw=1.0, label="Objetivo 95%")
        self.ax_p6_c.set_xticks(x_idx, chs)
        self.ax_p6_c.set_ylim(75, 104)
        self.ax_p6_c.set_ylabel("Cobertura (%)")
        self.ax_p6_c.set_title("Cobertura empírica del intervalo 95% por canal y régimen")
        self.ax_p6_c.grid(True, alpha=0.25)
        self.ax_p6_c.legend(loc="lower left", ncol=3, fontsize=8)

        self.fig_p6.tight_layout()
        _vincular_leyenda_interactiva(self.fig_p6, self.canvas_p6)
        self.canvas_p6.draw()

        res_lineas = []
        for c in ("RTD", "NTC", "Mejora", "Media3"):
            est = guardar.get((cond, c, "estable"), {})
            per = guardar.get((cond, c, "perturbación"), {})
            res_lineas.append(
                f"{c}: RMSE_est={est.get('rmse', 0):.3f} °C, cob_est={100*est.get('cobertura', 0):.1f}%, "
                f"cob_pert={100*per.get('cobertura', 0):.1f}%, ancho95={est.get('ancho', 0):.2f} °C"
            )
        self.p6_resumen.set("\n".join(res_lineas))


def main() -> None:
    root = tk.Tk()
    root.title("Congelador SAM-2026-2 · Pasos 1 a 6")
    root.geometry("1220x780")
    sv_ttk.set_theme("light")
    CongeladorApp(root)
    root.mainloop()
