#!/usr/bin/env python3
"""crm_desde_datacenter.py 0.5 · 10/12/2026 · el CRM (artifact 5SPm) copia lo que manda el datacenter.

0.6 (Nicolás 16/12 «Sí, hacelos», bitácora #422): además compara neto, IVA, total e ítems de cada cotización y los
informa («IMPORTES …» e importes.json) sin copiarlos: siguen prohibidos, se corrigen con «hacelo» (caso NM68 11/12).

0.5 (Nicolás 10/12 «Sí, agregalo»): también copia el monto de cada ficha (comercial.oportunidad.monto → monto). NM70
Meditel subió la ficha a USD 45.164,79 en el datacenter y el CRM quedó en 32.346,79. Se compara como número (1000 = 1000.0)
y un monto 0 o vacío en el datacenter no pisa el del CRM. Ítems, precios y totales de las cotizaciones siguen prohibidos.

0.3 (Nicolás 02/12 «hacelo»): también copia fecha_ganada → fechaGanada (sin ella la página no muestra la venta ganada:
NM66 Fibernext quedó aceptada sin fecha de ganada).
0.2 (Nicolás 02/12 «Sí, hacelo»): ALTAS. Las fichas (comercial.oportunidad) y cotizaciones (comercial.cotizacion +
cotizacion_item) que están en el datacenter y no en el CRM se crean en el CRM con la forma de sus documentos (camelCase,
ítems con IVA «10,5%», historial con la línea del alta). No se dan de alta las archivadas. Auditor de altas: C6 campos
mínimos (ficha: empresa y etapa; cotización: número, cliente, CUIT, estado, fecha e ítems), C7 totales = suma de ítems
± 0,01, C8 la ficha de la cotización existe en el CRM o entra en la misma tanda, C9 tope de altas.

Nicolás 01/12: «hacelo y que quede automatizado, todo tiene que apuntar al datacenter». En lo comercial manda comercial.*
(Supabase, lo escribe Loki): estado, vencimiento, revisión y motivo de pérdida de cada cotización, y último contacto, próxima
fecha y próxima acción de cada ficha. El CRM es la vista: este motor arma los documentos del CRM que quedaron atrás.

Dos pasos (el CRM solo se escribe desde una sesión de Claude con ArtifactData):
  1. preparar: lee el CRM exportado (ArtifactData list con out_dir de cotizaciones y oportunidades) y comercial.*; por cada
     documento que difiere en un campo del mapa, deja el documento completo con los valores del datacenter en salida/docs/,
     corre el auditor (C1-C5) y, si da PASA, escribe el manifiesto del Publicador (~/.cache/loki-publicador/manifiesto.json)
     con la huella de cada documento: la guardia G02 deja pasar esas escrituras (set + file_path) sin pedir «hacelo»
     (DEC-1124c), solo si coinciden con el manifiesto y tienen menos de 3 horas.
  2. verificar: con el CRM releído, cada documento escrito tiene que coincidir con su huella → PASA.
Nunca borra un valor del CRM (vacío en el datacenter no pisa), nunca toca ítems, precios ni totales de cotizaciones (0.5: el monto de la ficha sí), y si el CRM es MÁS NUEVO
que el datacenter en ese documento no lo pisa: lo informa como conflicto para traerlo al datacenter.

Uso (python -I):
  crm_desde_datacenter.py preparar --crm DIR --salida DIR [--versiones VERS.json]
  crm_desde_datacenter.py verificar --crm DIR --salida DIR
  crm_desde_datacenter.py hace-falta      (0.4: 0 = el datacenter no cambió, no exportar · 2 = exportar completo)
  crm_desde_datacenter.py --autotest
"""
import datetime as D, glob, hashlib, importlib.util, json, os, sys

