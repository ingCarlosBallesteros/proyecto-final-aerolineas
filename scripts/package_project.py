"""Empaqueta archivos versionados y un bundle Git, sin datos de runtime.

Ejecutar desde cualquier carpeta: python3 scripts/package_project.py.
Requiere Git disponible; no es necesario para ejecutar Aero.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT.parent / 'ProyectoFinalAerolinea.zip')
    args = parser.parse_args()
    if git('status', '--porcelain').strip():
        parser.error('Guarda los cambios en Git antes de generar la entrega.')
    paths = git('ls-files', '-z').decode().split('\0')
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    checksums = []
    with TemporaryDirectory(prefix='aero-package-') as directory:
        bundle = Path(directory) / 'historial.git.bundle'
        git('bundle', 'create', str(bundle), '--all')
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            for relative in sorted(filter(None, paths)):
                source = ROOT / relative
                archive.write(source, 'ProyectoFinalAerolinea/' + relative)
                checksums.append(f'{hashlib.sha256(source.read_bytes()).hexdigest()}  {relative}')
            archive.write(bundle, 'ProyectoFinalAerolinea/historial.git.bundle')
            checksums.append(f'{hashlib.sha256(bundle.read_bytes()).hexdigest()}  historial.git.bundle')
            archive.writestr('ProyectoFinalAerolinea/MANIFEST.sha256', '\n'.join(checksums) + '\n')
        with zipfile.ZipFile(output) as archive:
            if archive.testzip() is not None:
                raise RuntimeError('Error de integridad del ZIP.')
    print(f'Paquete: {output}')
    print(f'Archivos: {len(checksums) + 1}')
    print(f'SHA256: {hashlib.sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
