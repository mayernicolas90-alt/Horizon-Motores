/* Motor de Seguimiento · bloque <script id="hz-rueda"> del CRM 5SPm · líneas 6874-7012 de la página versión 1796658328-1990 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* 30/10 · Rueda de la base (box en Seguimiento): 15 fichas por día para que toda la base se mueva y se actualice de a poco.
   Ciclo sin respuesta: 3 → 5 → 10 → 15 días (después cada 15). Respondió: vuelve a 3. No corresponde: sale de la rueda.
   Campos propios en la ficha: ruedaFecha (cuándo vuelve), ruedaIntentos (sin respuesta seguidos), ruedaFuera ("si").
   El cupo del día se guarda en config/rueda {fecha, ids, hechos} para que sea el mismo en todos los dispositivos.
   No toca proximaFecha ni proximaAccion: la agenda comercial sigue igual. "Sin respuesta" no cuenta como contacto. */
const HZR_CUPO=10,HZR_DIAS=[3,5,10,15];/* 01/12 Nicolás: «10 por día» (base inactiva, prioridad) */
/* 07/12 rueda 1.1 (Nicolás: «vos deberías leer el datacenter» → «copia diaria»): después del arrastre y de las que vuelven por ruedaFecha,
   la rueda toma el orden del datacenter (config/ruedaOrden, copia diaria de motores.contactar que hace Loki con rueda_desde_datacenter.py;
   posventa y cuentas que no se trabajan ya vienen fuera). Ese orden incluye clientes ganados (recompra). Si el documento falta o tiene
   más de 3 días, sigue el orden viejo (contacto más viejo). Qué ofrecer: el del datacenter primero. */
const HZR_RES={respondio:'Respondió',sin_respuesta:'Sin respuesta',no_corresponde:'No corresponde'};
function hzrAbierta(o){
 if(['cotizado','negociacion'].includes(o.etapa))return true;
 if((st.cots||[]).some(c=>c.oportunidadId===o.id&&!c.archivada&&!['aceptada','rechazada'].includes(String(c.estado||'').toLowerCase())&&!(typeof hzWon==='function'&&hzWon(c))))return true;
 if((st.mues||[]).some(m=>m.oportunidadId===o.id&&typeof MACTIVA!=='undefined'&&MACTIVA.has(String(m.estado||'').toLowerCase())))return true;
 return false}
function hzrBase(o){return !o.archivada&&o.noProspectar!=='si'&&o.ruedaFuera!=='si'&&!['ganado','perdido'].includes(o.etapa)&&!hzrAbierta(o)}
function hzrElegible(o,t){return hzrBase(o)&&!!waNumber(o.telefono)&&!(o.proximaFecha&&o.proximaFecha>t)}
function hzrElegibleDC(o,t){return !o.archivada&&o.noProspectar!=='si'&&o.ruedaFuera!=='si'&&o.etapa!=='perdido'&&!hzrAbierta(o)&&!!waNumber(o.telefono)&&!(o.proximaFecha&&o.proximaFecha>t)}
function hzrDC(t){const d=st.ruedaOrden;if(!d||!Array.isArray(d.items)||!d.fecha)return [];const dias=(new Date(t+'T12:00:00Z')-new Date(String(d.fecha).slice(0,10)+'T12:00:00Z'))/864e5;return dias>=0&&dias<=3?d.items:[]}
function hzrFalta(o){const f=[];
 if(o.usaFH!=='si'&&!o.marcaOlt)f.push('FiberHome Sí/No · OLT');
 if(!String(o.contacto||'').trim())f.push('Nombre del contacto');
 if(!String(o.productos||'').trim()&&o.clienteHorizon!=='si')f.push('Qué compra');
 return f}
