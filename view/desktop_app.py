"""Vista MVC: widgets y presentación. Todas las operaciones pasan por AirlineController."""
from pathlib import Path
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

NAVY = '#13263b'
TEAL = '#087f8c'
BG = '#f0f4f8'
INK = '#182f46'
MUTED = '#60738a'

STATE_NAMES = {'pending': 'Pendiente', 'confirmed': 'Confirmada', 'checked_in': 'Check-in realizado', 'boarded': 'Abordada', 'cancelled': 'Cancelada'}


class FormDialog(tk.Toplevel):
    """Formularios modales; no contiene reglas académicas ni autorización."""
    def __init__(self, parent, title, fields, submit, hint=''):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=BG)
        self.transient(parent)
        self.resizable(False, False)
        self.values = {}
        self.callback = submit
        # Los formularios extensos siguen siendo editables en pantallas pequeñas.
        canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        body = ttk.Frame(canvas, padding=24)
        canvas.create_window((0, 0), window=body, anchor='nw')
        body.bind('<Configure>', lambda _e: canvas.configure(scrollregion=canvas.bbox('all')))
        ttk.Label(body, text=title, style='Title.TLabel').grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 12))
        row = 1
        if hint:
            self.hint_label = ttk.Label(body, text=hint, wraplength=560, style='Muted.TLabel')
            self.hint_label.grid(row=row, column=0, columnspan=2, sticky='w', pady=(0, 14))
            row += 1
        for key, label, kind, value in fields:
            ttk.Label(body, text=label, wraplength=180).grid(row=row, column=0, sticky='nw', padx=(0, 18), pady=7)
            if kind == 'text':
                widget = tk.Text(body, width=53, height=7, wrap='word', font=('Helvetica', 12), relief='solid', bd=1)
                widget.insert('1.0', value)
            elif kind == 'choice':
                widget = ttk.Combobox(body, values=value, state='readonly', width=48)
                if value:
                    widget.current(0)
            else:
                widget = ttk.Entry(body, width=51, show='•' if kind == 'password' else '')
                widget.insert(0, value)
            widget.grid(row=row, column=1, sticky='ew', pady=7)
            self.values[key] = widget
            row += 1
        controls = ttk.Frame(body)
        controls.grid(row=row, column=0, columnspan=2, sticky='e', pady=(18, 0))
        ttk.Button(controls, text='Cancelar', command=self.destroy).pack(side='left', padx=6)
        ttk.Button(controls, text='Guardar', command=self.save, style='Accent.TButton').pack(side='left')
        self.bind('<Escape>', lambda _e: self.destroy())
        self.update_idletasks()
        width = min(body.winfo_reqwidth() + 20, self.winfo_screenwidth() - 60)
        height = min(body.winfo_reqheight(), self.winfo_screenheight() - 130)
        self.geometry(f'{width}x{height}+{parent.winfo_rootx() + 65}+{max(30, parent.winfo_rooty() + 35)}')
        self.grab_set()
        if self.values:
            next(iter(self.values.values())).focus_set()

    def save(self):
        values = {key: widget.get('1.0', 'end-1c') if isinstance(widget, tk.Text) else widget.get()
                  for key, widget in self.values.items()}
        try:
            self.callback(values)
        except (ValueError, PermissionError, OSError) as exc:
            messagebox.showerror('Revisa los datos', str(exc), parent=self)
            return
        except Exception as exc:
            messagebox.showerror('No se pudo completar', str(exc), parent=self)
            return
        self.destroy()


def money(value):
    number = f'{Decimal(str(value)):,.2f}'
    return '$ ' + number.replace(',', '_').replace('.', ',').replace('_', '.') + ' COP'


def local_time(value):
    return value.replace('T', ' ')[:16]


