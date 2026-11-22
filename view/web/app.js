/** Controlador MVC del cliente: coordina formularios, adaptador HTTP y vistas. */
import {AirlineAPI} from './api.js';
import * as view from './views.js';

const api = new AirlineAPI();
const main = document.querySelector('main');
const modal = document.querySelector('#modal');
const content = document.querySelector('#modal-content');
const state = {page:'dashboard', catalog:null, snapshot:null, search:'', status:'', refreshing:false};
let formVersion = 0;
let toastTimer;

function toast(message) {
  const box=document.querySelector('#toast');
  box.textContent=message;
  box.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>box.classList.remove('show'),5000);
}

function render() {
  const pages={
    dashboard:()=>view.dashboard(state.snapshot),
    flights:()=>view.title('Vuelos','Administra rutas, horarios y disponibilidad de asientos.',view.button('＋ Crear vuelo','new-flight','','primary'))+`<section class="panel">${view.flightTable(state.snapshot.flights)}</section>`,
    reservations:()=>view.reservationsPage(state.snapshot,state.search,state.status),
    activity:()=>view.activityPage(state.snapshot),
  };
  main.innerHTML=pages[state.page]();
  document.querySelectorAll('[data-nav]').forEach(el=>el.classList.toggle('active',el.dataset.nav===state.page));
  document.querySelector('#unread').textContent=state.snapshot.notifications.filter(n=>!n.read).length;
}

async function refresh(redraw=true) {
  if (state.refreshing) return;
  state.refreshing=true;
  try {
    state.snapshot=await api.snapshot();
    document.querySelector('#connection').textContent='Servidor conectado';
    if(redraw) render();
  } finally {state.refreshing=false;}
}

function openModal(html) {
  formVersion++;
  content.innerHTML=html;
  if (!modal.open) modal.showModal();
  content.querySelector('input,select,button')?.focus();
}
function closeModal(){formVersion++;modal.close();}
modal.addEventListener('cancel',()=>formVersion++);

function bindForm(operation, success='Operación registrada') {
  const form=content.querySelector('form');
  form.addEventListener('submit',async event=>{
    event.preventDefault();
    if (!form.reportValidity()) return;
    const submit=form.querySelector('[type=submit]');
    if(submit.disabled) return;
    submit.disabled=true;
    form.querySelector('.form-error').textContent='';
    try {
      const result=await operation(new FormData(form),form);
      closeModal();
      await refresh();
      toast(success);
      if(result?.passenger_name) openModal(view.detailView(result,state.catalog));
    } catch(error) {
      form.querySelector('.form-error').textContent=error.message;
    } finally {submit.disabled=false;}
  });
  return form;
}

function newFlight() {
  const capacity=state.catalog.cabins.map(c=>view.field(c.name,c.key,'number',c.key==='economy'?'24':'4','required min="0" max="60" step="1"')).join('');
  openModal(`${view.modalHeader('Crear vuelo','Define la operación y los asientos disponibles por cabina.')}<form><div class="form-grid">
    ${view.field('Código de vuelo','code','text','','required maxlength="20" placeholder="AE101"')}
    ${view.field('Salida · hora de Colombia','departure','datetime-local','','required')}
    ${view.field('Origen','origin','text','','required maxlength="60" placeholder="Pereira"')}
    ${view.field('Destino','destination','text','','required maxlength="60" placeholder="Bogotá"')}
    ${view.field('Tarifa base · COP','base_price','number','','required min="0.01" max="1000000000000" step="0.01" placeholder="250000"')}
    </div><div class="form-section"><h3>Capacidad por cabina</h3><div class="capacity-grid">${capacity}</div><p class="hint">Máximo 60 asientos por cabina y 120 por vuelo.</p></div>${view.formFooter('Crear vuelo')}</form>`);
  bindForm(data=>api.command('create_flight',{
    code:data.get('code'), origin:data.get('origin'), destination:data.get('destination'),
    departure:data.get('departure'), base_price:data.get('base_price'),
    seat_counts:Object.fromEntries(state.catalog.cabins.map(c=>[c.key,Number(data.get(c.key))])),
  }),'Vuelo creado');
}

