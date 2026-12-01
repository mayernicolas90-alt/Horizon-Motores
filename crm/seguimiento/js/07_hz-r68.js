/* Motor de Seguimiento · bloque <script id="hz-r68"> del CRM 5SPm · líneas 8695-8820 de la página versión 1796157871-9daf · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R6.8 · 05/11 (Nicolás: "hace la 1 2 3").
   1) La ficha manda sobre el motor:
      - Recompra Hecha / En espera (hz_recompra) también saca la recompra de las Oportunidades del motor (Para hoy y Base para trabajar) hasta su fecha.
      - Si el CRM ya sabe de una compra más nueva que la foto del motor (renglón facturado en facturacion o cotización aceptada),
        la próxima recompra se cuenta desde esa compra (compra + ciclo). Si todavía no llegó, la recompra del motor sale.
        No cuentan para esto OLT, placas, switches, energía, EDFA, ODF, anticipos ni ajustes.
   2) Cuentas compartidas (cuentaCompartida = si, ej. Internet Plus): sus compras no son recompra ni oportunidad del motor de Nicolás.
      Quedan afuera de Postventa (recompra), del radar y el botón Recompra, de las Oportunidades del motor y de la rueda de prospectos.
      Lo de Nicolás en esa cuenta (cotizaciones, agenda, muestras, operaciones) sigue igual, con la marca "Cuenta compartida".
   3) La entrega manual manda (+15 días y remitos): está en hz-r67 (Ventas).
   No escribe en la base. */
