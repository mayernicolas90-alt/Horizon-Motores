/* Motor de Seguimiento · bloque <script id="hz-r71-limpieza"> del CRM 5SPm · líneas 9730-9917 de la página versión 1795540523-c7e8 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R7.1 · 11/11/2026 (Nicolás: «hacelo»).
   1) Tabla única de días (window.hzDias): Contactado 7 · En seguimiento 5 · Sin requerimiento 15 si ya compró (clienteHorizon = si) y 30 si nunca compró · Sin respuesta 3.
      La leen: el chip Limpieza, «Registrar gestión», el estado de la ficha (Próximo paso) y «No por ahora» de Estados de WhatsApp.
      El semáforo (LIMITE) y el box de cotizaciones no cambian.
   2) Chip «Limpieza» en Seguimiento: fichas de base (prospecto, contactado, calificado, sin requerimiento) con fecha vencida + hasta 5 por día sin fecha.
      Quedan afuera: archivadas, no prospectar, otro vendedor, compartidas y las que tienen plata (cotización abierta, homologación activa, recompra con evidencia).
      Tres botones por ficha: Contactado · Sin requerimiento · En seguimiento. Cada toque escribe la ficha (fecha, etapa si corresponde, historial y hz_limpieza).
      Solo «Contactado» cuenta como contacto (ultimoContacto = hoy).
   3) Ficha compacta: los 8 chips solo con título y siempre a la vista; el lugar de Notas es «Cargar gestión», desplegable como los demás (Contactado · Sin requerimiento · En seguimiento); las notas se abren desde «Contacto y notas». */