function reschedule(id) {
  const flight=state.snapshot.flights.find(f=>f.id===id);
  openModal(`${view.modalHeader(`Reprogramar ${flight.code}`,'Los pasajeros con reservas activas recibirán una notificación.')}<form>${view.field('Nueva salida · hora de Colombia','departure','datetime-local',flight.departure.slice(0,16),'required')}${view.formFooter('Actualizar horario')}</form>`);
  bindForm(data=>api.command('reschedule_flight',{flight_id:id,departure:data.get('departure')}),'Horario actualizado');
}

function priceHTML(quote) {
  return `<div class="quote-total"><span>Total de la reserva</span><strong>${view.money(quote.total)}</strong></div><ul class="price-lines">${quote.lines.map(l=>`<li><span>${view.escapeHTML(l.label)}</span><strong>${view.money(l.amount)}</strong></li>`).join('')}</ul><p class="hint">Anticipación ${quote.advance_days} días · factor de temporada ${quote.season_multiplier}. El servidor recalcula al guardar.</p>`;
}

async function newReservation(flightId='') {
  const flights=state.snapshot.flights.filter(f=>f.available>0 && new Date(f.departure)>new Date());
  if(!flights.length){toast('Crea un vuelo futuro con asientos disponibles para reservar.');newFlight();return;}
  const extras=state.catalog.extras.map(x=>`<label class="check"><input type="checkbox" name="extras" value="${view.escapeHTML(x.key)}">${view.escapeHTML(x.name)} · ${view.money(x.price)}</label>`).join('');
  openModal(`${view.modalHeader('Nueva reserva','Selecciona un vuelo y un asiento, luego completa los datos del pasajero.')}<form>
    <div class="form-grid">${view.select('Vuelo','flight_id',flights.map(f=>view.option(f.id,`${f.code} · ${f.origin} → ${f.destination}`,f.id===flightId)).join(''))}
    ${view.select('Cabina','cabin',state.catalog.cabins.map(c=>view.option(c.key,c.name)).join(''))}</div>
    <div class="form-section"><h3>Selecciona tu asiento</h3><div id="seats" class="seats" aria-label="Asientos del vuelo"></div><p class="hint">Azul claro · disponible &nbsp; Gris · ocupado &nbsp; Azul intenso · seleccionado</p><input type="hidden" name="seat"></div>
    <div class="form-section form-grid">${view.field('Nombre del pasajero','passenger_name','text','','required maxlength="120" autocomplete="name"')}
    ${view.field('Correo del pasajero','passenger_email','email','','required maxlength="254" autocomplete="email"')}
    ${view.field('Correo del agente · opcional','agent_email','email','','maxlength="254"')}
    ${view.field('Preferencias · opcional','preferences','text','','maxlength="500" placeholder="Ventana, asistencia…"')}</div>
    <div class="form-section"><h3>Servicios adicionales</h3><div class="checks">${extras}</div></div>
    <div id="quote" class="quote">Calculando tarifa…</div>${view.formFooter('Crear reserva')}</form>`);
  const version=formVersion;
  let sequence=0;
  let quoteReady=false;
  const form=bindForm(data=>{
    if(!data.get('seat')) throw new Error('Selecciona un asiento disponible.');
    if(!quoteReady) throw new Error('Espera a que se calcule la tarifa.');
    return api.command('create_reservation',{
      flight_id:data.get('flight_id'), cabin:data.get('cabin'),seat:data.get('seat'),
      passenger_name:data.get('passenger_name'),passenger_email:data.get('passenger_email'),
      agent_email:data.get('agent_email'),extras:data.getAll('extras'),preferences:data.get('preferences'),
    });
  },'Reserva creada y asiento asignado');
  async function updateOptions(resetSeat=true) {
    const current=++sequence;
    quoteReady=false;
    const data=new FormData(form);
    if(resetSeat) form.elements.seat.value='';
    form.querySelector('#quote').textContent='Calculando tarifa…';
    try {
      const [seats,quote]=await Promise.all([api.seats(data.get('flight_id')),api.command('quote',{flight_id:data.get('flight_id'),cabin:data.get('cabin'),extras:data.getAll('extras')})]);
      if(current!==sequence || version!==formVersion) return;
      form.querySelector('#seats').innerHTML=seats.filter(s=>s.cabin===data.get('cabin')).map(s=>`<button type="button" class="seat-button ${s.label===form.elements.seat.value?'selected':''}" data-seat="${view.escapeHTML(s.label)}" ${s.available?'':'disabled'} aria-label="Asiento ${view.escapeHTML(s.label)}${s.available?' disponible':' ocupado'}" aria-pressed="${s.label===form.elements.seat.value}">${view.escapeHTML(s.label)}</button>`).join('') || '<p class="hint">Este vuelo no tiene asientos en esta cabina.</p>';
      form.querySelector('#quote').innerHTML=priceHTML(quote);
      quoteReady=true;
    } catch(error){if(current===sequence && version===formVersion) form.querySelector('#quote').textContent=error.message;}
  }
  form.addEventListener('change',event=>{
    if(['flight_id','cabin','extras'].includes(event.target.name)) updateOptions(event.target.name!=='extras');
  });
  form.querySelector('#seats').addEventListener('click',event=>{
    const seat=event.target.closest('[data-seat]');
    if(!seat || seat.disabled) return;
    form.elements.seat.value=seat.dataset.seat;
    form.querySelectorAll('[data-seat]').forEach(s=>{s.classList.toggle('selected',s===seat);s.setAttribute('aria-pressed',String(s===seat));});
  });
  await updateOptions();
}

