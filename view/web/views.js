/** Vistas puras. Escapan datos y presentan las proyecciones recibidas del servidor. */
export const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[char]));
export const money = value => new Intl.NumberFormat('es-CO', {style:'currency', currency:'COP', maximumFractionDigits:2}).format(Number(value || 0));
export const date = value => new Intl.DateTimeFormat('es-CO', {dateStyle:'medium', timeStyle:'short', timeZone:'America/Bogota'}).format(new Date(value));
const e = escapeHTML;
export const actionNames = {pay:'Registrar pago', confirm:'Confirmar reserva', cancel:'Cancelar reserva', check_in:'Realizar check-in', board:'Registrar abordaje', refund:'Registrar reembolso', change_seat:'Cambiar asiento', upgrade:'Mejorar cabina'};
export const statusNames = {pending:'Pendiente', confirmed:'Confirmada', checked_in:'Check-in', boarded:'Abordada', cancelled:'Cancelada'};
export const badge = (status, label) => `<span class="badge ${e(status)}">${e(label || statusNames[status])}</span>`;
export const empty = (title, text, button='') => `<div class="empty"><span class="empty-mark">↗</span><h3>${e(title)}</h3><p>${e(text)}</p>${button}</div>`;
export const button = (text, action, id='', type='secondary') => `<button class="button ${type}" data-action="${e(action)}" data-id="${e(id)}">${e(text)}</button>`;
export const title = (heading, sub, action='') => `<div class="section-heading"><div><h1>${e(heading)}</h1><p>${e(sub)}</p></div>${action}</div>`;
export const field = (label, name, type='text', value='', attributes='') => `<label class="field"><span>${e(label)}</span><input name="${e(name)}" type="${type}" value="${e(value)}" ${attributes}></label>`;
export const option = (value, label, selected=false) => `<option value="${e(value)}" ${selected?'selected':''}>${e(label)}</option>`;
export const select = (label, name, options) => `<label class="field"><span>${e(label)}</span><select name="${e(name)}" required>${options}</select></label>`;
export const modalHeader = (heading, sub='') => `<header class="dialog-header"><div><h2 id="modal-title">${e(heading)}</h2><p>${e(sub)}</p></div><button class="icon-button" data-action="close" aria-label="Cerrar ventana">×</button></header>`;
export const formFooter = (submit='Guardar') => `<p class="form-error" role="alert"></p><div class="dialog-footer"><button type="button" class="button secondary" data-action="close">Cerrar</button><button type="submit" class="button primary">${e(submit)}</button></div>`;

export function flightTable(flights) {
  if (!flights.length) return empty('Tu operación comienza con un vuelo', 'Define la ruta, la fecha de salida y la capacidad por cabina.', button('Crear primer vuelo','new-flight','','primary'));
  return `<div class="table-scroll"><table><thead><tr><th>Vuelo / ruta</th><th>Salida · Colombia</th><th>Disponibilidad</th><th>Tarifa base</th><th><span class="sr-only">Acciones</span></th></tr></thead><tbody>${flights.map(f => {
    const occupied = f.seats-f.available;
    return `<tr><td><strong>${e(f.code)}</strong><span class="cell-sub">${e(f.origin)} <span class="arrow">→</span> ${e(f.destination)}</span></td><td>${e(date(f.departure))}</td><td><span class="availability">${f.available} <small>de ${f.seats} libres</small></span><progress value="${occupied}" max="${f.seats}" aria-label="${occupied} asientos ocupados"></progress></td><td>${money(f.base_price)}</td><td><div class="row-actions">${button('Reservar','reserve-flight',f.id)}${button('Horario','reschedule',f.id,'quiet')}</div></td></tr>`;
  }).join('')}</tbody></table></div>`;
}

export function reservationTable(rows) {
  if (!rows.length) return empty('Sin reservas para mostrar', 'Las reservas que crees aparecerán aquí con su estado y saldo.');
  return `<div class="table-scroll"><table><thead><tr><th>Pasajero / reserva</th><th>Vuelo</th><th>Asiento</th><th>Estado</th><th>Total / saldo</th><th><span class="sr-only">Acciones</span></th></tr></thead><tbody>${rows.map(r => `<tr><td><strong>${e(r.passenger_name)}</strong><span class="cell-sub mono">${e(r.code)}</span></td><td>${e(r.flight_code)}<span class="cell-sub">${e(r.origin)} → ${e(r.destination)}</span></td><td><span class="seat-label">${e(r.seat)}</span></td><td>${badge(r.status, r.status_label)}</td><td><strong>${money(r.total)}</strong><span class="cell-sub">Saldo ${money(r.balance)}</span></td><td>${button('Ver reserva','detail',r.id,'quiet')}</td></tr>`).join('')}</tbody></table></div>`;
}

export function dashboard(snapshot) {
  const s=snapshot.summary;
  const upcoming=snapshot.flights.filter(f=>new Date(f.departure)>new Date()).slice(0,4);
  const metrics=[['Vuelos registrados',s.flights,'Rutas en tu operación'],['Reservas activas',s.active,`${s.pending} pendientes de confirmar`],['Pagos netos registrados',money(s.paid),'Comprobantes externos'],['Reembolsos pendientes',money(s.refund_due),'Importe por devolver']];
  return `${title('Cada viaje, bajo control.', 'Organiza vuelos, gestiona reservas y sigue cada cambio de la operación.')}
  <section class="metrics" aria-label="Resumen de operación">${metrics.map(([name,value,hint],i)=>`<article class="metric ${i===1?'accent':''}"><span>${e(name)}</span><strong>${e(value)}</strong><small>${e(hint)}</small></article>`).join('')}</section>
  <section class="panel"><header class="panel-header"><div><h2>Próximas salidas</h2><p>Disponibilidad actualizada desde el servidor</p></div>${button('＋ Crear vuelo','new-flight','','primary')}</header>${flightTable(upcoming)}</section>
  <section class="panel"><header class="panel-header"><div><h2>Reservas recientes</h2><p>Seguimiento del pasajero y del estado de su viaje</p></div><button class="text-button" data-nav="reservations">Ver todas →</button></header>${reservationTable(snapshot.reservations.slice(0,5))}</section>`;
}

