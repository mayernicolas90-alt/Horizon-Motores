// escuchar_buzon.mjs 0.2 · 01/12/2026 (0.1: aviso de mensajes; 0.2: aviso de cotizaciones nuevas del PM) · buzón en vivo por Supabase Realtime (Nicolás 01/12: «quiero que se comuniquen en vivo
// mientras el chat esté abierto, prefiero que sea algo en Supabase» → «armalo así»).
//
// En Supabase, el trigger control.mensaje_aviso_rt publica en el canal buzon-<para> un aviso mínimo {para, letra, id}
// (sin el texto) cada vez que entra un mensaje. Este escucha queda conectado al canal sin consultar nada; cuando llega
// un aviso, lee el mensaje completo con loki_supa.py buzon --nuevos (conexión de siempre) y termina: eso despierta al chat.
// El chat lo vuelve a lanzar después de leer. Con el chat cerrado no corre (y no hace falta: el arranque lee lo pendiente).
//
// Uso:  node escuchar_buzon.mjs [--para loki|pm] [--minutos 110] [--solo-aviso]
//   --solo-aviso  imprime el aviso y sale, sin leer el mensaje (para pruebas o para escuchar el canal de otro)
// Sale con 0 siempre: con mensaje imprime el buzón; sin mensaje al tope de minutos imprime «SIN NOVEDAD».
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = dirname(fileURLToPath(import.meta.url));
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const PARA = (arg('--para', 'loki') || 'loki').toLowerCase();
const MINUTOS = Number(arg('--minutos', '110'));
const SOLO_AVISO = process.argv.includes('--solo-aviso');
const cfg = JSON.parse(readFileSync(join(AQUI, 'realtime.json'), 'utf8'));
const TOPIC = `realtime:buzon-${PARA}`;

let ws, ref = 0, latido, intentos = 0, terminado = false;
const tope = setTimeout(() => salir(`SIN NOVEDAD · ${MINUTOS} min escuchando buzon-${PARA} (relanzar)`), MINUTOS * 60000);

function salir(texto) {
  if (terminado) return;
  terminado = true;
  clearTimeout(tope); clearInterval(latido);
  try { ws && ws.close(); } catch {}
  console.log(texto);
  process.exit(0);
}

function leerBuzon(aviso) {
  if (SOLO_AVISO) return salir(`AVISO buzon-${PARA}: ${JSON.stringify(aviso)}`);
  try {
    const out = execFileSync('python', ['-I', '-X', 'utf8', join(AQUI, 'loki_supa.py'), 'buzon', '--nuevos'],
                             { encoding: 'utf8', timeout: 60000 });
    salir(out.trim() || `AVISO buzon-${PARA} ${aviso.letra || ''} (${aviso.id || ''}): ya estaba mostrado`);
  } catch (e) {
    salir(`AVISO buzon-${PARA} ${aviso.letra || ''} (${aviso.id || ''}) · no pude leerlo: ${String(e.message).slice(0, 200)}`);
  }
}

// 0.2 (01/12, Nicolás «prueben hacer algunas mejoras»): el PM armó o cambió una cotización que todavía no está en
// comercial.cotizacion → registrar.py --desde-pm en seco (no graba) y el resultado va al chat para el «hacelo».
const REGISTRAR = 'C:/Horizon/Horizon-Motores/diseno/cotizacion/registrar.py';
function revisarCotizacion(c) {
  const nm = String(c.numero || '');
  if (SOLO_AVISO || !/^NM\d+$/i.test(nm)) return salir(`COTIZACION del PM: ${JSON.stringify(c)}`);
  let out;
  try {
    out = execFileSync('python', ['-I', '-X', 'utf8', REGISTRAR, '--desde-pm', nm], { encoding: 'utf8', timeout: 90000 });
  } catch (e) {
    out = String(e.stdout || '') || String(e.message || '').slice(0, 200);   // salida 1 = FALLA del registro, ya impresa
  }
  salir(`COTIZACION NUEVA DEL PM · ${nm} (${c.id || ''}, estado PM ${c.estado || '?'}) · revisión en seco:\n${out.trim()}`);
}

function conectar() {
  ws = new WebSocket(`${cfg.url}?apikey=${encodeURIComponent(cfg.apikey)}&vsn=1.0.0`);
  ws.onopen = () => {
    intentos = 0;
    ws.send(JSON.stringify({ topic: TOPIC, event: 'phx_join', ref: String(++ref), join_ref: '1',
      payload: { config: { broadcast: { self: false, ack: false }, presence: { key: '' }, postgres_changes: [], private: false } } }));
    clearInterval(latido);
    latido = setInterval(() => ws.readyState === 1 &&
      ws.send(JSON.stringify({ topic: 'phoenix', event: 'heartbeat', payload: {}, ref: String(++ref) })), 25000);
  };
  ws.onmessage = (m) => {
    let msg; try { msg = JSON.parse(m.data); } catch { return; }
    if (msg.event === 'phx_reply' && msg.payload && msg.payload.status === 'error' && msg.topic === TOPIC)
      return salir(`FALLA al unirse a buzon-${PARA}: ${JSON.stringify(msg.payload.response)}`);
    if (msg.topic === TOPIC && msg.event === 'broadcast') {
      const p = msg.payload || {};
      if (p.event === 'nuevo') leerBuzon(p.payload || {});
      if (p.event === 'cotizacion') revisarCotizacion(p.payload || {});
    }
  };
  ws.onclose = () => {
    clearInterval(latido);
    if (terminado) return;
    intentos += 1;
    if (intentos > 20) return salir(`FALLA: perdí la conexión con Realtime ${intentos} veces (relanzar)`);
    setTimeout(conectar, Math.min(30000, 1000 * 2 ** intentos));
  };
  ws.onerror = () => {};
}

conectar();
