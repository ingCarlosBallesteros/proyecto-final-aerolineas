"""Entrada opcional del adaptador Tkinter conservado del ejercicio 6.

La entrega cliente-servidor se inicia con main.py. Esta entrada local permite
comparar dos interfaces sobre los mismos casos de uso y puertos.
"""
import argparse
from pathlib import Path

from controller.airline_controller import AirlineController
from model.infraestructure.bootstrap import build_application


def main():
    parser = argparse.ArgumentParser(description='Aero · Adaptador local Tkinter opcional')
    parser.add_argument('--data-dir', type=Path, default=Path(__file__).resolve().parent / 'runtime')
    args = parser.parse_args()
    import tkinter as tk
    from view.desktop_app import AirlineDesktopApp
    app = build_application(args.data_dir)
    try:
        root = tk.Tk()
        AirlineDesktopApp(root, AirlineController(app), args.data_dir)
        root.mainloop()
    finally:
        app.close()


if __name__ == '__main__':
    main()