async function reservationAction(id,kind) {
  const r=await api.reservation(id);
  if(!r.actions.includes(kind)){toast('La reserva cambió. Actualiza su detalle.');return;}
  const simple={confirm:'La reserva pagada pasará a Confirmada.',check_in:'Se registrará el check-in del pasajero.',board:'Se registrará el abordaje del pasajero.'};
  if(simple[kind]){
    openModal(`${view.modalHeader(view.actionNames[kind],r.code)}<form><p>${simple[kind]}</p>${view.formFooter(view.actionNames[kind])}</form>`);
    bindForm(()=>api.command(kind,{reservation_id:id}));
    return;
  }
  if(kind==='pay'||kind==='refund'){
    const amount=kind==='pay'?r.balance:r.refund_due;
    openModal(`${view.modalHeader(view.actionNames[kind],`${r.code} · Disponible ${view.money(amount)}`)}<form><p class="hint">Registra el importe y la referencia del comprobante externo que ya tienes.</p><div class="form-grid">${view.field('Importe · COP','amount','number',amount,`required min="0.01" max="${view.escapeHTML(amount)}" step="0.01"`)}${view.field('Referencia del comprobante','reference','text','','required maxlength="120"')}</div>${view.formFooter('Registrar comprobante')}</form>`);
    bindForm(data=>api.command(kind==='pay'?'record_payment':'record_refund',{reservation_id:id,amount:data.get('amount'),reference:data.get('reference')}));
    return;
  }
  if(kind==='cancel'){
    openModal(`${view.modalHeader('Cancelar reserva',r.code)}<form><p>El asiento quedará disponible. Los pagos registrados quedarán pendientes de reembolso.</p><label class="field"><span>Motivo de cancelación</span><textarea name="reason" required maxlength="500"></textarea></label>${view.formFooter('Cancelar reserva')}</form>`);
    bindForm(data=>api.command('cancel',{reservation_id:id,reason:data.get('reason')}));
    return;
  }
  const rank=state.catalog.cabins.find(c=>c.key===r.cabin).rank;
  const cabins=kind==='upgrade'?state.catalog.cabins.filter(c=>c.rank>rank):state.catalog.cabins.filter(c=>c.key===r.cabin);
  openModal(`${view.modalHeader(view.actionNames[kind],`${r.code} · Asiento actual ${r.seat}`)}<form><div class="form-grid">${view.select('Cabina','cabin',cabins.map(c=>view.option(c.key,c.name)).join(''))}${view.select('Nuevo asiento','seat','<option value="">Cargando…</option>')}</div><div id="upgrade-quote" class="hint"></div>${view.formFooter('Guardar cambio')}</form>`);
  const version=formVersion;
  let sequence=0;
  const form=bindForm(data=>api.command(kind,{reservation_id:id,seat:data.get('seat'),...(kind==='upgrade'?{cabin:data.get('cabin')}:{})}));
  async function updateSeats(){
    const current=++sequence;
    const cabin=form.elements.cabin.value;
    form.elements.seat.innerHTML='<option value="">Cargando…</option>';
    try{
      const seats=await api.seats(r.flight_id);
      if(version!==formVersion || current!==sequence) return;
      const available=seats.filter(s=>s.cabin===cabin && s.available);
      form.elements.seat.innerHTML=available.length?available.map(s=>view.option(s.label,s.label)).join(''):'<option value="">Sin asientos disponibles</option>';
      if(kind==='upgrade'){
        const quote=await api.command('quote_upgrade',{reservation_id:id,cabin});
        if(version===formVersion && current===sequence) form.querySelector('#upgrade-quote').innerHTML=priceHTML(quote);
      }
    }catch(error){if(version===formVersion) form.querySelector('.form-error').textContent=error.message;}
  }
  form.elements.cabin.addEventListener('change',updateSeats);
  await updateSeats();
}