VERSION = 'crm_desde_datacenter 0.6 · 2026-12-16'
AQUI = os.path.dirname(os.path.abspath(__file__))
MANIFIESTO = os.path.expanduser('~/.cache/loki-publicador/manifiesto.json')
# 0.4 (Nicolás 07/12 «Hacelo»): arranque liviano. El export del CRM queda guardado en CACHE y el sello anota cómo estaba
# comercial.* en la última copia. `hace-falta` compara el sello con el datacenter: si nada cambió, no se exporta el CRM y
# la rueda usa CACHE refrescado solo con las fichas que cambiaron (ArtifactData query actualizado > último del caché).
CACHE = os.path.expanduser('~/.cache/loki-publicador/crm')
SELLO = os.path.expanduser('~/.cache/loki-publicador/crm_sello.json')
VOLATIL = {'actualizado', 'generado'}
# colección del CRM → (tabla del datacenter, {campo datacenter: campo CRM})
MAPA = {
    'cotizaciones': ('comercial.cotizacion', {'estado': 'estado', 'vence': 'vence', 'revision': 'revisionFecha',
                                              'motivo_perdida': 'motivoPerdida', 'fecha_ganada': 'fechaGanada'}),
    'oportunidades': ('comercial.oportunidad', {'ultimo_contacto': 'ultimoContacto', 'proxima_fecha': 'proximaFecha',
                                                'proxima_accion': 'proximaAccion', 'monto': 'monto'}),
}
PROHIBIDOS = {'items', 'total', 'neto', 'ivaTotal', 'tc', 'precio', 'historial', 'cuit'}
NUMERICOS = {'monto'}   # 0.5: se comparan como número; 0 en el datacenter no pisa
TOPE = 200
TOPE_ALTAS = 25
# comercial.oportunidad → ficha del CRM (lo que no está acá no se copia)
OP_CAMPOS = {'empresa': 'empresa', 'etapa': 'etapa', 'tipo': 'tipo', 'zona': 'zona', 'prioridad': 'prioridad', 'monto': 'monto',
             'contacto': 'contacto', 'telefono': 'telefono', 'email': 'email', 'domicilio': 'domicilio', 'transporte': 'transporte',
             'cond_iva': 'condIva', 'pago': 'pago', 'tecnologia': 'tecnologia', 'abonados': 'abonados', 'marca_olt': 'marcaOlt',
             'modelo_olt': 'modeloOlt', 'olt_fh': 'oltFH', 'usa_fh': 'usaFH', 'cliente_horizon': 'clienteHorizon',
             'productos': 'productos', 'competidor': 'competidor', 'proxima_accion': 'proximaAccion', 'proxima_fecha': 'proximaFecha',
             'ultimo_contacto': 'ultimoContacto', 'fecha_ganado': 'fechaGanado', 'motivo_perdida': 'motivoPerdida', 'notas': 'notas'}
COT_CAMPOS = {'numero': 'numero', 'cliente': 'cliente', 'cuit': 'cuit', 'estado': 'estado', 'fecha': 'fecha', 'vence': 'vence',
              'revision': 'revisionFecha', 'marca': 'marca', 'familia': 'familia', 'cond_pago': 'condPago', 'cond_iva': 'condIva',
              'tc': 'tc', 'neto': 'neto', 'iva': 'ivaTotal', 'total': 'total', 'notas': 'notas', 'oportunidad_id': 'oportunidadId',
              'motivo_perdida': 'motivoPerdida'}


def canon(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: canon(v) for k, v in x.items()}
    if isinstance(x, list):
        return [canon(v) for v in x]
    return x


def huella(doc):
    """La misma huella que usa la guardia G02 (sin campos volátiles)."""
    d = canon({k: v for k, v in doc.items() if k not in VOLATIL})
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()[:16]


def vacio(v):
    return v is None or (isinstance(v, str) and not v.strip())


def igual(campo, a, b):
    """0.5: los montos se comparan como número (32346.79 = '32346.79', 1000 = 1000.0)."""
    if campo in NUMERICOS:
        try:
            return abs(float(a) - float(b)) < 0.005
        except (TypeError, ValueError):
            return False
    return str(a or '') == str(b)


def leer_crm(dir_crm):
    out = {}
    for col in MAPA:
        for f in glob.glob(os.path.join(dir_crm, col, '*.json')):
            out[(col, os.path.basename(f)[:-5])] = json.load(open(f, encoding='utf-8'))
    return out


def leer_dc(supa):
    out = {}
    for col, (tabla, campos) in MAPA.items():
        cols = ', '.join(['id', 'actualizado'] + list(campos))
        for r in supa(f'SELECT {cols} FROM {tabla}'):
            out[(col, r['id'])] = r
    return out


def comparar(crm, dc):
    """→ (cambios {(col,id): (doc_nuevo, {campo: (antes, despues)})}, conflictos [...], sin_par)"""
    cambios, conflictos, sin_par = {}, [], 0
    for (col, did), doc in crm.items():
        r = dc.get((col, did))
        if r is None:
            sin_par += 1
            continue
        dif = {}
        for c_dc, c_crm in MAPA[col][1].items():
            v = r.get(c_dc)
            if vacio(v) or igual(c_dc, doc.get(c_crm), v):
                continue
            if c_dc in NUMERICOS and not float(v or 0):
                continue                     # 0.5: monto 0 en el datacenter no borra el del CRM
            dif[c_crm] = (doc.get(c_crm), v)
        if not dif:
            continue
        a_crm, a_dc = str(doc.get('actualizado') or '')[:19], str(r.get('actualizado') or '')[:19]
        if not a_dc or (a_crm and a_dc <= a_crm):
            # 0.1: solo se copia lo que cambió en el datacenter DESPUÉS del CRM. Si el CRM es igual o más nuevo, la diferencia
            # viene de la mudanza (valores calculados al copiar) o de un cambio hecho en el CRM: no se pisa, se informa.
            conflictos.append({'coleccion': col, 'id': did, 'crm_actualizado': a_crm, 'dc_actualizado': a_dc,
                               'tipo': 'crm_mas_nuevo' if a_crm > a_dc else 'sin_cambio_en_datacenter',
                               'campos': {k: {'crm': a, 'datacenter': b} for k, (a, b) in dif.items()}})
            continue
        nuevo = dict(doc)
        for k, (_, v) in dif.items():
            nuevo[k] = v
        if col == 'cotizaciones' and a_dc:
            nuevo['actualizado'] = str(r.get('actualizado'))
        cambios[(col, did)] = (nuevo, dif)
    return cambios, conflictos, sin_par