(function(){
 'use strict';
 const H=window;
 const dg=x=>String(x??'').replace(/\D/g,'');
 const T=()=>today();
 const compartida=o=>!!o&&(o.cuentaCompartida==='si'||o.cuentaCompartida===true);
 const live=o=>o&&((st.ops||[]).find(x=>x.id===o.id)||o);
 const rcActiva=o=>{const x=live(o),r=x&&x.hz_recompra;return r&&r.hasta&&r.hasta>T()?r:null};
 const NOCIC=/\b(OLT|AN5516|AN6000|MA5800|MA5600|placa|tarjeta|GPOA|GFOA|GC8B|HSCA|switch|S57\d\d|S67\d\d|fuente|rectificador|ETP48|energ[ií]a|bater[ií]a|EDFA|ODF|CMTS|anticipo|ajuste|descuento|diferencia|bonificaci[oó]n|flete|env[ií]o)\b/i;
 const cuitsDe=o=>[...new Set([o.facturacionId,o.cuit,...(Array.isArray(o.cuitsAdicionales)?o.cuitsAdicionales:[]).map(x=>x&&typeof x==='object'?x.cuit:x)].map(dg).filter(k=>k.length===11))];
 /* última compra que conoce el CRM (facturación cargada + cotizaciones aceptadas) */
 function compraCRM(o){
  let f='';
  for(const k of cuitsDe(o)){const d=typeof H.hzFactDocFor==='function'&&H.hzFactDocFor(k);
   for(const l of (d&&Array.isArray(d.lineas)?d.lineas:[])){if(l.tipo&&l.tipo!=='F')continue;if(!(Number(l.cantidad)>0))continue;
    if(NOCIC.test([l.familia,l.subfamilia,l.producto].join(' ')))continue;const x=String(l.fecha||'').slice(0,10);if(x>f)f=x}}
  for(const c of (st.cots||[])){if(c.oportunidadId!==o.id||c.archivada)continue;if((typeof qEstado==='function'?qEstado(c):c.estado)!=='aceptada')continue;
   if((c.items||[]).length&&(c.items||[]).every(i=>NOCIC.test(String(i.articulo||''))))continue;
   const x=String(c.fechaGanada||(c.hz_operacion&&c.hz_operacion.facturaFecha)||'').slice(0,10);if(x>f)f=x}
  return f;
 }
 /* fecha de recompra corregida por la ficha: '' si no hay nada más nuevo que la foto del motor */
 function recompraFicha(o,c,op){
  if(!o||!c||!op||!op.ciclo)return '';
  const ref=String(c.ultimaCompra||'').slice(0,10),nb=compraCRM(o);
  if(!nb||!ref||nb<=ref)return '';
  return addDays(nb,Number(op.ciclo));
 }
 const opRecompra=o=>{const c=H.hzR65Cuenta&&H.hzR65Cuenta(o),op=c&&(c.oportunidades||[]).find(x=>x.tipo==='recompra');return c&&op?{c,op}:null};
 const AJ=new Map(); /* ficha -> {desde, fecha} para decir en qué se basa */

 /* ---------- Seguimiento: Postventa / Para hoy ---------- */
 function wrapBuild(n){
  if(typeof hzSegBuild!=='function'||!hzSegBuild.__rc){if(n<200)setTimeout(()=>wrapBuild(n+1),150);return}
  if(hzSegBuild.__r68)return;
  const orig=hzSegBuild;
  const f=function(){
   const g=orig.apply(this,arguments),t=T();AJ.clear();
   for(const k of Object.keys(g)){if(!Array.isArray(g[k]))continue;
    g[k]=g[k].filter(a=>{
     if(!a||!a.o)return true;
     if(compartida(a.o)&&(a.type==='recompra'||a.type==='prospectar'))return false;
     if(a.type==='recompra'&&String(a.id).startsWith('r65:')){
      const x=opRecompra(a.o);if(!x)return true;
      const nf=recompraFicha(a.o,x.c,x.op);if(!nf)return true;
      AJ.set(a.o.id,{desde:compraCRM(a.o),fecha:nf});
      if(nf>t)return false;
      if(!a.date||a.date<nf)a.date=typeof hzSegDate==='function'?hzSegDate(nf):nf;
     }
     return true});
   }
   if(Array.isArray(g.postventa))g.postventa.sort((a,b)=>(a.date||'9999').localeCompare(b.date||'9999')||(b.score||0)-(a.score||0));
   return g;
  };
  for(const k of Object.keys(orig))f[k]=orig[k];
  f.__r65=true;f.__rc=true;f.__r68=true;hzSegBuild=f;
  try{if(st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrapBuild(0);

 /* ---------- Oportunidades del motor (Para hoy y Base para trabajar) ---------- */
 function wrapLista(n){
  if(typeof H.hzR65Lista!=='function'||!H.hzR65Tabs){if(n<200)setTimeout(()=>wrapLista(n+1),150);return}
  if(H.hzR65Lista.__r68)return;
  const orig=H.hzR65Lista;
  const f=function(){
   const L=orig.apply(this,arguments)||[],t=T();
   const comp=new Set();(st.ops||[]).filter(compartida).forEach(o=>cuitsDe(o).forEach(k=>comp.add(k)));
   return L.filter(x=>{
    if(x.o&&compartida(x.o))return false;
    if(!x.o&&(x.c.cuits||[x.c.cuit]).some(k=>comp.has(dg(k))))return false;
    if(x.o&&x.op&&x.op.tipo==='recompra'){
     if(rcActiva(x.o))return false;
     const nf=recompraFicha(x.o,x.c,x.op);if(nf&&nf>t)return false;
    }
    return true});
  };
  f.__r68=true;H.hzR65Lista=f;
  try{if(st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrapLista(0);

 /* ---------- Radar, botón Recompra y rueda: sin cuentas compartidas ---------- */
 function wrapBuy(n){
  if(typeof hzBuyPattern!=='function'||!hzBuyPattern.__r66||typeof hz3RecurringSignals!=='function'){if(n<200)setTimeout(()=>wrapBuy(n+1),150);return}
  if(hzBuyPattern.__r68)return;
  const bp=hzBuyPattern;const f=function(o){return compartida(live(o))?null:bp.apply(this,arguments)};
  for(const k of Object.keys(bp))f[k]=bp[k];f.__r66=true;f.__r68=true;hzBuyPattern=f;
  const rs=hz3RecurringSignals;hz3RecurringSignals=function(){return (rs.apply(this,arguments)||[]).filter(x=>!compartida(x&&x.o))};
  if(typeof hzrBase==='function'&&!hzrBase.__r68){const rb=hzrBase;const g=function(o){return !compartida(o)&&rb.apply(this,arguments)};g.__r68=true;hzrBase=g}
  try{if(st.loaded)render()}catch(_){}
 }
 wrapBuy(0);

 /* ---------- Marca "Cuenta compartida" en las tarjetas de Seguimiento ---------- */
 function mark(){
  try{document.querySelectorAll('.hz-seg-list article').forEach(art=>{
   const id=art.querySelector('[data-pop]')?.getAttribute('data-pop');if(!id)return;
   const o=(st.ops||[]).find(x=>x.id===id);if(!compartida(o))return;
   const lv=art.querySelector('.hz-seg-level');if(lv&&!lv.querySelector('.hz-r68-comp'))lv.insertAdjacentHTML('beforeend','<span class="hz-r68-comp">Cuenta compartida</span>');
  })}catch(e){console.warn('[R6.8] marca',e)}
 }
 function wrapRender(n){
  if(typeof renderSeguimientoV2!=='function'||!renderSeguimientoV2.__r67){if(n<300)setTimeout(()=>wrapRender(n+1),200);return}
  if(renderSeguimientoV2.__r68)return;
  const r0=renderSeguimientoV2;const f=function(){const r=r0.apply(this,arguments);mark();return r};
  for(const k of Object.keys(r0))f[k]=r0[k];f.__r68=true;renderSeguimientoV2=f;
  try{if(st.loaded&&st.view==='seguimientos')render()}catch(_){}
 }
 wrapRender(0);

 H.hzR68={compartida,compraCRM,recompraFicha,AJ};
})();
