"""Copia consistente de SQLite en caliente. Ejecutar como usuario flycol."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import sqlite3

DATA = Path('/var/lib/flycol')
BACKUPS = DATA / 'backups'


def main():
    os.umask(0o077)
    BACKUPS.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    destination = BACKUPS / f'reservas-{stamp}.sqlite3'
    temporary = destination.with_suffix('.pending')
    try:
        with sqlite3.connect(f'file:{DATA / "reservas.sqlite3"}?mode=ro', uri=True) as source:
            with sqlite3.connect(temporary) as target:
                source.backup(target)
                if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise RuntimeError('El respaldo no superó la comprobación de integridad.')
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).timestamp()
    for path in BACKUPS.glob('reservas-*.sqlite3'):
        if path.stat().st_mtime < cutoff:
            path.unlink()
    print(f'Respaldo verificado: {destination.name}')


if __name__ == '__main__':
    main()
