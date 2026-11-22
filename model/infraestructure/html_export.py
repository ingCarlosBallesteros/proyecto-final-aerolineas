"""Documento HTML local, con todos los valores del usuario escapados."""
from html import escape
from pathlib import Path
import os
import tempfile


class HTMLReservationExporter:
    def render(self, reservation):
        e = lambda value: escape(str(value), quote=True)
        pairs = [('Pasajero', reservation['passenger_name']), ('Correo', reservation['passenger_email']),
                 ('Agente', reservation['agent_email'] or '—'), ('Vuelo', reservation['flight_code']),
                 ('Ruta', f'{reservation["origin"]} → {reservation["destination"]}'),
                 ('Salida (UTC−05:00)', reservation['departure']), ('Cabina', reservation['cabin']),
                 ('Asiento', reservation['seat']), ('Estado', reservation['status_label']),
                 ('Preferencias', reservation['preferences'] or '—'), ('Total COP', reservation['total']),
                 ('Pagos registrados COP', reservation['paid']), ('Saldo por registrar COP', reservation['balance']),
                 ('Reembolsos registrados COP', reservation['refunded']), ('Reembolso pendiente COP', reservation['refund_due'])]
        rows = ''.join(f'<tr><th>{e(k)}</th><td>{e(v)}</td></tr>' for k, v in pairs)
        lines = ''.join(f'<tr><td>{e(line["label"])}</td><td>{e(line["amount"])} COP</td></tr>' for line in reservation['quote']['lines'])
        payments = ''.join('<tr>' + ''.join(f'<td>{e(p[key])}</td>' for key in ('time', 'kind', 'amount', 'reference')) + '</tr>'
                           for p in reservation['payments']) or '<tr><td colspan="4">Sin registros contables.</td></tr>'
        history = ''.join(f'<li><time>{e(h["time"])}</time> · {e(h["action"])} · {e(h["from_state"])} → {e(h["to_state"])}<br>{e(h["detail"])}</li>' for h in reservation['history'])
        quote = reservation['quote']
        content = f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gestión local · {e(reservation['code'])}</title><style>
body{{font:16px system-ui,sans-serif;color:#182b3c;background:#edf2f5;margin:0}}main{{max-width:920px;margin:35px auto;background:white;padding:38px;border-radius:18px}}h1{{color:#123b53}}h2{{margin-top:32px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #dce4ea}}th{{width:32%}}.notice{{padding:18px;background:#fff1d6;border-left:4px solid #c78720;line-height:1.5}}li{{margin:16px 0}}time{{color:#526b7c}}@media print{{body{{background:white}}main{{margin:0;padding:0}}}}</style>
<main><p>PLATAFORMA ACADÉMICA · RESERVAS</p><h1>{e(reservation['code'])}</h1>
<p class="notice">Comprobante local de gestión; no es un boleto aéreo ni prueba de cobro bancario. Los pagos y reembolsos son registros manuales de comprobantes externos.</p>
<table>{rows}</table><h2>Desglose de tarifa</h2>
<p>Base {e(quote['base_price'])} COP × cabina {e(quote['cabin_multiplier'])} × temporada {e(quote['season_multiplier'])} × anticipación {e(quote['advance_multiplier'])}. Anticipación original: {e(quote['advance_days'])} días.</p>
<table>{lines}</table><h2>Pagos y reembolsos</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>COP</th><th>Referencia externa</th></tr></thead><tbody>{payments}</tbody></table><h2>Historial</h2><ol>{history}</ol></main></html>'''
        return content

    def export(self, reservation, path):
        target = Path(path).expanduser().resolve()
        if target.suffix.lower() != '.html':
            target = target.with_suffix('.html')
        content = self.render(reservation)
        # El reemplazo evita dejar un comprobante parcial si se interrumpe la escritura.
        descriptor, temporary = tempfile.mkstemp(prefix='.reserva-', suffix='.tmp', dir=target.parent)
        try:
            with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                stream.write(content)
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return str(target)