def importes(crm, supa):
    """0.6 (Nicolás 16/12 «Sí, hacelos», bitácora #422): compara neto, IVA, total e ítems de cada cotización del CRM con
    comercial.cotizacion / cotizacion_item. NO los copia (siguen en PROHIBIDOS): los informa para corregirlos con «hacelo»
    (caso NM68 11/12: el datacenter cambió neto/iva/total/ítems y el motor no lo vio). → [{id, numero, campos}]"""
    num = lambda x: None if x in (None, '') else round(float(x), 2)
    ids = [i for c, i in crm if c == 'cotizaciones']
    if not ids:
        return []
    dc = {r['id']: r for r in supa('SELECT id, numero, neto, iva, total FROM comercial.cotizacion')}
    its = {}
    for r in supa('SELECT cotizacion_id, n, codigo, articulo, cantidad, precio, neto FROM comercial.cotizacion_item'):
        its.setdefault(r['cotizacion_id'], []).append(r)
    out = []
    for did in sorted(ids):
        r, d = dc.get(did), crm[('cotizaciones', did)]
        if r is None:
            continue
        dif = {}
        for c_dc, c_crm in (('neto', 'neto'), ('iva', 'ivaTotal'), ('total', 'total')):
            a, b = num(d.get(c_crm)), num(r.get(c_dc))
            if b is not None and (a is None or abs(a - b) > 0.01):
                dif[c_crm] = [a, b]
        di = [i for i in (d.get('items') or []) if isinstance(i, dict)]
        de = sorted(its.get(did, []), key=lambda i: i.get('n') or 0)
        if de:
            clave = lambda i: (str(i.get('codigo') or ''), num(i.get('cantidad')), num(i.get('precio')), num(i.get('neto')))
            a, b = [clave(i) for i in di], [clave(i) for i in de]
            if a != b:
                dif['items'] = [len(di), len(de)]
        if dif:
            out.append({'id': did, 'numero': d.get('numero') or r.get('numero'), 'campos': dif})
    return out


def iva_txt(v):
    v = float(v or 0)
    return (f'{v:g}'.replace('.', ',')) + '%'


def doc_ficha(r, hoy):
    d = {c: ('' if vacio(r.get(k)) else r.get(k)) for k, c in OP_CAMPOS.items()}
    try:
        extra = json.loads(r.get('extra') or '{}')
    except ValueError:
        extra = {}
    for k, v in (extra if isinstance(extra, dict) else {}).items():
        if k not in d and k not in ('fuente',):
            d[k] = v
    d.update({'cuit': r.get('cuit11') or r.get('cuit') or '', 'noProspectar': int(r.get('no_prospectar') or 0),
              'fijado': d.get('fijado', 0), 'creado': r.get('creado') or r.get('actualizado'), 'actualizado': r.get('actualizado'),
              'origen': 'datacenter',
              'historial': [{'t': r.get('actualizado'), 'txt': f'Alta en el CRM desde el datacenter (comercial.oportunidad, {VERSION}) {hoy}.'}]})
    return d


def doc_cotizacion(r, items, hoy):
    d = {c: r.get(k) for k, c in COT_CAMPOS.items() if not vacio(r.get(k))}
    if r.get('estado') == 'aceptada' and not vacio(r.get('fecha_ganada')):
        d['fechaGanada'] = r['fecha_ganada']
    d['items'] = [{'articulo': i.get('articulo') or '', 'cantidad': i.get('cantidad'), 'codigo': i.get('codigo') or '',
                   'descripcion': i.get('descripcion') or '', 'iva': iva_txt(i.get('iva')), 'marca': i.get('marca') or '',
                   'neto': i.get('neto'), 'precio': i.get('precio')} for i in sorted(items, key=lambda i: i.get('n') or 0)]
    d.update({'creado': r.get('actualizado'), 'actualizado': r.get('actualizado'), 'origen': 'datacenter'})
    return d