function hzrArmar(t){
 const prev=st.rueda||{},hechos=prev.hechos||{},ids=[],ya=new Set();
 const dc=hzrDC(t),dcIds=new Set(dc.map(i=>i.id));
 const ok=o=>o&&!ya.has(o.id)&&(hzrElegible(o,t)||(dcIds.has(o.id)&&hzrElegibleDC(o,t)));
 const push=o=>{ids.push(o.id);ya.add(o.id)};
 /* 1) lo que quedó sin cerrar del cupo anterior */
 if(prev.fecha&&prev.fecha<t)for(const id of prev.ids||[]){if(ids.length>=HZR_CUPO)break;if(hechos[id])continue;const o=st.ops.find(x=>x.id===id);if(ok(o))push(o)}
 /* 2) las que vuelven hoy según el ciclo */
 st.ops.filter(o=>o.ruedaFecha&&o.ruedaFecha<=t).sort((a,b)=>a.ruedaFecha.localeCompare(b.ruedaFecha)).forEach(o=>{if(ids.length<HZR_CUPO&&ok(o))push(o)});
 /* 2b) rueda 1.1: el orden del datacenter */
 for(const it of dc){if(ids.length>=HZR_CUPO)break;const o=st.ops.find(x=>x.id===it.id);if(o&&(!o.ruedaFecha||o.ruedaFecha<=t)&&ok(o))push(o)}
 /* 3) fichas que nunca entraron, del contacto más viejo al más nuevo (nunca contactadas primero) */
 st.ops.filter(o=>!o.ruedaFecha).sort((a,b)=>(lastContact(a)||'').localeCompare(lastContact(b)||'')||String(a.empresa||'').localeCompare(String(b.empresa||''),'es')).forEach(o=>{if(ids.length<HZR_CUPO&&ok(o))push(o)});
 return {fecha:t,ids,hechos:{},armado:new Date().toISOString()};
}
let hzrArmando=false;
function hzrAsegurar(){
 const t=today();if(!st.db||!st.ruedaLista||!st.ruedaOrdenLista||!(st.ops||[]).length||hzrArmando)return;
 if(st.rueda&&st.rueda.fecha===t)return;
 hzrArmando=true;const d=hzrArmar(t);st.rueda=d;
 st.db.collection('config').doc('rueda').set(d).catch(e=>console.warn('[Horizon] rueda',e)).finally(()=>{hzrArmando=false});
}
/* Qué ofrecerle a cada ficha: reglas "ofrecer_cliente" del motor PM 1.6 (30/10), portadas tal cual. */
const HZR_OFRECER={
 'FiberHome':'ONT HG6145F3 y HG6543D · preguntar el modelo de OLT (AN5516 o AN6000) para ofrecer placas',
 'FiberHome AN5516':'ONT HG6145F3 y HG6543D (verificar versión de sistema y placa) · AN6000-7 cuando se quede sin puertos o quiera 10G',
 'FiberHome AN6000':'ONT HG6145F3 y HG6543D · placas GPOA C+ y GFOA C+ para crecer o pasar a XGS-PON',
 'Huawei':'Lista Huawei: placas GPHF C+ y CGHF C+ Combo, rectificador ETP48100 · ONT FiberHome solo con ACS para el WiFi'};
