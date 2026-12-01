/* Motor de Seguimiento · bloque <script id="hz-r69"> del CRM 5SPm · líneas 8856-9265 de la página versión 1796158493-c3a4 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R6.9 · 05/11 (Nicolás: "hace la 10"). Operación de cada venta: Pedido → Factura → Pago → Despacho.
   Fuentes (se suben en el box Operaciones de Pedidos; cada uno se reconoce por sus columnas):
   - Reporte_1 · pedidos pendientes (vendedor + producto). Dos veces por semana.
   - Reporte de comprobantes (factura, NC, ND, neto, total). Dos veces por semana. Quedan afuera las ND/NC por diferencia de cambio.
   - Reporte_2 · remitos. Los viernes.
   Se guarda en config/operaciones (sin precios por renglón; solo neto del comprobante, que ya está en el CRM con IVA).
   Puente pedido → factura: mismo cliente, mismo neto (±0,5 % o USD 1), factura del pedido en adelante.
   Factura anulada por NC del mismo cliente y mismo neto: no cuenta. Pago: no viene en los reportes; sale de la operación de la cotización (si está).
   Despacho: remito del mismo cliente desde 10 días antes hasta 60 después de la factura; o el Ventas sin nada pendiente; o Entregado (R6.8).
   Avisa: pedido sin factura a los 3 días hábiles y factura sin despacho a los 5 (supuesto de Claude; Nicolás puede cambiarlos).
   Solo fichas de Nicolás desde el 13/08/2026: sin cuentas fuera, de otro vendedor ni compartidas. No escribe hasta Guardar. */
