# Examen 3 — Estimación de temperatura

El objetivo es estimar la temperatura del producto en un congelador a partir de señales de operación y mediciones de temperatura. Esta rama contiene el simulador de referencia, el modelo térmico, los filtros y el flujo de experimentos para comparar Kalman lineal con un filtro de partículas bootstrap.

## Contenido de la rama

- `simulador/`: simulador de referencia, información de uso y procedencia.
- `estimacion/datos.py`: genera y lee los CSV del simulador. Los datos de verdad se reservan para la evaluación y no deben alimentar los estimadores.
- `estimacion/modelo.py`: modelo discreto del congelador, discretización, observabilidad y funciones para caracterizar las covarianzas de medición y proceso.
- `estimacion/filtros.py`: implementa el filtro de Kalman lineal (actualización de covarianza en forma de Joseph) y el filtro de partículas bootstrap. Ambos usan las mismas entradas y mediciones; manejan canales ausentes y reportan diagnósticos como innovaciones, NIS, tamaño efectivo, remuestreos y fallas.
- `experimentos.py`: coordina la preparación de datos, el cálculo de `R`, el ajuste de `Q` con semillas de desarrollo, la evaluación con semillas de prueba, las métricas y las salidas gráficas/tabulares.
- `config.json`: conserva la configuración seleccionada y las semillas de desarrollo y prueba.

Las señales incluyen temperaturas reconstruidas de RTD y NTC, temperatura de pared, potencia de refrigeración y temperatura ambiente. La puerta solo se informa en el escenario nominal. Los escenarios disponibles son `nominal`, `puerta_oculta`, `perdida` y `falla`.

## Datos y evaluación

El simulador puede ejecutarse desde la raíz del repositorio:

```bash
python3 simulador/simulador_referencia_examen_3.py --seed 101 --scenario nominal --out datos
```

Las semillas 101–105 están destinadas al desarrollo y las semillas 201–205 a prueba. Se pueden usar para los cuatro escenarios; `--dt 0.5` permite estudiar convergencia temporal respecto a `--dt 1`. La temperatura verdadera del producto y la puerta real se usan para ajustar/evaluar según corresponda, pero nunca para actualizar los filtros.

## Instalar y ejecutar

Desde la raíz del repositorio, instala las dependencias y ejecuta el flujo completo:

```bash
python3 -m pip install numpy scipy matplotlib
python3 experimentos.py
```

El programa prepara los datos de los cuatro escenarios, ajusta los parámetros usando solo las semillas de desarrollo y después evalúa en las semillas de prueba. Genera `config.json`, `datos/` y las salidas en `resultados/`: `resumen.json`, tablas en `resultados/tablas/` y figuras en `resultados/figuras/`.

No hay actualmente un archivo de dependencias dedicado ni una suite de pruebas automatizadas en esta rama.

Consulta `simulador/LEEME_simulador_referencia.txt` y `simulador/PROCEDENCIA.md` para más información sobre el simulador.
