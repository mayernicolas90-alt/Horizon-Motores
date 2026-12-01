/* Motor de Seguimiento · bloque <script id="hz-seguimiento-v2"> del CRM 5SPm · líneas 1482-1642 de la página versión 1796158236-1e40 · extraído tal cual por crm/seguimiento/extraer.py (no editar acá: el que corre es el de la página) */

/* Motor de Seguimiento V2: acciones independientes, sin fechas ficticias. */
let hzSegTab='vencidos';let hzSegGroupClient=false;let hzSegBaseType='todos';
/* Operación seguida: pedido confirmado o algún hito cargado (las ganadas viejas sin seguimiento no entran). */
const hzPvTracked=q=>{const op=q.hz_operacion||{};return !!(op.pedidoConfirmado||op.pago||op.despacho||op.entrega)};
function hzPvActive(o){const lc=lastContact(o);return (st.cots||[]).some(q=>q.oportunidadId===o.id&&!q.archivada&&typeof hzWon==='function'&&hzWon(q)&&hzPvTracked(q)&&((q.hz_operacion||{}).entrega!=='confirmado'||((q.hz_operacion||{}).controlFecha&&!(lc&&lc>=(q.hz_operacion||{}).controlFecha))))}
const hzSegActive=o=>o.noProspectar!=='si'&&o.etapa!=='perdido'&&(OPEN.has(o.etapa)||hzPvActive(o)||(typeof hzDue==='function'&&hzDue(o))||(o.etapa==='ganado'&&((typeof hzHasRepurchase==='function'&&hzHasRepurchase(o))||(typeof hz3Recurring==='function'&&hz3Recurring(o).some(r=>r.days<=21&&r.days>=-45)))));
const hzSegDate=x=>/^\d{4}-\d{2}-\d{2}$/.test(String(x||''))?String(x):'';
/* Vencimiento consultivo (motor V190.5 auditado): una cotización vencida no está perdida.
   Al vencer pide clasificar el estado; ya clasificada, vuelve en la fecha de revisión (o en un plazo por defecto). */