(function(){
 'use strict';
 const H=window;
 const DESDE='2026-08-13',DIAS_FACT=3,DIAS_DESP=5;
 const dig=s=>String(s??'').replace(/\D/g,'');
 const fmt=s=>s?String(s).slice(8,10)+'/'+String(s).slice(5,7)+'/'+String(s).slice(0,4):'—';
 const escH=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const T0=()=>typeof today==='function'?today():new Date().toISOString().slice(0,10);
 const D=s=>Date.UTC(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8,10));
 const days=(a,b)=>Math.round((D(a)-D(b))/864e5);
 const habiles=(a,b)=>{let n=0,d=new Date(D(a));const e=D(b);while(d.getTime()<e){d=new Date(d.getTime()+864e5);const w=d.getUTCDay();if(w&&w<6)n++}return n};
 const num=v=>{let s=String(v??'').trim();if(!s)return 0;if(/,\d{1,6}$/.test(s)&&!/\.\d+,/.test(s)&&s.indexOf('.')<0)s=s.replace(',','.');else if(/\.\d{3},/.test(s))s=s.replace(/\./g,'').replace(',','.');const n=parseFloat(s);return isFinite(n)?n:0};
 const norm=s=>String(s??'').normalize('NFKD').replace(/[^\x00-\x7F]/g,'').toLowerCase().replace(/[^a-z0-9 ]/g,' ').replace(/\b(s ?a ?s|s ?r ?l|s ?a|ltda|limitada|sapem|s ?a ?u|srl|sa|sas|cia|y)\b/g,' ').replace(/\s+/g,'');
 const nroC=x=>{const d=dig(x);return d.length>=4?String(parseInt(d.slice(-8),10)):''};
 const propio=v=>{const n=norm(v);return !n||n==='nicolasmayer'||n==='ventashorizon'||n==='mayernicolas'};
 const FUERA=/sur technology|presupuesto horizon|horizon trading/i;
 const EXCL=/sion s\.?a|\bsion\b|fesacom|pogliotti|\bamma\b|obercom|wiltel|gigared|generaci[oó]n wi-?fi|astesano|ax internet|fibrazo|tv music|support internet|itelsa|\bitel s\.?a|\bitsa\b|comworks/i;
 const fuera=o=>!!o&&(o.noProspectar==='si'||o.otroVendedor===true||o.otroVendedor==='si'||EXCL.test(String(o.empresa||'')));
 const compartida=o=>!!o&&(o.cuentaCompartida==='si'||o.cuentaCompartida===true);
 const ops=()=>(typeof st!=='undefined'&&st.ops)||[];

 /* ---------- lectura de CSV (Finnegans exporta en Windows-1252 y con ;) ---------- */
 async function texto(file){const b=await file.arrayBuffer();let t=new TextDecoder('utf-8').decode(b);if(t.includes('\uFFFD'))t=new TextDecoder('windows-1252').decode(b);return t.replace(/^﻿/,'')}
 function csv(t){const sep=(t.split('\n')[0].match(/;/g)||[]).length>=(t.split('\n')[0].match(/,/g)||[]).length?';':',';const rows=[];let row=[],f='',q=false;
  for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c==='"'){if(t[i+1]==='"'){f+='"';i++}else q=false}else f+=c}else if(c==='"')q=true;else if(c===sep){row.push(f);f=''}else if(c==='\n'){row.push(f.replace(/\r$/,''));rows.push(row);row=[];f=''}else f+=c}
  if(f||row.length){row.push(f);rows.push(row)}
  const head=(rows.shift()||[]).map(h=>norm(h).replace(/\s/g,''));return rows.filter(r=>r.some(x=>String(x).trim())).map(r=>{const o={};head.forEach((h,i)=>o[h]=String(r[i]??'').trim());return o})}
 const fecha=v=>{const t=String(v||'').trim();if(/^\d{4}-\d\d-\d\d/.test(t))return t.slice(0,10);const m=t.match(/^(\d{1,2})\/(\d{1,2})\/(\d{2,4})/);if(!m)return '';const y=m[3].length===2?'20'+m[3]:m[3];return `${y}-${m[2].padStart(2,'0')}-${m[1].padStart(2,'0')}`};
 function tipoDe(rows){const k=rows[0]?Object.keys(rows[0]):[];
  if(k.includes('importenetopendiente')&&k.includes('comprobante'))return 'r1';
  if(k.includes('nrocomp')&&k.includes('bruto')&&k.includes('documento'))return 'comp';
  if(k.includes('numerocomprobante')&&k.includes('docnrointerno')&&!k.includes('bruto'))return 'r2';
  return ''}
 function leerR1(rows){const m={};
  for(const r of rows){const p=r.comprobante;if(!/^P-/i.test(p))continue;const f=fecha(r.fecha);if(!f)continue;
   const x=m[p]||(m[p]={numero:p,fecha:f,cliente:r.cliente,vend:r.vendedor||'',cond:r.condicionpago||'',desc:r.descripcion||'',moneda:r.moneda||'',neto:0,items:[]});
   x.neto+=num(r.importe);x.items.push({prod:r.producto,q:num(r.cantidad)})}
  Object.values(m).forEach(x=>{x.neto=Math.round(x.neto*100)/100});return m}
 function leerComp(rows){const out=[];
  for(const r of rows){const f=fecha(r.fecha);if(!f||f<DESDE)continue;const doc=r.documento||'',desc=r.descripcion||'';
   if(FUERA.test(r.cliente))continue;
   if(/dif\.?\s*(de\s*)?cambio/i.test(doc)||/(dif(erencia)?|ajuste|tipo)\s*(de\s*)?cambio|dif\.?\s*cambio/i.test(desc))continue;
   const tipo=/cr[eé]dito/i.test(doc)?'NC':/d[eé]bito/i.test(doc)?'ND':/factura/i.test(doc)?'F':'';if(!tipo)continue;
   const bruto=num(r.bruto),tc=num(r.cotizacion)||1,pesos=/peso/i.test(r.moneda||'');
   const usd=Math.round((pesos?bruto/tc:bruto)*100)/100;
   out.push({fecha:f,tipo,doc:/anticipo/i.test(doc)?'anticipo':'',cliente:r.cliente,comp:r.nrocomp,usd,total:Math.round((pesos?num(r.total)/tc:num(r.total))*100)/100,moneda:pesos?'ARS':'USD'})}
  return out}
 function leerR2(rows){const out=[];
  for(const r of rows){const f=fecha(r.fecha);if(!f||f<DESDE)continue;if(FUERA.test(r.cliente))continue;
   if(/devoluci|rma/i.test(r.descripcion||''))continue;
   out.push({fecha:f,nro:r.numerocomprobante||r.docnrointerno,cliente:r.cliente})}
  return out}

 /* ---------- datos guardados ---------- */
 let OPS=null,ENT={},CTRL=null,MAN={};
 (function wait(n){if(typeof st!=='undefined'&&st.db){
   st.db.collection('config').doc('operaciones').onSnapshot(s=>{OPS=s&&s.exists!==false&&s.data?s.data():null;paintBox();refresh()},()=>{});
   st.db.collection('config').doc('ventasEntregas').onSnapshot(s=>{ENT=(s&&s.data?s.data():null)||{};refresh()},()=>{});
   st.db.collection('config').doc('ventasControl').onSnapshot(s=>{CTRL=s&&s.data?s.data():null;refresh()},()=>{});
   st.db.collection('config').doc('operacionesManual').onSnapshot(s=>{MAN=(s&&s.data?s.data():null)||{};refresh()},()=>{}); /* R7.0 */
  }else if(n<300)setTimeout(()=>wait(n+1),200)})(0);

 /* ---------- cliente (razón social del reporte) → ficha ---------- */
 function indice(){
  const byCuit=new Map(),byName=new Map();
  const cuits=o=>[o.cuit,o.facturacionId,...(Array.isArray(o.cuitsAdicionales)?o.cuitsAdicionales:[]).map(x=>x&&typeof x==='object'?x.cuit:x)].map(dig).filter(c=>c.length===11);
  for(const o of [...ops()].sort((a,b)=>a.id<b.id?-1:1)){if(o.archivada)continue;cuits(o).forEach(c=>{if(!byCuit.has(c))byCuit.set(c,o)});
   const ns=[o.empresa,...((/raz[oó]n social:\s*([^\n(]+)/i.exec(o.notas||'')||[])[1]?[(/raz[oó]n social:\s*([^\n(]+)/i.exec(o.notas||''))[1]]:[])];
   for(const n of ns){const k=norm(n);if(k.length>=4&&!byName.has(k))byName.set(k,o)}}
  const fa=typeof H.hzFactAll==='function'?H.hzFactAll():{};
  for(const [cuit,d] of Object.entries(fa||{})){const o=byCuit.get(dig(cuit));const k=norm(d&&d.cliente);if(o&&k.length>=4)byName.set(k,o)}
  return {byName,find(n){const k=norm(n);if(!k)return null;if(byName.has(k))return byName.get(k);
   if(k.length>=8)for(const [kk,o] of byName){if(kk.length>=8&&(kk.startsWith(k)||k.startsWith(kk)))return o}return null}};
 }
 /* vendedor de una factura según el Ventas (si está cargado): si es de otro, no es de Nicolás */
 function vendMap(){const fa=typeof H.hzFactAll==='function'?H.hzFactAll():{};const m=new Map();
  for(const d of Object.values(fa||{}))for(const l of (d.lineas||[])){if(!l.comprobante||String(l.fecha||'')<DESDE)continue;const k=String(l.comprobante).slice(0,1)+nroC(l.comprobante);
   const v=m.get(k)||{vend:l.vend||'',pte:0,hay:true};if(!v.vend&&l.vend)v.vend=l.vend;v.pte+=Math.max(0,Number(l.pte)||0);m.set(k,v)}
  return m}
 let CACHE=null;

 /* ---------- motor: una operación por venta ---------- */
 H.hzR69Calc=function(data,T){
  const own=!data;T=T||T0();data=data||OPS;if(!data)return null;
  const key=[data,ENT,CTRL,ops(),typeof st!=='undefined'&&st.cots,H.hzFactVer||0,T];
  if(own&&CACHE&&CACHE.key.every((v,i)=>v===key[i]))return CACHE.val;
  const val=calc(data,T);if(own)CACHE={key,val};return val};
 function calc(data,T){const ix=indice(),VM=vendMap(),vendDe=(o,comp)=>VM.get(String(comp).slice(0,1)+nroC(comp))||null;
  const comps=(data.comprobantes||[]).slice().sort((a,b)=>a.fecha<b.fecha?-1:1);
  /* anuladas: NC con el mismo neto (en negativo) del mismo cliente, hasta 180 días después */
  const anul=new Set(),usadaNC=new Set();
  for(const n of comps.filter(c=>c.tipo==='NC')){
   const igual=c=>c.tipo==='F'&&!anul.has(c.comp)&&norm(c.cliente)===norm(n.cliente)&&Math.abs(Math.abs(n.usd)-c.usd)<=Math.max(1,c.usd*0.005);
   const antes=comps.filter(c=>igual(c)&&days(n.fecha,c.fecha)>=0&&days(n.fecha,c.fecha)<=180).sort((a,b)=>days(n.fecha,a.fecha)-days(n.fecha,b.fecha));
   /* refacturación: si hay una factura igual del día de la NC hasta 10 días después, se anula la anterior y queda la nueva (como en Ventas) */
   const nueva=comps.find(c=>igual(c)&&days(c.fecha,n.fecha)>=0&&days(c.fecha,n.fecha)<=10);
   const f=(nueva&&antes.find(c=>c!==nueva&&c.fecha<=nueva.fecha&&c.comp<nueva.comp))||antes[0];
   if(f){anul.add(f.comp);usadaNC.add(n.comp)}}
  const facturas=comps.filter(c=>c.tipo==='F'&&!anul.has(c.comp));
  const pedidos=Object.values(data.pedidos||{}).filter(p=>p.fecha>=DESDE).sort((a,b)=>a.fecha<b.fecha?-1:1);
  const remitos=(data.remitos||[]).slice().sort((a,b)=>a.fecha<b.fecha?-1:1);
  const out=[],usadoF=new Set(),usadoR=new Set();
  const cot=(o,comp,f)=>{const n=nroC(comp);const cs=((typeof st!=='undefined'&&st.cots)||[]).filter(c=>c.oportunidadId===o.id&&!c.archivada);
   return cs.find(c=>nroC((c.hz_operacion||{}).factura)===n)||cs.find(c=>new RegExp('(?:FA\\s?|factura\\s+)0*'+n+'(?!\\d)','i').test(JSON.stringify(c.hz_operacion||{})+' '+(c.notas||'')))
    ||cs.filter(c=>(typeof qEstado==='function'?qEstado(c):c.estado)==='aceptada'&&(c.fechaGanada||c.fecha)&&Math.abs(days(f,c.fechaGanada||c.fecha))<=20).sort((a,b)=>Math.abs(days(f,a.fechaGanada||a.fecha))-Math.abs(days(f,b.fechaGanada||b.fecha)))[0]||null};
  const deNico=(o)=>o&&!fuera(o)&&!compartida(o);
  /* 1) facturas de Nicolás */
  for(const f of facturas){
   const o=ix.find(f.cliente);if(!deNico(o))continue;
   const vd=vendDe(o,f.comp);if(vd&&vd.vend&&!propio(vd.vend))continue;
   const p=pedidos.find(p=>!usadoF.has(p.numero)&&norm(p.cliente)===norm(f.cliente)&&Math.abs(p.neto-f.usd)<=Math.max(1,f.usd*0.005)&&days(f.fecha,p.fecha)>=-2&&days(f.fecha,p.fecha)<=120);
   if(p)usadoF.add(p.numero);
   const r=remitos.find(r=>!usadoR.has(r.nro)&&norm(r.cliente)===norm(f.cliente)&&days(r.fecha,f.fecha)>=-10&&days(r.fecha,f.fecha)<=60);
   if(r)usadoR.add(r.nro);
   const c=cot(o,f.comp,f.fecha),op=(c&&c.hz_operacion)||{};
   const e=ENT[f.comp]||ENT['FA'+nroC(f.comp)];const ent=e?(typeof e==='string'?{fecha:e}:e):null;
   const pteCTRL=((CTRL&&CTRL.ptes)||[]).find(x=>x.comp===f.comp);
   /* despacho: remito > entregado (botón/chat) > Ventas sin pendiente > operación de la cotización */
   let desp=null;
   if(r&&!(pteCTRL&&CTRL&&r.fecha<CTRL.hasta))desp={fecha:r.fecha,remito:r.nro,por:'remito'};
   else if(ent)desp={fecha:ent.fecha||f.fecha,remito:ent.remito||'',por:'entregado'};
   else if(vd&&vd.hay&&!vd.pte&&!pteCTRL)desp={fecha:'',remito:'',por:'ventas'};
   else if(op.entrega==='confirmado'||op.despacho==='confirmado')desp={fecha:'',remito:op.remito||'',por:'cotizacion'};
   if(f.doc==='anticipo'&&!desp)desp={fecha:'',remito:'',por:'anticipo'};
   const parcial=!!(r&&pteCTRL&&CTRL&&r.fecha<CTRL.hasta&&!ent);
   out.push({ficha:o.id,cliente:o.empresa||f.cliente,razon:f.cliente,
    pedido:p?{numero:p.numero,fecha:p.fecha,pendiente:!!p.pendiente,muestra:/muestra/i.test(p.desc||'')}:(op.pedido?{numero:String(op.pedido),fecha:'',pendiente:false}:null),
    factura:{comp:f.comp,fecha:f.fecha,usd:f.usd,total:f.total,anticipo:f.doc==='anticipo'},
    pago:op.pago==='confirmado'?'ok':'',cot:c?c.id:'',nm:c?c.numero||'':'',
    despacho:desp,parcial:parcial?{remito:r.nro,fecha:r.fecha}:null});
  }
  /* 2) pedidos todavía sin factura */
  for(const p of pedidos){if(usadoF.has(p.numero)||!p.pendiente)continue;
   const o=ix.find(p.cliente);if(!deNico(o))continue;if(p.vend&&!propio(p.vend))continue;
   out.push({ficha:o.id,cliente:o.empresa||p.cliente,razon:p.cliente,pedido:{numero:p.numero,fecha:p.fecha,pendiente:true,muestra:/muestra/i.test(p.desc||''),neto:p.neto},factura:null,pago:'',despacho:null});
  }
  /* estado y trabas */
  for(const x of out){
   x.trabas=[];
   if(!x.factura&&x.pedido&&x.pedido.fecha){const h=habiles(x.pedido.fecha,T);if(h>DIAS_FACT)x.trabas.push(`pedido sin factura hace ${h} días hábiles`)}
   if(x.factura&&!x.despacho){const h=habiles(x.factura.fecha,T);if(h>DIAS_DESP)x.trabas.push(`facturada sin despacho hace ${h} días hábiles`)}
   x.completa=!!(x.factura&&x.despacho);
   x.fecha=(x.factura&&x.factura.fecha)||(x.pedido&&x.pedido.fecha)||'';
  }
  const sinFicha=[...new Set([...facturas.filter(f=>{const v=vendDe(null,f.comp);return v&&propio(v.vend)&&!ix.find(f.cliente)&&!EXCL.test(f.cliente)}).map(f=>f.cliente),...pedidos.filter(p=>p.pendiente&&!ix.find(p.cliente)&&!EXCL.test(p.cliente)&&propio(p.vend)).map(p=>p.cliente)])];
  out.sort((a,b)=>(b.trabas.length?1:0)-(a.trabas.length?1:0)||(a.completa?1:0)-(b.completa?1:0)||(a.fecha<b.fecha?1:-1));
  return {ops:out,anuladas:[...anul],sinFicha};
 }
 /* el remito que encontró el cruce, para la mejora 3 (Falta remito / sin entregar) */
 H.hzR69RemitoDe=function(comp){const R=H.hzR69Calc();if(!R)return null;const x=R.ops.find(o=>o.factura&&o.factura.comp===comp);
  if(!x)return null;if(x.despacho&&x.despacho.remito)return {remito:x.despacho.remito,fecha:x.despacho.fecha,entregado:x.despacho.por==='remito'};
  if(x.parcial)return {remito:x.parcial.remito,fecha:x.parcial.fecha,entregado:false};return null};

 /* ---------- box Operaciones en Pedidos ---------- */
 let pend=null;
 function paintBox(){const e=document.querySelector('#hz-r69-box [data-r69-estado]');if(!e)return;
  const c=OPS&&OPS.cargas||{};
  e.textContent=OPS?`Último cargado: pedidos pendientes al ${fmt(c.r1)} · comprobantes al ${fmt(c.comp)} · remitos al ${fmt(c.r2)}.`:'Todavía no se cargó ningún reporte de operaciones.'}
 function mount(n){
  const prev=document.getElementById('hz-r67-box')||document.getElementById('hz-r65-imp-box');
  if(!prev){if(n<300)setTimeout(()=>mount(n+1),200);return}
  if(document.getElementById('hz-r69-box'))return;
  prev.insertAdjacentHTML('afterend',`<section class="hz-r69" id="hz-r69-box"><h3>Operaciones · pedidos, comprobantes y remitos</h3>
   <p class="hz-fin-muted">Pedidos pendientes y comprobantes dos veces por semana; remitos los viernes. Podés subir los tres juntos.</p>
   <p class="hz-fin-muted" data-r69-estado></p>
   <div class="hz-fin-row"><label>Reportes (.csv) <input type="file" id="hz-r69-file" accept=".csv,.txt" multiple></label></div>
   <div id="hz-r69-res" role="status"></div></section>`);
  document.getElementById('hz-r69-file').addEventListener('change',e=>{onFiles([...e.target.files]).finally(()=>{e.target.value=''})});
  paintBox();
 }
 (function remount(){mount(0);new MutationObserver(()=>{if(!document.getElementById('hz-r69-box')&&(document.getElementById('hz-r67-box')||document.getElementById('hz-r65-imp-box')))mount(0)}).observe(document.body,{childList:true,subtree:true})})();

 function merge(base,lect,T){
  const d=JSON.parse(JSON.stringify(base||{version:'r69-v1',pedidos:{},comprobantes:[],remitos:[],cargas:{}}));d.cargas=d.cargas||{};d.pedidos=d.pedidos||{};
  const cambios=[];
  if(lect.r1){const nuevos=lect.r1,ks=new Set(Object.keys(nuevos));let n=0,s=0;
   for(const [k,p] of Object.entries(nuevos)){if(!d.pedidos[k]){n++;d.pedidos[k]={...p,pendiente:true,primero:T,ultimo:T}}else d.pedidos[k]={...d.pedidos[k],...p,pendiente:true,ultimo:T}}
   for(const [k,p] of Object.entries(d.pedidos))if(p.pendiente&&!ks.has(k)){p.pendiente=false;p.salio=T;s++}
   d.cargas.r1=T;cambios.push(`Pedidos pendientes: ${ks.size} (${n} nuevos) · ${s} salieron de pendientes`)}
  if(lect.comp){const fs=lect.comp.map(c=>c.fecha).sort(),a=fs[0],b=fs.at(-1);
   const keep=(d.comprobantes||[]).filter(c=>!(c.fecha>=a&&c.fecha<=b));const prevN=(d.comprobantes||[]).length-keep.length;
   d.comprobantes=[...keep,...lect.comp].sort((x,y)=>x.fecha<y.fecha?-1:1);d.cargas.comp=b;
   cambios.push(`Comprobantes: ${lect.comp.length} desde el 13/08 (${lect.comp.filter(c=>c.tipo==='F').length} facturas, ${lect.comp.filter(c=>c.tipo==='NC').length} NC) · reemplazan ${prevN} del ${fmt(a)} al ${fmt(b)}`)}
  if(lect.r2){const fs=lect.r2.map(c=>c.fecha).sort(),a=fs[0],b=fs.at(-1);
   const keep=(d.remitos||[]).filter(c=>!(c.fecha>=a&&c.fecha<=b));
   d.remitos=[...keep,...lect.r2].sort((x,y)=>x.fecha<y.fecha?-1:1);d.cargas.r2=b;
   cambios.push(`Remitos: ${lect.r2.length} desde el 13/08, hasta el ${fmt(b)}`)}
  d.actualizado=new Date().toISOString();
  return {d,cambios};
 }
 async function onFiles(files){
  const out=document.getElementById('hz-r69-res');pend=null;const say=h=>{out.innerHTML=h};if(!files.length)return;
  say('Leyendo…');const lect={},errs=[];
  for(const f of files){try{const rows=csv(await texto(f));const t=tipoDe(rows);
    if(t==='r1')lect.r1=leerR1(rows);else if(t==='comp')lect.comp=leerComp(rows);else if(t==='r2')lect.r2=leerR2(rows);
    else errs.push(`${escH(f.name)}: no lo reconozco (columnas: ${escH(Object.keys(rows[0]||{}).slice(0,10).join(', '))})`)}
   catch(e){errs.push(`${escH(f.name)}: ${escH(e.message||e)}`)}}
  if(!lect.r1&&!lect.comp&&!lect.r2){say(`<p class="hz-r65-err">${errs.join('<br>')||'No se leyó nada.'}</p>`);return}
  const T=T0(),m=merge(OPS,lect,T),R=H.hzR69Calc(m.d,T);pend=m.d;
  const tr=R.ops.filter(x=>x.trabas.length);
  if(JSON.stringify(m.d).length>240000){say('<p class="hz-r65-err">Los datos superan el tamaño máximo de la base. Avisale a Claude.</p>');pend=null;return}
  say(`${errs.length?`<p class="hz-r65-err">${errs.join('<br>')}</p>`:''}<ul>${m.cambios.map(c=>`<li>${escH(c)}</li>`).join('')}</ul>
   <p><b>Tus operaciones:</b> ${R.ops.length} · ${R.ops.filter(x=>!x.completa).length} en curso · ${tr.length} trabadas · ${R.anuladas.length} facturas anuladas con NC no cuentan</p>
   ${tr.length?`<h4>Trabadas</h4><ul>${tr.slice(0,15).map(x=>`<li>${escH(x.cliente)} · ${x.factura?escH(x.factura.comp):escH(x.pedido.numero)} · ${escH(x.trabas.join(' · '))}</li>`).join('')}</ul>`:''}
   ${R.sinFicha.length?`<h4>Comprobantes o pedidos de clientes sin ficha (${R.sinFicha.length})</h4><ul>${R.sinFicha.slice(0,20).map(c=>`<li>${escH(c)}</li>`).join('')}${R.sinFicha.length>20?`<li>y ${R.sinFicha.length-20} más</li>`:''}</ul>`:''}
   <div class="hz-fin-row"><button type="button" id="hz-r69-save">Guardar</button><button type="button" id="hz-r69-cancel">Cancelar</button></div>`);
  document.getElementById('hz-r69-cancel').onclick=()=>{pend=null;say('Cancelado: no se guardó nada.')};
  document.getElementById('hz-r69-save').onclick=save;
 }
 async function save(){const out=document.getElementById('hz-r69-res'),b=document.getElementById('hz-r69-save');if(!pend||!st.db)return;b.disabled=true;b.textContent='Guardando…';
  try{await st.db.collection('config').doc('operaciones').set(pend);out.innerHTML='<p class="hz-r65-ok">Listo: operaciones actualizadas.</p>';pend=null;try{render()}catch(_){}}
  catch(e){b.disabled=false;b.textContent='Guardar';out.insertAdjacentHTML('beforeend','<p class="hz-r65-err">No se guardó. Probá de nuevo.</p>')}}

 /* ---------- Seguimiento: Operaciones en curso ----------
    R7.0 · 06/11 (Nicolás: "que los chips sean clickeables", "que sea una consecución de cosas, no datos tirados").
    Cadena pedido → factura → pago → despacho: se muestra lo hecho y el próximo paso; lo que viene después no aparece.
    Cada chip se toca: pedido y factura (de Finnegans) se ven; si faltan se cargan a mano; pago y despacho se confirman y se corrigen.
    Dónde se guarda: con cotización → su hz_operacion (lo mismo que usa la posventa de la ficha);
    sin cotización → config/operacionesManual[clave]; entrega de una factura real → config/ventasEntregas[comp] (como el botón Entregado de R6.8).
    Toda acción deja su línea en el historial de la ficha. Corregir no borra historial: agrega la línea de corrección. */
 let open=false,todas=false,LAST=[];
 const step=(ok,txt,late,act)=>`<button type="button" class="hz-r69-st hz-r70-chip${ok?' ok':late?' late':''}${act?' next':''}" data-r70-step="${act||''}">${ok?'✓ ':''}${escH(txt)}</button>`;
 const usd=n=>Number(n||0).toLocaleString('es-AR',{minimumFractionDigits:2,maximumFractionDigits:2});
 const cotOf=x=>x&&x.cot?((typeof st!=='undefined'&&st.cots)||[]).find(c=>c.id===x.cot)||null:null;
 const fichaOf=x=>x?(ops().find(o=>o.id===x.ficha)||null):null;
 const keysOf=x=>[x.pedido&&x.pedido.numero?'P:'+x.pedido.numero:null,x.factura&&x.factura.comp&&!x.factura.manual?'F:'+x.factura.comp:null].filter(Boolean);
 const manOf=x=>{const m={};for(const k of keysOf(x)){const v=MAN&&MAN[k];if(v)Object.assign(m,v)}return m};
 const keyOf=x=>keysOf(x).slice(-1)[0]||'';
 /* operación + lo cargado a mano + lo de la cotización: lo que se muestra */
 function view(x){
  const y={...x,trabas:[]},m=manOf(x),c=cotOf(x),op=(c&&c.hz_operacion)||{};
  if(!y.pedido&&m.pedido)y.pedido={numero:m.pedido.numero,fecha:m.pedido.fecha||'',manual:true};
  if(!y.factura&&m.factura)y.factura={comp:m.factura.comp,fecha:m.factura.fecha,total:m.factura.total||0,usd:0,manual:true};
  if(c){y.pago=op.pago==='confirmado'?'ok':'';y.pagoFecha=y.pago?op.pagoFecha||(op.pagoAt?String(op.pagoAt).slice(0,10):''):''}
  else if(m.pago&&m.pago.estado==='ok'){y.pago='ok';y.pagoFecha=m.pago.fecha||''}
  if(!y.despacho&&m.entrega)y.despacho={fecha:m.entrega.fecha||'',remito:m.entrega.remito||'',por:'manual'};
  if(!y.despacho){
   if(c&&op.despacho==='pendiente')y.despPedido={transporte:op.despachoTransporte||((fichaOf(x)||{}).transporte||'').split(' (')[0],fecha:op.despachoPedidoFecha||(op.despachoPedidoAt?String(op.despachoPedidoAt).slice(0,10):'')};
   else if(!c&&m.despacho&&m.despacho.estado==='pedido')y.despPedido={transporte:m.despacho.transporte||'',fecha:m.despacho.fecha||''}}
  const T=T0();
  if(!y.factura&&y.pedido&&y.pedido.fecha){const h=habiles(y.pedido.fecha,T);if(h>DIAS_FACT)y.trabas.push(`pedido sin factura hace ${h} días hábiles`)}
  if(y.factura&&!y.despacho&&y.factura.fecha){const h=habiles(y.factura.fecha,T);if(h>DIAS_DESP)y.trabas.push(`facturada sin entregar hace ${h} días hábiles`)}
  y.completa=!!(y.factura&&y.despacho);
  return y}
 function rowHTML(y,i){
  const p=y.pedido,f=y.factura,d=y.despacho,late=y.trabas.length>0,ch=[];
  /* 1 pedido: siempre (si falta y ya hay factura, es solo informativo) */
  ch.push(p?step(true,`Pedido ${nroC(p.numero)?'P-'+nroC(p.numero):p.numero}${p.fecha?' · '+fmt(p.fecha).slice(0,5):''}${p.manual?' (a mano)':''}`,false,'pedido'):step(false,'Pedido —',false,'pedido'));
  /* 2 factura */
  ch.push(f?step(true,`Factura ${nroC(f.comp)||f.comp}${f.fecha?' · '+fmt(f.fecha).slice(0,5):''}${f.manual?' (a mano)':''}`,false,'factura'):step(false,'Sin factura · cargar',late,'factura'));
  /* 3 pago: aparece cuando hay factura (o si ya está confirmado) */
  if(f||y.pago==='ok')ch.push(y.pago==='ok'?step(true,`Pago${y.pagoFecha?' · '+fmt(y.pagoFecha).slice(0,5):''}`,false,'pago'):step(false,'Confirmar pago',false,'pago'));
  /* 4 despacho: aparece con el pago confirmado (o si ya se entregó) */
  if(d)ch.push(step(true,d.remito?`Remito ${d.remito}${d.fecha?' · '+fmt(d.fecha).slice(0,5):''}`:d.por==='anticipo'?'Anticipo':`Entregado${d.fecha?' · '+fmt(d.fecha).slice(0,5):''}`,false,'despacho'));
  else if(y.pago==='ok')ch.push(y.parcial?step(false,`Parcial · remito ${y.parcial.remito}`,late,'despacho'):y.despPedido?step(false,`Despacho pedido${y.despPedido.transporte?' · '+y.despPedido.transporte:''} · confirmar entrega`,late,'despacho'):step(false,'Pedir despacho',late,'despacho'));
  return `<div class="hz-r69-r${late?' trabada':''}" data-r70-i="${i}"><div class="c"><b>${escH(y.cliente)}</b>${p&&p.muestra?' · muestra':''}${f&&f.total?` · USD ${usd(f.total)} con IVA`:''}${y.nm?' · '+escH(y.nm):''}<small>${late?escH(y.trabas.join(' · ')):y.completa?'completa':'en curso'}</small></div>
   <div class="hz-r69-steps">${ch.join('')}</div><button type="button" data-r67-open="${escH(y.ficha)}">Ficha</button></div>`}
 function html(){const R=H.hzR69Calc();if(!R)return '';
  const all=R.ops.map(view),cur=all.filter(x=>!x.completa),tr=cur.filter(x=>x.trabas.length);
  const T=T0(),lim=addDays(T,-30),comp=all.filter(x=>x.completa&&x.fecha>=lim);
  if(!cur.length&&!comp.length)return '';
  const list=todas?[...cur,...comp]:cur;LAST=list;
  return `<details class="hz-r69-ops" id="hz-r69-ops"${open?' open':''}><summary><b class="n">${cur.length}</b> ${cur.length===1?'operación':'operaciones'} en curso${tr.length?` · <b class="t">${tr.length}</b> ${tr.length===1?'trabada':'trabadas'}`:''}<span class="hz-fin-muted hz-r69-flow">pedido → factura → pago → despacho · tocá cada paso</span></summary>
   <div class="hz-r69-rows">${list.map(rowHTML).join('')||'<p class="hz-fin-muted">Nada en curso.</p>'}</div>
   ${comp.length?`<button type="button" class="hz-r69-more" data-r69-todas>${todas?'Ocultar completas':`Ver también las completas de los últimos 30 días (${comp.length})`}</button>`:''}</details>`}
 function refresh(){const main=document.querySelector('.hz-seg');if(!main)return;
  if(document.activeElement&&document.activeElement.matches&&document.activeElement.matches('.hz-r68-rem'))return;
  if(document.getElementById('hz-r70-modal'))return;
  const h=html(),old=document.getElementById('hz-r69-ops');
  if(old){if(h)old.outerHTML=h;else old.remove()}else if(h){const tg=main.querySelector('.hz-seg-tabs');(tg||main.firstElementChild).insertAdjacentHTML(tg?'beforebegin':'afterend',h)}
  try{H.hzR67&&H.hzR67.refreshAlert()}catch(_){}}

 /* ---------- escrituras ---------- */
 const nowISO=()=>new Date().toISOString();
 const say=t=>{try{typeof toast==='function'?toast(t):console.log(t)}catch(_){}};
 async function logFicha(x,txt,extra){const o=fichaOf(x);if(!o||!st.col)return;
  const u={historial:withLog(o.historial,txt),actualizado:nowISO(),...(extra||{})};await st.col.doc(o.id).update(u);Object.assign(o,u)}
 async function setMan(x,patch){const k=keyOf(x);if(!k)throw new Error('sin clave');
  const prev=(MAN&&MAN[k])||{},v={...prev,...patch,at:nowISO()};
  for(const [kk,vv] of Object.entries(patch))if(vv===null)delete v[kk];
  await st.db.collection('config').doc('operacionesManual').set({...(MAN||{}),[k]:v});MAN={...(MAN||{}),[k]:v}}
 async function setOp(c,patch){const op={...(c.hz_operacion||{})};
  for(const [k,v] of Object.entries(patch)){if(v===null)delete op[k];else op[k]=v}
  const u={hz_operacion:op,actualizado:nowISO()};await st.qcol.doc(c.id).update(u);Object.assign(c,u)}
 const numOf=x=>x.nm||(x.factura?'factura '+(nroC(x.factura.comp)||x.factura.comp):x.pedido?'pedido '+x.pedido.numero:'operación');

 async function guardarPedido(x,numero,fecha){
  if(x.pedido&&!x.pedido.manual)return;
  if(!numero){await setMan(x,{pedido:null});await logFicha(x,`Corrección (Seguimiento): se borró el pedido cargado a mano de la ${numOf(x)}`);return}
  await setMan(x,{pedido:{numero,fecha}});await logFicha(x,`Pedido cargado a mano (Seguimiento): ${numero}${fecha?' del '+ddmm(fecha):''} · ${numOf(x)}`)}
 async function guardarFactura(x,comp,fecha,total){
  if(x.factura&&!x.factura.manual)return;
  if(!comp){await setMan(x,{factura:null});await logFicha(x,`Corrección (Seguimiento): se borró la factura cargada a mano de la ${numOf(x)}`);return}
  await setMan(x,{factura:{comp,fecha,total}});await logFicha(x,`Factura cargada a mano (Seguimiento): ${comp} del ${ddmm(fecha)}${total?' · USD '+usd(total)+' con IVA':''} · ${numOf(x)} · se reemplaza sola cuando llegue el reporte de Finnegans`)}
 async function guardarPago(x,fecha){const c=cotOf(x),n=numOf(x),fc=x.factura&&x.factura.comp;
  if(c){await setOp(c,{pedidoConfirmado:true,pago:'confirmado',pagoAt:nowISO(),pagoFecha:fecha,...((c.hz_operacion||{}).factura||!fc?{}:{factura:fc})});
   if(!c.fechaGanada&&x.factura&&x.factura.fecha){try{await st.qcol.doc(c.id).update({fechaGanada:x.factura.fecha});c.fechaGanada=x.factura.fecha}catch(_){}}}
  else await setMan(x,{pago:{estado:'ok',fecha}});
  await logFicha(x,`Pago confirmado · ${n}${fc?' · factura '+fc:''} · acreditado el ${ddmm(fecha)} (Seguimiento)`);
  try{const o=fichaOf(x);if(o&&typeof hzPvPaso==='function'&&!x.despacho)await hzPvPaso(o,c||{numero:n},`Pedir despacho ${n}`,T0())}catch(_){}}
 async function corregirPago(x,fecha){const c=cotOf(x),n=numOf(x);
  if(fecha){if(c)await setOp(c,{pagoFecha:fecha});else await setMan(x,{pago:{estado:'ok',fecha}});
   await logFicha(x,`Corrección (Seguimiento): fecha de pago de la ${n} → ${ddmm(fecha)}`);return}
  if(c)await setOp(c,{pago:'',pagoAt:null,pagoFecha:null});else await setMan(x,{pago:null});
  await logFicha(x,`Corrección (Seguimiento): pago de la ${n} desmarcado (estaba confirmado por error)`)}
 async function pedirDespacho(x,transporte,fecha){const c=cotOf(x),n=numOf(x);
  if(c)await setOp(c,{despacho:'pendiente',despachoPedidoAt:nowISO(),despachoPedidoFecha:fecha,despachoTransporte:transporte||''});
  else await setMan(x,{despacho:{estado:'pedido',transporte,fecha}});
  await logFicha(x,`Despacho pedido · ${n}${transporte?' · '+transporte:''} · ${ddmm(fecha)} (Seguimiento)`);
  try{const o=fichaOf(x);if(o&&typeof hzPvPaso==='function')await hzPvPaso(o,c||{numero:n},`Confirmar entrega ${n}${transporte?' · '+transporte:''}`,addDays(T0(),3))}catch(_){}}
 async function cancelarDespacho(x){const c=cotOf(x),n=numOf(x);
  if(c)await setOp(c,{despacho:'',despachoPedidoAt:null,despachoPedidoFecha:null,despachoTransporte:null});else await setMan(x,{despacho:null});
  await logFicha(x,`Corrección (Seguimiento): despacho de la ${n} vuelve a "sin pedir"`)}
 async function confirmarEntrega(x,fecha,remito){const c=cotOf(x),n=numOf(x),f=x.factura;
  if(f&&!f.manual)await st.db.collection('config').doc('ventasEntregas').set({...ENT,[f.comp]:{fecha,remito:remito||'',por:'seguimiento'}});
  else await setMan(x,{entrega:{fecha,remito:remito||''}});
  const ctrl=addDays(T0(),7);
  if(c)await setOp(c,{despacho:'confirmado',despachoAt:(c.hz_operacion||{}).despachoAt||nowISO(),entrega:'confirmado',entregaAt:nowISO(),controlFecha:ctrl});
  const o=fichaOf(x),t=T0(),pend=o&&o.proximaFecha&&o.proximaFecha>=t&&!(typeof cumplida==='function'&&cumplida(o));
  await logFicha(x,`Entregado · ${n}${remito?' · remito '+remito:''} · ${ddmm(fecha)} · control el ${ddmm(ctrl)} (Seguimiento)`,
   (!pend||(o&&o.proximaFecha>ctrl))?{proximaAccion:`Control post entrega ${n}: ¿instalaron? ¿funcionó?`,proximaFecha:ctrl}:{})}
 async function deshacerEntrega(x){const c=cotOf(x),n=numOf(x),f=x.factura;
  if(f&&!f.manual&&ENT[f.comp]){const e={...ENT};delete e[f.comp];await st.db.collection('config').doc('ventasEntregas').set(e)}
  else await setMan(x,{entrega:null});
  if(c)await setOp(c,{entrega:'',entregaAt:null,despacho:'pendiente'});
  await logFicha(x,`Corrección (Seguimiento): la ${n} vuelve a "despacho pedido, sin entregar"`)}

 /* ---------- ventana de cada paso ---------- */
 function modal(x,paso){
  const T=T0(),p=x.pedido,f=x.factura,d=x.despacho,c=cotOf(x);
  const sh=document.createElement('div');sh.className='hz-result-overlay';sh.id='hz-r70-modal';
  const fld=(id,lab,val,type)=>`<label>${lab}<input id="${id}" ${type?`type="${type}"`:''} value="${escH(val||'')}"${type==='date'?` max="${T}"`:''}></label>`;
  const btn=(a,t,cls)=>`<button type="button" class="btn${cls?' '+cls:''}" data-r70-do="${a}">${t}</button>`;
  let tit='',body='',acts='';
  if(paso==='pedido'){tit='Pedido';
   if(p&&!p.manual){body=`<p>Pedido <b>${escH(p.numero)}</b>${p.fecha?' del '+fmt(p.fecha):''}. Viene del reporte de Finnegans: no se edita acá.</p>`}
   else{body=`<p class="hint">${p?'Cargado a mano. Corregilo o borralo.':'No llegó en los reportes de Finnegans. Si lo tenés, cargalo a mano (es opcional: hay ventas sin pedido).'}</p>${fld('r70n','N° de pedido',p?p.numero:'')}${fld('r70f','Fecha',p?p.fecha:'','date')}`;
    acts=(p?btn('pedido-borrar','Borrar','danger'):'')+btn('pedido-ok','Guardar','primary')}}
  else if(paso==='factura'){tit='Factura';
   if(f&&!f.manual){body=`<p>Factura <b>${escH(f.comp)}</b> del ${fmt(f.fecha)}${f.total?' · USD '+usd(f.total)+' con IVA':''}. Viene del reporte de comprobantes de Finnegans: no se edita acá.</p>`}
   else{body=`<p class="hint">${f?'Cargada a mano. Cuando llegue el reporte de Finnegans, manda la de Finnegans.':'Todavía no está en los comprobantes de Finnegans. Si ya te la pasaron, cargala para seguir con el pago.'}</p>${fld('r70n','N° de factura',f?f.comp:'')}${fld('r70f','Fecha',f?f.fecha:T,'date')}${fld('r70t','Total USD con IVA (opcional)',f&&f.total?String(f.total):'')}`;
    acts=(f?btn('factura-borrar','Borrar','danger'):'')+btn('factura-ok','Guardar','primary')}}
  else if(paso==='pago'){tit='Pago';
   if(x.pago==='ok'){body=`<p>Pago confirmado${x.pagoFecha?' el '+fmt(x.pagoFecha):''}${c?' (en la '+escH(c.numero||'cotización')+')':''}.</p><p class="hint">Corregir: cambiá la fecha o desmarcalo si se cargó por error. Queda la línea en el historial.</p>${fld('r70f','Fecha de acreditación',x.pagoFecha||T,'date')}`;
    acts=btn('pago-deshacer','Desmarcar pago','danger')+btn('pago-fecha','Guardar fecha','primary')}
   else{body=`<p>${f?'Factura '+escH(f.comp)+(f.total?' · USD '+usd(f.total)+' con IVA':''):''}</p>${fld('r70f','Fecha de acreditación',T,'date')}`;acts=btn('pago-ok','Confirmar pago','primary')}}
  else if(paso==='despacho'){tit='Despacho';const o=fichaOf(x);
   if(d){const mano=d.por==='manual'||d.por==='entregado';
    body=`<p>${d.remito?'Remito <b>'+escH(d.remito)+'</b>':'Entregado'}${d.fecha?' el '+fmt(d.fecha):''}. ${d.por==='remito'?'Sale del reporte de remitos de Finnegans: no se edita acá.':d.por==='ventas'?'Sale del Ventas (sin pendiente): no se edita acá.':d.por==='cotizacion'?'Marcado en la cotización.':'Marcado a mano.'}</p>`;
    acts=mano?btn('entrega-deshacer','Deshacer entrega','danger'):''}
   else if(x.despPedido){body=`<p>Despacho pedido${x.despPedido.fecha?' el '+fmt(x.despPedido.fecha):''}${x.despPedido.transporte?' · '+escH(x.despPedido.transporte):''}.</p>${fld('r70f','Fecha de entrega',T,'date')}${fld('r70n','N° de remito (opcional)','')}`;
    acts=btn('despacho-cancelar','Volver a "sin pedir"','danger')+btn('entrega-ok','Confirmar entrega','primary')}
   else{body=`${fld('r70n','Transporte / sucursal',(o&&o.transporte)||'')}${fld('r70f','Fecha del pedido de despacho',T,'date')}`;acts=btn('despacho-ok','Pedir despacho','primary')}}
  sh.innerHTML=`<section class="hz-result-modal" role="dialog" aria-modal="true"><div class="hz-result-head"><div><small>SEGUIMIENTO · ${tit.toUpperCase()}</small><h3>${escH(x.cliente)}${x.nm?' · '+escH(x.nm):''}</h3></div><button type="button" class="btn mini" data-r70-close aria-label="Cerrar">×</button></div>${body}${acts?`<div class="hz-result-actions">${acts}</div>`:''}</section>`;
  document.body.appendChild(sh);
  const v=id=>{const e=sh.querySelector('#'+id);return e?e.value.trim():''};
  const fechaOk=s=>/^\d{4}-\d{2}-\d{2}$/.test(s)&&s<=T;
  sh.addEventListener('click',async e=>{
   if(e.target===sh||e.target.closest('[data-r70-close]')){sh.remove();refresh();return}
   const b=e.target.closest('[data-r70-do]');if(!b||b.disabled)return;const a=b.dataset.r70Do;
   const need=['pedido-ok','factura-ok','pago-ok','pago-fecha','despacho-ok','entrega-ok'].includes(a);
   if(need&&!fechaOk(v('r70f'))&&!(a==='pedido-ok'&&!v('r70f'))){say('Indicá una fecha válida (hasta hoy)');return}
   if(a==='factura-ok'&&!v('r70n')){say('Falta el número de factura');return}
   if(a==='pedido-ok'&&!v('r70n')){say('Falta el número de pedido');return}
   if(/deshacer|borrar|cancelar/.test(a)&&!b.dataset.sure){b.dataset.sure='1';b.dataset.txt=b.textContent;b.textContent='Tocá de nuevo para confirmar';setTimeout(()=>{if(b.isConnected&&b.dataset.sure){delete b.dataset.sure;b.textContent=b.dataset.txt}},4000);return}
   sh.querySelectorAll('button').forEach(z=>z.disabled=true);b.textContent='Guardando…';
   try{
    if(a==='pedido-ok')await guardarPedido(x,v('r70n'),v('r70f'));
    else if(a==='pedido-borrar')await guardarPedido(x,'','');
    else if(a==='factura-ok')await guardarFactura(x,v('r70n'),v('r70f'),Number(String(v('r70t')).replace(/\./g,'').replace(',','.'))||0);
    else if(a==='factura-borrar')await guardarFactura(x,'','',0);
    else if(a==='pago-ok')await guardarPago(x,v('r70f'));
    else if(a==='pago-fecha')await corregirPago(x,v('r70f'));
    else if(a==='pago-deshacer')await corregirPago(x,'');
    else if(a==='despacho-ok')await pedirDespacho(x,v('r70n'),v('r70f'));
    else if(a==='despacho-cancelar')await cancelarDespacho(x);
    else if(a==='entrega-ok')await confirmarEntrega(x,v('r70f'),v('r70n'));
    else if(a==='entrega-deshacer')await deshacerEntrega(x);
    sh.remove();say('Guardado · quedó en el historial de la ficha');
    try{typeof render==='function'&&render()}catch(_){}refresh();
   }catch(err){console.warn('[R7.0]',err);sh.querySelectorAll('button').forEach(z=>z.disabled=false);b.textContent='No se guardó · reintentar'}
  });
 }
 document.addEventListener('toggle',e=>{if(e.target&&e.target.id==='hz-r69-ops')open=e.target.open},true);
 document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-r69-todas]');if(!b)return;e.preventDefault();todas=!todas;open=true;refresh()});
 document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-r70-step]');if(!b||!b.dataset.r70Step)return;
  const r=b.closest('[data-r70-i]');const x=r&&LAST[+r.dataset.r70I];if(!x)return;e.preventDefault();e.stopPropagation();
  if(!st.db||!st.col){say('Sin conexión con la base');return}modal(x,b.dataset.r70Step)},true);
 function hookSeg(n){if(typeof renderSeguimientoV2!=='function'||!renderSeguimientoV2.__r68){if(n<300)setTimeout(()=>hookSeg(n+1),200);return}
  if(renderSeguimientoV2.__r69)return;const r0=renderSeguimientoV2;
  const f=function(){const r=r0.apply(this,arguments);try{refresh()}catch(err){console.warn('[R6.9]',err)}return r};
  for(const k of Object.keys(r0))f[k]=r0[k];f.__r69=true;renderSeguimientoV2=f;refresh()}
 hookSeg(0);
 (function watch(n){if(typeof st==='undefined'||!st.col||!st.qcol){if(n<300)setTimeout(()=>watch(n+1),300);return}
  try{st.qcol.onSnapshot(()=>setTimeout(refresh,0),()=>{})}catch(_){}})(0);
 H.hzR69={csv,tipoDe,leerR1,leerComp,leerR2,merge,refresh,get data(){return OPS}};
})();
