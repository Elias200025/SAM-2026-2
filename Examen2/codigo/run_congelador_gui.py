"""Punto de entrada de la interfaz gráfica para SAM-2026-2/Examen2/codigo/congelador."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "SAM-2026-2" / "Examen2" / "codigo"))

from congelador.gui import main


if __name__ == "__main__":
    main()