const HZ_VTO_DIAS={sin_respuesta:2,sin_fondos:7,espera_aprobacion:7,evaluando:3,seguimiento:3,espera_decision:3,negociar:3,renovar:3,postergada:21};
const HZ_VTO_LBL={sin_respuesta:'Sin respuesta',sin_fondos:'Sin fondos',espera_aprobacion:'Espera de aprobación',evaluando:'Analizando',seguimiento:'Analizando',espera_decision:'Espera de decisión',negociar:'Revisando condiciones',renovar:'Renovar precio',postergada:'Postergada'};
function hzVtoClass(q){
 const e=String(q?.estado||'').toLowerCase(),r=String(q?.hz_resultado?.estado||'').toLowerCase();
 if(['sin_fondos','postergada','espera_aprobacion','espera_decision'].includes(e))return e;
 if(HZ_VTO_DIAS[r])return r;
 return '';
}
function hzVtoReview(q,o,cls){
 const d=hzSegDate(q?.revisionFecha)||hzSegDate(q?.hz_resultado?.fechaSeguimiento)||(o&&!cumplida(o)?hzSegDate(o.proximaFecha):'');
 if(d)return d;
 const base=String(q?.hz_resultado?.actualizado||q?.actualizado||q?.vence||'').slice(0,10);
 return /^\d{4}-\d{2}-\d{2}$/.test(base)?addDays(base,HZ_VTO_DIAS[cls]||3):today();
}
function hzAccountDevelopment(o){
 // Motor distinto del de cierre: calidad de cuenta y valor de la siguiente gestión.
 let s=10;const f=hzFundingStatus(o);
 if(o.usaFH==='si')s+=12;else if(o.usaFH==='no')s+=7;
 if(o.clienteHorizon==='si')s+=14;else if(o.clienteHorizon==='no')s+=8;
 if(o.contacto||o.email||o.telefono)s+=10;
 if(String(o.proximaAccion||'').trim())s+=12;
 if(o.decisor==='si')s+=8;
 if(['desarrollo','muestra','cotizado'].includes(String(o.estadoConsultivo||'').toLowerCase()))s+=8;
 if(f==='sin_fondos'||f==='pendiente')s+=10;
 if((st.mues||[]).some(m=>m.oportunidadId===o.id&&MACTIVA.has(m.estado)))s+=12;
 if((st.cots||[]).some(c=>c.oportunidadId===o.id&&HZ_SENT.has(c.estado)&&hz3QuoteValid(c)))s+=10;
 return Math.min(100,Math.max(0,s));
}
function hzSegBuild(){
 const now=today(),groups={vencidos:[],agenda:[],postventa:[],base:[]}, qmap=new Map(), mmap=new Map();
 (st.cots||[]).filter(hz3QuoteValid).forEach(q=>{if(q.oportunidadId){const a=qmap.get(q.oportunidadId)||[];a.push(q);qmap.set(q.oportunidadId,a)}});
 (st.mues||[]).forEach(m=>{if(m.oportunidadId){const a=mmap.get(m.oportunidadId)||[];a.push(m);mmap.set(m.oportunidadId,a)}});
 const add=(o,id,type,label,date,criticality,extra={})=>{
   let dt=hzSegDate(date),group=extra.pv?'postventa':dt?(dt<now?'vencidos':'agenda'):'base';
   const development=hzAccountDevelopment(o);
   const daysSince=lastContact(o)?Math.max(0,dnum(now)-dnum(lastContact(o))):100;
   const delay=dt&&dt<now?Math.max(1,dnum(now)-dnum(dt)):0;
   const datePoints=group==='vencidos'?Math.min(35,18+Math.round(5*Math.log2(1+delay))):group==='agenda'?(dt===now?35:Math.max(8,29-Math.round((dnum(dt)-dnum(now))/2))):0;
   const kindPoints=Math.min(25,criticality);
   const risk=type==='cotizacion'||type==='vencimiento'?15:type==='muestra'?12:type==='postventa'?14:4;
   const technical=type==='muestra'?5:0;
   let score=group==='base'?Math.min(100,Math.round(development*.42)+Math.min(12,Math.round(daysSince/14))+Math.min(20,kindPoints*.8)+(o.contacto||o.telefono||o.email?12:2)):
     Math.min(100,Math.round(datePoints*.65+kindPoints*.9+development*.28+risk+technical));
   groups[group].push({id,o,type,label,date:dt,score,daysSince,delay,...extra});
 };
 /* Buscador global: también filtra Seguimiento (empresa, contacto, productos, zona, teléfono, acción, notas o número de cotización). */
 const qq=String(st.q||'').trim().toLowerCase();
 const match=o=>!qq||[o.empresa,o.contacto,o.productos,o.zona,o.telefono,o.proximaAccion,o.notas,...(qmap.get(o.id)||[]).map(c=>c.numero)].join(' ').toLowerCase().includes(qq);
 (st.ops||[]).filter(hzSegActive).filter(match).forEach(o=>{
   let n=0;const lc=lastContact(o);
   /* Un seguimiento con fecha pasada se da por cumplido si hubo contacto ese día o después (mismo criterio que el Sales Engine). */
   const done=d=>!!(d&&lc&&lc>=d);
   /* Acción de la cuenta (próxima fecha de la ficha), si no está cumplida. */
   const accDate=hzSegDate(o.proximaFecha),accPending=accDate&&!done(accDate)?accDate:'';
   const notes=[],quoteRows=[];
   for(const q of(qmap.get(o.id)||[])){
     if(String(q.estado||'').toLowerCase()==='espera_decision'){
       const next=hzSegDate(q.revisionFecha||q.hz_resultado?.fechaSeguimiento||'');
       quoteRows.push([o,'decision:'+String(q.id||q.numero||n++),'cotizacion',
         'Espera de decisión · '+(q.numero||'cotización')+' · Confirmar resolución del cliente'+(q.hz_resultado?.nota?' · '+q.hz_resultado.nota:''),
         next,23,{cotizacionId:q.id}]);
       continue;
     }
     {const eW=String(q.estado||'').toLowerCase();
      if(['sin_fondos','postergada','espera_aprobacion'].includes(eW)){
       const ex=hzSegDate(q.vence),rv=hzVtoReview(q,o,eW),numW=q.numero||'cotización';
       quoteRows.push([o,'espera:'+String(q.id||q.numero||n++),'cotizacion',(ex&&ex<=now?'Retomar y renovar ':'Revisar ')+numW+' · '+HZ_VTO_LBL[eW]+(q.hz_resultado?.nota?' · '+q.hz_resultado.nota:''),rv,24,{cotizacionId:q.id}]);
       continue;}}
     if(!HZ_SENT.has(String(q.estado||'').toLowerCase())||(typeof hzWon==='function'&&hzWon(q)))continue;
     const qid=String(q.id||q.numero||n++),num=q.numero||qid,fRaw=hzSegDate(q.hz_resultado?.fechaSeguimiento),follow0=fRaw&&!(String(q.hz_resultado?.actualizado||'').slice(0,10)>fRaw)?fRaw:'',rvDC=hzSegDate(q.revisionFecha),follow=rvDC&&(!follow0||rvDC>follow0)?rvDC:follow0,expiry=hzSegDate(q.vence);/* seg 1.1 (01/12, Nicolás: «el datacenter es el que manda»): la revisión del datacenter (revisionFecha) manda si es más nueva que la fecha de seguimiento propia. */
     const venceTxt=expiry?(expiry<now?'venció el '+ddmm(expiry).slice(0,5):'vence el '+ddmm(expiry).slice(0,5)):'';
     /* V190.5: vencida sin clasificar → alerta para clasificar; clasificada → retomar y renovar en su fecha de revisión. */
     if(expiry&&expiry<=now){const cls=hzVtoClass(q),rv=hzQRev(q)||expiry,pend=rv<=now;
       quoteRows.push([o,'quote:'+qid,pend?'vencimiento':'cotizacion',(pend?'Actualizar cotización ':'Revisar cotización ')+num+(cls?' · '+(HZ_VTO_LBL[cls]||cls):'')+(q.hz_resultado?.nota?' · '+q.hz_resultado.nota:'')+(pend?': nuevo estado y en cuántos días volver a verla, o darla por perdida':''),rv,pend?26:25,{cotizacionId:q.id}]);
       continue;}
     /* El vencimiento no es una acción aparte: es la fecha límite de la acción de esa cotización. */
     if(follow)quoteRows.push([o,'quote:'+qid,'cotizacion','Seguimiento cotización '+num+(q.hz_resultado?.nota?' · '+q.hz_resultado.nota:'')+(venceTxt?' · '+venceTxt:''),follow,25,{cotizacionId:q.id}]);
     else if(accPending)notes.push('Cotización '+num+(venceTxt?' '+venceTxt:' sin vencimiento'));
     else if(expiry)quoteRows.push([o,'quote:'+qid,'cotizacion',expiry<now?'Cotización '+num+' venció el '+ddmm(expiry).slice(0,5)+': renovarla o cerrarla con el resultado':'Confirmar decisión de la cotización '+num+' antes del vencimiento ('+ddmm(expiry).slice(0,5)+')',expiry,25,{cotizacionId:q.id}]);
     else quoteRows.push([o,'quote:'+qid,'cotizacion','Programar seguimiento cotización '+num,'',25,{cotizacionId:q.id}]);
   }
   const quoteDates=new Set(quoteRows.map(r=>r[4]).filter(Boolean));
   if(accPending&&quoteDates.has(accPending)&&notes.length){const r=quoteRows.find(r=>r[4]===accPending);r[3]+=' · '+notes.join(' · ')}
   quoteRows.forEach(r=>add(...r));
   /* Se omite si coincide con la fecha de una cotización (es la misma gestión). Si hay cotizaciones sin seguimiento propio, su vencimiento se informa dentro de esta acción. */
   if(accPending&&!quoteDates.has(accPending))add(o,'cuenta:'+o.id,notes.length?'cotizacion':'cuenta',(o.proximaAccion||'Contactar y registrar resultado')+(notes.length?' · '+notes.join(' · '):''),accPending,notes.length?25:15);
   for(const m of(mmap.get(o.id)||[])){
     if(!MACTIVA.has(String(m.estado||'').toLowerCase()))continue;
     add(o,'sample:'+String(m.id||n++),'muestra','Gestionar muestra · '+(m.productos||m.estado||'Evaluación técnica'),m.seguimiento,22,{muestraId:m.id});
   }
for(const q of(qmap.get(o.id)||[])){
     if(q.archivada||!(typeof hzWon==='function'&&hzWon(q))||!hzPvTracked(q))continue;
     const op=q.hz_operacion||{},num=q.numero||'cotización',lcp=lastContact(o);
     if(op.entrega!=='confirmado'){const paso=op.pago!=='confirmado'?'Confirmar pago':op.despacho!=='confirmado'?(op.despacho==='pendiente'?'Seguir el despacho pedido':'Pedir despacho'):'Confirmar entrega';
       add(o,'pv:'+q.id,'postventa','Operación '+num+' · '+paso+' · '+fmtUSD(Number(q.total)||0),'',21,{pv:true,cotizacionId:q.id});}
     else if(op.controlFecha&&!(lcp&&lcp>=op.controlFecha))add(o,'ctl:'+q.id,'postventa','Control post entrega '+num+' (7–10 días): ¿instalaron? ¿funcionó?',op.controlFecha,22,{pv:true,cotizacionId:q.id});
   }
   for(const r of hz3Recurring(o)){
     if(r.days>21||r.days< -45)continue;
     const label='Recompra estimada · '+r.family+' · '+r.count+' compras ganadas · cada '+r.cycle+' días'+(r.qty?' · '+r.qty+' unidades':'')+' · confianza '+r.confidence+'. Confirmar necesidad y stock';
     add(o,'recompra:'+o.id+':'+r.family,'recompra',label,r.next,19,{pv:true});
   }
   const hasAny=groups.vencidos.some(x=>x.o.id===o.id)||groups.agenda.some(x=>x.o.id===o.id)||groups.base.some(x=>x.o.id===o.id)||groups.postventa.some(x=>x.o.id===o.id);
   {const pat=hzBuyPattern(o);if(pat&&(pat.status==='toca'||pat.status==='atrasado')&&!hz3Recurring(o).some(r=>r.days<=21&&r.days>=-45)){add(o,'patron:'+o.id,'recompra',(pat.status==='toca'?'Le toca reponer':'Atrasado en su ciclo de compra')+(pat.foco?' '+pat.foco.nombre:'')+' · compra cada '+pat.cycle+' días · última compra '+ddmm(pat.foco?pat.foco.last:pat.last).slice(0,5)+'. Consultar necesidad y stock',pat.next,20,{pv:true});}}
   {const fd=hzFundingStatus(o);if((fd==='sin_fondos'||fd==='pendiente')&&!groups.vencidos.concat(groups.agenda,groups.base).some(a=>a.o.id===o.id&&a.type==='financiacion')){add(o,'funding:'+o.id,'financiacion',fd==='sin_fondos'?'Revisar financiación antes de reactivar la venta':'Consultar aprobación del presupuesto',hzSegDate(o.financiacionRevision),24);}}
   const hasAny2=groups.vencidos.some(x=>x.o.id===o.id)||groups.agenda.some(x=>x.o.id===o.id)||groups.base.some(x=>x.o.id===o.id)||groups.postventa.some(x=>x.o.id===o.id);
   if(!hasAny&&!hasAny2)add(o,'plan:'+o.id,'prospectar',o.proximaAccion||'Definir próximo paso comercial','',o.etapa==='negociacion'?22:12);
 });
 groups.vencidos.sort((a,b)=>b.score-a.score||a.date.localeCompare(b.date));
 groups.agenda.sort((a,b)=>a.date.localeCompare(b.date)||b.score-a.score);
 groups.base.sort((a,b)=>b.score-a.score||String(a.o.empresa).localeCompare(String(b.o.empresa),'es'));
 groups.postventa.sort((a,b)=>(a.date||'9999').localeCompare(b.date||'9999')||b.score-a.score);
 return groups;
}
function renderSeguimientoV2(main){
 const groups=hzSegBuild(),tabs=[['vencidos','Vencidos y atrasados'],['agenda','Hoy y próximos'],['postventa','Postventa'],['base','Base para trabajar']];
 const t=today(),until=addDays(t,14);
 // Prioridad del grupo: vencimientos reales y señales comerciales; no por volumen bruto.
 const priorityFor=(key)=>{
   const xs=groups[key]||[];if(!xs.length)return {points:0,why:'Sin tareas pendientes'};
   const strongest=xs.reduce((m,a)=>Math.max(m,Number(a.score)||0),0);
   const urgent=xs.filter(a=>a.date&&a.date<=t).length;
   const upcoming=xs.filter(a=>a.date&&a.date>t&&a.date<=addDays(t,3)).length;
   const strategic=xs.filter(a=>a.o?.prioridad==='A'||a.o?.usaFH==='si').length;
   // Una fecha vencida pesa más que un prospecto sin fecha; no se inventan vencimientos.
   const points=Math.round(Math.min(100,strongest*.46+(key==='vencidos'?32+Math.min(15,urgent*2):key==='agenda'?17+Math.min(15,upcoming*3):3)+Math.min(8,strategic*2)));
   const why=key==='vencidos'?`${urgent} gestiones vencidas; prioridad de regularización`:key==='agenda'?`${upcoming} compromisos en los próximos 3 días`:key==='postventa'?`${xs.length} operaciones, controles o recompras`:`${strategic} señales estratégicas; sin fechas comprometidas`;
   return {points,why};
 };
 const pr=Object.fromEntries(tabs.map(([key])=>[key,priorityFor(key)]));
 const suggested=tabs.map(([key])=>key).filter(key=>groups[key].length).sort((a,b)=>pr[b].points-pr[a].points)[0]||'base';
 const HZ_BT=[['comprador','Compradores'],['desarrollo','Desarrollo'],['prospeccion','Prospección']],bOrd={comprador:0,desarrollo:1,prospeccion:2};
 const btype=o=>(o.clienteHorizon==='si'||o.etapa==='ganado'||(typeof hzBuyPattern==='function'&&hzBuyPattern(o)))?'comprador':(['contactado','calificado','cotizado','negociacion','pausa'].includes(o.etapa)||(st.cots||[]).some(c=>c.oportunidadId===o.id))?'desarrollo':'prospeccion';
 let items=groups[hzSegTab]||[],baseBar='';
 if(hzSegTab==='base'){const cnt={comprador:0,desarrollo:0,prospeccion:0};items=items.map(a=>({...a,btype:btype(a.o)}));items.forEach(a=>cnt[a.btype]++);
  items.sort((a,b)=>bOrd[a.btype]-bOrd[b.btype]||b.score-a.score);
  if(hzSegBaseType!=='todos')items=items.filter(a=>a.btype===hzSegBaseType);
  baseBar=`<div class="hz-queue-filterbar">${[['todos','Todos',groups.base.length],...HZ_BT.map(([k,l])=>[k,l,cnt[k]])].map(([k,l,n])=>`<button type="button" class="hz-queue-chip" data-hz-btype="${k}" aria-pressed="${hzSegBaseType===k}">${l}<b>${n}</b></button>`).join('')}</div>`;}
 const row=a=>`<article class="hz-seg-row hz-seg-action-row"><div class="hz-seg-head"><div class="hz-seg-client"><span class="hz-seg-level">${a.score} pts · ${esc(stageName(a.o.etapa))} · ${a.type==='vencimiento'?'Cotización':a.type==='muestra'?'Homologación':a.type==='cotizacion'?'Cotización':a.type==='postventa'?'Posventa':a.type==='recompra'?'Recompra':'Cuenta'}${a.btype?' · '+({comprador:'Comprador',desarrollo:'Desarrollo',prospeccion:'Prospección'})[a.btype]:''}</span><h4>${esc(a.o.empresa||'Sin nombre')}</h4><p>${esc(a.o.contacto||'Sin contacto asignado')}${a.o.monto?' · '+fmtUSD(a.o.monto):''}</p></div><button class="btn mini" type="button" data-pop="${esc(a.o.id)}">Abrir ficha</button>${a.type==='vencimiento'&&a.cotizacionId?`<button class="btn mini primary" type="button" data-hz-result="${esc(a.o.id)}" data-hz-quote="${esc(a.cotizacionId)}">Clasificar</button>`:''}</div><div class="hz-seg-tasks"><div class="hz-seg-task"><span>${esc(a.label)}</span>${a.date?`<time class="${a.date<t?'late':''}">${esc(ddmm(a.date))}${a.date>until?' · posterior a 14 días':''}</time>`:'<em>Sin fecha</em>'}</div></div></article>`;
 let content=items.map(row).join('');
 if(hzSegGroupClient){const by=new Map();items.forEach(a=>{const arr=by.get(a.o.id)||[];arr.push(a);by.set(a.o.id,arr)});content=[...by.values()].map(arr=>`<details class="hz-seg-group"><summary><strong>${esc(arr[0].o.empresa||'Sin nombre')}</strong><span>${arr.length} ${arr.length===1?'acción':'acciones'} · Prioridad ${Math.max(...arr.map(a=>a.score))}</span></summary><div class="hz-seg-group-content">${arr.map(row).join('')}</div></details>`).join('')}
 const unique=xs=>new Set(xs.map(x=>x.o.id)).size;
 const nSF=(typeof senales==='function'?senales():[]).filter(x=>x.k==='sinfecha').length;
 main.innerHTML=`<div class="hz-seg hz-seg-premium"><div class="hz-seg-compact"><div><span class="hz-seg-kicker">HORIZON · GESTIÓN OPERATIVA</span><h2>Seguimiento</h2></div><button type="button" class="hz-ped-btn" onclick="window.hzPedidosOpen&&hzPedidosOpen()" title="Pedidos de venta"><span aria-hidden="true">▤</span> Pedidos</button><div class="hz-seg-metrics"><span class="hz-seg-metric-late"><strong>${groups.vencidos.length}</strong> acciones vencidas</span><span class="hz-seg-metric-agenda"><strong>${groups.agenda.length}</strong> programadas</span><span class="hz-seg-metric-agenda"><strong>${groups.postventa.length}</strong> en postventa</span>${nSF?`<span class="hz-seg-metric-late"><strong>${nSF}</strong> negocios abiertos sin fecha</span>`:""}<span class="hz-seg-metric-base"><strong>${groups.base.length}</strong> sin fecha</span></div></div><nav class="hz-seg-tabs" aria-label="Tipos de seguimiento">${tabs.map(([k,l])=>`<button type="button" data-hz-segtab="${k}" aria-pressed="${hzSegTab===k}" class="${suggested===k?'hz-priority-tab':''}">${l}<b>${groups[k].length}</b>${suggested===k?'<span class="hz-priority-chip">PRIORITARIA</span>':''}</button>`).join('')}</nav><div class="hz-priority-guide"><strong>Prioridad recomendada: ${esc(tabs.find(x=>x[0]===suggested)[1])}</strong><span>${esc(pr[suggested].why)} · Índice orientativo ${pr[suggested].points}/100</span><button type="button" class="btn mini" data-hz-priority="${suggested}">Ver prioridades</button></div><div class="hz-seg-title"><h3>${tabs.find(a=>a[0]===hzSegTab)[1]}</h3><span>${items.length} acciones · ${unique(items)} clientes</span></div><div class="hz-seg-options"><span>${hzSegTab==='vencidos'?'Solo fechas efectivamente vencidas':hzSegTab==='agenda'?'Agenda ordenada por fecha, incluidos compromisos posteriores a 14 días':hzSegTab==='postventa'?'Operaciones en curso, control post entrega y recompras de los próximos 30 días; un paso vencido queda en rojo':'Sin compromisos fechados; ordenar por potencial y antigüedad'}</span><label><input id="hz-seg-group" type="checkbox" ${hzSegGroupClient?'checked':''}> Agrupar por cliente</label></div>${baseBar}${items.length?`<div class="hz-seg-list">${content}</div>`:'<p class="hz-seg-empty">No hay acciones pendientes en esta categoría.</p>'}</div>`;
 main.querySelectorAll('[data-hz-segtab]').forEach(b=>b.addEventListener('click',()=>{hzSegTab=b.dataset.hzSegtab;renderSeguimientoV2(main)}));
 const recommended=main.querySelector('[data-hz-priority]');if(recommended)recommended.addEventListener('click',()=>{hzSegTab=recommended.dataset.hzPriority;renderSeguimientoV2(main)});
 const toggle=main.querySelector('#hz-seg-group');if(toggle)toggle.addEventListener('change',()=>{hzSegGroupClient=toggle.checked;renderSeguimientoV2(main)});
 main.querySelectorAll('[data-hz-btype]').forEach(b=>b.addEventListener('click',()=>{hzSegBaseType=b.dataset.hzBtype;renderSeguimientoV2(main)}));
}