function hzrPerfil(o){const pl=x=>String(x||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 if(pl(o.marcaOlt).startsWith('no tiene'))return 'sin OLT';
 const marca=pl(o.marcaOlt)+' '+((o.oltFH==='si'||(!o.marcaOlt&&o.usaFH==='si'&&o.fhTipo!=='pasivo'))?'fiberhome':''),mod=pl(o.modeloOlt)+' '+pl(o.notas);
 if(/fiber ?home/.test(marca)){if(mod.includes('5516'))return 'FiberHome AN5516';if(/an6000|olt6000|6000/.test(mod))return 'FiberHome AN6000';return 'FiberHome'}
 if(marca.includes('huawei'))return 'Huawei';return null}
function hzrOfrecer(o){const p=hzrPerfil(o);let rep='';const dci=hzrDC(today()).find(i=>i.id===o.id);if(dci&&dci.ofrecer)return dci.ofrecer+' (datacenter) · '+hzrOfrecerBase(o,p);
 try{const pat=typeof hzBuyPattern==='function'?hzBuyPattern(o):null;if(pat&&(pat.productos||[]).length)rep='Ya compró: '+pat.productos.slice(0,2).join(', ')+(pat.cycle?' · cada '+pat.cycle+' días':'')+(pat.status==='toca'?' · le toca':pat.status==='atrasado'?' · atrasado':'')}catch(e){}
 const base=hzrOfrecerBase(o,p);return rep?rep+' · '+base:base}
function hzrOfrecerBase(o,p){
 if(p==='sin OLT')return 'No tiene OLT: pasivos y cables (cajas, ADSS, drop)';
 if(p&&HZR_OFRECER[p])return HZR_OFRECER[p];
 if(o.usaFH==='si'&&o.fhTipo==='pasivo')return 'Compra pasivo FiberHome: cajas FitDP, ADSS y drop · preguntar qué OLT tiene';
 return 'Preguntar qué OLT tiene (marca y modelo) para saber qué ofrecerle'}
function hzrDiasTxt(o,t){const lc=lastContact(o);if(!lc)return 'nunca contactado';const n=Math.round((new Date(t+'T12:00:00Z')-new Date(lc+'T12:00:00Z'))/864e5);return n<=0?'contactado hoy':n===1?'hace 1 día':'hace '+n+' días'}
function hzrBoxHTML(){
 hzrAsegurar();
 const t=today(),r=st.rueda&&st.rueda.fecha===t?st.rueda:null,hechos=(r&&r.hechos)||{};
 const lista=r?(r.ids||[]).map(id=>st.ops.find(o=>o.id===id)).filter(Boolean):[];
 const pend=lista.filter(o=>!hechos[o.id]),done=lista.filter(o=>hechos[o.id]);
 const base=(st.ops||[]).filter(hzrBase),conTel=base.filter(o=>waNumber(o.telefono)),sinTel=base.filter(o=>!waNumber(o.telefono));
 const enRueda=conTel.filter(o=>o.ruedaFecha).length,porVer=conTel.length-enRueda;
 const wa=o=>{const n=waNumber(o.telefono);return n?`<a class="wal" href="https://wa.me/${n}" target="_blank" rel="noopener" title="WhatsApp: ${esc(o.telefono)}" aria-label="Abrir WhatsApp de ${esc(o.empresa||'cliente')}"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm5.3 14.1c-.2.6-1.3 1.2-1.8 1.2-.5.1-1 .1-3.3-.8-2.8-1.1-4.6-4-4.7-4.2-.1-.2-1.1-1.5-1.1-2.9s.7-2.1 1-2.3c.2-.3.5-.3.7-.3h.5c.2 0 .4 0 .6.5l.8 2c.1.2.1.4 0 .5l-.3.5-.4.4c-.1.1-.3.3-.1.6.2.3.8 1.3 1.6 2.1 1.1 1 2 1.3 2.3 1.4.3.2.5.1.6-.1l.9-1c.2-.3.4-.2.6-.1l1.9.9c.3.1.5.2.5.3.1.2.1.7-.1 1.3z"/></svg></a>`:''};
 const esc2=o=>{const n=Number(o.ruedaIntentos)||0;return o.ruedaFecha?(n?`${n} sin respuesta · ciclo ${HZR_DIAS[Math.min(n,3)]} días`:'ciclo 3 días'):'primera vuelta'};
 const row=o=>{const f=hzrFalta(o),vieja=o.ruedaFecha&&o.ruedaFecha<t?` · <b>desde el ${esc(ddmm(o.ruedaFecha).slice(0,5))}</b>`:'';
  return `<div class="hzw-row hzr-row"><button type="button" class="hzw-name" data-hzr-open="${esc(o.id)}"><strong>${esc(o.empresa||'Cliente')}</strong>${f.length?`<span class="hzr-falta">Falta: ${esc(f[0])}</span>`:''}<small>${esc(o.contacto||'Sin contacto')} · ${esc(o.telefono||'')} · ${esc(stageName(o.etapa))} · ${esc(hzrDiasTxt(o,t))} · ${esc(esc2(o))}${vieja}</small>${f.length>1?`<small class="hzr-mas">También falta: ${f.slice(1).map(esc).join(' · ')}</small>`:''}${(()=>{const G='Preguntar qué OLT tiene (marca y modelo) para saber qué ofrecerle';let x=hzrOfrecer(o);if(f.some(z=>z.includes('OLT'))){x=x.replace(' · '+G,'');if(x===G)x=''}return x?`<small class="hzr-of">Ofrecer: ${esc(x)}</small>`:''})()}</button><span class="hzw-btns">${wa(o)}<button type="button" class="si" data-hzr-res="respondio" data-hzr-id="${esc(o.id)}">Respondió</button><button type="button" data-hzr-res="sin_respuesta" data-hzr-id="${esc(o.id)}">Sin respuesta</button><button type="button" class="no" data-hzr-res="no_corresponde" data-hzr-id="${esc(o.id)}">No corresponde</button></span></div>`};
 const doneRow=o=>{const h=hechos[o.id];return `<div class="hzw-acc hzr-done"><button type="button" class="hzw-name" data-hzr-open="${esc(o.id)}"><strong>${esc(o.empresa||'Cliente')}</strong><small>${esc(HZR_RES[h.res]||h.res)}${h.vuelve?' · vuelve el '+esc(ddmm(h.vuelve).slice(0,5)):''}</small></button></div>`};
 const stRows=sinTel.slice().sort((a,b)=>String(a.empresa||'').localeCompare(String(b.empresa||''),'es')).map(o=>`<div class="hzw-acc"><button type="button" class="hzw-name" data-hzr-open="${esc(o.id)}"><strong>${esc(o.empresa||'Cliente')}</strong><small>${esc(o.contacto||'Sin contacto')}${o.email?' · '+esc(o.email):''} · ${esc(stageName(o.etapa))}</small></button></div>`).join('');
 return `<details class="hz-pipeline-bandeja hz-bandeja-top" id="hz-rueda-popover" aria-label="Rueda de la base"${st.ruedaOpen?' open':''}><summary class="hz-bandeja-tab" title="${HZR_CUPO} fichas por día para que toda la base se mueva"><span class="hz-bandeja-tab-icon" aria-hidden="true">↻</span><span class="hz-bandeja-tab-label">Base del día${r?' · '+pend.length:''}</span><span class="hz-bandeja-tab-arrow" aria-hidden="true">⌄</span></summary><div class="hz-bandeja-content"><div class="hz-bandeja-panel-head"><div><span class="hz-bandeja-overline">RUEDA DE LA BASE · ${HZR_CUPO} POR DÍA · CICLO 3-5-10-15</span><strong>Base del día</strong><p>Escribiles, completá el dato que falta y marcá qué pasó. Sin respuesta vuelve en 3, 5, 10 y después cada 15 días.</p></div><button class="hz-bandeja-close" type="button" aria-label="Cerrar" onclick="st.ruedaOpen=false;this.closest('details').open=false">×</button></div><div class="hz-bandeja-scroll">
 <div class="hzr-kpis"><span><b>${pend.length}</b> por hacer</span><span><b>${done.length}</b> hechas hoy</span><span><b>${enRueda}</b> ya en la rueda</span><span><b>${porVer}</b> por entrar</span></div>
 <div class="hzw-sec">Para hoy · ${pend.length}</div>${r?(pend.map(row).join('')||'<p class="hint" style="padding:4px 14px 10px">Listo por hoy. Mañana se arma el cupo nuevo.</p>'):'<p class="hint" style="padding:4px 14px 10px">Armando el cupo del día…</p>'}
 ${done.length?`<div class="hzw-sec">Hechas hoy · ${done.length}</div>${done.map(doneRow).join('')}`:''}
 ${sinTel.length?`<details class="hzr-sintel"><summary class="hzw-sec">Sin teléfono · ${sinTel.length} (no entran en la rueda)</summary><p class="hzw-hint" style="margin:0 2px 8px">Conseguí el WhatsApp (mail, web u otro contacto) y cargalo en la ficha: desde ahí entra sola.</p>${stRows}</details>`:''}
 </div></div></details>`;
}
async function hzrResultado(id,res,btn){
 const o=st.ops.find(x=>x.id===id);if(!o||!st.col||!st.db)return;
 const t=today(),r=st.rueda&&st.rueda.fecha===t?st.rueda:null;
 btn?.closest('.hzw-btns')?.querySelectorAll('button').forEach(b=>b.disabled=true);
 const u={actualizado:new Date().toISOString()};let vuelve='';
 if(res==='respondio'){u.ultimoContacto=t;u.ruedaIntentos=0;vuelve=addDays(t,HZR_DIAS[0]);u.ruedaFecha=vuelve}
 else if(res==='sin_respuesta'){const n=Number(o.ruedaIntentos)||0;vuelve=addDays(t,HZR_DIAS[Math.min(n,3)]);u.ruedaIntentos=n+1;u.ruedaFecha=vuelve}
 else{u.ruedaFuera='si'}
 u.historial=withLog(o.historial,res==='no_corresponde'?'Base del día: no corresponde (sale de la rueda)':`Base del día: ${HZR_RES[res]} · vuelve el ${ddmm(vuelve).slice(0,5)}`);
 try{
  await st.col.doc(id).update(u);
  if(r){const h={...(r.hechos||{}),[id]:{res,vuelve,t:new Date().toISOString()}};st.rueda={...r,hechos:h};await st.db.collection('config').doc('rueda').set(st.rueda)}
  toast(`${o.empresa}: ${HZR_RES[res]}${vuelve?' · vuelve el '+ddmm(vuelve).slice(0,5):''}`);
  if(res==='respondio'){st.ruedaOpen=false;const d=document.getElementById('hz-rueda-popover');if(d)d.open=false;openSheet(st.ops.find(x=>x.id===id)||o)}
 }catch(e){console.warn('[Horizon] rueda',e);toast('No se pudo registrar');btn?.closest('.hzw-btns')?.querySelectorAll('button').forEach(b=>b.disabled=false)}
}
/* Se suma arriba de Seguimiento, igual que los boxes del Pipeline. */
(function(){
 const orig=renderSeguimientoV2;
 renderSeguimientoV2=function(main){orig(main);try{const h=main.querySelector('.hz-seg-compact');if(h){const w=document.createElement('div');w.className='hz-home-three hzr-wrap';w.innerHTML='<div class="hz-pipeline-meta-right">'+hzrBoxHTML()+'</div>';h.appendChild(w)}}catch(e){console.error('[Horizon] rueda',e)}};
})();
document.addEventListener('click',ev=>{
 const r=ev.target.closest&&ev.target.closest('[data-hzr-res]');
 if(r){ev.preventDefault();ev.stopPropagation();hzrResultado(r.dataset.hzrId,r.dataset.hzrRes,r);return}
 const op=ev.target.closest&&ev.target.closest('[data-hzr-open]');
 if(op){ev.preventDefault();ev.stopPropagation();const o=st.ops.find(x=>x.id===op.dataset.hzrOpen);if(o){st.ruedaOpen=false;const d=document.getElementById('hz-rueda-popover');if(d)d.open=false;openSheet(o)}return}
 const b=document.getElementById('hz-rueda-popover');
 if(b&&b.open&&!b.contains(ev.target)&&!(ev.target.closest&&ev.target.closest('#hzResultOverlay,aside.sheet,#scrim,#toast'))){b.open=false;st.ruedaOpen=false}
},true);
document.addEventListener('toggle',ev=>{const t=ev.target;if(t&&t.id==='hz-rueda-popover')st.ruedaOpen=t.open},true);
document.addEventListener('keydown',ev=>{if(ev.key==='Escape'){const b=document.getElementById('hz-rueda-popover');if(b&&b.open){b.open=false;st.ruedaOpen=false}}});
(function hzrSub(){
 if(!st.db){setTimeout(hzrSub,400);return}
 st.db.collection('config').doc('rueda').onSnapshot(d=>{st.rueda=d?.exists===false?null:(d?.data?.()||null);st.ruedaLista=true;if(st.view==='seguimientos'){try{render()}catch(e){console.error(e)}}},()=>{st.ruedaLista=true});
 st.db.collection('config').doc('ruedaOrden').onSnapshot(d=>{st.ruedaOrden=d?.exists===false?null:(d?.data?.()||null);st.ruedaOrdenLista=true;if(st.view==='seguimientos'){try{render()}catch(e){console.error(e)}}},()=>{st.ruedaOrdenLista=true});
 setTimeout(()=>{if(!st.ruedaOrdenLista){st.ruedaOrdenLista=true;if(st.view==='seguimientos'){try{render()}catch(e){console.error(e)}}}},8000);
})();

/* 30/10: Segmentación plegada al abrir la ficha (sin resumen); se abre tocando el título. */
(function(){
 const st_=document.createElement('style');st_.id='hz-seg-fold';
 st_.textContent='#segSec>h3{cursor:pointer;user-select:none}#segSec>h3::before{content:"▸ ";color:var(--accent)}#segSec:not(.hz-seg-closed)>h3::before{content:"▾ "}#segSec.hz-seg-closed>:not(h3){display:none!important}';
 document.head.appendChild(st_);
 const cerrar=()=>{const s=document.getElementById('segSec');if(s)s.classList.add('hz-seg-closed')};
 if(typeof openSheet==='function'){const _o=openSheet;openSheet=function(){const r=_o.apply(this,arguments);try{cerrar()}catch(e){}return r}}
 document.addEventListener('click',e=>{const h=e.target.closest&&e.target.closest('#segSec>h3');if(h){h.parentElement.classList.toggle('hz-seg-closed')}},true);
})();