export function reservationsPage(snapshot, term='', status='') {
  const rows=snapshot.reservations.filter(r=>(!status || r.status===status) && `${r.code} ${r.passenger_name} ${r.flight_code}`.toLocaleLowerCase('es').includes(term.toLocaleLowerCase('es')));
  return `${title('Reservas', 'Consulta el historial, los pagos y las acciones disponibles de cada reserva.',button('＋ Nueva reserva','new-reservation','','primary'))}
  <section class="panel"><div class="filters"><label class="field search"><span>Buscar reserva</span><input id="search" type="search" placeholder="Pasajero, código o vuelo" value="${e(term)}"></label>${select('Estado','status-filter',option('','Todos los estados',!status)+Object.entries(statusNames).map(([k,v])=>option(k,v,status===k)).join(''))}<span class="result-count">${rows.length} resultados</span></div><div id="reservation-results">${reservationTable(rows)}</div></section>`;
}

export function activityPage(snapshot) {
  return `${title('Actividad', 'Notificaciones e historial de ejecución de la operación.',button('Marcar avisos como leídos','read-notices'))}
  <div class="activity-grid"><section class="panel"><header class="panel-header"><div><h2>Notificaciones</h2><p>Seguimiento de cambios para pasajeros y agentes</p></div></header><div class="notifications">${snapshot.notifications.length?snapshot.notifications.slice(0,60).map(n=>`<article class="notice ${n.read?'':'unread'}"><div><strong>${e(n.title)}</strong><time>${e(date(n.time))}</time></div><p>${e(n.message)}</p><small>${e(n.recipient)}</small></article>`).join(''):empty('Bandeja vacía','Los cambios de una reserva generan avisos automáticamente.')}</div></section>
  <section class="panel"><header class="panel-header"><div><h2>Procesos del servidor</h2><p>Patrones y operaciones que se ejecutan en cada acción</p></div></header><div class="trace">${[...snapshot.events].reverse().slice(0,80).map(ev=>`<article><div><span class="pattern">${e(ev.pattern)}</span><time>${e(new Date(ev.time).toLocaleTimeString('es-CO',{timeZone:'America/Bogota'}))}</time></div><strong>${e(ev.action)}</strong><p>${e(ev.detail)}</p></article>`).join('')}</div></section></div>`;
}

export function detailView(r, catalog) {
  const current=catalog.cabins.find(c=>c.key===r.cabin);
  const canUpgrade=catalog.cabins.some(c=>c.rank>(current?.rank ?? 0));
  return `${modalHeader(r.code, `${r.flight_code} · ${r.origin} → ${r.destination}`)}<div class="detail-top">${badge(r.status,r.status_label)}<span class="seat-label">Asiento ${e(r.seat)}</span><span>${e(current?.name || r.cabin)}</span></div>
  <div class="detail-grid"><div><small>PASAJERO</small><h3>${e(r.passenger_name)}</h3><p>${e(r.passenger_email)}</p></div><div><small>SALIDA · COLOMBIA</small><h3>${e(date(r.departure))}</h3><p>${e(r.preferences || 'Sin preferencias adicionales')}</p></div></div>
  <div class="money-strip"><div><small>Total</small><strong>${money(r.total)}</strong></div><div><small>Pagos registrados</small><strong>${money(r.paid)}</strong></div><div><small>${r.status==='cancelled'?'Por reembolsar':'Saldo'}</small><strong>${money(r.status==='cancelled'?r.refund_due:r.balance)}</strong></div></div>
  <div class="detail-actions">${r.actions.filter(a=>a!=='upgrade'||canUpgrade).map(a=>`<button class="button ${a==='cancel'?'danger':'secondary'}" data-action="reservation-action" data-kind="${a}" data-id="${e(r.id)}">${e(actionNames[a])}</button>`).join('')}<a class="button quiet" href="/api/reservations/${e(r.id)}/receipt" download>Descargar comprobante</a></div>
  <details open><summary>Desglose de tarifa</summary><ul class="price-lines">${r.quote.lines.map(l=>`<li><span>${e(l.label)}</span><strong>${money(l.amount)}</strong></li>`).join('')}</ul></details>
  <details><summary>Pagos y reembolsos · ${r.payments.length}</summary><ul class="price-lines">${r.payments.map(p=>`<li><span>${p.kind==='refund'?'Reembolso':'Pago'} · ${e(p.reference)}<small>${e(date(p.time))}</small></span><strong>${money(p.amount)}</strong></li>`).join('') || '<li>Sin movimientos registrados.</li>'}</ul><p class="hint">Los importes corresponden a comprobantes externos registrados por el operador.</p></details>
  <details><summary>Historial · ${r.history.length} eventos</summary><ol class="history">${[...r.history].reverse().map(h=>`<li><strong>${e(h.detail)}</strong><small>${e(date(h.time))} · ${e(statusNames[h.to_state] || h.to_state)}</small></li>`).join('')}</ol></details><div class="dialog-footer">${button('Cerrar','close')}</div>`;
}
