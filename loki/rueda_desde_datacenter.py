#!/usr/bin/env python3
"""rueda_desde_datacenter.py 0.1 · 07/12/2026 · la rueda del CRM toma su orden del datacenter (copia diaria).

Nicolás 07/12: «vos deberías leer el datacenter» → «Sí, copia diaria». El orden único de contacto vive en motores.contactar
(contactar.py del PM, nota gm: niveles FiberHome → fibra → ONU → resto y, dentro de cada nivel, P(compra 30 d) de
plan_venta 0.1). La página del CRM no lee Supabase: cada mañana este motor arma config/ruedaOrden y Loki lo escribe en el
CRM (5SPm) por ArtifactData. El CRM es la vista; no decide nada.

Qué arma (config/ruedaOrden):
  · items: fichas del CRM en el orden de motores.contactar (fecha más nueva), con nivel, P, motivo y qué ofrecer
    (plan_venta.oferta: última línea + la más comprada, sin HFC ni discontinuados → reemplazo FTTH).
  · Fuera (lee el datacenter, no le pide nada al PM): posventa = cotización ganada sin entregar o ganada hace ≤ 30 días
    (comercial.cotizacion), igual que plan_venta; cuentas que no se trabajan (clientes.cuenta trabajar=0); CUIT sin ficha
    en el CRM (van a sinFicha, para crearlas).
  · La página (bloque hz-rueda, v. rueda 1.1) usa items después del arrastre del cupo y de las que vuelven por ruedaFecha,
    y solo si el documento tiene ≤ 3 días; si no, sigue con el orden viejo (contacto más viejo).
Auditor: R1 la fecha de motores.contactar tiene ≤ 3 días · R2 cada item es una ficha del CRM exportado · R3 sin repetidos ·
R4 ningún item en posventa ni excluido · R5 al menos 1 item. Con PASA escribe el manifiesto del Publicador (guardia G02:
set + file_path, < 3 h), como crm_desde_datacenter.

Uso (python -I):  rueda_desde_datacenter.py preparar --crm DIR_OPORTUNIDADES --salida DIR [--hoy AAAA-MM-DD]
                  rueda_desde_datacenter.py verificar --leido ARCHIVO.json --salida DIR
                  rueda_desde_datacenter.py --autotest
"""
import datetime as D, glob, hashlib, importlib.util, json, os, re, sys

VERSION = 'rueda_desde_datacenter 0.1 · 2026-12-07'
AQUI = os.path.dirname(os.path.abspath(__file__))
MANIFIESTO = os.path.expanduser('~/.cache/loki-publicador/manifiesto.json')
VOLATIL = {'actualizado', 'generado'}
TOPE_DIAS = 3
c11 = lambda c: re.sub(r'\D', '', str(c or ''))
fd = lambda s: D.date.fromisoformat(str(s)[:10]) if str(s or '')[:4].isdigit() else None


def canon(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: canon(v) for k, v in x.items()}
    if isinstance(x, list):
        return [canon(v) for v in x]
    return x


def huella(doc):
    """La misma huella que la guardia G02 (sin campos volátiles)."""
    d = canon({k: v for k, v in doc.items() if k not in VOLATIL})
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()[:16]


def posventa(cots, hoy):
    """CUIT con cotización ganada sin entregar o ganada hace ≤ 30 días."""
    out = set()
    for c in cots:
        if str(c.get('estado')) not in ('aceptada', 'ganada'):
            continue
        fg = fd(c.get('fecha_ganada'))
        if str(c.get('entrega') or 'pendiente').startswith('pendiente') or (fg and (hoy - fg).days <= 30):
            out.add(c11(c.get('cuit11') or c.get('cuit')))
    return out


def texto_oferta(of):
    return ' + '.join(o['linea'] + (f" ({o['ultimo_modelo']})" if o.get('ultimo_modelo') else '') for o in of)


