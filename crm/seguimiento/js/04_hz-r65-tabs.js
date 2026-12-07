/* Motor de Seguimiento · bloque <script id="hz-r65-tabs"> del CRM 5SPm · líneas 8033-8137 de la página versión 1796658328-1990 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R6.5 · Seguimiento en 4 pestañas por prioridad (03/11, Nicolás: "armalo").
   1 Para hoy: lo vencido y lo de hoy + las 3 mejores oportunidades (Base Horizon) · una fila por cliente con su acción más importante.
   2 Próximos: compromisos de mañana en adelante.
   3 Postventa: operaciones en curso, controles y recompras con evidencia (primero lo que tiene un paso vencido).
   4 Base para trabajar: oportunidades 4.ª a 8.ª.
   01/12 (Nicolás: «move la ficha Base del día donde está para hoy»): los prospectos de la rueda (Base del día, cupo HZR_CUPO) pasan a Para hoy.
   Orden dentro de cada pestaña: cierre de cotización › recompra › reemplazo / cruzada › resto; la fecha solo desempata.
   Sin las fichas de métricas de arriba (repetían los números de las pestañas). */
(function(){
 'use strict';
 const H=window;
 H.hzR65SinTab=true;
 let TAB='hoy';
 const TABS=[['hoy','Para hoy'],['postventa','Postventa'],['prox','Próximos'],['base','Base para trabajar']];/* 01/12 Nicolás: orden por importancia, la más importante a la izquierda */
 const OPP_HOY=3,OPP_BASE=5,PROS_BASE=typeof HZR_CUPO!=='undefined'?HZR_CUPO:10;
 /* Prioridad de una fila: 0 cierre (cotización, vencimiento, financiación, homologación) · 1 recompra/postventa · 2 reemplazo/cruzada · 3 resto */
 function tier(a){
  if(['cotizacion','vencimiento','financiacion','muestra'].includes(a.type))return 0;
  if(a.type==='recompra'||a.type==='postventa')return 1;
  const c=H.hzR65Cuenta&&H.hzR65Cuenta(a.o);
  if(c&&c.oportunidades&&c.oportunidades[0])return Math.max(1,Math.min(3,c.oportunidades[0].nivel));
  return 3;
 }
 const byPrio=(a,b)=>a._t-b._t||(b.score||0)-(a.score||0)||String(a.date||'9999').localeCompare(String(b.date||'9999'));
 /* Oportunidades elegibles para empujar: con ficha o sin ficha, sin cotización abierta (esas ya están en Para hoy), no contactadas en los últimos 7 días. */
 function opps(excluir){
  const L=(H.hzR65Lista?H.hzR65Lista():[]).filter(x=>x.nivel>0);
  const t=today(),lim=addDays(t,-7);
  return L.filter(x=>{if(x.o&&excluir.has(x.o.id))return false;const lc=x.o&&lastContact(x.o);return !(lc&&lc>=lim)});
 }
 const esc2=x=>esc(x);
 function rowHTML(list){ /* list: filas de un mismo cliente, la primera es la de mayor prioridad */
  const a=list[0],t=today();
  const tipo=a.type==='vencimiento'||a.type==='cotizacion'?'Cotización':a.type==='muestra'?'Homologación':a.type==='postventa'?'Posventa':a.type==='recompra'?'Recompra':a.type==='financiacion'?'Financiación':'Cuenta';
  const tasks=list.map(x=>`<div class="hz-seg-task"><span>${esc2(x.label)}</span>${x.date?`<time class="${x.date<t?'late':''}">${esc2(ddmm(x.date))}</time>`:'<em>Sin fecha</em>'}${x.type==='vencimiento'&&x.cotizacionId?`<button class="btn mini primary" type="button" data-hz-result="${esc2(x.o.id)}" data-hz-quote="${esc2(x.cotizacionId)}">Clasificar</button>`:''}</div>`).join('');
  const dias=a.date&&a.date>t?`<span class="hz-r65-days">en ${dnum(a.date)-dnum(t)} día${dnum(a.date)-dnum(t)===1?'':'s'}</span>`:'';
  return `<article class="hz-seg-row hz-seg-action-row"><div class="hz-seg-head"><div class="hz-seg-client"><span class="hz-seg-level">${a.score} pts · ${esc2(stageName(a.o.etapa))} · ${tipo} ${dias}</span><h4>${esc2(a.o.empresa||'Sin nombre')}</h4><p>${esc2(a.o.contacto||'Sin contacto asignado')}${a.o.monto?' · '+fmtUSD(a.o.monto):''}</p></div><button class="btn mini" type="button" data-pop="${esc2(a.o.id)}">Abrir ficha</button></div><div class="hz-seg-tasks">${tasks}</div></article>`;
 }
 function oppHTML(x,i){
  const c=x.c,op=x.op,o=x.o,n=typeof waNumber==='function'&&o?waNumber(o.telefono):'';
  const ev=H.hzR65EvHTML?H.hzR65EvHTML({nivel:x.nivel,tipo:op.tipo,c,op,hip:!!op.hipotesis}):'';
  return `<article class="hz-seg-row hz-seg-action-row hz-r65-row"><div class="hz-seg-head"><div class="hz-seg-client"><span class="hz-seg-level">Oportunidad ${i} · ${o?esc2(stageName(o.etapa)):'Sin ficha · CUIT '+esc2(c.cuit)}</span><h4>${esc2(o?o.empresa:c.cliente)}</h4><p>${esc2(o?(o.contacto||'Sin contacto asignado'):(c.razonSocial||''))}</p></div>${o?`<div class="hz-bpt-btns">${n?`<a class="btn mini" href="https://wa.me/${n}" target="_blank" rel="noopener">WhatsApp</a>`:''}<button class="btn mini" type="button" data-pop="${esc2(o.id)}">Abrir ficha</button></div>`:''}</div><div class="hz-seg-tasks"><div class="hz-seg-task"><span>${esc2(op.accion)}</span>${op.fechaEstimada&&x.nivel===1?`<time class="${op.fechaEstimada<today()?'late':''}">${esc2(ddmm(op.fechaEstimada))}</time>`:'<em>Sin fecha</em>'}</div>${ev}</div></article>`;
 }
 function prospects(){
  const r=st.rueda||{},hechos=r.hechos||{};
  const ids=(r.fecha===today()?(r.ids||[]):[]).filter(id=>!hechos[id]);
  return ids.map(id=>st.ops.find(o=>o.id===id)).filter(Boolean).slice(0,PROS_BASE);
 }
 function prosHTML(o){
  const n=typeof waNumber==='function'?waNumber(o.telefono):'',lc=lastContact(o);
  return `<article class="hz-seg-row hz-seg-action-row"><div class="hz-seg-head"><div class="hz-seg-client"><span class="hz-seg-level">Prospecto · ${esc2(stageName(o.etapa))} · ${lc?'último contacto '+esc2(ddmm(lc)):'sin contacto registrado'}</span><h4>${esc2(o.empresa||'Sin nombre')}</h4><p>${esc2([o.contacto,o.tipo,o.marcaOlt].filter(Boolean).join(' · '))}</p></div><div class="hz-bpt-btns">${n?`<a class="btn mini" href="https://wa.me/${n}" target="_blank" rel="noopener">WhatsApp</a>`:''}<button class="btn mini" type="button" data-pop="${esc2(o.id)}">Abrir ficha</button></div></div><div class="hz-seg-tasks"><div class="hz-seg-task"><span>${esc2(typeof hzrOfrecer==='function'?hzrOfrecer(o):(o.proximaAccion||'Primer contacto'))}</span><em>Base del día</em></div></div></article>`;
 }
 function grupoCliente(items){const m=new Map();for(const a of items){const k=a.o.id;if(!m.has(k))m.set(k,[]);m.get(k).push(a)}return [...m.values()].map(l=>l.sort(byPrio)).sort((x,y)=>byPrio(x[0],y[0]))}
 function build(){
  const g=hzSegBuild(),t=today();
  const all=[...g.vencidos,...g.agenda].map(a=>Object.assign(a,{_t:tier(a)}));
  const hoy=all.filter(a=>!a.date||a.date<=t),prox=all.filter(a=>a.date&&a.date>t);
  const pv=g.postventa.map(a=>Object.assign(a,{_t:tier(a)})).sort((a,b)=>((b.date&&b.date<t)?1:0)-((a.date&&a.date<t)?1:0)||byPrio(a,b));
  const enAgenda=new Set(all.map(a=>a.o.id));
  const op=opps(enAgenda);
  return {hoy:grupoCliente(hoy),prox:grupoCliente(prox),pv,opHoy:op.slice(0,OPP_HOY),opBase:op.slice(OPP_HOY,OPP_HOY+OPP_BASE),pros:prospects()};
 }
 function draw(main){
  const root=main.querySelector('.hz-seg');if(!root)return;
  const B=build();
  const n={hoy:B.hoy.length+B.opHoy.length+B.pros.length,prox:B.prox.length,postventa:B.pv.length,base:B.opBase.length};
  root.querySelectorAll('.hz-seg-metrics,.hz-priority-guide,.hz-seg-list,.hz-seg-empty,.hz-queue-filterbar,.hz-bpt-alert,.hz-r65-foot,.hz-r65-sinficha').forEach(x=>x.remove());
  const nav=root.querySelector('.hz-seg-tabs');
  if(nav)nav.innerHTML=TABS.map(([k,l])=>`<button type="button" data-hz-tab4="${k}" aria-pressed="${TAB===k}"${TAB===k?' class="hz-priority-tab"':''}>${l}<b>${n[k]}</b></button>`).join('');
  const ttl=root.querySelector('.hz-seg-title'),opt=root.querySelector('.hz-seg-options');
  const T=TABS.find(x=>x[0]===TAB)[1];
  let html='',sub='';
  if(TAB==='hoy'){
   sub=`${B.hoy.length} clientes con algo vencido o para hoy · ${B.opHoy.length} oportunidades para empujar · ${B.pros.length} de la Base del día`;
   html=B.hoy.map(rowHTML).join('')+(B.opHoy.length?`<h3 class="hz-r65-sec">Oportunidades del día <small>las ${B.opHoy.length} mejores de la base Horizon · cuando contactás una, entra la siguiente</small></h3>`+B.opHoy.map((x,i)=>oppHTML(x,i+1)).join(''):'')+
    `<h3 class="hz-r65-sec">Base del día <small>${B.pros.length} pendientes de hoy · marcá el resultado desde el botón Base del día</small></h3>`+(B.pros.map(prosHTML).join('')||'<p class="hz-seg-empty">No quedan fichas de la Base del día pendientes hoy.</p>');
  }else if(TAB==='prox'){
   sub=`${B.prox.length} clientes con compromisos de mañana en adelante`;html=B.prox.map(rowHTML).join('');
  }else if(TAB==='postventa'){
   sub=`${B.pv.length} acciones · primero lo que tiene un paso vencido`;html=B.pv.map(a=>rowHTML([a])).join('');
  }else{
   sub=`${B.opBase.length} oportunidades de clientes Horizon · la Base del día está en Para hoy`;
   html=`<h3 class="hz-r65-sec">Oportunidades de clientes Horizon <small>de la 4.ª a la 8.ª (las 3 primeras están en Para hoy)</small></h3>`+B.opBase.map((x,i)=>oppHTML(x,i+OPP_HOY+1)).join('');
  }
  if(ttl)ttl.innerHTML=`<h3>${T}</h3><span>${esc2(sub)}</span>`;
  if(opt)opt.innerHTML=`<span>Orden: cierre de cotización › recompra › reemplazo / cruzada › resto · la fecha solo desempata</span>`;
  (opt||ttl||root.lastElementChild).insertAdjacentHTML('afterend',`<div class="hz-seg-list">${html||'<p class="hz-seg-empty">Nada pendiente acá.</p>'}</div>`);
  try{H.hzR65Decorate&&H.hzR65Decorate(main)}catch(e){console.warn('[R6.5 tabs] evidencia',e)}
  /* la evidencia va una sola vez por cliente, al final de sus tareas */
  root.querySelectorAll('.hz-seg-list article .hz-seg-tasks').forEach(box=>{const evs=[...box.querySelectorAll(':scope > [data-r65]')];evs.slice(1).forEach(x=>x.remove());if(evs[0])box.appendChild(evs[0])});
 }
 document.addEventListener('click',e=>{const b=e.target.closest('[data-hz-tab4]');if(!b)return;e.preventDefault();TAB=b.dataset.hzTab4;try{render()}catch(_){}},true);
 function wrap(n){
  if(typeof renderSeguimientoV2!=='function'||!renderSeguimientoV2.__r65){if(n<200)setTimeout(()=>wrap(n+1),150);return}
  if(renderSeguimientoV2.__tabs4)return;
  const orig=renderSeguimientoV2;
  const f=function(main){try{hzSegTab='vencidos'}catch(_){}const r=orig.apply(this,arguments);try{draw(main)}catch(e){console.warn('[R6.5 tabs]',e)}return r};
  f.__r65=true;f.__tabs4=true;renderSeguimientoV2=f;
  try{if(typeof st!=='undefined'&&st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrap(0);
 H.hzR65Tabs={get tab(){return TAB},set tab(v){TAB=v},build};
})();
