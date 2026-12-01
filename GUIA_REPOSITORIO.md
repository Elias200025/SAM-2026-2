# Guía para montar el repositorio único (ramas `examen-2` y `examen-3`)

El enunciado pide **un solo repositorio** con dos ramas. La rama `examen-2` conserva la
primera entrega y `examen-3` la continúa con los estimadores. Cada integrante debe tener
commits propios e identificables, así que repartan los commits (ver el paso 4).

## 1. Crear el repositorio
En GitHub (cuenta `Elias200025` u otra del grupo): **New repository**, por ejemplo
`SAM-2026-2-congelador`, público o con el docente invitado, sin README. Agreguen a los
compañeros en *Settings → Collaborators*.

## 2. Rama `examen-2`
Abran una terminal dentro de esta carpeta (`Examen Final`) y ejecuten:
```bash
git init
git checkout -b examen-2
git add Examen2/codigo Examen2/informe GUIA_REPOSITORIO.md
git commit -m "Examen 2: gemelo, cadena de medición e incertidumbre"
git remote add origin https://github.com/Elias200025/SAM-2026-2-congelador.git
git push -u origin examen-2
```
El ID del commit que va en el informe y en Classroom se obtiene con `git log -1 --format=%H`.

## 3. Rama `examen-3` (a partir de `examen-2`)
```bash
git checkout -b examen-3
git add Examen3/codigo Examen3/informe
git commit -m "Examen 3: Kalman lineal y filtro de partículas con el simulador de referencia"
git push -u origin examen-3
git log -1 --format=%H
```
`Examen3/codigo/datos/` está en `.gitignore`: los CSV se regeneran exactamente con
`python experimentos.py`.

## 4. Contribuciones identificables
Para que cada integrante quede registrado, sugerimos que cada uno haga sus propios commits
desde su cuenta sobre la parte que explica en el video. Por ejemplo:
- Integrante A: `congelador/gemelo.py` y la sección del paso 1–2.
- Integrante B: `congelador/medicion.py`, `incertidumbre.py` y los pasos 3–4.
- Integrante C: `experimentos.py` (pasos 5–6) y, en E3, `estimacion/filtros.py`.

Una forma práctica es subir primero el esqueleto y luego que cada uno agregue o mejore su
módulo (comentarios, pruebas, figuras) con `git add`, `git commit` y `git push`.

## 5. Antes de entregar
1. Compilen los dos informes en Overleaf (subir `Informe_*.tex` + carpetas `figuras/` y `tablas/`).
2. Reemplacen lo que está en rojo: integrantes, nombre real del repositorio, ID del commit y enlace del video.
3. Verifiquen que el informe tenga como máximo 5 páginas (E2: 5, E3: 4 en la compilación de prueba).
4. Abran el enlace del video en una ventana privada para comprobar que el docente pueda verlo.
