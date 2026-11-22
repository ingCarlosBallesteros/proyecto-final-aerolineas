"""Exportación opcional de documentación; requiere reportlab y PNG ya generados."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'docs' / 'Diagramas_Aero.pdf'
PAGES = [
    ('arquitectura', '01 / Arquitectura y flujo', 'Estilo principal: hexagonal. MVC en la presentación; cliente web y servidor HTTP separados.'),
    ('dominio', '02 / Clases del dominio', 'Builder, Strategy y State. Los SVG y DOT adjuntos conservan el detalle editable y ampliable.'),
    ('aplicacion', '03 / Clases de aplicación y puertos', 'Facade, Observer, contratos y adaptadores. Realización estructural de Protocol; no exige herencia explícita.'),
    ('estados', '04 / Estados de la reserva', 'Las transiciones se validan en el servidor. La interfaz muestra las acciones habilitadas por el estado.'),
]


def main():
    width, height = landscape(A3)
    pdf = canvas.Canvas(str(OUTPUT), pagesize=(width, height))
    pdf.setTitle('Aero · Diagramas de arquitectura y clases')
    pdf.setAuthor('Proyecto Aero · documentación preparada con asistencia de IA')
    for filename, title, description in PAGES:
        pdf.setFillColor(HexColor('#17243b'))
        pdf.rect(0, height-84, width, 84, fill=1, stroke=0)
        pdf.setFillColor(HexColor('#ffffff'))
        pdf.setFont('Helvetica-Bold', 23)
        pdf.drawString(36, height-48, title)
        reader = ImageReader(str(ROOT / 'docs' / 'diagramas' / f'{filename}.png'))
        iw, ih = reader.getSize()
        ratio = min((width-64)/iw, (height-175)/ih)
        drawn_w, drawn_h = iw*ratio, ih*ratio
        pdf.drawImage(reader, (width-drawn_w)/2, 72+(height-175-drawn_h)/2,
                      width=drawn_w, height=drawn_h)
        pdf.setFillColor(HexColor('#42526d'))
        pdf.setFont('Helvetica', 10)
        pdf.drawString(36, 42, description)
        pdf.drawRightString(width-36, 22, 'Proyecto Final 1 · Arquitectura Cliente Servidor · Aero')
        pdf.showPage()
    pdf.save()
    print(OUTPUT)


if __name__ == '__main__':
    main()
