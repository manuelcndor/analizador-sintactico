#!/bin/bash
# Doble clic para abrir el analizador. La primera vez instala lo necesario (unos 2 GB con los modelos).
cd "$(dirname "$0")" || exit 1
if ! .venv/bin/python -c "import stanza" 2>/dev/null; then
  PY=$(command -v python3.11 || command -v python3.12 || command -v python3.13 || command -v python3)
  echo "Preparando el entorno con $PY…"
  "$PY" -m venv --clear .venv && .venv/bin/python -m pip install -q -r requirements.txt || exit 1
fi
exec .venv/bin/python -m sintaxis
