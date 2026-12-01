/* Motor de Seguimiento · bloque <script id="hz-r67"> del CRM 5SPm · líneas 8384-8690 de la página versión 1795540523-c7e8 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R6.7 · 04/11 (Nicolás: "hacelo").
   Ventas (facturación por renglón, Ventas_2025.xlsx / Ventas_AAAA-MM-DD.xlsx) en el box Pedidos de Seguimiento.
   1) Siembra / carga semanal: las líneas van a la colección facturacion (sin precios ni importes). La recompra por cliente
      y producto la recalcula el motor de siempre (hzBuyPattern), con NC descontadas. Reemplaza, por año, el tramo que cubre el archivo.
   2) Control (config/ventasControl): conciliación cotización ↔ factura, NC con producto y facturado sin entregar (Pte dest.).
      No cambia cotizaciones ni fichas: lista para que Nicolás decida.
   3) Alerta en Seguimiento: facturas de Nicolás con mercadería sin entregar; "Entregado" la saca (config/ventasEntregas). */
(function(){
 'use strict';
 const H=window;
 const dig=s=>String(s??'').replace(/\D/g,'');
 const norm=s=>String(s??'').normalize('NFKD').replace(/[^\x00-\x7F]/g,'').toLowerCase().replace(/[^a-z0-9]/g,'');
 const toks=s=>new Set(String(s??'').normalize('NFKD').replace(/[^\x00-\x7F]/g,'').toUpperCase().split(/[^A-Z0-9]+/).filter(w=>w.length>=3&&!/^(CABLE|OPTICO|OPTICA|FIBRA|CON|PARA|DE|GPON|ONT|ONU|FH|HW)$/.test(w)));
 const num=v=>{if(typeof v==='number')return v;let s=String(v??'').trim();if(!s)return 0;if(/,\d{1,2}$/.test(s)||/\.\d{3},/.test(s))s=s.replace(/\./g,'').replace(',','.');else s=s.replace(/,/g,'');const n=parseFloat(s);return isFinite(n)?n:0};
 const D=s=>Date.UTC(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8,10));
 const days=(a,b)=>Math.round((D(a)-D(b))/864e5);
 const fmt=s=>s?s.slice(8,10)+'/'+s.slice(5,7)+'/'+s.slice(0,4):'—';
 const escH=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const T0=()=>typeof today==='function'?today():new Date().toISOString().slice(0,10);
 const DESDE='2026-08-13'; /* lo de Nicolás arranca el 13/08/2026 */
 const FUERA=/sur technology|presupuesto horizon|horizon trading/i;
 const EXCL=/sion s\.?a|\bsion\b|fesacom|pogliotti|\bamma\b|obercom|wiltel|gigared|generaci[oó]n wi-?fi|astesano|ax internet|fibrazo|tv music|support internet|itelsa|\bitel s\.?a|\bitsa\b|comworks/i;
 const propio=v=>{const n=norm(v);return !n||n==='nicolasmayer'||n==='ventashorizon'||n==='mayernicolas'};

 /* ---------- lector de Excel (SheetJS, se carga solo cuando hace falta) ---------- */
 let xl=null;
 function loadXLSX(){if(H.XLSX)return Promise.resolve(H.XLSX);if(xl)return xl;
  xl=new Promise((ok,ko)=>{const s=document.createElement('script');s.src='https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js';s.onload=()=>ok(H.XLSX);s.onerror=()=>{xl=null;ko(new Error('no se pudo cargar el lector de Excel'))};document.head.appendChild(s)});return xl}
 const cleanDate=v=>{if(v instanceof Date&&!isNaN(v)){const d=new Date(v.getTime()-v.getTimezoneOffset()*6e4);return d.toISOString().slice(0,10)}
  if(typeof v==='number'&&v>20000&&v<80000){return new Date(Math.round((v-25569)*864e5)).toISOString().slice(0,10)}
  const t=String(v||'').trim();if(/^\d{4}-\d\d-\d\d/.test(t))return t.slice(0,10);const m=t.match(/^(\d{1,2})[\/-](\d{1,2})[\/-](\d{2,4})/);if(!m)return '';const y=m[3].length===2?'20'+m[3]:m[3];return `${y}-${m[2].padStart(2,'0')}-${m[1].padStart(2,'0')}`};
 const COLS={fecha:/^fecha$/,cliente:/^(cliente|razonsocial)$/,comp:/^(comprobante|nrocomprobante|comp)$/,vend:/^vendedor$/,prod:/^(producto|articulo|descripcion)$/,
  q:/^cantidad$/,pte:/^(ptedest|pendientedestino|ptedestino|pendiente)/,usd:/^importe/,cod:/^(codproducto|codigoproducto|codigo|cod)$/,marca:/^marca$/,
  cuit:/^(nrodeidentificacion|nroidentificacion|nroidentificacin|cuit|identificacion)/,empresa:/^empresa$/,fam:/^familia$/,sub:/^subfamilia$/,tipo:/^(tipo|tipocomprobante|tipodecomprobante)$/,doc:/^(docnrointerno|nrointerno|docinterno)/};
 const NEED=['fecha','cliente','comp','prod','q','cuit'];
 async function readVentas(file){
  const X=await loadXLSX();const wb=X.read(await file.arrayBuffer(),{type:'array',cellDates:true});
  for(const name of wb.SheetNames){
   const aoa=X.utils.sheet_to_json(wb.Sheets[name],{header:1,raw:true,defval:''});
   for(let h=0;h<Math.min(aoa.length,15);h++){
    const head=aoa[h].map(x=>norm(x)),map={};
    for(const [k,re] of Object.entries(COLS)){const i=head.findIndex(x=>re.test(x));if(i>=0&&!(k in map))map[k]=i}
    if(!NEED.every(k=>k in map))continue;
    const rows=[];
    for(const a of aoa.slice(h+1)){
     const g=k=>k in map?a[map[k]]:'';const fecha=cleanDate(g('fecha'));if(!fecha)continue;
     if('empresa' in map&&String(g('empresa')).trim()&&!/horizon trading/i.test(String(g('empresa'))))continue;
     const cliente=String(g('cliente')).trim();if(FUERA.test(cliente))continue;
     const comp=String(g('comp')).trim(),tipoTxt=String(g('tipo')||'')+' '+String(g('doc')||'')+' '+comp;
     let q=num(g('q'));const usd=num(g('usd'));
     const tipo=/\b(NC|N\.C\.?|NCR|NOTA DE CR)/i.test(tipoTxt)||/cr[eé]dito/i.test(tipoTxt)||(q<0)?'NC':/\b(ND|N\.D\.?|NOTA DE D)/i.test(tipoTxt)||/d[eé]bito/i.test(tipoTxt)?'ND':'F';
     if(tipo==='NC')q=-Math.abs(q);if(tipo==='ND')q=0;
     rows.push({fecha,cliente,comp,vend:String(g('vend')).trim(),prod:String(g('prod')).trim(),cod:String(g('cod')).trim(),q,pte:Math.max(0,num(g('pte'))),usd,
      marca:String(g('marca')).trim(),cuit:dig(g('cuit')),fam:String(g('fam')).trim(),sub:String(g('sub')).trim(),tipo});
    }
    /* descuentos dentro de una factura: si el mismo comprobante tiene renglones positivos, el negativo es un ajuste, no una NC */
    const pos=new Set(rows.filter(r=>r.q>0).map(r=>r.comp+'|'+r.cuit));
    for(const r of rows)if(r.tipo==='NC'&&pos.has(r.comp+'|'+r.cuit)){r.tipo='AJ';r.q=0}
    return {rows,hoja:name,cols:Object.keys(map)};
   }
  }
  const first=wb.SheetNames[0]?X.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]],{header:1,defval:''})[0]||[]:[];
  throw new Error('no encontré las columnas Fecha, Cliente, Comprobante, Producto, Cantidad y CUIT. Encabezados leídos: '+first.slice(0,16).join(' · '));
 }

 /* ---------- facturación guardada (para el catálogo de familias y el reemplazo por tramo) ---------- */
 let FACT={};
 (async()=>{try{const db=await H.claude?.use?.('db');if(!db)return;db.collection('facturacion').onSnapshot(s=>{const d={};s.docs.forEach(x=>{d[x.id]=x.data()||{}});FACT=d},()=>{})}catch(_){}})();
 let CTRL=null,ENT={};
 (function wait(n){if(typeof st!=='undefined'&&st.db){
   st.db.collection('config').doc('ventasControl').onSnapshot(s=>{CTRL=s&&s.data?s.data():null;paintBox();refreshAlert()},()=>{});
   st.db.collection('config').doc('ventasEntregas').onSnapshot(s=>{ENT=(s&&s.data?s.data():null)||{};refreshAlert()},()=>{});
  }else if(n<300)setTimeout(()=>wait(n+1),200)})(0);

 function catalog(){const byCod=new Map(),byProd=new Map();
  for(const d of Object.values(FACT))for(const l of (d.lineas||[])){if(!l.familia&&!l.subfamilia)continue;const v={familia:l.familia||'',subfamilia:l.subfamilia||''};
   if(l.cod&&!byCod.has(String(l.cod)))byCod.set(String(l.cod),v);const k=norm(l.producto);if(k&&!byProd.has(k))byProd.set(k,v)}
  return {byCod,byProd}}

 /* ---------- fichas y cotizaciones ---------- */
 /* fichas activas por CUIT; las archivadas o fuera (otro vendedor, no prospectar) marcan el CUIT como "no listar" */
 let NOLIST=new Set();
 function fichaIndex(){const all=(typeof st!=='undefined'&&(st.opsAll||st.ops))||[],m=new Map();NOLIST=new Set();
  const cuits=o=>[o.cuit,o.facturacionId,...(Array.isArray(o.cuitsAdicionales)?o.cuitsAdicionales:[]).map(x=>x&&typeof x==='object'?x.cuit:x)].map(dig).filter(c=>c.length===11);
  for(const o of [...all].sort((a,b)=>a.id<b.id?-1:1)){if(o.archivada){if(fuera(o))cuits(o).forEach(c=>NOLIST.add(c));continue}
   for(const c of cuits(o))if(!m.has(c))m.set(c,o)}
  for(const [c,o] of m)if(fuera(o))NOLIST.add(c);
  return m}
 const fuera=o=>!!o&&(o.noProspectar==='si'||o.otroVendedor===true||o.otroVendedor==='si'||EXCL.test(String(o.empresa||'')));

 /* ---------- cálculo ---------- */
 /* refacturación: factura anulada por NC y rehecha (mismo producto y cantidad) dentro de los 10 días de la NC → cuenta una sola vez, con la nueva */
 function refact(rows){
  const g=new Map();for(const r of rows){const k=r.cuit+'|'+r.comp;if(!g.has(k))g.set(k,{cuit:r.cuit,comp:r.comp,fecha:r.fecha,tipo:r.tipo,items:[]});g.get(k).items.push(r)}
  const cs=[...g.values()],sig=v=>v.items.filter(i=>i.q!==0).map(i=>norm(i.prod)+':'+Math.abs(i.q)).sort().join('|');
  const drop=new Set(),pares=[];
  for(const n of cs.filter(v=>v.tipo==='NC')){const sn=sig(n);if(!sn)continue;
   const a=cs.find(v=>v.tipo==='F'&&v.cuit===n.cuit&&!drop.has(v)&&sig(v)===sn&&days(n.fecha,v.fecha)>=0&&days(n.fecha,v.fecha)<=180);
   const b=a&&cs.find(v=>v.tipo==='F'&&v!==a&&v.cuit===n.cuit&&!drop.has(v)&&sig(v)===sn&&days(v.fecha,n.fecha)>=0&&days(v.fecha,n.fecha)<=10);
   if(a&&b){drop.add(a);drop.add(n);pares.push({anulada:a.comp,nc:n.comp,nueva:b.comp,cuit:n.cuit,fecha:b.fecha})}}
  const ds=new Set([...drop].map(v=>v.cuit+'|'+v.comp));
  return {rows:rows.filter(r=>!ds.has(r.cuit+'|'+r.comp)),pares};
 }
 H.hzR67Calc=function(rows,T){
  T=T||T0();
  const rf=refact(rows);rows=rf.rows;
  const years={};for(const r of rows){const y=r.fecha.slice(0,4);if(!years[y])years[y]={desde:y+'-01-01',hasta:r.fecha};if(r.fecha>years[y].hasta)years[y].hasta=r.fecha}
  const inRange=f=>{const y=years[f.slice(0,4)];return !!y&&f>=y.desde&&f<=y.hasta};
  const cat=catalog(),fi=fichaIndex();
  /* 1) nuevas líneas de facturación por CUIT (sin precios) */
  const by=new Map();
  for(const r of rows){if(r.cuit.length!==11)continue;const c=cat.byCod.get(r.cod)||cat.byProd.get(norm(r.prod))||{};
   if(!by.has(r.cuit))by.set(r.cuit,{cliente:r.cliente,lineas:[]});
   by.get(r.cuit).lineas.push({fecha:r.fecha,tipo:r.tipo,comprobante:r.comp,producto:r.prod,cantidad:r.q,familia:r.fam||c.familia||'',subfamilia:r.sub||c.subfamilia||'',marca:r.marca,cod:r.cod,pte:r.pte,vend:r.vend})}
  const docs=[];let nuevos=0,lineasNuevas=0,lineasQuitadas=0;
  const ids=new Set([...by.keys(),...Object.keys(FACT)]);
  for(const id of ids){const old=FACT[id],nw=by.get(id);
   const keep=(old&&Array.isArray(old.lineas)?old.lineas:[]).filter(l=>!inRange(String(l.fecha||'')));
   const quit=(old&&old.lineas?old.lineas.length:0)-keep.length;
   if(!nw&&!quit)continue;
   const lineas=[...keep,...(nw?nw.lineas:[])].sort((a,b)=>a.fecha<b.fecha?-1:a.fecha>b.fecha?1:0);
   if(!old)nuevos++;lineasNuevas+=nw?nw.lineas.length:0;lineasQuitadas+=quit;
   /* tope de ~256 KB por documento: si no entra, se quedan los últimos 36 meses */
   let ls=lineas;if(JSON.stringify(ls).length>230000){const lim=String(Number(T.slice(0,4))-3)+T.slice(4);ls=ls.filter(l=>String(l.fecha)>=lim)}
   docs.push({id,data:{...(old||{}),cliente:(nw&&nw.cliente)||(old&&old.cliente)||'',cuit:id,lineas:ls,actualizado:new Date().toISOString()}})}
  /* 2) comprobantes de Nicolás (desde 13/08) */
  const comps=new Map();
  for(const r of rows){if(r.fecha<DESDE||!propio(r.vend)||NOLIST.has(r.cuit)||EXCL.test(r.cliente))continue;const k=r.comp+'|'+r.cuit;
   if(!comps.has(k))comps.set(k,{comp:r.comp,fecha:r.fecha,tipo:r.tipo,cuit:r.cuit,cliente:r.cliente,items:[]});comps.get(k).items.push(r)}
  const cots=((typeof st!=='undefined'&&st.cots)||[]).filter(c=>!c.archivada&&c.oportunidadId);
  const solapa=(c,items)=>{const its=c.items||[];for(const a of its){const ca=String(a.codigo||'').trim(),ta=toks(a.articulo);
    for(const b of items){if(ca&&b.cod&&ca===String(b.cod).trim())return true;const tb=toks(b.prod);let n=0;for(const w of ta)if(tb.has(w))n++;if(n>=2||(n===1&&ta.size===1))return true}}return false};
  const conc={perdidaFacturada:[],vigenteFacturada:[],sinCotizacion:[],sinFicha:[],aceptadaSinFactura:[]};
  const usadas=new Set();
  /* número de factura: 'FA A-00005-00001710' → 1710; se busca en la cotización (hz_operacion, notas) y en la ficha */
  const nro=x=>{const d=dig(x);return d.length>=4?String(parseInt(d.slice(-8),10)):''};
  const menciona=(txt,n)=>!!n&&new RegExp('(?:FA\\s?|FC_?|factura\\s+(?:A[-\\s]?)?|A[-\\s]0*5[-\\s]|\\b0*5-)0*'+n+'(?!\\d)','i').test(String(txt||''));
  const qTxt=c=>JSON.stringify(c.hz_operacion||{})+' '+(c.notas||'')+' '+(c.numero||'');
  const oTxt=o=>(o.notas||'')+' '+(Array.isArray(o.historial)?o.historial.map(h=>h&&h.txt).join(' '):'');
  const compartida=o=>!!o&&(o.cuentaCompartida==='si'||o.cuentaCompartida===true);
  /* factura anulada: cada renglón vuelve con NC del mismo cliente (mismo producto, hasta 180 días después) */
  const ncBy=new Map();for(const r of rows)if(r.tipo==='NC'&&r.cuit){if(!ncBy.has(r.cuit))ncBy.set(r.cuit,[]);ncBy.get(r.cuit).push(r)}
  const anulada=v=>{const ncs=ncBy.get(v.cuit)||[];if(!ncs.length)return false;const its=v.items.filter(i=>i.q>0);if(!its.length)return false;
   return its.every(i=>{const k=norm(i.prod);const back=ncs.filter(n=>norm(n.prod)===k&&days(n.fecha,v.fecha)>=0&&days(n.fecha,v.fecha)<=180).reduce((t,n)=>t+Math.abs(n.q),0);return back>=i.q})};
  const NOPROD=/^(descuento|anticipo|diferencia|ajuste|bonificaci)/i;
  const fFa=[...comps.values()].filter(v=>v.tipo==='F').sort((a,b)=>a.fecha<b.fecha?-1:1);
  const ANUL=new Set(fFa.filter(anulada).map(v=>v.comp+'|'+v.cuit));
  for(const v of fFa){
   if(ANUL.has(v.comp+'|'+v.cuit))continue;
   const o=fi.get(v.cuit),n=nro(v.comp);
   const vis=v.items.filter(i=>!NOPROD.test(i.prod)),que=(vis.length?vis:v.items).map(i=>`${i.q} × ${i.prod}`).slice(0,3).join(' · ');
   if(!o){conc.sinFicha.push({comp:v.comp,fecha:v.fecha,cliente:v.cliente,cuit:v.cuit,que});continue}
   if(fuera(o)||compartida(o))continue;
   const mine=cots.filter(c=>c.oportunidadId===o.id);
   const dq=c=>c.fechaGanada||c.fecha||'';
   let c=mine.find(x=>menciona(qTxt(x),n));
   if(!c)c=mine.filter(x=>x.fecha&&days(v.fecha,x.fecha)>=-3&&days(v.fecha,x.fecha)<=120&&solapa(x,v.items))
    .sort((a,b)=>(qE(a)==='aceptada'?0:1)-(qE(b)==='aceptada'?0:1)||days(v.fecha,a.fecha)-days(v.fecha,b.fecha))[0];
   if(!c)c=mine.filter(x=>qE(x)==='aceptada'&&!usadas.has(x.id)&&dq(x)&&days(v.fecha,dq(x))>=-5&&days(v.fecha,dq(x))<=20)
    .sort((a,b)=>Math.abs(days(v.fecha,dq(a)))-Math.abs(days(v.fecha,dq(b))))[0];
   const base={comp:v.comp,fecha:v.fecha,ficha:o.id,cliente:o.empresa||v.cliente,que};
   if(!c){if(!menciona(oTxt(o),n))conc.sinCotizacion.push(base);continue}
   usadas.add(c.id);const e=qE(c);
   if(e==='rechazada')conc.perdidaFacturada.push({...base,nm:c.numero||'s/NM',cot:c.id});
   else if(e!=='aceptada')conc.vigenteFacturada.push({...base,nm:c.numero||'s/NM',cot:c.id,estado:e});
  }
  const hastaAll=Object.values(years).map(y=>y.hasta).sort().at(-1)||T;
  for(const c of cots){if(qE(c)!=='aceptada'||usadas.has(c.id))continue;const f=c.fechaGanada||c.fecha;if(!f||f<DESDE||days(hastaAll,f)<7)continue;
   if(c.hz_operacion&&c.hz_operacion.factura)continue; /* el CRM ya tiene su factura */
   const o=((typeof st!=='undefined'&&st.ops)||[]).find(x=>x.id===c.oportunidadId);if(!o||fuera(o)||compartida(o))continue;
   const cs=[o.cuit,o.facturacionId,...(o.cuitsAdicionales||[]).map(x=>x&&x.cuit||x)].map(dig);
   const hay=fFa.some(v=>cs.includes(v.cuit)&&(menciona(qTxt(c),nro(v.comp))||(days(v.fecha,c.fecha)>=-3&&days(v.fecha,c.fecha)<=120&&solapa(c,v.items))));if(hay)continue;
   conc.aceptadaSinFactura.push({nm:c.numero||'s/NM',cot:c.id,ficha:c.oportunidadId,cliente:(o&&o.empresa)||c.cliente,fecha:f})}
  /* 3) NC con producto (devoluciones) y 4) facturado sin entregar — clientes de Nicolás */
  const nc=[],ptes=[];
  for(const v of comps.values()){const o=fi.get(v.cuit);if(o&&(fuera(o)||compartida(o)))continue;if(ANUL.has(v.comp+'|'+v.cuit))continue;
   const base={comp:v.comp,fecha:v.fecha,ficha:o?o.id:'',cliente:o?o.empresa:v.cliente};
   if(v.tipo==='NC'){const it=v.items.filter(i=>i.prod&&i.q!==0);if(it.length)nc.push({...base,que:it.map(i=>`${Math.abs(i.q)} × ${i.prod}`).slice(0,3).join(' · ')})}
   if(v.tipo==='F'){const it=v.items.filter(i=>i.pte>0);if(it.length)ptes.push({...base,items:it.map(i=>({prod:i.prod,q:i.q,pte:i.pte}))})}}
  const srt=a=>a.sort((x,y)=>x.fecha<y.fecha?1:-1);
  Object.values(conc).forEach(srt);srt(nc);srt(ptes);
  return {docs,nuevos,lineasNuevas,lineasQuitadas,years,refacturadas:rf.pares,ctrl:{version:'r67-v1',generado:new Date().toISOString().slice(0,16),hasta:hastaAll,conciliacion:conc,nc,ptes}};
 };
 const qE=c=>typeof qEstado==='function'?qEstado(c):(c.estado||'borrador');

 /* ---------- box en Pedidos ---------- */
 let pend=null;
 function paintBox(){const e=document.querySelector('#hz-r67-box [data-r67-estado]');if(!e)return;
  e.textContent=CTRL?`Último Ventas cargado: facturación al ${fmt(CTRL.hasta)} (${fmt(String(CTRL.generado||'').slice(0,10))}).`:'Todavía no se cargó ningún Ventas.'}
 function mount(n){
  const prev=document.getElementById('hz-r65-imp-box')||document.getElementById('hz-fin-card');
  if(!prev){if(n<300)setTimeout(()=>mount(n+1),200);return}
  if(document.getElementById('hz-r67-box'))return;
  const html=`<section class="hz-r67" id="hz-r67-box"><h3>Ventas · facturación por renglón</h3>
   <p class="hz-fin-muted">Subí el Ventas de la semana (y la primera vez también el de 2025). Actualiza qué compra cada cliente y cada cuánto, y revisa cotizaciones contra facturas. Antes de guardar te muestra qué cambia.</p>
   <p class="hz-fin-muted" data-r67-estado></p>
   <div class="hz-fin-row"><label>Ventas (.xlsx) <input type="file" id="hz-r67-file" accept=".xlsx,.xls" multiple></label></div>
   <div id="hz-r67-res" role="status"></div></section>`;
  if(prev.id==='hz-r65-imp-box')prev.insertAdjacentHTML('afterend',html);else (prev.firstElementChild||prev).insertAdjacentHTML('afterend',html);
  document.getElementById('hz-r67-file').addEventListener('change',e=>{onFiles([...e.target.files]).finally(()=>{e.target.value=''})});
  paintBox();
 }
 (function remount(){mount(0);new MutationObserver(()=>{if(!document.getElementById('hz-r67-box')&&(document.getElementById('hz-r65-imp-box')))mount(0)}).observe(document.body,{childList:true,subtree:true})})();

 const L=(xs,fn,max=15)=>xs.length?`<ul>${xs.slice(0,max).map(x=>`<li>${fn(x)}</li>`).join('')}${xs.length>max?`<li>y ${xs.length-max} más</li>`:''}</ul>`:'<p class="hz-fin-muted">Ninguna.</p>';
 const lnk=x=>x.ficha?`<a href="#" data-r67-open="${escH(x.ficha)}">${escH(x.cliente)}</a>`:escH(x.cliente);
 function ctrlHTML(c){const k=c.conciliacion;
  return `<h4>Perdidas que se facturaron (${k.perdidaFacturada.length})</h4>${L(k.perdidaFacturada,x=>`${x.nm} · ${lnk(x)} · ${escH(x.comp)} del ${fmt(x.fecha)}`)}
  <h4>Abiertas que ya se facturaron (${k.vigenteFacturada.length})</h4>${L(k.vigenteFacturada,x=>`${x.nm} · ${lnk(x)} · ${escH(x.comp)} del ${fmt(x.fecha)}`)}
  <h4>Facturas sin cotización en el CRM (${k.sinCotizacion.length})</h4>${L(k.sinCotizacion,x=>`${lnk(x)} · ${escH(x.comp)} del ${fmt(x.fecha)} · ${escH(x.que)}`)}
  <h4>Aceptadas sin factura todavía (${k.aceptadaSinFactura.length})</h4>${L(k.aceptadaSinFactura,x=>`${x.nm} · ${lnk(x)} · ganada ${fmt(x.fecha)}`)}
  <h4>Compraron y no tienen ficha (${k.sinFicha.length})</h4>${L(k.sinFicha,x=>`${escH(x.cliente)} · ${escH(x.comp)} del ${fmt(x.fecha)} · ${escH(x.que)}`)}
  <h4>Notas de crédito con producto (${c.nc.length})</h4>${L(c.nc,x=>`${lnk(x)} · ${escH(x.comp)} del ${fmt(x.fecha)} · ${escH(x.que)}`)}
  <h4>Facturado sin entregar (${c.ptes.length})</h4>${L(c.ptes,x=>`${lnk(x)} · ${escH(x.comp)} del ${fmt(x.fecha)} · ${x.items.map(i=>`${i.pte} de ${i.q} × ${escH(i.prod)}`).join(' · ')}`)}`}
 async function onFiles(files){
  const out=document.getElementById('hz-r67-res');pend=null;const say=h=>{out.innerHTML=h};if(!files.length)return;
  say('Leyendo…');let rows=[];const errs=[],leidos=[];
  for(const f of files){try{const r=await readVentas(f);if(!r.rows.length){errs.push(`${escH(f.name)}: sin filas de facturación`);continue}
    rows=rows.concat(r.rows);const ds=r.rows.map(x=>x.fecha).sort();leidos.push(`${escH(f.name)}: ${r.rows.length} renglones del ${fmt(ds[0])} al ${fmt(ds.at(-1))}`)}
   catch(e){errs.push(`${escH(f.name)}: ${escH(e.message||e)}`)}}
  if(!rows.length){say(`<p class="hz-r65-err">${errs.join('<br>')||'No se leyó nada.'}</p>`);return}
  const res=H.hzR67Calc(rows);pend=res;
  const avisos=[];if(CTRL&&CTRL.hasta&&res.ctrl.hasta<CTRL.hasta)avisos.push(`Este Ventas llega al ${fmt(res.ctrl.hasta)} y el último cargado al ${fmt(CTRL.hasta)}: es más viejo.`);
  const sinCuit=rows.filter(r=>r.cuit.length!==11).length;if(sinCuit)avisos.push(`${sinCuit} renglones sin CUIT válido: no se cargan.`);
  say(`${errs.length?`<p class="hz-r65-err">${errs.join('<br>')}</p>`:''}${avisos.length?`<p class="hz-r65-err">${avisos.join('<br>')}</p>`:''}
   <p><b>Leído:</b> ${leidos.join(' · ')}</p>
   ${res.refacturadas.length?`<p class="hz-fin-muted">Refacturaciones (factura anulada y rehecha, cuentan una vez): ${res.refacturadas.length}</p>`:''}
   <p><b>Facturación:</b> se reemplaza ${Object.entries(res.years).map(([y,v])=>`${y} (hasta ${fmt(v.hasta)})`).join(' y ')} · ${res.docs.length} clientes con cambios (${res.nuevos} nuevos) · ${res.lineasNuevas} renglones entran, ${res.lineasQuitadas} se reemplazan. Lo anterior a esos tramos queda igual.</p>
   ${ctrlHTML(res.ctrl)}
   <div class="hz-fin-row"><button type="button" id="hz-r67-save">Guardar</button><button type="button" id="hz-r67-cancel">Cancelar</button></div>`);
  document.getElementById('hz-r67-cancel').onclick=()=>{pend=null;say('Cancelado: no se guardó nada.')};
  document.getElementById('hz-r67-save').onclick=save;
 }
 async function save(){
  const out=document.getElementById('hz-r67-res'),b=document.getElementById('hz-r67-save');if(!pend||!st.db)return;
  b.disabled=true;let ok=0;const fail=[];
  for(const d of pend.docs){b.textContent=`Guardando ${ok+1} de ${pend.docs.length}…`;
   try{await st.db.collection('facturacion').doc(d.id).set(d.data);ok++}catch(e){fail.push(d.data.cliente||d.id)}}
  try{await st.db.collection('config').doc('ventasControl').set(pend.ctrl)}catch(e){fail.push('control')}
  out.innerHTML=fail.length?`<p class="hz-r65-err">Se guardaron ${ok} de ${pend.docs.length}. No se guardó: ${escH(fail.slice(0,10).join(', '))}${fail.length>10?'…':''}. Volvé a subir el archivo para reintentar.</p>`
   :`<p class="hz-r65-ok">Listo: ${ok} clientes actualizados · facturación al ${fmt(pend.ctrl.hasta)}. La recompra de Postventa ya usa estos datos.</p>${ctrlHTML(pend.ctrl)}`;
  pend=null;try{render()}catch(_){}
 }
 document.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('[data-r67-open]');if(!a)return;e.preventDefault();
  const o=((typeof st!=='undefined'&&st.ops)||[]).find(x=>x.id===a.dataset.r67Open);if(o&&typeof openSheet==='function')openSheet(o)});

 /* ---------- alerta en Seguimiento: facturado sin entregar ---------- */
 /* R6.8 · 05/11 (Nicolás: "hace la 1 2 3") · mejora 3: la entrega que dice Nicolás manda sobre "Pte dest." de la facturación.
    Entregado = botón Entregado / carga del chat (config/ventasEntregas[comp] = fecha o {fecha, remito}),
    o la ficha: operación de la cotización con entrega confirmada para esa factura, o línea del historial que diga que se entregó esa factura.
    Entregada sin remito: a los 15 días sale en "Falta remito" para pedirlo (o marcar que no hace falta). */
 const REMITO_DIAS=15;
 const nroC=x=>{const d=dig(x);return d.length>=4?String(parseInt(d.slice(-8),10)):''};
 const entVal=v=>v?(typeof v==='string'?{fecha:v}:(typeof v==='object'?v:{fecha:T0()})):null;
 const entKey=x=>ENT[x.comp]?x.comp:(nroC(x.comp)&&ENT['FA'+nroC(x.comp)]?'FA'+nroC(x.comp):'');
 const NOREM=/^(anticipo|descuento|diferencia|ajuste|bonificaci|flete|env[ií]o)/i;
 function entrega(x){
  const rm=typeof H.hzR69RemitoDe==='function'?H.hzR69RemitoDe(x.comp):null; /* R6.9: remito del reporte de remitos */
  const k=entKey(x);if(k){const v=entVal(ENT[k]);return {...v,remito:v.remito||(rm&&rm.entregado?rm.remito:''),key:k,por:'dato'}}
  if(rm&&rm.entregado)return {fecha:rm.fecha,remito:rm.remito,por:'remito'};
  const n=nroC(x.comp),o=x.ficha&&((typeof st!=='undefined'&&st.ops)||[]).find(y=>y.id===x.ficha);if(!n||!o)return null;
  for(const c of ((typeof st!=='undefined'&&st.cots)||[])){if(c.oportunidadId!==o.id)continue;const op=c.hz_operacion||{};
   if(op.entrega==='confirmado'&&nroC(op.factura)===n)return {fecha:String(op.entregaFecha||op.facturaFecha||x.fecha).slice(0,10),remito:op.remito||'',por:'ficha'}}
  const re=new RegExp('(?:^|\\D)0*'+n+'(?!\\d)');
  for(const h of (Array.isArray(o.historial)?o.historial:[]).slice().reverse()){const t=String(h&&h.txt||'');
   if(re.test(t)&&/entregad[oa]s?|se entreg[oó]|ya (se )?entreg|lleg[oó] (bien|la mercader)|recibi(eron|[oó]) (la mercader|el pedido|todo)/i.test(t)&&!/sin entregar|no se entreg|falta(n)? entregar|pendiente de entrega/i.test(t))
    return {fecha:String(h.t||x.fecha).slice(0,10),remito:(/remito\s*(?:n[°º.]?\s*)?([0-9-]{4,})/i.exec(t)||[])[1]||'',por:'ficha'}}
  return null}
 const pendientes=()=>((CTRL&&CTRL.ptes)||[]).filter(x=>!entrega(x));
 /* entregadas sin remito hace 15 días o más (solo fichas de Nicolás; sin anticipos ni ajustes) */
 const faltaRemito=()=>((CTRL&&CTRL.ptes)||[]).map(x=>({x,e:entrega(x)})).filter(({x,e})=>e&&!e.remito&&x.ficha&&x.items.some(i=>!NOREM.test(i.prod))&&days(T0(),e.fecha||x.fecha)>=REMITO_DIAS);
 let alertOpen=false,remOpen=false;
 function alertHTML(){const xs=pendientes();if(!xs.length)return '';
  return `<details class="hz-r67-alert" id="hz-r67-alert"${alertOpen?' open':''}><summary><b class="n">${xs.length}</b> ${xs.length===1?'factura':'facturas'} con mercadería sin entregar <span class="hz-fin-muted" style="margin-left:auto;font-weight:500">según facturación al ${fmt(CTRL.hasta)}</span></summary>
   <div class="rows">${xs.map(x=>`<div class="r"><div><b>${escH(x.cliente)}</b> · ${escH(x.comp)} del ${fmt(x.fecha)}<small>${x.items.map(i=>`faltan ${i.pte} de ${i.q} × ${escH(i.prod)}`).join(' · ')}</small></div>
    <div class="b">${x.ficha?`<button type="button" data-r67-open="${escH(x.ficha)}">Ficha</button>`:''}<input class="hz-r68-rem" data-r68-rem-in="${escH(x.comp)}" placeholder="N° remito" aria-label="Número de remito (opcional)"><button type="button" data-r67-ent="${escH(x.comp)}" title="Ya se entregó: sale de la lista">Entregado</button></div></div>`).join('')}</div></details>`}
 function remHTML(){const xs=faltaRemito();if(!xs.length)return '';
  return `<details class="hz-r67-alert" id="hz-r68-rem"${remOpen?' open':''}><summary><b class="n">${xs.length}</b> ${xs.length===1?'entrega':'entregas'} sin remito hace ${REMITO_DIAS} días o más</summary>
   <div class="rows">${xs.map(({x,e})=>`<div class="r"><div><b>${escH(x.cliente)}</b> · ${escH(x.comp)} del ${fmt(x.fecha)}<small>entregada el ${fmt(e.fecha||x.fecha)} · ${x.items.filter(i=>!NOREM.test(i.prod)).map(i=>`${i.q} × ${escH(i.prod)}`).slice(0,3).join(' · ')}</small></div>
    <div class="b"><button type="button" data-r67-open="${escH(x.ficha)}">Ficha</button><input class="hz-r68-rem" data-r68-rem-in="${escH(x.comp)}" placeholder="N° remito" aria-label="Número de remito"><button type="button" data-r68-rem="${escH(x.comp)}">Guardar</button><button type="button" data-r68-rem="${escH(x.comp)}" data-r68-norem="1" title="Sale de la lista sin remito">No hace falta</button></div></div>`).join('')}</div></details>`}
 function refreshAlert(){const main=document.querySelector('.hz-seg');if(!main)return;
  if(document.activeElement&&document.activeElement.matches&&document.activeElement.matches('.hz-r68-rem'))return; /* no borrar lo que se está escribiendo */
  const put=(id,h)=>{const old=document.getElementById(id);if(old){if(h)old.outerHTML=h;else old.remove()}else if(h){const tg=main.querySelector('.hz-seg-tabs');(tg||main.firstElementChild).insertAdjacentHTML(tg?'beforebegin':'afterend',h)}};
  put('hz-r67-alert',alertHTML());put('hz-r68-rem',remHTML())}
 document.addEventListener('toggle',e=>{if(e.target&&e.target.id==='hz-r67-alert')alertOpen=e.target.open;if(e.target&&e.target.id==='hz-r68-rem')remOpen=e.target.open},true);
 const remIn=comp=>{const i=[...document.querySelectorAll('[data-r68-rem-in]')].find(x=>x.dataset.r68RemIn===comp);return i?String(i.value||'').trim():''};
 document.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('[data-r67-ent]');if(!b||!st.db)return;b.disabled=true;
  const comp=b.dataset.r67Ent,rem=remIn(comp);
  try{await st.db.collection('config').doc('ventasEntregas').set({...ENT,[comp]:{fecha:T0(),remito:rem,por:'boton'}})}catch(err){b.disabled=false;b.textContent='No se guardó · reintentar'}});
 document.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('[data-r68-rem]');if(!b||!st.db)return;
  const comp=b.dataset.r68Rem,no=!!b.dataset.r68Norem,rem=no?'no hace falta':remIn(comp);if(!rem){const i=[...document.querySelectorAll('[data-r68-rem-in]')].find(x=>x.dataset.r68RemIn===comp);if(i)i.focus();return}
  const x=((CTRL&&CTRL.ptes)||[]).find(y=>y.comp===comp),en=x&&entrega(x);
  const k=(en&&en.key)||comp,prev=entVal(ENT[k])||{fecha:(en&&en.fecha)||T0()};
  b.parentElement.querySelectorAll('button').forEach(z=>z.disabled=true);
  try{await st.db.collection('config').doc('ventasEntregas').set({...ENT,[k]:{...prev,remito:rem,remitoFecha:T0()}})}catch(err){b.parentElement.querySelectorAll('button').forEach(z=>z.disabled=false);b.textContent='No se guardó · reintentar'}});
 /* la ficha y las cotizaciones también deciden la entrega: al cambiar, se redibuja */
 (function watch(n){if(typeof st==='undefined'||!st.col||!st.qcol){if(n<300)setTimeout(()=>watch(n+1),300);return}
  try{st.col.onSnapshot(()=>setTimeout(refreshAlert,0),()=>{});st.qcol.onSnapshot(()=>setTimeout(refreshAlert,0),()=>{})}catch(_){}})(0);
 function hookSeg(n){if(typeof renderSeguimientoV2!=='function'){if(n<300)setTimeout(()=>hookSeg(n+1),200);return}
  if(renderSeguimientoV2.__r67)return;const r0=renderSeguimientoV2;
  const f=function(){const r=r0.apply(this,arguments);try{refreshAlert()}catch(err){console.warn('[R6.7]',err)}return r};
  for(const k of Object.keys(r0))f[k]=r0[k];f.__r67=true;renderSeguimientoV2=f;refreshAlert()}
 hookSeg(0);
 H.hzR67={readVentas,refreshAlert,pendientes,entrega,faltaRemito};
})();