document.addEventListener('click',async event=>{
  const nav=event.target.closest('[data-nav]');
  if(nav && state.snapshot){state.page=nav.dataset.nav;render();return;}
  const el=event.target.closest('[data-action]');
  if(!el || el.disabled) return;
  const actions={
    close:closeModal, 'new-flight':newFlight,
    'new-reservation':()=>newReservation(), 'reserve-flight':()=>newReservation(el.dataset.id),
    reschedule:()=>reschedule(el.dataset.id),
    detail:async()=>openModal(view.detailView(await api.reservation(el.dataset.id),state.catalog)),
    'reservation-action':()=>reservationAction(el.dataset.id,el.dataset.kind),
    'read-notices':async()=>{await api.command('mark_notifications_read');await refresh();toast('Avisos marcados como leídos');},
    retry:initialize,
  };
  try{await actions[el.dataset.action]?.();}catch(error){toast(error.message);}
});

main.addEventListener('input',event=>{
  if(event.target.id==='search'){
    state.search=event.target.value;
    const rows=state.snapshot.reservations.filter(r=>(!state.status || r.status===state.status) && `${r.code} ${r.passenger_name} ${r.flight_code}`.toLocaleLowerCase('es').includes(state.search.toLocaleLowerCase('es')));
    main.querySelector('#reservation-results').innerHTML=view.reservationTable(rows);
    main.querySelector('.result-count').textContent=`${rows.length} resultados`;
  }
});
main.addEventListener('change',event=>{if(event.target.name==='status-filter'){state.status=event.target.value;render();}});

async function initialize(){
  try{
    const [catalog,snapshot]=await Promise.all([api.catalog(),api.snapshot()]);
    state.catalog=catalog;state.snapshot=snapshot;
    document.querySelector('#connection').textContent='Servidor conectado';
    render();
  }catch(error){main.innerHTML=`<div class="connection-error">${view.escapeHTML(error.message)}</div>${view.button('Reintentar conexión','retry','','primary')}`;}
}
document.querySelector('#today').textContent=new Date().toLocaleDateString('es-CO',{weekday:'long',day:'numeric',month:'long',timeZone:'America/Bogota'});
await initialize();
setInterval(async()=>{
  if(modal.open || document.hidden || ['INPUT','SELECT','TEXTAREA'].includes(document.activeElement?.tagName)) return;
  try{await refresh();}catch{document.querySelector('#connection').textContent='Conexión interrumpida';}
},4000);
