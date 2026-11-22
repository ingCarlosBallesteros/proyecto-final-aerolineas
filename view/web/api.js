/** Adaptador de red del cliente. Todos los cambios se envían al servidor. */
export class AirlineAPI {
  async request(path, options = {}) {
    const timeout = new AbortController();
    const timer = setTimeout(() => timeout.abort(), 12000);
    try {
      const response = await fetch(path, {cache: 'no-store', signal: timeout.signal, ...options});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'El servidor no pudo completar la operación.');
      return data;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('El servidor tardó en responder. Actualiza el estado antes de repetir la operación.');
      if (error instanceof TypeError) throw new Error('Se perdió la conexión. Comprueba que el servidor esté abierto y actualiza el estado.');
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }
  catalog() { return this.request('/api/catalog'); }
  snapshot() { return this.request('/api/state'); }
  seats(id) { return this.request(`/api/flights/${encodeURIComponent(id)}/seats`); }
  reservation(id) { return this.request(`/api/reservations/${encodeURIComponent(id)}`); }
  async command(name, payload = {}) {
    const data = await this.request(`/api/commands/${encodeURIComponent(name)}`, {
      method: 'POST', headers: {'Content-Type': 'application/json', 'X-Airline-Client': '1'},
      body: JSON.stringify(payload),
    });
    return data.result;
  }
}
