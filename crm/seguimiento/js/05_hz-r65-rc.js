/* Motor de Seguimiento · bloque <script id="hz-r65-rc"> del CRM 5SPm · líneas 8137-8272 de la página versión 1795540523-c7e8 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R6.5 · 03/11 (Nicolás: "armalo").
   1) Ficha: FiberHome y Cliente Horizon en "Sí" se ven solo como logo arriba (no se repiten en los desplegables).
      Si falta uno, queda su desplegable. Tocar el logo vuelve a mostrar el desplegable para cambiarlo.
      El ▶ de FiberHome (activo ONU/ONT · pasivo fibra/cajas) queda siempre a mano.
   2) Recompra: botones Hecha / En espera en la tarjeta de Postventa y en la ficha. Se guarda en la ficha (hz_recompra) + historial.
      Hecha: el ciclo vuelve a contar desde hoy (sale hasta hoy + ciclo). En espera: sale 15 días y vuelve. */
(function(){
 'use strict';
 const H=window,ESPERA=15;
 const esc2=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const $id=id=>document.getElementById(id);

 /* ---------- 1) FiberHome / Cliente Horizon ---------- */
 let IMG=null;const FORCE={fh:false,ch:false};
 function imgs(){
  if(IMG)return IMG;
  try{const head=document.querySelector('#sheet>header');if(!head||!origBrand)return null;
   origBrand({clienteHorizon:'si',usaFH:'si'});
   const t=head.querySelector('.hz-sh-tags');if(!t)return null;
   IMG={hz:t.querySelector('.hzt')?.innerHTML||'',fh:t.querySelector('.fht')?.innerHTML||''};t.remove();
  }catch(e){console.warn('[R6.5 ficha] logos',e)}
  return IMG;
 }
 function applyTop(){
  const usa=$id('f_usaFH'),ch=$id('f_clienteHorizon');if(!usa||!ch)return;
  const fhSi=usa.value==='si',chSi=ch.value==='si';
  const chL=ch.closest('label');if(chL)chL.hidden=chSi&&!FORCE.ch;
  const hideFh=fhSi&&!FORCE.fh;usa.hidden=hideFh;
  const row=usa.closest('.hz-fh-row')||usa.parentElement;
  let tx=row&&row.querySelector('.hz-fh-tipotxt');
  if(row&&!tx){tx=document.createElement('span');tx.className='hz-fh-tipotxt';row.appendChild(tx)}
  if(tx){tx.hidden=!hideFh;tx.textContent=({activo:'Activo (ONU / ONT)',pasivo:'Pasivo (fibra / cajas)',ambos:'Activo y pasivo'})[$id('f_fhTipo')?.value||'']||'Activo o pasivo: sin detalle'}
  const fhL=usa.closest('label');if(fhL&&fhL.firstChild&&fhL.firstChild.nodeType===3)fhL.firstChild.nodeValue=hideFh?'FiberHome en':'FiberHome';
  /* logos: uno por dato, cada uno clickeable */
  const head=document.querySelector('#sheet>header');if(!head)return;
  const I=imgs();head.querySelectorAll('.hz-sh-band,.hz-sh-brand,.hz-sh-tags').forEach(x=>x.remove());
  if(!I||(!chSi&&!fhSi))return;
  const html=`<span class="hz-sh-tags" aria-label="Segmentación">${chSi?`<span class="hzt" role="button" tabindex="0" data-hz-logo="ch" title="Cliente Horizon · tocá para cambiar">${I.hz}</span>`:''}${fhSi?`<span class="fht" role="button" tabindex="0" data-hz-logo="fh" title="Usa FiberHome · tocá para cambiar">${I.fh}</span>`:''}</span>`;
  const t=head.querySelector('#shTitle');if(t)t.insertAdjacentHTML('afterend',html);
 }
 let origBrand=null;
 function hookBrand(n){
  if(typeof H.hzR64Brand!=='function'){if(n<200)setTimeout(()=>hookBrand(n+1),150);return}
  if(H.hzR64Brand.__rc)return;
  origBrand=H.hzR64Brand;
  const f=function(o){FORCE.fh=false;FORCE.ch=false;try{applyTop();rcFicha(o)}catch(e){console.warn('[R6.5 ficha]',e)}};
  f.__rc=true;H.hzR64Brand=f;
 }
 hookBrand(0);
 document.addEventListener('click',e=>{const l=e.target.closest&&e.target.closest('[data-hz-logo]');if(!l)return;e.preventDefault();
  const k=l.dataset.hzLogo;FORCE[k]=true;applyTop();const s=$id(k==='fh'?'f_usaFH':'f_clienteHorizon');if(s){s.focus();try{s.scrollIntoView({block:'center',behavior:'smooth'})}catch(_){}}});
 document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches&&e.target.matches('[data-hz-logo]')){e.preventDefault();e.target.click()}});
 document.addEventListener('change',e=>{if(e.target&&['f_usaFH','f_clienteHorizon','f_fhTipo'].includes(e.target.id))setTimeout(applyTop,0)});

 /* ---------- 2) Recompra: Hecha / En espera ---------- */
 const RC=new Map();   // ficha|etiqueta -> {ciclo}
 const ALL=new Map();  // ficha -> [{label,date,ciclo}] (antes de filtrar, para la ficha)
 const cicloDe=(a,o)=>{
  let c=0;try{const cu=H.hzR65Cuenta&&H.hzR65Cuenta(o),op=cu&&(cu.oportunidades||[]).find(x=>x.tipo==='recompra');if(op&&op.ciclo&&String(a.id).startsWith('r65:'))c=op.ciclo}catch(_){}
  if(!c)c=Number((/cada ~?(\d+) días/.exec(a.label||'')||[])[1]||0);
  return c>=20?c:60;
 };
 const live=o=>(st.ops||[]).find(x=>x.id===o.id)||o;
 const estado=o=>{const r=live(o).hz_recompra;return r&&r.hasta?r:null};
 function wrapBuild(n){
  if(typeof hzSegBuild!=='function'||!hzSegBuild.__r65){if(n<200)setTimeout(()=>wrapBuild(n+1),150);return}
  if(hzSegBuild.__rc)return;
  const orig=hzSegBuild;
  const f=function(){
   const g=orig.apply(this,arguments);RC.clear();ALL.clear();const t=today();
   for(const k of Object.keys(g)){
    g[k]=g[k].filter(a=>{
     if(a.type!=='recompra'||!a.o)return true;
     const ciclo=cicloDe(a,a.o);const l=ALL.get(a.o.id)||[];l.push({label:a.label,date:a.date,ciclo});ALL.set(a.o.id,l);
     const r=estado(a.o);
     if(r&&r.hasta>t)return false;               /* hecha o en espera: fuera hasta la fecha */
     if(r&&r.hasta&&(!a.date||a.date<r.hasta))a.date=r.hasta;  /* vuelve con la fecha nueva */
     RC.set(a.o.id+'|'+a.label,{ciclo});return true;
    });
   }
   if(g.postventa)g.postventa.sort((a,b)=>(a.date||'9999').localeCompare(b.date||'9999')||b.score-a.score);
   return g;
  };
  f.__r65=true;f.__rc=true;hzSegBuild=f;
  try{if(typeof st!=='undefined'&&st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrapBuild(0);
 const btns=(id,ciclo)=>`<span class="hz-rc-btns"><button type="button" data-hz-rc="hecha" data-id="${esc2(id)}" data-ciclo="${ciclo}" title="Compró: el ciclo vuelve a contar desde hoy">Hecha</button><button type="button" data-hz-rc="espera" data-id="${esc2(id)}" data-ciclo="${ciclo}" title="Le ofreciste y todavía no: vuelve en ${ESPERA} días">En espera</button></span>`;
 function decorate(main){
  (main||document).querySelectorAll('.hz-seg-list article').forEach(art=>{
   const pid=art.querySelector('[data-pop]')?.getAttribute('data-pop');if(!pid)return;
   art.querySelectorAll('.hz-seg-task').forEach(t=>{
    if(t.querySelector('.hz-rc-btns'))return;const sp=t.querySelector('span');if(!sp)return;
    const x=RC.get(pid+'|'+sp.textContent);if(!x)return;
    t.insertAdjacentHTML('beforeend',btns(pid,x.ciclo));
   });
  });
 }
 function wrapRender(n){
  if(typeof renderSeguimientoV2!=='function'||!renderSeguimientoV2.__tabs4){if(n<200)setTimeout(()=>wrapRender(n+1),150);return}
  if(renderSeguimientoV2.__rc)return;
  const orig=renderSeguimientoV2;
  const f=function(main){const r=orig.apply(this,arguments);try{decorate(main)}catch(e){console.warn('[R6.5 recompra]',e)}return r};
  f.__r65=true;f.__tabs4=true;f.__rc=true;renderSeguimientoV2=f;
  try{if(typeof st!=='undefined'&&st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrapRender(0);
 /* Ficha: bloque de recompra arriba (solo si la cuenta tiene recompra) */
 function rcFicha(o){
  const old=$id('hzRcFicha');if(old)old.remove();
  if(!o||!o.id)return;
  if(!ALL.size){try{hzSegBuild()}catch(_){}}
  const l=ALL.get(o.id);if(!l||!l.length)return;
  const a=l.slice().sort((x,y)=>(x.date||'9999').localeCompare(y.date||'9999'))[0],r=estado(o),t=today();
  const top=$id('hzTopSeg');if(!top)return;
  const st0=r&&r.hasta>t?`<span class="hz-rc-st">${r.estado==='hecha'?'Hecha el '+ddmm(r.t)+' · vuelve el '+ddmm(r.hasta):'En espera · vuelve el '+ddmm(r.hasta)}</span>`:'';
  const fecha=r&&r.hasta&&r.hasta<=t&&(!a.date||a.date<r.hasta)?r.hasta:a.date;
  top.insertAdjacentHTML('beforebegin',`<div id="hzRcFicha" class="section"><span class="hz-rc-txt"><b>Recompra</b> · ${esc2(a.label)}${fecha&&!st0?' · '+ddmm(fecha):''}</span>${st0||btns(o.id,a.ciclo)}</div>`);
 }
 document.addEventListener('click',async e=>{
  const b=e.target.closest&&e.target.closest('[data-hz-rc]');if(!b)return;e.preventDefault();e.stopPropagation();
  const id=b.dataset.id,o=(st.ops||[]).find(x=>x.id===id);if(!o){toast('No encontré la ficha');return}
  const hecha=b.dataset.hzRc==='hecha',ciclo=Number(b.dataset.ciclo)||60,t=today(),hasta=addDays(t,hecha?ciclo:ESPERA);
  const now=new Date().toISOString();
  const txt=hecha?`Recompra hecha · el ciclo (~${ciclo} días) vuelve a contar: próxima el ${ddmm(hasta)}`:`Recompra en espera · vuelve el ${ddmm(hasta)}`;
  const u={hz_recompra:{estado:hecha?'hecha':'espera',t,hasta,ciclo},historial:[...(o.historial||[]),{t:now,txt}].slice(-60),actualizado:now};
  b.parentElement.querySelectorAll('button').forEach(x=>x.disabled=true);
  try{await st.col.doc(o.id).update(u);Object.assign(o,u);if(st.cur&&st.cur.id===o.id){Object.assign(st.cur,u);rcFicha(st.cur)}
   toast(hecha?'Recompra hecha · vuelve el '+ddmm(hasta):'En espera · vuelve el '+ddmm(hasta));
   try{if(st.view==='seguimientos')render()}catch(_){}}
  catch(err){console.warn('[R6.5 recompra] guardar',err);toast('No se pudo guardar');b.parentElement.querySelectorAll('button').forEach(x=>x.disabled=false)}
 },true);
 H.hzR65Rc={RC,ALL,applyTop,rcFicha};
})();