class AirlineDesktopApp:
    def __init__(self, root, controller, data_dir):
        self.root, self.controller = root, controller
        self.data_dir = Path(data_dir)
        self.tables, self.data = {}, {}
        self.flight_choices = {}
        self.event_history = []
        self.poll_id = None
        self.notification_signature = None
        self.cabin_catalog = self.controller.cabins()
        self.cabin_names = {item['key']: item['name'] for item in self.cabin_catalog}
        self.cabin_keys = {item['name']: item['key'] for item in self.cabin_catalog}
        self.extra_catalog = self.controller.extras()
        self.root.title('Reservas de Aerolínea · Taller II')
        self.root.geometry('1320x850')
        self.root.minsize(1100, 740)
        self.root.configure(bg=BG)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self._styles()
        self.build()
        self.controller.bind_view(self.render_snapshot)
        self.refresh()
        self.poll_id = self.root.after(300, self.poll)

    def _styles(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure('.', font=('Helvetica', 12), background=BG, foreground=INK)
        style.configure('TFrame', background=BG)
        style.configure('TLabel', background=BG)
        style.configure('Title.TLabel', font=('Helvetica', 22, 'bold'))
        style.configure('Heading.TLabel', font=('Helvetica', 15, 'bold'))
        style.configure('Muted.TLabel', foreground=MUTED)
        style.configure('TButton', padding=(12, 7), background='#e1eaf0', borderwidth=0)
        style.map('TButton', background=[('active', '#ccdde7')], foreground=[('disabled', '#9aabb8')])
        style.configure('Accent.TButton', foreground='white', background=TEAL)
        style.map('Accent.TButton', background=[('active', '#07616b')])
        style.configure('Treeview', rowheight=30, background='white', fieldbackground='white', borderwidth=0)
        style.configure('Treeview.Heading', font=('Helvetica', 11, 'bold'), padding=7, background='#dfe8f0')
        style.map('Treeview', background=[('selected', '#cce9ee')], foreground=[('selected', INK)])
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', padding=(14, 10), background='#dce5ee')
        style.map('TNotebook.Tab', background=[('selected', 'white')], foreground=[('selected', TEAL)])
        style.configure('TEntry', padding=5)
        style.configure('TCombobox', padding=5)
        style.configure('TCheckbutton', padding=(0, 3))

    def build(self):
        header = tk.Frame(self.root, bg=NAVY)
        header.pack(fill='x')
        tk.Label(header, text='AEROLÍNEA / RESERVAS', bg=NAVY, fg='white', font=('Helvetica', 22, 'bold')).pack(side='left', padx=24, pady=20)
        tk.Label(header, text='Gestión local  ·  Datos guardados en SQLite', bg=NAVY, fg='#b8d7e1', font=('Helvetica', 12)).pack(side='right', padx=24)
        self.content = ttk.Frame(self.root, padding=(22, 12, 22, 8))
        self.content.pack(fill='both', expand=True)
        top = ttk.Frame(self.content)
        top.pack(fill='x', pady=(0, 10))
        ttk.Label(top, text='Reservas · Asientos · Tarifas · Estados', style='Muted.TLabel').pack(side='left')
        ttk.Label(top, text='Horarios UTC−05:00  /  Moneda COP', foreground=TEAL).pack(side='right')
        self.notebook = ttk.Notebook(self.content)
        self.notebook.pack(fill='both', expand=True)
        self.tabs = {}
        for key, name in [('home', 'Inicio'), ('flights', 'Vuelos y asientos'), ('new', 'Nueva reserva'), ('reservations', 'Reservas'), ('notifications', 'Notificaciones'), ('events', 'Procesos')]:
            frame = ttk.Frame(self.notebook, padding=14)
            self.notebook.add(frame, text=name)
            self.tabs[key] = frame
        self.build_home()
        self.build_flights()
        self.build_new()
        self.build_reservations()
        self.build_notifications()
        self.build_events()
        ttk.Label(self.content, text='RECORRIDO DE LOS PATRONES EN VIVO', font=('Helvetica', 10, 'bold'), foreground=TEAL).pack(anchor='w', pady=(11, 5))
        self.live = tk.Text(self.content, height=3, bg=NAVY, fg='#bfe2df', font=('Menlo', 10), relief='flat', padx=12, pady=7, state='disabled')
        self.live.pack(fill='x')
        self.status = ttk.Label(self.content, text='Sistema listo. Crea un vuelo para comenzar.', style='Muted.TLabel')
        self.status.pack(anchor='w', pady=(6, 0))

    def title(self, parent, title, detail):
        ttk.Label(parent, text=title, style='Heading.TLabel').pack(anchor='w')
        ttk.Label(parent, text=detail, style='Muted.TLabel', wraplength=970).pack(anchor='w', pady=(4, 11))

    def table(self, parent, key, columns, widths, height=6, expand=True):
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=expand)
        tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show='headings', selectmode='browse', height=height)
        for (key_name, title), width in zip(columns, widths):
            tree.heading(key_name, text=title)
            tree.column(key_name, width=width, minwidth=65, stretch=True)
        y = ttk.Scrollbar(frame, command=tree.yview)
        x = ttk.Scrollbar(frame, orient='horizontal', command=tree.xview)
        tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        tree.grid(row=0, column=0, sticky='nsew')
        y.grid(row=0, column=1, sticky='ns')
        x.grid(row=1, column=0, sticky='ew')
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.tables[key] = tree
        return tree

    def fill(self, key, rows, mapper):
        tree = self.tables[key]
        selected = tree.selection()
        tree.delete(*tree.get_children())
        self.data[key] = {str(row['id']): row for row in rows}
        for row in rows:
            tree.insert('', 'end', iid=str(row['id']), values=mapper(row))
        if selected and tree.exists(selected[0]):
            tree.selection_set(selected[0])

    def selected(self, key):
        selected = self.tables[key].selection()
        if not selected:
            raise ValueError('Selecciona una fila de la tabla para continuar.')
        return self.data[key][selected[0]]

    def safe(self, callback):
        try:
            return callback()
        except (ValueError, PermissionError, OSError) as exc:
            messagebox.showerror('No se pudo completar', str(exc), parent=self.root)
        except Exception as exc:
            messagebox.showerror('Error de la aplicación', str(exc), parent=self.root)

    def changed(self, callback, message):
        result = callback()
        self.status.configure(text=message)
        if isinstance(result, dict) and result.get('id') in self.data.get('reservations', {}):
            self.tables['reservations'].selection_set(result['id'])
            self.reservation_selection()
        return result

    def build_home(self):
        frame = self.tabs['home']
        self.title(frame, 'Panel de operaciones', 'Construye reservas paso a paso, revisa su tarifa y sigue cada cambio de estado.')
        cards = ttk.Frame(frame)
        cards.pack(fill='x', pady=7)
        self.counters = {}
        for key, label in [('flights', 'Vuelos'), ('active', 'Reservas activas'), ('pending', 'Pendientes'), ('confirmed', 'Confirmadas'), ('cancelled', 'Canceladas')]:
            card = tk.Frame(cards, bg='white', padx=18, pady=12)
            card.pack(side='left', fill='both', expand=True, padx=(0, 9))
            value = tk.Label(card, text='0', font=('Helvetica', 28, 'bold'), bg='white', fg=TEAL)
            value.pack(anchor='w')
            tk.Label(card, text=label, bg='white', fg=MUTED, font=('Helvetica', 11)).pack(anchor='w', pady=(3, 0))
            self.counters[key] = value
        self.finance = ttk.Label(frame, style='Heading.TLabel')
        self.finance.pack(anchor='w', pady=(17, 12))
        ttk.Label(frame, text='01  Crea un vuelo y define sus asientos por clase.\n02  Selecciona un asiento, agrega servicios y construye la reserva.\n03  Registra un pago recibido y confirma la reserva.\n04  Realiza check-in y registra el abordaje, o cancela antes del check-in.', font=('Helvetica', 13), justify='left').pack(anchor='w', pady=9)
        ttk.Label(frame, text='Builder construye · Strategy calcula · State controla · Observer notifica', foreground=TEAL, font=('Helvetica', 12, 'bold')).pack(anchor='w', pady=11)
        ttk.Label(frame, text='Los registros se conservan al cerrar. Los pagos y reembolsos se anotan con comprobantes externos;\nesta aplicación no cobra tarjetas ni emite boletos de una aerolínea. El catálogo de vuelos lo crea el operador.', style='Muted.TLabel', justify='left').pack(anchor='w', pady=5)

    def build_flights(self):
        frame = self.tabs['flights']
        self.title(frame, 'Vuelos y disponibilidad', 'El mapa representa los asientos del catálogo local. Pulsa un asiento libre para llevarlo al formulario de reserva.')
        bar = ttk.Frame(frame)
        bar.pack(fill='x', pady=(0, 9))
        ttk.Button(bar, text='Crear vuelo', style='Accent.TButton', command=lambda: self.safe(self.create_flight)).pack(side='left', padx=(0, 8))
        ttk.Button(bar, text='Cambiar horario', command=lambda: self.safe(self.reschedule)).pack(side='left')
        ttk.Button(bar, text='Actualizar', command=lambda: self.safe(self.refresh)).pack(side='right')
        tree = self.table(frame, 'flights', [('code', 'Vuelo'), ('route', 'Ruta'), ('date', 'Salida (UTC−05)'), ('base', 'Precio base'), ('seats', 'Libres / total')], [100, 360, 180, 190, 115], height=4, expand=False)
        tree.bind('<<TreeviewSelect>>', lambda _e: self.draw_seats())
        ttk.Label(frame, text='● Disponible    ● Ocupado    |    Primera · Premium · Económica', foreground=TEAL).pack(anchor='w', pady=(8, 5))
        map_frame = ttk.Frame(frame)
        map_frame.pack(fill='both', expand=True)
        self.seat_canvas = tk.Canvas(map_frame, background='white', highlightthickness=0, height=170)
        scroll = ttk.Scrollbar(map_frame, command=self.seat_canvas.yview)
        self.seat_canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.seat_canvas.pack(fill='both', expand=True)
        self.seat_canvas.bind('<Configure>', lambda _e: self.draw_seats())

    def create_flight(self):
        default_time = (datetime.now(timezone(timedelta(hours=-5))) + timedelta(days=14)).strftime('%Y-%m-%d %H:%M')
        def save(v):
            result = self.changed(lambda: self.controller.create_flight(v), 'Vuelo creado y asientos disponibles.')
            self.tables['flights'].selection_set(result['id'])
            self.draw_seats()
        FormDialog(self.root, 'Crear vuelo', [('code', 'Código del vuelo', 'entry', ''), ('origin', 'Origen', 'entry', ''),
            ('destination', 'Destino', 'entry', ''), ('departure', 'Salida · UTC−05', 'entry', default_time),
            ('price', 'Precio base en COP', 'entry', '300000.00'), ('economy', 'Asientos económicos', 'entry', '24'),
            ('premium', 'Asientos premium', 'entry', '8'), ('first', 'Asientos primera clase', 'entry', '4')], save,
            hint='Introduce los datos de tu catálogo. Fecha: AAAA-MM-DD HH:MM. Máximo 60 asientos por clase y 120 en total; puedes usar 0 en una clase.')

    def reschedule(self):
        flight = self.selected('flights')
        FormDialog(self.root, 'Cambiar horario', [('departure', 'Nueva salida · UTC−05', 'entry', local_time(flight['departure']))],
            lambda v: self.changed(lambda: self.controller.reschedule_flight(flight['id'], v), 'Horario actualizado y notificaciones en proceso.'),
            hint=f"Vuelo {flight['code']}. Las tarifas de las reservas existentes se conservan. No se permite cambiar un vuelo con una reserva abordada.")

    def draw_seats(self):
        canvas = self.seat_canvas
        canvas.delete('all')
        if not self.tables['flights'].selection():
            canvas.create_text(25, 32, anchor='w', text='Crea o selecciona un vuelo para ver sus asientos.', fill=MUTED, font=('Helvetica', 13))
            return
        flight = self.selected('flights')
        seats = self.controller.list_seats(flight['id'])
        width = max(canvas.winfo_width(), 900)
        panel_width = width / 3
        max_height = 150
        for col, cabin in enumerate(('first', 'premium', 'economy')):
            x0 = col * panel_width + 15
            cabin_seats = [s for s in seats if s['cabin'] == cabin]
            available = sum(s['available'] for s in cabin_seats)
            canvas.create_text(x0, 20, anchor='w', text=f'{self.cabin_names[cabin]} · {available}/{len(cabin_seats)} libres', font=('Helvetica', 12, 'bold'), fill=INK)
            if not cabin_seats:
                canvas.create_text(x0, 55, anchor='w', text='Sin asientos en esta clase', fill=MUTED)
            for i, seat in enumerate(cabin_seats):
                x, y = x0 + (i % 4) * 64, 43 + (i // 4) * 39
                tag = f'seat_{seat["label"]}'
                color = '#d8f2ea' if seat['available'] else '#e8dfe2'
                canvas.create_rectangle(x, y, x + 54, y + 29, fill=color, outline='#a7c9c0' if seat['available'] else '#d7bcc3', tags=(tag,))
                canvas.create_text(x + 27, y + 15, text=seat['label'], fill=TEAL if seat['available'] else '#906774', font=('Helvetica', 10, 'bold'), tags=(tag,))
                canvas.tag_bind(tag, '<Button-1>', lambda _e, f=flight, s=seat: self.safe(lambda: self.seat_clicked(f, s)))
                max_height = max(max_height, y + 45)
        canvas.configure(scrollregion=(0, 0, width, max_height))

    def seat_clicked(self, flight, seat):
        if not seat['available']:
            reservation_id = seat.get('reservation_id')
            if reservation_id and self.tables['reservations'].exists(reservation_id):
                self.tables['reservations'].selection_set(reservation_id)
                self.reservation_selection()
                self.notebook.select(self.tabs['reservations'])
            else:
                self.status.configure(text='Asiento ocupado. Actualiza la disponibilidad para ver su reserva.')
            return
        label = next(label for label, fid in self.flight_choices.items() if fid == flight['id'])
        self.new_fields['flight'].set(label)
        self.new_fields['cabin'].set(self.cabin_names[seat['cabin']])
        self.update_new_seats()
        self.new_fields['seat'].set(seat['label'])
        self.update_quote()
        self.notebook.select(self.tabs['new'])

    def build_new(self):
        frame = self.tabs['new']
        self.title(frame, 'Construye una reserva', 'Completa pasajero, vuelo, asiento y servicios. La tarifa se guarda al crear la reserva; el pago se registra después.')
        columns = ttk.Frame(frame)
        columns.pack(fill='both', expand=True)
        left, right = ttk.Frame(columns), ttk.Frame(columns, padding=(24, 0, 0, 0))
        left.pack(side='left', fill='both', expand=True)
        right.pack(side='right', fill='both', expand=True)
        left.columnconfigure(0, weight=1)
        left.columnconfigure(1, weight=1)
        self.new_fields = {}
        for key, label, row, col in [('name', 'Nombre del pasajero', 0, 0), ('email', 'Correo del pasajero', 0, 1), ('agent', 'Correo del agente (opcional)', 2, 0)]:
            ttk.Label(left, text=label).grid(row=row, column=col, sticky='w', pady=(0, 4))
            entry = ttk.Entry(left, width=27)
            entry.grid(row=row + 1, column=col, sticky='ew', padx=(0, 10), pady=(0, 10), columnspan=2 if key == 'agent' else 1)
            self.new_fields[key] = entry
        ttk.Label(left, text='Vuelo').grid(row=4, column=0, sticky='w', pady=(0, 4))
        self.new_fields['flight'] = ttk.Combobox(left, state='readonly', width=50)
        self.new_fields['flight'].grid(row=5, column=0, columnspan=2, sticky='ew', padx=(0, 10), pady=(0, 10))
        self.new_fields['flight'].bind('<<ComboboxSelected>>', lambda _e: self.update_new_seats())
        for key, label, col in [('cabin', 'Clase', 0), ('seat', 'Asiento', 1)]:
            ttk.Label(left, text=label).grid(row=6, column=col, sticky='w', pady=(0, 4))
            combo = ttk.Combobox(left, state='readonly', width=22)
            combo.grid(row=7, column=col, sticky='ew', padx=(0, 10), pady=(0, 8))
            self.new_fields[key] = combo
        self.new_fields['cabin'].configure(values=list(self.cabin_keys))
        self.new_fields['cabin'].current(0)
        self.new_fields['cabin'].bind('<<ComboboxSelected>>', lambda _e: self.update_new_seats())
        extra_frame = ttk.Frame(left)
        extra_frame.grid(row=8, column=0, columnspan=2, sticky='ew', pady=(0, 7))
        self.extra_vars = {}
        for extra in self.extra_catalog:
            value = tk.BooleanVar(value=False)
            self.extra_vars[extra['key']] = value
            ttk.Checkbutton(extra_frame, text=f"{extra['name']} · {money(extra['price'])}", variable=value, command=self.update_quote).pack(anchor='w')
        ttk.Label(left, text='Preferencias (opcional)').grid(row=9, column=0, columnspan=2, sticky='w', pady=(0, 4))
        self.new_fields['preferences'] = tk.Text(left, height=2, width=45, wrap='word', font=('Helvetica', 11), relief='solid', bd=1)
        self.new_fields['preferences'].grid(row=10, column=0, columnspan=2, sticky='ew', padx=(0, 10))
        buttons = ttk.Frame(left)
        buttons.grid(row=11, column=0, columnspan=2, sticky='w', pady=(12, 0))
        ttk.Button(buttons, text='Crear reserva', style='Accent.TButton', command=lambda: self.safe(self.create_reservation)).pack(side='left', padx=(0, 10))
        ttk.Button(buttons, text='Ver mapa', command=lambda: self.notebook.select(self.tabs['flights'])).pack(side='left')
        ttk.Label(right, text='Desglose de la tarifa', style='Heading.TLabel').pack(anchor='w', pady=(0, 12))
        quote_frame = ttk.Frame(right)
        quote_frame.pack(fill='both', expand=True)
        self.quote_text = tk.Text(quote_frame, height=11, width=43, bg='white', fg=INK, font=('Helvetica', 13), padx=16, pady=14, wrap='word', relief='flat', state='disabled')
        quote_scroll = ttk.Scrollbar(quote_frame, command=self.quote_text.yview)
        self.quote_text.configure(yscrollcommand=quote_scroll.set)
        quote_scroll.pack(side='right', fill='y')
        self.quote_text.pack(fill='both', expand=True)
        self.quote_total = ttk.Label(right, text='Selecciona un vuelo', font=('Helvetica', 20, 'bold'), foreground=TEAL)
        self.quote_total.pack(anchor='w', pady=12)
        ttk.Label(right, text='Política académica: clase × temporada × anticipación.\nLos servicios se suman al final. No son tarifas publicadas\npor una aerolínea externa.', style='Muted.TLabel', justify='left').pack(anchor='w', pady=(0, 8))

    def new_selection(self):
        flight_id = self.flight_choices.get(self.new_fields['flight'].get())
        cabin = self.cabin_keys.get(self.new_fields['cabin'].get())
        return flight_id, cabin, [key for key, var in self.extra_vars.items() if var.get()]

    def update_new_seats(self):
        flight_id, cabin, _ = self.new_selection()
        old = self.new_fields['seat'].get()
        seats = self.controller.available_seats(flight_id, cabin)
        self.new_fields['seat'].configure(values=seats)
        self.new_fields['seat'].set(old if old in seats else seats[0] if seats else '')
        self.update_quote()

    def update_quote(self):
        flight_id, cabin, extras = self.new_selection()
        self.quote_text.configure(state='normal')
        self.quote_text.delete('1.0', 'end')
        if not flight_id or not cabin:
            self.quote_text.insert('1.0', 'Crea un vuelo para empezar. Luego selecciona su clase y servicios.')
            self.quote_total.configure(text='Sin tarifa seleccionada')
        else:
            try:
                quote = self.controller.quote(flight_id, cabin, extras)
                lines = [f"Precio base\n{money(quote['base_price'])}"]
                lines += [f"{line['label']}\n{money(line['amount'])}" for line in quote['lines']]
                lines += [f"Factores aplicados\nClase × {quote['cabin_multiplier']}\nTemporada × {quote['season_multiplier']}\nAnticipación × {quote['advance_multiplier']} ({quote['advance_days']} días)"]
                self.quote_text.insert('1.0', '\n\n'.join(lines))
                self.quote_total.configure(text=money(quote['total']))
            except ValueError as exc:
                self.quote_text.insert('1.0', str(exc))
                self.quote_total.configure(text='Tarifa no disponible')
        self.quote_text.configure(state='disabled')

    def create_reservation(self):
        flight_id, cabin, extras = self.new_selection()
        values = {key: self.new_fields[key].get() for key in ('name', 'email', 'agent', 'seat')}
        values.update(flight_id=flight_id, cabin=cabin, extras=extras, preferences=self.new_fields['preferences'].get('1.0', 'end-1c'))
        result = self.changed(lambda: self.controller.create_reservation(values), 'Reserva creada. Registra el pago recibido para poder confirmarla.')
        for key in ('name', 'email', 'agent'):
            self.new_fields[key].delete(0, 'end')
        self.new_fields['preferences'].delete('1.0', 'end')
        self.tables['reservations'].selection_set(result['id'])
        self.reservation_selection()
        self.notebook.select(self.tabs['reservations'])

    def build_reservations(self):
        frame = self.tabs['reservations']
        self.title(frame, 'Reservas y ciclo de vida', 'Las acciones se habilitan según State. Los cambios de asiento y upgrades se permiten únicamente mientras la reserva está pendiente.')
        filters = ttk.Frame(frame)
        filters.pack(fill='x', pady=(0, 8))
        ttk.Label(filters, text='Buscar').pack(side='left', padx=(0, 8))
        self.search = ttk.Entry(filters, width=25)
        self.search.pack(side='left', padx=(0, 12))
        self.search.bind('<KeyRelease>', lambda _e: self.refresh_reservations())
        self.state_filter = ttk.Combobox(filters, values=['Todas'] + list(STATE_NAMES.values()), state='readonly', width=20)
        self.state_filter.current(0)
        self.state_filter.pack(side='left')
        self.state_filter.bind('<<ComboboxSelected>>', lambda _e: self.refresh_reservations())
        ttk.Button(filters, text='Actualizar', command=lambda: self.safe(self.refresh)).pack(side='right')
        tree = self.table(frame, 'reservations', [('code', 'Reserva'), ('name', 'Pasajero'), ('flight', 'Vuelo'), ('seat', 'Clase / asiento'), ('state', 'Estado'), ('total', 'Total'), ('balance', 'Saldo')], [95, 180, 90, 160, 145, 165, 165], height=4)
        tree.bind('<<TreeviewSelect>>', lambda _e: self.reservation_selection())
        self.action_buttons = {}
        for actions in [[('pay', 'Registrar pago', self.pay), ('confirm', 'Confirmar', lambda: self.transition('confirm')), ('upgrade', 'Upgrade', self.upgrade), ('change_seat', 'Cambiar asiento', self.change_seat), ('cancel', 'Cancelar reserva', self.cancel)], [('check_in', 'Check-in', lambda: self.transition('check_in')), ('board', 'Registrar abordaje', lambda: self.transition('board')), ('refund', 'Registrar reembolso', self.refund), ('export', 'Comprobante HTML', self.export), ('detail', 'Ver detalle', self.view_detail)]]:
            bar = ttk.Frame(frame)
            bar.pack(fill='x', pady=(7, 0))
            for key, label, callback in actions:
                button = ttk.Button(bar, text=label, command=lambda cb=callback: self.safe(cb), state='disabled')
                button.pack(side='left', padx=(0, 7))
                self.action_buttons[key] = button
        self.reservation_detail = ttk.Label(frame, text='Selecciona una reserva para consultar sus acciones y saldos.', wraplength=1010, style='Muted.TLabel')
        self.reservation_detail.pack(anchor='w', pady=(10, 4))
        self.state_canvas = tk.Canvas(frame, height=38, bg=BG, highlightthickness=0)
        self.state_canvas.pack(fill='x')

    def refresh_reservations(self):
        rows = self.controller.list_reservations(self.search.get(), self.state_filter.get())
        self.fill('reservations', rows, lambda r: (r['code'], r['passenger_name'], r['flight_code'], f"{self.cabin_names[r['cabin']]} / {r['seat']}", r['status_label'], money(r['total']), money(r['balance'])))
        self.reservation_selection()

    def reservation_selection(self):
        self.state_canvas.delete('all')
        if not self.tables['reservations'].selection():
            for button in self.action_buttons.values():
                button.configure(state='disabled')
            self.reservation_detail.configure(text='Selecciona una reserva para consultar sus acciones y saldos.')
            return
        row = self.controller.get_reservation(self.selected('reservations')['id'])
        for key, button in self.action_buttons.items():
            allowed = key in row['ui_actions'] or key in ('export', 'detail')
            button.configure(state='normal' if allowed else 'disabled')
        self.reservation_detail.configure(text=f"{row['origin']} → {row['destination']} · {local_time(row['departure'])} (UTC−05)\nPagos registrados: {money(row['paid'])}  |  Devuelto: {money(row['refunded'])}  |  Por devolver: {money(row['refund_due'])}")
        for i, state in enumerate(('pending', 'confirmed', 'checked_in', 'boarded', 'cancelled')):
            x = i * 190
            fill = '#087f8c' if row['status'] == state else '#dee7ee'
            self.state_canvas.create_rectangle(x, 4, x + 176, 32, fill=fill, outline='')
            self.state_canvas.create_text(x + 88, 18, text=STATE_NAMES[state], fill='white' if row['status'] == state else MUTED, font=('Helvetica', 11, 'bold'))
            if i < 3:
                self.state_canvas.create_text(x + 183, 18, text='›', fill=MUTED)

    def current_reservation(self):
        return self.controller.get_reservation(self.selected('reservations')['id'])

    def pay(self):
        row = self.current_reservation()
        FormDialog(self.root, 'Registrar pago ya recibido', [('amount', 'Importe en COP', 'entry', row['balance']), ('reference', 'Referencia del comprobante', 'entry', '')],
            lambda v: self.changed(lambda: self.controller.record_payment(row['id'], v), 'Pago registrado. Si no queda saldo, puedes confirmar la reserva.'),
            hint=f"Reserva {row['code']}. Registra un pago realizado fuera de esta aplicación. Esta acción no cobra tarjetas ni transfiere fondos; admite pagos parciales hasta cubrir el saldo.")

    def transition(self, action):
        row = self.current_reservation()
        self.changed(lambda: self.controller.transition(row['id'], action), 'Estado actualizado; Observer notifica a los destinatarios.')

    def change_seat(self):
        row = self.current_reservation()
        seats = self.controller.available_seats(row['flight_id'], row['cabin'])
        if not seats:
            raise ValueError('No hay otro asiento disponible en esta clase.')
        FormDialog(self.root, 'Cambiar asiento', [('seat', 'Asiento disponible', 'choice', seats)],
            lambda v: self.changed(lambda: self.controller.change_seat(row['id'], v), 'Asiento cambiado; el anterior queda disponible.'),
            hint=f"Reserva {row['code']} · Asiento actual {row['seat']}. El precio se conserva.")

    def upgrade(self):
        row = self.current_reservation()
        higher = self.controller.upgrade_choices(row)
        if not higher:
            raise ValueError('La reserva ya está en la clase más alta.')
        dialog = FormDialog(self.root, 'Upgrade de clase', [('cabin', 'Nueva clase', 'choice', list(higher)), ('seat', 'Nuevo asiento', 'choice', [])],
            lambda v: self.changed(lambda: self.controller.upgrade(row['id'], higher[v['cabin']], v), 'Upgrade guardado. Consulta el nuevo saldo antes de confirmar.'),
            hint='Selecciona clase y asiento. Se conservan los factores originales de temporada y anticipación, los servicios y los pagos registrados.')
        def changed_class(_e=None):
            cabin = higher[dialog.values['cabin'].get()]
            preview = self.controller.upgrade_preview(row['id'], cabin)
            seats = preview['seats']
            dialog.values['seat'].configure(values=seats)
            dialog.values['seat'].set(seats[0] if seats else '')
            quote = preview['quote']
            dialog.hint_label.configure(text=f"Total actual: {money(row['total'])}\nNuevo total: {money(quote['total'])} · Saldo: {money(preview['balance'])}\nSe conservan servicios y factores originales. {'Selecciona un asiento disponible.' if seats else 'No hay asientos disponibles en esta clase.'}")
        dialog.values['cabin'].bind('<<ComboboxSelected>>', changed_class)
        changed_class()

    def cancel(self):
        row = self.current_reservation()
        FormDialog(self.root, 'Cancelar reserva', [('reason', 'Motivo', 'text', '')],
            lambda v: self.changed(lambda: self.controller.cancel(row['id'], v), 'Reserva cancelada y asiento liberado. Revisa si hay dinero pendiente de devolución.'),
            hint=f"Reserva {row['code']}. Se libera el asiento y se anula el saldo por cobrar. Los pagos recibidos quedan pendientes de reembolso; no se devuelve dinero automáticamente.")

    def refund(self):
        row = self.current_reservation()
        FormDialog(self.root, 'Registrar devolución realizada', [('amount', 'Importe devuelto en COP', 'entry', row['refund_due']), ('reference', 'Referencia del comprobante', 'entry', '')],
            lambda v: self.changed(lambda: self.controller.record_refund(row['id'], v), 'Reembolso registrado en el historial.'),
            hint=f"Reserva {row['code']}. Introduce el comprobante de una devolución realizada por un medio externo. Esta aplicación únicamente registra el movimiento.")

    def export(self):
        row = self.current_reservation()
        path = filedialog.asksaveasfilename(parent=self.root, title='Guardar comprobante local', initialfile=f"reserva_{row['code']}.html", defaultextension='.html', filetypes=[('Documento HTML', '*.html')])
        if path:
            actual_path = self.controller.export_reservation(row['id'], path)
            self.status.configure(text=f'Comprobante local guardado: {actual_path}')

    def view_detail(self):
        row = self.current_reservation()
        popup = tk.Toplevel(self.root)
        popup.title(f"Reserva {row['code']}")
        popup.geometry('790x640')
        popup.transient(self.root)
        container = ttk.Frame(popup)
        container.pack(fill='both', expand=True)
        text = tk.Text(container, wrap='word', font=('Helvetica', 12), padx=22, pady=20)
        scrollbar = ttk.Scrollbar(container, command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        text.pack(fill='both', expand=True)
        lines = [f"RESERVA {row['code']} · {row['status_label']}", f"Pasajero: {row['passenger_name']} · {row['passenger_email']}", f"Agente: {row['agent_email'] or 'Sin agente'}", f"{row['flight_code']} · {row['origin']} → {row['destination']}", f"Salida: {local_time(row['departure'])} UTC−05 · {self.cabin_names[row['cabin']]} · {row['seat']}", f"Preferencias: {row['preferences'] or 'Ninguna'}", '\nTARIFA']
        lines += [f"{item['label']}: {money(item['amount'])}" for item in row['quote']['lines']]
        lines += [f"Total: {money(row['total'])} · Saldo por pagar: {money(row['balance'])}", f"Pendiente de devolución: {money(row['refund_due'])}", '\nMOVIMIENTOS MANUALES']
        lines += [f"{local_time(item['time'])} · {'Pago' if item['kind'] in ('payment', 'charge') else 'Reembolso'} · {money(item['amount'])} · {item['reference']}" for item in row['payments']]
        lines += ['\nHISTORIAL'] + [f"{local_time(item['time'])} · {item['action']} · {item['from_state']} → {item['to_state']}\n{item['detail']}" for item in row['history']]
        lines += ['\nComprobante local de gestión. No es un boleto aéreo ni prueba de cobro bancario.']
        text.insert('1.0', '\n'.join(lines))
        text.configure(state='disabled')
        ttk.Button(popup, text='Cerrar', command=popup.destroy).pack(pady=10)

    def build_notifications(self):
        frame = self.tabs['notifications']
        self.title(frame, 'Bandeja del operador', 'Observer registra avisos dirigidos al pasajero y al agente. Esta bandeja local muestra los destinatarios; el correo externo sólo funciona si se activa SMTP.')
        bar = ttk.Frame(frame)
        bar.pack(fill='x', pady=(0, 10))
        ttk.Button(bar, text='Ver mensaje', command=lambda: self.safe(self.view_notification)).pack(side='left', padx=(0, 8))
        ttk.Button(bar, text='Marcar como leídas', command=lambda: self.safe(lambda: self.changed(self.controller.mark_notifications_read, 'Notificaciones marcadas como leídas.'))).pack(side='left')
        self.table(frame, 'notifications', [('read', 'Estado'), ('time', 'Fecha'), ('recipient', 'Destinatario'), ('title', 'Asunto'), ('message', 'Mensaje')], [80, 160, 230, 210, 370])

    def view_notification(self):
        row = self.selected('notifications')
        messagebox.showinfo(row['title'], row['message'], parent=self.root)

    def build_events(self):
        frame = self.tabs['events']
        self.title(frame, 'Cómo se ejecuta cada operación', 'Sigue la construcción con Builder, el cálculo con Strategy, las reglas State y la entrega de Observer. La traza técnica no incluye datos personales.')
        container = ttk.Frame(frame)
        container.pack(fill='both', expand=True)
        self.event_view = tk.Text(container, bg=NAVY, fg='#c9e4e6', font=('Menlo', 11), wrap='word', relief='flat', padx=16, pady=12, state='disabled')
        scrollbar = ttk.Scrollbar(container, command=self.event_view.yview)
        self.event_view.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.event_view.pack(fill='both', expand=True)

    def refresh(self):
        self.controller.refresh()

    def render_snapshot(self, snapshot):
        summary = snapshot['summary']
        for key, label in self.counters.items():
            label.configure(text=str(summary[key]))
        self.finance.configure(text=f"Pagos netos registrados: {money(summary['paid'])}    ·    Pendiente de devolución: {money(summary['refund_due'])}")
        old_flight = self.flight_choices.get(self.new_fields['flight'].get())
        flights = snapshot['flights']
        self.fill('flights', flights, lambda r: (r['code'], f"{r['origin']} → {r['destination']}", local_time(r['departure']), money(r['base_price']), f"{r['available']} / {r['seats']}"))
        self.flight_choices = {f"{r['code']} · {r['origin']} → {r['destination']} · {local_time(r['departure'])}": r['id'] for r in flights}
        self.new_fields['flight'].configure(values=list(self.flight_choices))
        choices = [key for key, value in self.flight_choices.items() if value == old_flight]
        self.new_fields['flight'].set(choices[0] if choices else next(iter(self.flight_choices), ''))
        self.update_new_seats()
        self.refresh_reservations()
        self.draw_seats()
        self.refresh_notifications(snapshot['notifications'])

    def refresh_notifications(self, rows=None):
        rows = self.controller.notifications() if rows is None else rows
        signature = repr(rows)
        if signature == self.notification_signature:
            return
        self.notification_signature = signature
        self.fill('notifications', rows, lambda r: ('Leída' if r['read'] else 'Nueva', local_time(r['time']), r['recipient'], r['title'], r['message']))
        self.notebook.tab(self.tabs['notifications'], text=f"Notificaciones ({sum(not row['read'] for row in rows)})")

    def render_events(self):
        lines = [f"{item['time']}  [{item['pattern']}] {item['action']} · {item['detail']}" for item in self.event_history]
        for widget, contents in [(self.live, '\n'.join(lines[-3:])), (self.event_view, '\n'.join(lines))]:
            widget.configure(state='normal')
            widget.delete('1.0', 'end')
            widget.insert('1.0', contents)
            widget.see('end')
            widget.configure(state='disabled')

    def poll(self):
        self.poll_id = None
        update = self.controller.poll()
        if update['events_changed']:
            self.event_history = update['events']
            self.render_events()
        self.refresh_notifications(update['notifications'])
        self.poll_id = self.root.after(700, self.poll)

    def close(self):
        if self.poll_id:
            self.root.after_cancel(self.poll_id)
        self.controller.close()
        self.root.destroy()