def armar(contactar, fichas, cots, excl, ofertas, hoy):
    """contactar: filas de motores.contactar (una fecha) · fichas: {crm_id: doc del CRM} · ofertas: {cuit: [oferta]}."""
    pv = posventa(cots, hoy)
    por_cuit = {}
    for f in fichas.values():
        if c11(f.get('cuit')) and not f.get('archivada'):
            por_cuit.setdefault(c11(f.get('cuit')), f.get('id'))
    items, sin, fuera, ya = [], [], {'posventa': [], 'no_se_trabaja': []}, set()
    for r in sorted(contactar, key=lambda r: int(r['orden'])):
        cuit = c11(r['cuit11'])
        if cuit in pv:
            fuera['posventa'].append(r['empresa']); continue
        if cuit in excl:
            fuera['no_se_trabaja'].append(r['empresa']); continue
        fid = r.get('crm_id') if r.get('crm_id') in fichas else por_cuit.get(cuit)
        madre = (fichas.get(fid) or {}).get('unificadaEn')
        if madre and madre in fichas:
            fid = madre
        if not fid:
            sin.append({'cuit': cuit, 'empresa': r['empresa'], 'orden': int(r['orden'])}); continue
        if fid in ya:
            continue
        ya.add(fid)
        items.append({'id': fid, 'cuit': cuit, 'orden': int(r['orden']), 'nivel': r['nivel_nombre'],
                      'p': round(float(r['prob_30d'] or 0), 3), 'motivo': r.get('motivo') or '',
                      'ofrecer': texto_oferta(ofertas.get(cuit) or [])})
    return {'fecha': hoy.isoformat(), 'calculado': str(contactar[0]['calculado']) if contactar else None,
            'fuente': 'motores.contactar (PM, contactar 1.0) + ofertas plan_venta 0.1 + posventa comercial.cotizacion',
            'version': VERSION, 'items': items, 'sinFicha': sin, 'fuera': fuera,
            'generado': D.datetime.now(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')}


def auditar(doc, fichas, cots, excl, hoy):
    pv = posventa(cots, hoy)
    ids = [i['id'] for i in doc['items']]
    cal = fd(doc.get('calculado'))
    r = [('R1 motores.contactar con ≤ 3 días', bool(cal) and (hoy - cal).days <= TOPE_DIAS),
         ('R2 cada item es una ficha del CRM', all(i in fichas for i in ids)),
         ('R3 sin repetidos', len(ids) == len(set(ids))),
         ('R4 ninguno en posventa ni excluido', not any(i['cuit'] in pv or i['cuit'] in excl for i in doc['items'])),
         ('R5 al menos 1 item', len(ids) > 0)]
    return ('PASA' if all(ok for _, ok in r) else 'FALLA'), r


def _mod(nombre, ruta):
    sp = importlib.util.spec_from_file_location(nombre, ruta); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def leer_fichas(dir_crm):
    out = {}
    for p in glob.glob(os.path.join(dir_crm, '*.json')):
        d = json.load(open(p, encoding='utf-8'))
        d = d.get('data', d) if isinstance(d.get('data'), dict) else d
        d.setdefault('id', os.path.basename(p)[:-5])
        out[os.path.basename(p)[:-5]] = d
    return out


def preparar(dir_crm, salida, hoy):
    E = _mod('espejo', os.path.expanduser('~/.loki/espejo.py'))
    q = lambda sql: E.supa(sql, solo_lectura=True)
    contactar = q("SELECT calculado, cuit11, crm_id, empresa, nivel, nivel_nombre, orden, prob_30d, motivo FROM motores.contactar "
                  "WHERE calculado = (SELECT max(calculado) FROM motores.contactar)")
    cots = q("SELECT cuit, cuit11, estado, fecha_ganada, entrega FROM comercial.cotizacion")
    excl = {r['c'] for r in q("SELECT cuit11 c FROM clientes.cuenta WHERE trabajar=0 AND cuit11 IS NOT NULL")}
    PV = _mod('plan_venta', os.path.join(AQUI, 'plan_venta.py'))
    hist, _, _, _ = PV.leer()
    ofertas = {}
    for r in contactar:
        ev = hist.get(c11(r['cuit11']))
        if ev:
            past = [e for e in ev if e['f0'] <= hoy]
            if past:
                ofertas[c11(r['cuit11'])] = PV.oferta(past)
    fichas = leer_fichas(dir_crm)
    doc = armar(contactar, fichas, cots, excl, ofertas, hoy)
    estado, r = auditar(doc, fichas, cots, excl, hoy)
    os.makedirs(salida, exist_ok=True)
    p = os.path.abspath(os.path.join(salida, 'ruedaOrden.json'))
    json.dump(doc, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    man = {'motor': 'rueda_desde_datacenter', 'version': VERSION, 'auditor': estado, 'fallas': [n for n, ok in r if not ok],
           'creado': D.datetime.now(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'),
           'cambios': [{'collection': 'config', 'doc_id': 'ruedaOrden', 'file_path': p, 'sha': huella(doc)}]}
    json.dump(man, open(os.path.join(salida, 'manifiesto.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if estado == 'PASA':
        os.makedirs(os.path.dirname(MANIFIESTO), exist_ok=True)
        json.dump(man, open(MANIFIESTO, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for n, ok in r:
        print(('PASA ' if ok else 'FALLA ') + n)
    print(f"ruedaOrden: {len(doc['items'])} fichas en orden · {len(doc['sinFicha'])} sin ficha · fuera: posventa "
          f"{len(doc['fuera']['posventa'])} ({', '.join(doc['fuera']['posventa'][:6])}) · no se trabajan {len(doc['fuera']['no_se_trabaja'])} · "
          f"contactar del {doc['calculado']} · auditor {estado}" + (f" · escribir config/ruedaOrden con file_path {p}" if estado == 'PASA' else ''))
    for i in doc['items'][:10]:
        print(f"  {i['orden']:>3} {i['id']:<34} {i['nivel']:<10} P {i['p']:.0%} · {i['ofrecer'][:70]}")
    return 0 if estado == 'PASA' else 1


def verificar(leido, salida):
    man = json.load(open(os.path.join(salida, 'manifiesto.json'), encoding='utf-8'))
    d = json.load(open(leido, encoding='utf-8'))
    d = d.get('data', d) if isinstance(d.get('data'), dict) else d
    ok = huella(d) == man['cambios'][0]['sha']
    print(f"config/ruedaOrden releído: huella {'igual' if ok else 'DISTINTA'} → {'PASA' if ok else 'FALLA'}")
    return 0 if ok else 1


def autotest():
    hoy = D.date(2026, 12, 8)
    fichas = {'f-a': {'id': 'f-a', 'cuit': '30-1'}, 'f-b': {'id': 'f-b', 'cuit': '302'}, 'f-c': {'id': 'f-c', 'cuit': '303', 'unificadaEn': 'f-m'},
              'f-m': {'id': 'f-m', 'cuit': '309'}, 'f-x': {'id': 'f-x', 'cuit': '305', 'archivada': True}}
    C = lambda o, cuit, crm=None, cal='2026-12-07': {'calculado': cal, 'cuit11': cuit, 'crm_id': crm, 'empresa': 'E' + cuit, 'nivel': 1,
                                                    'nivel_nombre': 'FiberHome', 'orden': o, 'prob_30d': 0.3, 'motivo': 'm'}
    contactar = [C(1, '304'), C(2, '302'), C(3, '301', 'f-a'), C(4, '303', 'f-c'), C(5, '306'), C(6, '307'), C(7, '305')]
    cots = [{'cuit': '304', 'estado': 'aceptada', 'fecha_ganada': '2026-10-01', 'entrega': 'pendiente'},
            {'cuit': '307', 'estado': 'aceptada', 'fecha_ganada': '2026-12-01', 'entrega': 'confirmado'},
            {'cuit': '302', 'estado': 'aceptada', 'fecha_ganada': '2026-09-01', 'entrega': 'confirmado'}]
    excl = {'306'}
    of = {'302': [{'linea': 'ONU', 'ultimo_modelo': 'Ont X', 'veces': 3}]}
    d = armar(contactar, fichas, cots, excl, of, hoy)
    est, _ = auditar(d, fichas, cots, excl, hoy)
    viejo = armar([C(1, '302', cal='2026-12-01')], fichas, [], set(), {}, hoy)
    pruebas = [
        ('posventa fuera: ganada sin entregar y ganada hace ≤ 30 días', d['fuera']['posventa'] == ['E304', 'E307']),
        ('excluida (trabajar=0) fuera', d['fuera']['no_se_trabaja'] == ['E306']),
        ('orden del datacenter y ficha por CUIT si falta crm_id', [i['id'] for i in d['items']] == ['f-b', 'f-a', 'f-m']),
        ('unificada → se contacta la madre', d['items'][2]['id'] == 'f-m'),
        ('ficha archivada o sin ficha → sinFicha', [s['cuit'] for s in d['sinFicha']] == ['305']),
        ('qué ofrecer viene de plan_venta', d['items'][0]['ofrecer'] == 'ONU (Ont X)'),
        ('auditor PASA', est == 'PASA'),
        ('contactar de hace 7 días → FALLA (R1)', auditar(viejo, fichas, [], set(), hoy)[0] == 'FALLA'),
        ('huella igual sin campos volátiles', huella(d) == huella({**d, 'generado': 'otro'})),
    ]
    for n, ok in pruebas:
        print(('PASA ' if ok else 'FALLA ') + n)
    print(f"autotest {sum(ok for _, ok in pruebas)}/{len(pruebas)}")
    return 0 if all(ok for _, ok in pruebas) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); sys.exit(0)
    if a[0] == '--autotest':
        sys.exit(autotest())
    if a[0] == 'preparar':
        sys.exit(preparar(arg('--crm'), arg('--salida'), fd(arg('--hoy')) or D.date.today()))
    if a[0] == 'verificar':
        sys.exit(verificar(arg('--leido'), arg('--salida')))