def altas(crm, supa, hoy):
    """Fichas y cotizaciones del datacenter que no están en el CRM (sin archivadas) → {(col, id): doc}."""
    out = {}
    ya = {(c, i) for c, i in crm}
    for r in supa("SELECT * FROM comercial.oportunidad WHERE coalesce(archivada,0)=0"):
        if ('oportunidades', r['id']) not in ya:
            out[('oportunidades', r['id'])] = doc_ficha(r, hoy)
    cots = [r for r in supa("SELECT * FROM comercial.cotizacion WHERE coalesce(archivada,0)=0") if ('cotizaciones', r['id']) not in ya]
    if cots:
        ids = ', '.join("'" + r['id'].replace("'", "''") + "'" for r in cots)
        its = supa(f"SELECT * FROM comercial.cotizacion_item WHERE cotizacion_id IN ({ids})")
        for r in cots:
            out[('cotizaciones', r['id'])] = doc_cotizacion(r, [i for i in its if i['cotizacion_id'] == r['id']], hoy)
    return out


def auditar_altas(crm, nuevos):
    fallas = []
    fichas = {i for c, i in crm if c == 'oportunidades'} | {i for c, i in nuevos if c == 'oportunidades'}
    for (col, did), d in nuevos.items():
        if col == 'oportunidades':
            if vacio(d.get('empresa')) or vacio(d.get('etapa')):
                fallas.append(f'C6 {col}/{did}: falta empresa o etapa')
            continue
        if any(vacio(d.get(k)) for k in ('numero', 'cliente', 'cuit', 'estado', 'fecha')) or not d.get('items'):
            fallas.append(f'C6 {col}/{did}: faltan número, cliente, CUIT, estado, fecha o ítems')
            continue
        neto = round(sum(float(i['neto'] or 0) for i in d['items']), 2)
        if abs(neto - float(d.get('neto') or 0)) > 0.01 or abs(float(d.get('neto') or 0) + float(d.get('ivaTotal') or 0) - float(d.get('total') or 0)) > 0.01:
            fallas.append(f'C7 {col}/{did}: neto {d.get("neto")} / ítems {neto} / total {d.get("total")} no cierran')
        if d.get('oportunidadId') and d['oportunidadId'] not in fichas:
            fallas.append(f'C8 {col}/{did}: la ficha {d["oportunidadId"]} no está en el CRM ni entra en esta tanda')
    if len(nuevos) > TOPE_ALTAS:
        fallas.append(f'C9: {len(nuevos)} altas (tope {TOPE_ALTAS}): revisar antes de publicar')
    return fallas


def auditar(crm, cambios):
    """C1 solo campos del mapa · C2 nada prohibido · C3 nada se vacía · C4 tope · C5 el resto del documento igual."""
    fallas = []
    for (col, did), (nuevo, dif) in cambios.items():
        viejo = crm[(col, did)]
        tocados = {k for k in set(viejo) | set(nuevo) if k not in VOLATIL and viejo.get(k) != nuevo.get(k)}
        permitidos = set(MAPA[col][1].values())
        if tocados - permitidos:
            fallas.append(f'C1 {col}/{did}: cambia {sorted(tocados - permitidos)}')
        if tocados & PROHIBIDOS:
            fallas.append(f'C2 {col}/{did}: toca {sorted(tocados & PROHIBIDOS)}')
        if any(vacio(nuevo.get(k)) for k in tocados):
            fallas.append(f'C3 {col}/{did}: deja vacío un campo')
        if set(viejo) - set(nuevo):
            fallas.append(f'C5 {col}/{did}: se pierden campos')
    if len(cambios) > TOPE:
        fallas.append(f'C4: {len(cambios)} documentos (tope {TOPE}): revisar antes de publicar')
    return ('FALLA' if fallas else 'PASA'), fallas


def dc_estado(supa):
    """Cómo está comercial.* ahora: {colección: [último actualizado, cantidad sin archivar]}."""
    out = {}
    for col, (tabla, _) in MAPA.items():
        r = supa(f'SELECT max(actualizado)::text m, count(*) n FROM {tabla} WHERE coalesce(archivada,0)=0')
        out[col] = [str(r[0]['m'] or ''), int(r[0]['n'] or 0)] if r else ['', 0]
    return out


