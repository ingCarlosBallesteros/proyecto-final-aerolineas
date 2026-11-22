#!/bin/zsh
cd "$(dirname "$0")" || exit 1
python3 -B main.py --open
code=$?
if [ "$code" -ne 0 ]; then
  printf '\nNo se pudo iniciar Aero. Revisa el mensaje anterior.\n'
  read -r '?Presiona Enter para cerrar.'
fi
exit "$code"