(function(){
 'use strict';
 if(window.__hzR71)return;window.__hzR71=true;
 const H=window,VERSION='R7.1',CUPO=5;
 const DIAS={contactado:7,seguimiento:5,sinReqCliente:15,sinReqNuevo:30,sinRespuesta:3};
 const esCliente=o=>!!o&&o.clienteHorizon==='si';
 function hzDias(k,o){if(k==='sinReq')return esCliente(o)?DIAS.sinReqCliente:DIAS.sinReqNuevo;return DIAS[k]}
 H.hzDias=hzDias;H.HZ_DIAS=DIAS;

 /* ---------- 1) tabla única: reglas que ya existían ---------- */
 try{
  if(typeof RESULTADOS!=='undefined'){
   const set=(k,d)=>{const r=RESULTADOS.find(x=>x[0]===k);if(r)r[2]=d};
   set('no_contesto',DIAS.sinRespuesta);set('evaluacion',DIAS.seguimiento);set('interesado',DIAS.seguimiento);
   const sn=RESULTADOS.find(x=>x[0]==='sin_necesidad');
   if(sn)Object.defineProperty(sn,2,{configurable:true,enumerable:true,get(){let o=null;try{o=st.cur?(st.ops.find(x=>x.id===st.cur.id)||st.cur):null}catch(_){}return hzDias('sinReq',o)}});
  }
 }catch(e){console.warn('[R7.1] RESULTADOS',e)}
 try{
  if(typeof QUICK_RULES!=='undefined'){
   QUICK_RULES.sin_respuesta.days=DIAS.sinRespuesta;
   Object.defineProperty(QUICK_RULES.sin_requerimiento,'days',{configurable:true,enumerable:true,get(){let o=null;try{o=st.ops.find(x=>x.id===quickId)||null}catch(_){}return hzDias('sinReq',o)}});
  }
 }catch(e){console.warn('[R7.1] QUICK_RULES',e)}

 /* ---------- 2) chip Limpieza ---------- */
 let ON=false;
 const BASE=new Set(['prospecto','contactado','calificado','pausa']);
 const E=x=>esc(x);
 const fuera=o=>!!o.archivada||o.noProspectar==='si'||o.otroVendedor===true||o.otroVendedor==='si'||o.cuentaCompartida==='si'||o.cuentaCompartida===true;
 function conPlata(o){
  try{if(typeof hzOpenDeals==='function'&&hzOpenDeals(o).length)return true}catch(_){}
  try{if((st.mues||[]).some(m=>m.oportunidadId===o.id&&['pedida','sin_retirar','enviada','prueba','aprobada'].includes(m.estado)))return true}catch(_){}
  try{const c=H.hzR65Cuenta&&H.hzR65Cuenta(o);if(c&&(c.oportunidades||[]).some(x=>x.nivel===0||x.nivel===1))return true}catch(_){}
  return false;
 }
 function lista(){
  const t=today(),ops=(st.ops||[]);
  const el=ops.filter(o=>BASE.has(o.etapa)&&!fuera(o)&&!conPlata(o));
  const venc=el.filter(o=>o.proximaFecha&&o.proximaFecha<t).sort((a,b)=>String(a.proximaFecha).localeCompare(String(b.proximaFecha))||String(a.empresa||'').localeCompare(String(b.empresa||''),'es'));
  const usadas=ops.filter(o=>o.hz_limpieza&&o.hz_limpieza.t===t&&o.hz_limpieza.origen==='sinfecha').length;
  const r=st.rueda&&st.rueda.fecha===t?st.rueda:null,enRueda=new Set((r&&r.ids)||[]);
  const sinTodas=el.filter(o=>!o.proximaFecha&&!enRueda.has(o.id)).sort((a,b)=>(esCliente(b)?1:0)-(esCliente(a)?1:0)||String(lastContact(a)||'').localeCompare(String(lastContact(b)||''))||String(a.empresa||'').localeCompare(String(b.empresa||''),'es'));
  const cupo=Math.max(0,CUPO-usadas);
  return {venc,sin:sinTodas.slice(0,cupo),sinTotal:sinTodas.length,usadas,cupo};
 }
 H.hzR71={version:VERSION,lista,dias:hzDias,get on(){return ON},set on(v){ON=!!v}};
 function row(o,origen){
  const t=today(),lc=lastContact(o),n=typeof waNumber==='function'?waNumber(o.telefono):'';
  const dv=o.proximaFecha?Math.max(0,Math.round(dnum(t)-dnum(o.proximaFecha))):null;
  const sub=[stageName(o.etapa),esCliente(o)?'cliente Horizon':'nunca compró',lc?'último contacto '+ddmm(lc):'sin contacto registrado'].join(' · ');
  const sr=hzDias('sinReq',o);
  return `<article class="hz-seg-row hz-seg-action-row"><div class="hz-seg-head"><div class="hz-seg-client"><span class="hz-seg-level">${E(sub)}</span><h4>${E(o.empresa||'Sin nombre')}</h4><p>${E(o.contacto||'Sin contacto asignado')}</p></div><div class="hz-bpt-btns">${n?`<a class="btn mini" href="https://wa.me/${n}" target="_blank" rel="noopener">WhatsApp</a>`:''}<button class="btn mini" type="button" data-pop="${E(o.id)}">Abrir ficha</button></div></div><div class="hz-seg-tasks"><div class="hz-seg-task"><span>${E(o.proximaAccion||'Sin próximo paso')}</span>${o.proximaFecha?`<time class="late">${E(ddmm(o.proximaFecha))} · hace ${dv} d</time>`:'<em>Sin fecha</em>'}</div><div class="hz-r71-btns"><button type="button" data-hz-limp-res="contactado" data-hz-limp-id="${E(o.id)}" data-hz-limp-or="${origen}">Contactado · ${DIAS.contactado} d</button><button type="button" data-hz-limp-res="sinreq" data-hz-limp-id="${E(o.id)}" data-hz-limp-or="${origen}">Sin requerimiento · ${sr} d</button><button type="button" data-hz-limp-res="seguimiento" data-hz-limp-id="${E(o.id)}" data-hz-limp-or="${origen}">En seguimiento · ${DIAS.seguimiento} d</button></div></div></article>`;
 }
 function draw(main){
  const root=main&&main.querySelector?main.querySelector('.hz-seg'):null;if(!root)return;
  root.querySelectorAll('.hz-r71-chip').forEach(x=>x.remove());
  const L=lista(),n=L.venc.length+L.sin.length;
  const nav=root.querySelector('.hz-seg-tabs');if(!nav)return;
  nav.insertAdjacentHTML('afterend',`<button type="button" class="hz-r71-chip" data-hz-limp-open aria-pressed="${ON}"><span style="margin:0;color:inherit">Limpieza</span> <b>${n}</b> ${n===1?'ficha':'fichas'} de base para ordenar · ${L.venc.length} con fecha vencida · ${L.sin.length} sin fecha<span>${ON?'Cerrar ‹':'Ver ›'}</span></button>`);
  if(!ON)return;
  nav.querySelectorAll('button').forEach(b=>{b.setAttribute('aria-pressed','false');b.classList.remove('hz-priority-tab')});
  root.querySelectorAll('.hz-seg-list,.hz-seg-empty,.hz-queue-filterbar,.hz-bpt-alert,.hz-r65-foot,.hz-r65-sinficha').forEach(x=>x.remove());
  const ttl=root.querySelector('.hz-seg-title'),opt=root.querySelector('.hz-seg-options');
  if(ttl)ttl.innerHTML=`<h3>Limpieza de la base</h3><span>${L.venc.length} con fecha vencida · ${L.sin.length} sin fecha (cupo ${CUPO} por día, usadas hoy ${L.usadas}; quedan ${Math.max(0,L.sinTotal-L.sin.length)} sin fecha en la base)</span>`;
  if(opt)opt.innerHTML=`<span>Un toque por ficha · Contactado ${DIAS.contactado} d · En seguimiento ${DIAS.seguimiento} d · Sin requerimiento ${DIAS.sinReqCliente} d si ya compró y ${DIAS.sinReqNuevo} d si nunca compró</span>`;
  const html=(L.venc.length?`<h3 class="hz-r71-sec">Fecha vencida <small>${L.venc.length} · la más vieja primero</small></h3>`+L.venc.map(o=>row(o,'vencida')).join(''):'')+
   (L.sin.length?`<h3 class="hz-r71-sec">Sin fecha <small>${L.sin.length} de hoy · primero los que ya compraron</small></h3>`+L.sin.map(o=>row(o,'sinfecha')).join(''):'');
  (opt||ttl||nav).insertAdjacentHTML('afterend',`<div class="hz-seg-list">${html||'<p class="hz-seg-empty">La base está al día: nada para limpiar.</p>'}</div>`);
 }
 async function aplicar(id,res,origen,btn){
  const o=(st.ops||[]).find(x=>x.id===id);if(!o||!st.col)return;
  const t=today(),now=new Date().toISOString();
  const antes=`antes: ${stageName(o.etapa)}, ${o.proximaFecha?'fecha '+ddmm(o.proximaFecha):'sin fecha'}`;
  const u={actualizado:now};let txt='';const pre=origen==='ficha'?'Ficha':'Limpieza';
  if(res==='contactado'){
   const f=habil(addDays(t,DIAS.contactado));u.ultimoContacto=t;u.proximaFecha=f;u.proximaAccion=o.proximaAccion||'Seguimiento';
   if(o.etapa==='prospecto'||o.etapa==='pausa')u.etapa='contactado';
   txt=`${pre} · Contactado · próximo ${ddmm(f)} (${antes})`;
  }else if(res==='sinreq'){
   const d=hzDias('sinReq',o),f=habil(addDays(t,d)),base='Consultar si surgió requerimiento',old=String(o.proximaAccion||'').trim();
   if(['prospecto','contactado','calificado','pausa'].includes(o.etapa))u.etapa='pausa';u.proximaFecha=f;u.proximaAccion=(!old||old.indexOf(base)===0)?(old||base):(base+' · pendiente: '+old).slice(0,400);
   txt=`${pre} · Sin requerimiento · vuelve ${ddmm(f)} (${d} d, ${esCliente(o)?'ya compró':'nunca compró'}; ${antes})`;
  }else if(res==='seguimiento'){
   const f=habil(addDays(t,DIAS.seguimiento));u.proximaFecha=f;u.proximaAccion=o.proximaAccion||'Seguimiento';
   txt=`${pre} · En seguimiento · próximo ${ddmm(f)} (${antes})`;
  }else return;
  u.historial=withLog(o.historial,txt);u.hz_limpieza={t,res,origen:origen==='sinfecha'?'sinfecha':origen==='ficha'?'ficha':'vencida'};
  const box=btn&&btn.closest('.hz-r71-btns');if(box)box.querySelectorAll('button').forEach(b=>b.disabled=true);
  
  try{await st.col.doc(o.id).update(u);Object.assign(o,u);try{if(st.cur&&st.cur.id===o.id)Object.assign(st.cur,u)}catch(_){}try{pintarFicha()}catch(_){}try{render()}catch(_){}try{toast(`${o.empresa}: ${res==='contactado'?'Contactado':res==='sinreq'?'Sin requerimiento':'En seguimiento'} · ${ddmm(u.proximaFecha)}`)}catch(_){}}
  catch(err){console.warn('[R7.1]',err);if(box)box.querySelectorAll('button').forEach(b=>b.disabled=false);try{toast('No se guardó: probá de nuevo')}catch(_){}}
 }
 /* en window (captura): corre antes que el click de las pestañas, así al tocar una pestaña la Limpieza ya está cerrada cuando se redibuja */
 window.addEventListener('click',e=>{
  const t=e.target;if(!t||!t.closest)return;
  const r=t.closest('[data-hz-limp-res]');if(r){e.preventDefault();e.stopPropagation();aplicar(r.dataset.hzLimpId,r.dataset.hzLimpRes,r.dataset.hzLimpOr,r);return}
  const c=t.closest('[data-hz-limp-open]');if(c){e.preventDefault();ON=!ON;try{render()}catch(_){}return}
  if(ON&&t.closest('.hz-seg-tabs button'))ON=false;
 },true);
 /* ---------- 3) ficha compacta (Nicolás 11/11: «Opción 2», «los chips solo deben tener el título», «que sea desplegable como son los chips existentes») ----------
    - Los 8 chips muestran solo el título y quedan siempre a la vista.
    - El lugar de Notas es «Cargar gestión»: se despliega debajo de la ficha, igual que los otros chips (usa el mismo data-fc-open de R7.0), con Contactado · Sin requerimiento · En seguimiento.
    - Las notas se abren desde «Contacto y notas» (antes Datos de contacto). No cambia el lienzo 588x800 ni los colores de R7.0.
    - En fichas con plata (cotizado, negociación, ganado) los botones no cambian la etapa. */
 const TT="font-family:'Manrope',sans-serif;font-weight:700;font-size:14px;line-height:1.3";
 const titulo=t=>`<span style="${TT};display:flex;gap:6px;align-items:baseline"><i style="font-style:normal;color:#55c2d6;flex:none">▸</i><span>${E(t)}</span></span>`;
 const G_OFF='box-sizing:border-box;border:1.5px solid #55c2d6;border-radius:12px;background:#132238;padding:12px 14px;overflow:hidden;display:flex;flex-direction:column;justify-content:center;gap:6px;cursor:pointer';
 const G_ON='box-sizing:border-box;border:1.5px solid #3b7ded;border-radius:12px;background:#132238;padding:12px 14px;overflow:hidden;display:flex;flex-direction:column;justify-content:center;gap:6px;cursor:pointer';
 function pintarFicha(){
  const sh=document.getElementById('sheet'),fc=document.getElementById('hzFc');let sec=document.getElementById('hzR71Sec');
  const c=(typeof st!=='undefined'&&st.cur&&st.cur.id)?st.cur:null;
  if(!sh||sh.hidden||!fc||!c){if(sec)sec.remove();return}
  const tiles=[...fc.querySelectorAll('.hz-fc-tile[data-fc]')];if(!tiles.length)return;
  const grid=tiles[0].parentElement,o=(st.ops||[]).find(x=>x.id===c.id)||c,abierto=sh.dataset.fcOpen==='gestion';
  /* a) solo el título */
  for(const t of tiles){
   if(t.dataset.r71)continue;t.dataset.r71='1';
   const k=t.dataset.fc,sp=t.querySelector('span');
   if(k==='notas')continue;
   const txt=k==='contacto'?'Contacto y notas':String(sp?sp.textContent:'').replace(/^\s*▸\s*/,'').trim();
   t.innerHTML=titulo(txt);
  }
  /* b) el lugar de Notas pasa a ser «Cargar gestión» */
  const tn=grid.querySelector('.hz-fc-tile[data-fc="notas"]');
  if(tn){
   const g=document.createElement('div');g.className='hz-r71-t';g.id='hzR71G';g.setAttribute('role','button');g.tabIndex=0;g.setAttribute('data-r71-g','toggle');
   g.innerHTML=`<span style="${TT};font-weight:800;color:#55c2d6;display:flex;gap:6px;align-items:baseline"><i style="font-style:normal;flex:none">▸</i><span>Cargar gestión</span></span>`;
   tn.replaceWith(g);
  }
  const g=grid.querySelector('#hzR71G');
  if(g){const want=abierto?G_ON:G_OFF;if(g.getAttribute('style')!==want)g.setAttribute('style',want);const ex=String(abierto);if(g.getAttribute('aria-expanded')!==ex)g.setAttribute('aria-expanded',ex)}
  /* c) «Contacto y notas» abre también las notas */
  if(sh.dataset.fcOpen==='contacto'){const nb=document.getElementById('fNotasBox');if(nb&&nb.classList.contains('hz-fc-hide'))nb.classList.remove('hz-fc-hide')}
  /* d) sección desplegable debajo de la ficha */
  if(!abierto){if(sec)sec.remove();return}
  const sr=hzDias('sinReq',o),hoyL=o.hz_limpieza&&o.hz_limpieza.t===today()?({contactado:'Contactado',sinreq:'Sin requerimiento',seguimiento:'En seguimiento'}[o.hz_limpieza.res]||''):'';
  const btn=(res,l,d)=>`<button class="btn" type="button" data-hz-limp-res="${res}" data-hz-limp-id="${E(o.id)}" data-hz-limp-or="ficha" title="${E(d)}">${l}</button>`;
  /* mismo formato que las demás secciones de la ficha: <details class="section hist"> con <summary><h3> y .rowbtns / .btn */
  const html=`<summary><h3>Cargar gestión <span class="hint">${hoyL?`· cargado hoy: ${E(hoyL)} · próximo ${E(ddmm(o.proximaFecha||''))}`:''}</span></h3></summary><div class="rowbtns">${btn('contactado',`Contactado · ${DIAS.contactado} d`,'Último contacto hoy')}${btn('sinreq',`Sin requerimiento · ${sr} d`,esCliente(o)?'Ya compró: 15 días':'Nunca compró: 30 días')}${btn('seguimiento',`En seguimiento · ${DIAS.seguimiento} d`,'Misma etapa, fecha nueva')}</div>`;
  if(!sec){sec=document.createElement('details');sec.id='hzR71Sec';sec.className='section hist';sec.open=true}
  if(sec.innerHTML!==html){sec.innerHTML=html;sec.open=true}
  if(sec.previousElementSibling!==fc)fc.insertAdjacentElement('afterend',sec);
 }
 (function bootFicha(n){
  const sh=document.getElementById('sheet');
  if(!sh){if(n<200)setTimeout(()=>bootFicha(n+1),200);return}
  let raf=0;const soon=()=>{if(raf)return;raf=requestAnimationFrame(()=>{raf=0;try{pintarFicha()}catch(e){console.warn('[R7.1 ficha]',e)}})};
  new MutationObserver(soon).observe(sh,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden','data-fc-open']});
  soon();
 })(0);
 window.addEventListener('click',e=>{
  const t=e.target&&e.target.closest?e.target.closest('[data-r71-g]'):null;if(!t)return;
  e.preventDefault();e.stopPropagation();
  const sh=document.getElementById('sheet');if(!sh)return;
  sh.dataset.fcOpen=sh.dataset.fcOpen==='gestion'?'':'gestion';
  try{H.hzR70&&H.hzR70.paint&&H.hzR70.paint()}catch(_){}
  try{pintarFicha()}catch(_){}
  if(sh.dataset.fcOpen==='gestion')setTimeout(()=>{try{const s=document.getElementById('hzR71Sec');if(s)s.scrollIntoView({block:'nearest',behavior:'smooth'})}catch(_){}},30);
 },true);
 window.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target&&e.target.classList&&e.target.classList.contains('hz-r71-t')){e.preventDefault();e.target.click()}},true);
 /* Se engancha último: espera a que la cadena de Seguimiento (R6.5 → R6.9) termine de envolverse (misma función durante 1,5 s). */
 let last=null,quiet=0;
 function wrap(n){
  const fn=typeof renderSeguimientoV2==='function'?renderSeguimientoV2:null;
  if(fn&&fn.__r71)return;
  if(!fn||!H.hzR65Tabs){if(n<400)setTimeout(()=>wrap(n+1),150);return}
  if(fn!==last){last=fn;quiet=0}else quiet++;
  if(quiet<10){if(n<400)setTimeout(()=>wrap(n+1),150);return}
  const orig=fn;
  const f=function(main){const r=orig.apply(this,arguments);try{draw(main)}catch(e){console.warn('[R7.1]',e)}return r};
  for(const k of Object.keys(orig))f[k]=orig[k];
  f.__r71=true;renderSeguimientoV2=f;
  try{if(typeof st!=='undefined'&&st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrap(0);
})();
