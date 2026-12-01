/* Motor de Seguimiento · bloque <script id="hz-r73-buscador"> del CRM 5SPm · líneas 10022-10106 de la página versión 1796157871-9daf · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* R7.3 · 19/11 (Nicolás, «Armalo»; ajuste del mismo día). Buscador de fichas en Seguimiento:
   - Seguimiento: la barra de búsqueda va abajo del título y, con texto, muestra «Fichas que coinciden» con TODAS las fichas
     no archivadas (empresa, contacto, mail, teléfono, zona, CUIT, notas, contactos y CUIT adicionales; sin acentos) además de filtrar las listas.
   - Pipeline: sin barra de búsqueda (Nicolás 19/11: «sacala de pipeline»).
   - El resto de las pestañas (Cotizaciones, Homologación, ZTT) siguen con la barra de arriba como antes.
   No cambia listas, ranking ni Sales Engine. Tocar una fila abre la ficha (mismo data-id de siempre). */
(function(){
 'use strict';
 const norm=s=>String(s??'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
 const dig=s=>String(s??'').replace(/\D/g,'');
 const css=document.createElement('style');css.id='hz-r73-css';
 css.textContent='.hz-r73-bar{margin:12px 0 12px;width:100%}'
 +'#main .hz-r73-bar input.search{display:block;width:100%;max-width:none;min-width:0;box-sizing:border-box;min-height:46px!important;margin:0;padding:10px 14px!important;border-radius:12px!important;border:1px solid color-mix(in srgb,var(--accent) 40%,transparent)!important;background:color-mix(in srgb,var(--accent) 8%,var(--panel))!important;color:var(--ink)!important;font-family:inherit;font-size:14px!important;font-weight:700!important;box-shadow:none}'
 +'#main .hz-r73-bar input.search::placeholder{color:var(--muted);font-weight:700;opacity:1}'
 +'#main .hz-r73-bar input.search:focus{outline:none;box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent)!important}'
 +'.hz-r73{margin:10px 0 4px;border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:10px 14px}'
 +'.hz-r73 h3{margin:0 0 8px;font-size:13px;font-weight:800;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.hz-r73 h3 span{color:var(--muted);font-weight:600}'
 +'.hz-r73 ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;max-height:360px;overflow:auto}'
 +'.hz-r73 li button{width:100%;text-align:left;border:1px solid var(--line);background:var(--bg);border-radius:10px;padding:8px 10px;display:flex;justify-content:space-between;gap:10px;align-items:baseline;color:var(--ink);cursor:pointer;font:inherit}'
 +'.hz-r73 li button:hover{border-color:var(--accent)}.hz-r73 li b{font-weight:800}.hz-r73 small{display:block;color:var(--muted);font-size:12px;margin-top:2px;overflow-wrap:anywhere}'
 +'.hz-r73 .hz-r73-st{font-size:11.5px;color:var(--muted);white-space:nowrap;text-align:right}.hz-r73 .hz-r73-st.sin{color:var(--warn);font-weight:700}'
 +'.hz-r73 p{margin:0;font-size:12.5px;color:var(--muted)}'
 /* Nicolás 19/11: «sacá el chip de WhatsApp, no funciona por ahora, queda en stand by» = el desplegable «Estados Wsp» (no los links wa.me). Se oculta, no se borra: para volver, sacar esta línea. */
 +'#hz-est-popover{display:none!important}';
 document.head.appendChild(css);
 function texto(o){
  const ca=(o.contactosAdicionales||[]).map(c=>[c.nombre,c.mail,c.celular,c.cargo].join(' ')).join(' ');
  const cu=(o.cuitsAdicionales||[]).map(c=>[c.cuit,c.nombre].join(' ')).join(' ');
  return norm([o.empresa,o.contacto,o.email,o.telefono,o.zona,o.cuit,o.notas,ca,cu].join(' '));
 }
 function digitos(o){
  return [o.cuit,o.telefono,...(o.contactosAdicionales||[]).map(c=>c.celular),...(o.cuitsAdicionales||[]).map(c=>c.cuit)].map(dig).filter(Boolean);
 }
 function matches(q){
  const nq=norm(q).trim(); if(nq.length<2)return [];
  const dq=dig(q);
  return (st.ops||[]).filter(o=>texto(o).includes(nq)||(dq.length>=6&&digitos(o).some(d=>d.includes(dq))))
   .sort((a,b)=>String(a.empresa||'').localeCompare(String(b.empresa||''),'es'));
 }
 function fila(o){
  const sub=[o.contacto,o.zona,stageName(o.etapa)].filter(Boolean).map(esc).join(' · ');
  const pf=o.proximaFecha?('Próximo paso '+esc(String(o.proximaFecha).slice(8,10)+'/'+String(o.proximaFecha).slice(5,7))):'Sin próximo paso';
  return '<li><button type="button" data-id="'+esc(o.id)+'"><span><b>'+esc(o.empresa||'Sin nombre')+'</b><small>'+sub+'</small></span><span class="hz-r73-st'+(o.proximaFecha?'':' sin')+'">'+pf+'</span></button></li>';
 }
 let foco=null; /* posición del cursor mientras se escribe en la barra de Seguimiento */
 function paint(){
  try{
   const main=document.getElementById('main'), top=document.getElementById('q'); if(!main||!top)return;
   const enSeg=st.view==='seguimientos', enPipe=st.view==='pipeline';
   top.hidden=enSeg||enPipe;
   if(enPipe&&String(st.q||'')){st.q='';top.value='';foco=null;render();return}
   if(!enSeg){main.querySelectorAll('.hz-r73-bar,.hz-r73').forEach(n=>n.remove());if(top.value!==String(st.q||''))top.value=String(st.q||'');return}
   main.querySelectorAll('.hz-r73-bar,.hz-r73').forEach(n=>n.remove());
   const head=main.querySelector('.hz-seg-compact'); if(!head)return;
   const bar=document.createElement('div'); bar.className='hz-r73-bar';
   bar.innerHTML='<input class="search" id="hz-r73-q" type="search" placeholder="Buscar empresa, contacto, teléfono, CUIT…" aria-label="Buscar fichas" autocomplete="off">';
   const inp=bar.querySelector('input'); inp.value=String(st.q||'');
   inp.addEventListener('input',e=>{foco={start:e.target.selectionStart,end:e.target.selectionEnd};st.q=e.target.value;top.value=st.q;render()});
   inp.addEventListener('blur',()=>{setTimeout(()=>{if(document.activeElement!==document.getElementById('hz-r73-q'))foco=null},0)});
   head.after(bar);
   /* Misma pinta que las barras de abajo (facturas sin entregar, remitos): se copia el estilo calculado de la primera que haya */
   /* Nicolás 19/11: igual a la barra «operaciones en curso» (.hz-r69-ops) en tamaño, color y letra */
   try{const ref=main.querySelector('.hz-r69-ops');if(ref){const cs=getComputedStyle(ref),s=ref.querySelector(':scope>summary'),ss=s?getComputedStyle(s):cs,P=(k,v)=>inp.style.setProperty(k,v,'important');
    P('background-color',cs.backgroundColor);P('border-color',cs.borderTopColor);P('border-width',cs.borderTopWidth);P('border-style','solid');
    P('border-radius',cs.borderTopLeftRadius);P('color',cs.color);P('font-weight',ss.fontWeight);P('font-size',ss.fontSize);P('font-family',ss.fontFamily);
    P('padding-left',cs.paddingLeft);P('padding-right',cs.paddingRight);const h=ref.open?0:ref.offsetHeight;if(h>30&&h<80)P('min-height',h+'px')}}catch(_){}
   const q=String(st.q||'').trim();
   if(q&&st.loaded){
    const l=matches(q);
    const sec=document.createElement('section'); sec.className='hz-r73'; sec.setAttribute('aria-label','Fichas que coinciden');
    sec.innerHTML='<h3>Fichas que coinciden <span>'+l.length+'</span></h3>'+(l.length?'<ul>'+l.slice(0,50).map(fila).join('')+'</ul>'+(l.length>50?'<p>Se muestran 50 de '+l.length+'. Escribí algo más específico.</p>':''):'<p>Ninguna ficha activa coincide con «'+esc(q)+'».</p>');
    bar.after(sec);
   }
   if(foco){inp.focus();try{inp.setSelectionRange(foco.start,foco.end)}catch(_){}}
  }catch(e){console.error('[hz-r73]',e)}
 }
 const _render=render; render=function(){const r=_render.apply(this,arguments);paint();return r};
 if(typeof renderSeguimientoV2==='function'){const _s=renderSeguimientoV2;const f=function(){const r=_s.apply(this,arguments);setTimeout(paint,0);return r};for(const k of Object.keys(_s))f[k]=_s[k];f.__r73=true;renderSeguimientoV2=f}
 const mo=new MutationObserver(()=>{const m=document.getElementById('main');if(m&&st.view==='seguimientos'&&!m.querySelector('#hz-r73-q')&&m.querySelector('.hz-seg-compact'))paint()});
 mo.observe(document.getElementById('main'),{childList:true,subtree:true});
 window.hzR73={version:'R7.3b',matches,paint};
 paint();
})();
