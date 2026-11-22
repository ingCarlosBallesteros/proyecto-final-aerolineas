"""Prueba funcional de formularios Tk + SQLite temporal; ningún cobro o correo real."""
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox
from datetime import datetime, timezone, timedelta

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from model.infraestructure.bootstrap import build_application
from view.desktop_app import AirlineDesktopApp, FormDialog
from controller.airline_controller import AirlineController

errors = []
messagebox.showerror = lambda title, text, **kw: errors.append((title, text))
messagebox.showinfo = lambda *a, **kw: None
messagebox.askyesno = lambda *a, **kw: True
clock = lambda: datetime(2031, 5, 1, 10, tzinfo=timezone(timedelta(hours=-5)))
folder = tempfile.TemporaryDirectory(prefix='airline-gui-')
app = build_application(folder.name, clock=clock)
root = tk.Tk()
root.report_callback_exception = lambda kind, value, trace: errors.append((kind.__name__, str(value)))
controller = AirlineController(app)
ui = AirlineDesktopApp(root, controller, folder.name)


def pump():
    root.update_idletasks()
    root.update()


def enter(widget, value):
    if isinstance(widget, tk.Text):
        widget.delete('1.0', 'end')
        widget.insert('1.0', value)
    elif hasattr(widget, 'set'):
        widget.set(value)
        widget.event_generate('<<ComboboxSelected>>')
    else:
        widget.delete(0, 'end')
        widget.insert(0, value)


def form(callback, values):
    callback()
    pump()
    dialog = next(w for w in root.winfo_children() if isinstance(w, FormDialog))
    for key, value in values.items():
        enter(dialog.values[key], value)
    dialog.save()
    pump()
    assert not errors, errors


def new_passenger(name, email, seat):
    flight = app.facade.list_flights()[0]
    selected_seat = next(s for s in app.facade.list_seats(flight['id']) if s['label'] == seat)
    ui.seat_clicked(flight, selected_seat)
    for key, value in {'name': name, 'email': email, 'agent': 'agente@example.test', 'preferences': 'Preferencia escrita por el operador'}.items():
        enter(ui.new_fields[key], value)
    ui.create_reservation()
    pump()
    return ui.current_reservation()


try:
    pump()
    assert not app.facade.list_flights()
    form(ui.create_flight, {'code': 'QA601', 'origin': 'Bogotá', 'destination': 'Medellín', 'departure': '2031-07-04 10:00', 'price': '100000.00', 'economy': '4', 'premium': '2', 'first': '1'})
    flight = app.facade.list_flights()[0]
    assert len(app.facade.list_seats(flight['id'])) == 7
    ui.extra_vars['baggage'].set(True)
    ui.update_quote()
    first = new_passenger('Pasajero Uno', 'uno@example.test', 'E01')
    assert first['total'] == '168000.00', first['quote']
    form(ui.pay, {'amount': '50000.00', 'reference': 'QA-COMPROBANTE-001'})
    form(ui.upgrade, {'cabin': 'Premium', 'seat': 'P01'})
    upgraded = ui.current_reservation()
    assert upgraded['total'] == '232800.00' and upgraded['paid'] == '50000.00'
    assert next(s for s in app.facade.list_seats(flight['id']) if s['label'] == 'E01')['available']
    form(ui.pay, {'reference': 'QA-COMPROBANTE-002'})
    ui.transition('confirm')
    assert ui.current_reservation()['status'] == 'confirmed'
    assert str(ui.action_buttons['upgrade'].cget('state')) == 'disabled'
    ui.tables['flights'].selection_set(flight['id'])
    form(ui.reschedule, {'departure': '2031-07-06 11:00'})
    assert ui.current_reservation()['total'] == '232800.00'
    ui.transition('check_in')
    ui.transition('board')
    assert ui.current_reservation()['status'] == 'boarded'
    second = new_passenger('Pasajero Dos', 'dos@example.test', 'E01')
    form(ui.pay, {'amount': '20000.00', 'reference': 'QA-COMPROBANTE-003'})
    form(ui.cancel, {'reason': 'Cambio de planes registrado por el operador'})
    assert ui.current_reservation()['refund_due'] == '20000.00'
    form(ui.refund, {'reference': 'QA-DEVOLUCION-001'})
    assert ui.current_reservation()['refund_due'] == '0.00'
    assert next(s for s in app.facade.list_seats(flight['id']) if s['label'] == 'E01')['available']
    from view import desktop_app
    report = Path(folder.name) / 'comprobante.html'
    desktop_app.filedialog.asksaveasfilename = lambda **kw: str(report)
    ui.export()
    assert report.exists() and 'Pasajero Dos' in report.read_text()
    app.publisher.drain()
    ui.refresh_notifications()
    assert ui.data['notifications']
    root.geometry('1100x740')
    pump()
    for key, frame in ui.tabs.items():
        ui.notebook.select(frame)
        pump()
        for child in frame.winfo_children():
            if child.winfo_class() == 'TLabel':
                assert child.winfo_ismapped(), ('Etiqueta oculta', key, child.cget('text'))
                assert child.winfo_height() >= child.winfo_reqheight(), ('Etiqueta cortada', key, child.cget('text'))
        if key == 'new':
            for field_name, field in ui.new_fields.items():
                assert field.winfo_ismapped(), ('Campo oculto', field_name)
                assert field.winfo_rooty() + field.winfo_height() <= frame.winfo_rooty() + frame.winfo_height(), ('Campo fuera de pantalla', field_name)
    ui.event_history = app.events.snapshot()
    ui.render_events()
    text = ui.event_view.get('1.0', 'end')
    for pattern in ('Builder', 'Strategy', 'State', 'Observer'):
        assert '[' + pattern + ']' in text
    assert not errors, errors
    if ui.poll_id:
        root.after_cancel(ui.poll_id)
        ui.poll_id = None
    app.close()
    reopened = build_application(folder.name, clock=clock)
    try:
        assert len(reopened.facade.list_reservations()) == 2
        assert reopened.facade.get_reservation(first['id'])['status'] == 'boarded'
        assert reopened.facade.get_reservation(second['id'])['status'] == 'cancelled'
        assert reopened.facade.notifications()
    finally:
        reopened.close()
    print('GUI OK: vuelo, mapa, reserva, tarifa 168000 COP, pago parcial, upgrade 232800 COP, confirmación, reprogramación, check-in, abordaje, cancelación, reembolso, HTML, notificaciones y reapertura SQLite.')
    print('Ventana:', root.winfo_width(), 'x', root.winfo_height(), '| errores Tk:', len(errors))
finally:
    if ui.poll_id:
        root.after_cancel(ui.poll_id)
    app.close()
    root.destroy()
    folder.cleanup()