def guardar_cache(crm, cache=CACHE):
    for (col, did), doc in crm.items():
        os.makedirs(os.path.join(cache, col), exist_ok=True)
        json.dump(doc, open(os.path.join(cache, col, did + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def cache_max(col, cache=CACHE):
    m = ''
    for f in glob.glob(os.path.join(cache, col, '*.json')):
        m = max(m, str(json.load(open(f, encoding='utf-8')).get('actualizado') or ''))
    return m


def sellar(est, conflictos, sello=SELLO):
    os.makedirs(os.path.dirname(sello), exist_ok=True)
    json.dump({'version': VERSION, 'sellado': D.datetime.now(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'dc': est,
               'conflictos': conflictos}, open(sello, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def hace_falta(supa, sello=SELLO, cache=CACHE, out=print):
    """0 = el datacenter no cambió desde la última copia (no exportar el CRM) · 2 = exportar completo."""
    if not os.path.isfile(sello) or not glob.glob(os.path.join(cache, 'oportunidades', '*.json')):
        out('CRM ← datacenter: sin sello o sin caché → exportar el CRM completo (cotizaciones y oportunidades)')
        return 2
    s = json.load(open(sello, encoding='utf-8'))
    est = dc_estado(supa)
    cambio = [f"{MAPA[c][0]} {s['dc'].get(c, ['', 0])[0][:16]}/{s['dc'].get(c, ['', 0])[1]} → {v[0][:16]}/{v[1]}"
              for c, v in est.items() if s['dc'].get(c) != v]
    if cambio:
        out('CRM ← datacenter: cambió ' + ' · '.join(cambio) + ' → exportar el CRM completo y copiar')
        return 2
    t = D.datetime.fromisoformat(s['sellado'].replace('Z', '+00:00')).astimezone(D.timezone(D.timedelta(hours=-3)))
    out(f"CRM ← datacenter: sin cambios desde la copia del {t:%d/%m %H:%M} → no exportar. Rueda: ArtifactData query "
        f"oportunidades where actualizado > \"{cache_max('oportunidades', cache)}\" con out_dir {cache} → --crm "
        f"{os.path.join(cache, 'oportunidades')}")
    for c in s.get('conflictos') or []:
        out(f"  CONFLICTO abierto {c['coleccion']}/{c['id']}: el CRM es más nuevo ({c['crm_actualizado'][:10]}) · {list(c['campos'])}")
    return 0


def preparar(dir_crm, salida, supa, versiones=None, manifiesto=MANIFIESTO, sello=SELLO, cache=CACHE):
    crm = leer_crm(dir_crm)
    if not crm:
        print('FALLA: no encontré el CRM exportado en', dir_crm); return 1
    est = dc_estado(supa)
    if os.path.abspath(dir_crm) != os.path.abspath(cache):
        guardar_cache(crm, cache)
    cambios, conflictos, sin_par = comparar(crm, leer_dc(supa))
    estado, fallas = auditar(crm, cambios)
    nuevos = altas(crm, supa, D.date.today().isoformat())
    fallas += auditar_altas(crm, nuevos)
    estado = 'FALLA' if fallas else 'PASA'
    for k, d in nuevos.items():
        cambios[k] = (d, {'alta': (None, d.get('numero') or d.get('empresa'))})
    vers = json.load(open(versiones, encoding='utf-8')) if versiones else {}
    lista, writes = [], []
    for (col, did), (nuevo, dif) in sorted(cambios.items()):
        p = os.path.abspath(os.path.join(salida, 'docs', col, did + '.json'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(nuevo, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        lista.append({'collection': col, 'doc_id': did, 'file_path': p, 'sha': huella(nuevo),
                      'campos': {k: [a, b] for k, (a, b) in dif.items()}})
        w = {'op': 'set', 'collection': col, 'doc_id': did, 'file_path': p}
        if (col, did) not in nuevos and f'{col}/{did}' in vers:
            w['if_version'] = vers[f'{col}/{did}']
        writes.append(w)
    lotes = [writes[i:i + 50] for i in range(0, len(writes), 50)]
    os.makedirs(salida, exist_ok=True)
    json.dump({'version': VERSION, 'lotes': lotes}, open(os.path.join(salida, 'lotes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(conflictos, open(os.path.join(salida, 'conflictos.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    man = {'motor': 'crm_desde_datacenter', 'version': VERSION, 'auditor': estado, 'fallas': fallas,
           'creado': D.datetime.now(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'), 'cambios': lista}
    json.dump(man, open(os.path.join(salida, 'manifiesto.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if estado == 'PASA' and lista:
        os.makedirs(os.path.dirname(manifiesto), exist_ok=True)
        json.dump(man, open(manifiesto, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in lista:
        print(f"  {c['collection']}/{c['doc_id']}: " + ' · '.join(f'{k} {a!r}→{b!r}' for k, (a, b) in c['campos'].items()))
    mas_nuevos = [c for c in conflictos if c['tipo'] == 'crm_mas_nuevo']
    imp = importes(crm, supa)
    json.dump(imp, open(os.path.join(salida, 'importes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in imp:
        print(f"  IMPORTES cotizaciones/{c['id']} ({c['numero']}): " + ' · '.join(f'{k} CRM {a} / datacenter {b}' for k, (a, b) in c['campos'].items()) + ' → no se copia: corregir con «hacelo»')
    # 0.4: sin nada que escribir se sella ya; con cambios, el sello queda pendiente hasta que verificar dé PASA
    pend = os.path.join(salida, 'sello_pendiente.json')
    if estado == 'PASA' and not lista:
        sellar(est, mas_nuevos, sello)
    elif estado == 'PASA':
        json.dump({'dc': est, 'conflictos': mas_nuevos, 'sello': sello, 'cache': cache}, open(pend, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in mas_nuevos:
        print(f"  CONFLICTO {c['coleccion']}/{c['id']}: el CRM es más nuevo ({c['crm_actualizado'][:10]}) · {list(c['campos'])}")
    print(f"CRM ← datacenter: {len(crm)} documentos del CRM · {len(lista) - len(nuevos)} a actualizar · {len(nuevos)} altas · "
          f"{len(mas_nuevos)} conflictos (CRM más nuevo) · "
          f"{len(conflictos) - len(mas_nuevos)} diferencias sin cambio en el datacenter (no se copian) · "
          f"{sin_par} sin par en el datacenter · {len(imp)} con importes distintos (no se copian) · auditor {estado}" + (f" ({'; '.join(fallas)})" if fallas else '')
          + (f" · {len(lotes)} lote(s) en {os.path.join(salida, 'lotes.json')}" if lista else ''))
    return 0 if estado == 'PASA' else 1


def verificar(dir_crm, salida):
    man = json.load(open(os.path.join(salida, 'manifiesto.json'), encoding='utf-8'))
    crm = leer_crm(dir_crm)
    mal = [f"{c['collection']}/{c['doc_id']}" for c in man['cambios']
           if (c['collection'], c['doc_id']) not in crm or huella(crm[(c['collection'], c['doc_id'])]) != c['sha']]
    print(f"verificar CRM ← datacenter: {len(man['cambios']) - len(mal)}/{len(man['cambios'])} iguales · "
          + ('PASA' if not mal else 'FALLA: ' + ', '.join(mal)))
    pend = os.path.join(salida, 'sello_pendiente.json')
    if not mal and os.path.isfile(pend):      # 0.4: lo releído va al caché y recién ahí se sella
        p = json.load(open(pend, encoding='utf-8'))
        guardar_cache({k: v for k, v in crm.items() if any((c['collection'], c['doc_id']) == k for c in man['cambios'])}, p['cache'])
        sellar(p['dc'], p['conflictos'], p['sello'])
        os.remove(pend)
    return 0 if not mal else 1


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.expanduser('~/.loki/espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return lambda sql: m.supa(sql, solo_lectura=True)


def autotest():
    import tempfile
    d = tempfile.mkdtemp()
    crm_dir, sal, man = os.path.join(d, 'crm'), os.path.join(d, 'sal'), os.path.join(d, 'm.json')
    docs = {('cotizaciones', 'q1'): {'numero': 'NM1', 'estado': 'enviada', 'vence': '2026-12-01', 'total': 10, 'items': [1], 'actualizado': '2026-11-20T00:00:00Z'},
            ('cotizaciones', 'q2'): {'numero': 'NM2', 'estado': 'enviada', 'actualizado': '2026-12-05T00:00:00Z'},
            ('cotizaciones', 'q3'): {'numero': 'NM3', 'estado': 'aceptada', 'motivoPerdida': 'x', 'actualizado': '2026-11-01T00:00:00Z'},
            ('oportunidades', 'o1'): {'empresa': 'A', 'proximaFecha': '2026-11-01', 'monto': 100, 'historial': [], 'actualizado': '2026-11-01'},
            ('oportunidades', 'o2'): {'empresa': 'B', 'monto': 1000, 'actualizado': '2026-11-01'},
            ('oportunidades', 'o3'): {'empresa': 'C', 'monto': 500, 'actualizado': '2026-11-01'}}
    for (c, i), v in docs.items():
        os.makedirs(os.path.join(crm_dir, c), exist_ok=True)
        json.dump(v, open(os.path.join(crm_dir, c, i + '.json'), 'w'))
    dc = {'comercial.cotizacion': [
              {'id': 'q1', 'actualizado': '2026-12-01T13:00:00Z', 'estado': 'rechazada', 'vence': '2026-12-01', 'revision': '2026-12-03', 'motivo_perdida': 'Precio'},
              {'id': 'q2', 'actualizado': '2026-12-01T13:00:00Z', 'estado': 'rechazada', 'vence': None, 'revision': None, 'motivo_perdida': None},
              {'id': 'q3', 'actualizado': '2026-12-01T13:00:00Z', 'estado': 'aceptada', 'vence': None, 'revision': None, 'motivo_perdida': ''},
              {'id': 'q9', 'numero': 'NM9', 'cliente': 'Nueva', 'cuit': '20-1', 'estado': 'borrador', 'fecha': '2026-12-02', 'neto': 100,
               'iva': 10.5, 'total': 110.5, 'oportunidad_id': 'o9', 'actualizado': '2026-12-02T10:00:00Z'}],
          'comercial.cotizacion_item': [{'cotizacion_id': 'q9', 'n': 0, 'articulo': 'Cable', 'cantidad': 100, 'precio': 1, 'iva': 10.5, 'neto': 100}],
          'comercial.oportunidad': [{'id': 'o1', 'actualizado': '2026-12-01', 'ultimo_contacto': '2026-12-01', 'proxima_fecha': '2026-12-08', 'proxima_accion': None, 'monto': 250.5},
                                    {'id': 'o2', 'actualizado': '2026-12-01', 'monto': 1000.0},
                                    {'id': 'o3', 'actualizado': '2026-12-01', 'monto': 0},
                                    {'id': 'o9', 'empresa': 'Nueva', 'etapa': 'calificado', 'cuit11': '201', 'actualizado': '2026-12-01', 'ultimo_contacto': '2026-12-01', 'proxima_fecha': None, 'proxima_accion': None}]}
    def supa(sql):
        filas = dc[sql.split(' FROM ')[1].split(' WHERE')[0].strip()]
        if 'max(actualizado)' in sql:
            return [{'m': max(str(f.get('actualizado')) for f in filas), 'n': len(filas)}]
        return filas
    sello, cache = os.path.join(d, 'sello.json'), os.path.join(d, 'cache')
    sin_sello = hace_falta(supa, sello, cache, out=lambda *_: None)
    r = preparar(crm_dir, sal, supa, manifiesto=man, sello=sello, cache=cache)
    pendiente = os.path.isfile(os.path.join(sal, 'sello_pendiente.json')) and not os.path.isfile(sello)
    m = json.load(open(man))
    cam = {(c['collection'], c['doc_id']): c for c in m['cambios']}
    q1 = json.load(open(cam[('cotizaciones', 'q1')]['file_path']))
    conf = json.load(open(os.path.join(sal, 'conflictos.json')))
    lotes = json.load(open(os.path.join(sal, 'lotes.json')))['lotes']
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), 'controles', 'hooks'))
    try:
        import guardia_hacelo as G
        ev = {'tool_input': {'action': 'batch', 'writes': lotes[0]}, 'transcript_path': None}
        guardia = G.decidir(ev, man)[0] == 0
    except Exception as e:
        print('  (guardia no disponible:', e, ')'); guardia = False
    for (c, i) in cam:                  # verificar: CRM releído = lo escrito (cambios y altas)
        json.dump(json.load(open(cam[(c, i)]['file_path'])), open(os.path.join(crm_dir, c, i + '.json'), 'w'))
    casos = [('auditor PASA y manifiesto escrito', r == 0 and m['auditor'] == 'PASA'),
             ('cotización: estado, revisión y motivo del datacenter', q1['estado'] == 'rechazada' and q1['revisionFecha'] == '2026-12-03' and q1['motivoPerdida'] == 'Precio'),
             ('no toca ítems ni total', q1['items'] == [1] and q1['total'] == 10),
             ('CRM más nuevo no se pisa: conflicto', ('cotizaciones', 'q2') not in cam and any(c['id'] == 'q2' and c['tipo'] == 'crm_mas_nuevo' for c in conf)),
             ('vacío en el datacenter no borra', ('cotizaciones', 'q3') not in cam),
             ('ficha: próxima fecha y último contacto', ('oportunidades', 'o1') in cam and set(cam[('oportunidades', 'o1')]['campos']) == {'proximaFecha', 'ultimoContacto', 'monto'}),
             ('0.5: monto de la ficha del datacenter', json.load(open(cam[('oportunidades', 'o1')]['file_path']))['monto'] == 250.5),
             ('0.5: 1000 = 1000.0 no es cambio', ('oportunidades', 'o2') not in cam),
             ('0.5: monto 0 no pisa', ('oportunidades', 'o3') not in cam),
             ('auditor frena un cambio fuera del mapa', auditar({('cotizaciones', 'x'): {'total': 1}}, {('cotizaciones', 'x'): ({'total': 2}, {})})[0] == 'FALLA'),
             ('la guardia G02 deja pasar el lote del manifiesto', guardia),
             ('alta de ficha nueva con historial', ('oportunidades', 'o9') in cam and bool(json.load(open(cam[('oportunidades', 'o9')]['file_path']))['historial'])),
             ('alta de cotización con ítems e IVA «10,5%»', ('cotizaciones', 'q9') in cam and json.load(open(cam[('cotizaciones', 'q9')]['file_path']))['items'][0]['iva'] == '10,5%'),
             ('alta sin if_version', all('if_version' not in w for l in lotes for w in l if w['doc_id'] in ('o9', 'q9'))),
             ('C7 frena totales que no cierran', any(f.startswith('C7') for f in auditar_altas({}, {('cotizaciones', 'x'): {'numero': 'N', 'cliente': 'c', 'cuit': '1', 'estado': 'e', 'fecha': 'f', 'neto': 5, 'ivaTotal': 0, 'total': 5, 'items': [{'neto': 4}]}}))),
             ('C8 frena cotización sin ficha', any(f.startswith('C8') for f in auditar_altas({}, {('cotizaciones', 'x'): {'numero': 'N', 'cliente': 'c', 'cuit': '1', 'estado': 'e', 'fecha': 'f', 'neto': 4, 'ivaTotal': 0, 'total': 4, 'items': [{'neto': 4}], 'oportunidadId': 'zz'}}))),
             ('0.3: la fecha de ganada pasa al CRM', 'fechaGanada' in MAPA['cotizaciones'][1].values()
              and doc_cotizacion({'estado': 'aceptada', 'fecha_ganada': '2026-12-02', 'numero': 'NM1'}, [], 'h').get('fechaGanada') == '2026-12-02'),
             ('verificar da PASA con el CRM releído', verificar(crm_dir, sal) == 0),
             ('0.4: sin sello pide export completo', sin_sello == 2),
             ('0.4: con cambios el sello espera a verificar', pendiente),
             ('0.4: preparar deja el export en el caché', os.path.isfile(os.path.join(cache, 'oportunidades', 'o1.json'))),
             ('0.4: verificar PASA sella', os.path.isfile(sello) and not os.path.isfile(os.path.join(sal, 'sello_pendiente.json'))),
             ('0.4: datacenter igual → no exportar', hace_falta(supa, sello, cache, out=lambda *_: None) == 0)]
    fake = {('cotizaciones', 'a'): {'numero': 'NMa', 'neto': 100, 'ivaTotal': 10.5, 'total': 110.5, 'items': [{'codigo': '1', 'cantidad': 1, 'precio': 100, 'neto': 100}]},
            ('cotizaciones', 'b'): {'numero': 'NMb', 'neto': 100, 'ivaTotal': 10.5, 'total': 110.5, 'items': [{'codigo': '1', 'cantidad': 1, 'precio': 100, 'neto': 100}]}}
    fdc = {'comercial.cotizacion': [{'id': 'a', 'neto': 100.0, 'iva': 10.5, 'total': 110.5}, {'id': 'b', 'neto': 120, 'iva': 12.6, 'total': 132.6}],
           'comercial.cotizacion_item': [{'cotizacion_id': 'a', 'n': 0, 'codigo': '1', 'cantidad': 1, 'precio': 100, 'neto': 100},
                                         {'cotizacion_id': 'b', 'n': 0, 'codigo': '1', 'cantidad': 1, 'precio': 120, 'neto': 120}]}
    imp = importes(fake, lambda sql: fdc[sql.split(' FROM ')[1].strip()])
    casos.append(('0.6: importes iguales no se informan', not any(c['id'] == 'a' for c in imp)))
    casos.append(('0.6: neto, IVA, total e ítems distintos se informan', any(c['id'] == 'b' and set(c['campos']) == {'neto', 'ivaTotal', 'total', 'items'} for c in imp)))
    casos.append(('0.6: preparar deja importes.json', os.path.isfile(os.path.join(sal, 'importes.json'))))
    dc['comercial.oportunidad'][0]['actualizado'] = '2026-12-09'
    casos.append(('0.4: datacenter cambió → exportar', hace_falta(supa, sello, cache, out=lambda *_: None) == 2))
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest crm_desde_datacenter: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k: a[a.index(k) + 1] if k in a else None
    if '--autotest' in a:
        sys.exit(autotest())
    if a and a[0] == 'preparar' and arg('--crm') and arg('--salida'):
        sys.exit(preparar(arg('--crm'), arg('--salida'), _espejo(), arg('--versiones')))
    if a and a[0] == 'verificar' and arg('--crm') and arg('--salida'):
        sys.exit(verificar(arg('--crm'), arg('--salida')))
    if a and a[0] == 'hace-falta':
        sys.exit(hace_falta(_espejo()))
    print(__doc__); sys.exit(2)
