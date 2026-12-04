#!/usr/bin/env python3
"""stockfish_supa.py 0.2 · 04/12/2026 · Stockfish VALOR sobre el datacenter (Nicolás 01/12: «armen el motor»).
0.2 (04/12, nota fy): ventas solo de Horizon, y de SUR TECHNOLOGY desde el 27/11 (empresa_fin.py).

Misma regla que el Stockfish auditor 2.6 del CRM (valor_cuentas, código en conocimiento.documento 'stockfish_auditor_2.6'):
el número es el VALOR de la cuenta, no la chance de cerrar. Cinco componentes, cada uno = percentil dentro de las cuentas
sin restricción × peso:
  compras24  40  USD netos de NC en 730 días, sin diferencia de cambio, ARS al TC del comprobante
  recencia   20  días desde la última compra (menos = mejor)
  frecuencia 15  facturas (F/ANT) en 730 días sin las anuladas por NC
  amplitud   10  familias + marcas compradas (histórico)
  abierta    15  USD con IVA de cotizaciones vivas (vigentes o vencidas sin estado)
Cuentas archivadas, no prospectar u otro vendedor: sin valor (motivo).

Diferencia con el 2.6: lee Supabase en vez de la exportación del CRM. Ventas = biblioteca.ventas (R10 por línea);
fichas y cotizaciones = comercial.*; cuenta = la ficha del CRM (clientes.cuenta CUIT → crm_id), y si el CUIT no tiene
ficha, la cuenta es el CUIT (como el 2.6, que también puntúa clientes sin ficha).

Uso:
  python -I -X utf8 stockfish_supa.py [--hoy AAAA-MM-DD]            en seco: calcula y compara con la última foto cargada
  python -I -X utf8 stockfish_supa.py --escribir                    graba la foto de hoy en motores.stockfish_valor (rol loki)
  python -I -X utf8 stockfish_supa.py --autotest
"""
import collections, datetime, importlib.util, json, os, re, sys

VERSION = '0.2'
REGLA = '2.6'
PESOS = {'compras24': 40, 'recencia': 20, 'frecuencia': 15, 'amplitud': 10, 'abierta': 15}
VENTANA = 730
INTERNO = '30714931616'
VIVAS = ('borrador', 'enviada', 'espera_decision', 'espera_aprobacion')
DIF_CAMBIO = ('NDVDC', 'NCVDC')
NOTAS_CREDITO = ('NCVEE', 'NCV', 'FCENCVTAELEC')
ANTICIPO = ('FACTANTI',)


def tipo(doc):
    t = (doc or '').split(' - ')[0].strip()
    if t in DIF_CAMBIO:
        return 'DC'
    if t in NOTAS_CREDITO:
        return 'NC'
    if t.startswith('ND'):
        return 'ND'
    if t in ANTICIPO:
        return 'ANT'
    return 'F'


def num(x):
    try:
        return float(str(x).replace(',', '.'))
    except (TypeError, ValueError):
        return 0.0


def dig(s):
    return re.sub(r'\D', '', str(s or ''))


def usd(r):
    imp = num(r['importe'])
    if (r.get('moneda') or '').lower().startswith('d'):
        return imp
    tc = num(r.get('cotizacion_tc'))
    return imp / tc if tc > 1 else 0.0


def armar(ventas, fichas, cuenta_de, cotizaciones, hoy, bloqueo=None):
    """ventas: filas de biblioteca.ventas · fichas: crm_id → {restricciones} · cuenta_de: cuit11 → crm_id ·
    cotizaciones: filas de comercial.cotizacion. Devuelve {cuenta: datos} y {cuenta: restricciones}."""
    d_hoy = datetime.date.fromisoformat(hoy)
    desde = (d_hoy - datetime.timedelta(days=VENTANA)).isoformat()
    key = lambda c: cuenta_de.get(c) or f'cuit:{c}'
    lineas = collections.defaultdict(list)
    for r in ventas:
        c = dig(r['cuit'])
        if len(c) != 11 or c == INTERNO or (r['fecha'] or '') > hoy:
            continue
        lineas[key(c)].append(r)
    restr = {k: v for k, v in fichas.items() if v}
    for c, motivo in (bloqueo or {}).items():      # clientes.cuenta trabajar=0 (D07 + CRM): sin valor aunque no tenga ficha
        restr.setdefault(key(c), ['noTrabajar: ' + motivo])
    datos = {}
    for k, ls in lineas.items():
        if k in restr:
            continue
        en24 = [r for r in ls if r['fecha'] >= desde and tipo(r['doc']) != 'DC']
        compras24 = sum(usd(r) for r in en24)
        # comprobantes: total por documento; una NC anula una factura anterior de igual monto (regla V23 del 2.6)
        tot = collections.defaultdict(float); fecha = {}; tip = {}
        for r in ls:
            t = tipo(r['doc'])
            if t == 'DC':
                continue
            tot[r['doc']] += usd(r); fecha[r['doc']] = r['fecha']; tip[r['doc']] = t
        facts = sorted((fecha[d], d) for d in tot if tip[d] in ('F', 'ANT') and tot[d] > 0)
        anuladas = set()
        for f_nc, nc in sorted((fecha[d], d) for d in tot if tip[d] == 'NC'):
            for f_fa, fa in reversed(facts):
                if fa not in anuladas and f_fa <= f_nc and abs(abs(tot[nc]) - tot[fa]) <= 0.01 * max(abs(tot[nc]), tot[fa]):
                    anuladas.add(fa); break
        validas = [(f, d) for f, d in facts if d not in anuladas]
        ultima = validas[-1][0] if validas else None
        datos[k] = {'compras24': round(compras24, 2),
                    'recencia': (d_hoy - datetime.date.fromisoformat(ultima[:10])).days if ultima else None,
                    'frecuencia': sum(1 for f, d in validas if f >= desde),
                    'amplitud': len({r['familia'] for r in ls if (r.get('familia') or '').strip()})
                                + len({r['marca'] for r in ls if (r.get('marca') or '').strip()}),
                    'abierta': 0.0}
    for q in cotizaciones:
        if (q.get('estado') or '') not in VIVAS or q.get('archivada'):
            continue
        k = q.get('oportunidad_id') if q.get('oportunidad_id') in fichas else key(dig(q.get('cuit11') or q.get('cuit')))
        if k in restr:
            continue
        d = datos.setdefault(k, {'compras24': 0.0, 'recencia': None, 'frecuencia': 0, 'amplitud': 0, 'abierta': 0.0})
        d['abierta'] = round(d['abierta'] + num(q.get('total')), 2)
    return datos, restr


def puntuar(datos, restr):
    """Igual que valor_cuentas del 2.6: percentil (peor + medio empate) / n × peso; 0 o vacío = 0 puntos."""
    def pct(comp, v, menor_mejor=False):
        if v is None or (not menor_mejor and v <= 0):
            return 0.0
        vals = [x[comp] for x in datos.values() if x[comp] is not None and (menor_mejor or x[comp] > 0)]
        peor = sum(1 for x in vals if (x > v if menor_mejor else x < v)); igual = sum(1 for x in vals if x == v)
        return (peor + 0.5 * igual) / len(vals)
    out = {}
    for k, x in sorted(datos.items()):
        comp = {c: {'dato': x[c], 'puntos': round(w * pct(c, x[c], c == 'recencia'), 1), 'max': w} for c, w in PESOS.items()}
        out[k] = {'valor': int(round(sum(v['puntos'] for v in comp.values()))), 'componentes': comp}
    for k, r in sorted(restr.items()):
        out[k] = {'valor': None, 'motivo': r}
    return out


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.join(os.path.expanduser('~'), '.loki', 'espejo.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def _regla():
    """empresa_fin.py (regla única: Horizon + SUR desde el 27/11), al lado de este script."""
    sp = importlib.util.spec_from_file_location('empresa_fin', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'empresa_fin.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def leer(E):
    ventas = E.supa('SELECT fecha, cuit, doc, importe, moneda, cotizacion_tc, familia, marca FROM biblioteca.ventas WHERE '
                    + _regla().sql(), solo_lectura=True)   # solo Horizon (+ SUR desde el 27/11)
    fichas = {}
    for o in E.supa('SELECT id, archivada, no_prospectar, otro_vendedor FROM comercial.oportunidad', solo_lectura=True):
        fichas[o['id']] = sorted(n for n, c in (('archivada', 'archivada'), ('noProspectar', 'no_prospectar'),
                                                ('otroVendedor', 'otro_vendedor')) if int(o.get(c) or 0))
    cuenta_de = {}
    for c in E.supa('SELECT cuit11, crm_id, archivada FROM clientes.cuenta WHERE cuit11 IS NOT NULL AND crm_id IS NOT NULL '
                    'ORDER BY coalesce(archivada,0), crm_id', solo_lectura=True):
        if c['crm_id'] in fichas:
            cuenta_de.setdefault(c['cuit11'], c['crm_id'])     # ficha no archivada primero (como canonica() del 2.6)
    cots = E.supa('SELECT oportunidad_id, cuit, cuit11, estado, total, archivada FROM comercial.cotizacion', solo_lectura=True)
    bloqueo = {c['cuit11']: c['motivo'] or 'no se trabaja' for c in E.supa(
        'SELECT cuit11, motivo FROM clientes.cuenta WHERE cuit11 IS NOT NULL AND trabajar=0', solo_lectura=True)}
    return ventas, fichas, cuenta_de, cots, bloqueo


def comparar(E, nuevo):
    f = E.supa('SELECT max(foto)::text f FROM motores.stockfish_valor', solo_lectura=True)[0]['f']
    viejo = {r['crm_id']: (None if r['valor'] is None else float(r['valor']))
             for r in E.supa(f"SELECT crm_id, valor FROM motores.stockfish_valor WHERE foto='{f}'", solo_lectura=True)}
    comunes = [k for k in nuevo if k in viejo and nuevo[k]['valor'] is not None and viejo[k] is not None]
    if not comunes:
        print(f'sin cuentas comunes con la foto {f}'); return
    a = [viejo[k] for k in comunes]; b = [nuevo[k]['valor'] for k in comunes]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = sum((x - ma) ** 2 for x in a) ** .5; vb = sum((y - mb) ** 2 for y in b) ** .5
    r = cov / (va * vb) if va and vb else 0
    dif = sorted(((abs(nuevo[k]['valor'] - viejo[k]), k) for k in comunes), reverse=True)
    top = lambda d: {k for k, _ in sorted(d.items(), key=lambda x: -x[1])[:20]}
    t_v = top({k: viejo[k] for k in comunes}); t_n = top({k: nuevo[k]['valor'] for k in comunes})
    print(f'COMPARACIÓN con la foto {f} (CRM, regla 2.6): {len(comunes)} cuentas comunes · correlación {r:.2f} · '
          f'diferencia media {sum(d for d, _ in dif) / len(dif):.1f} pts · iguales {sum(1 for d, _ in dif if d == 0)} · '
          f'top 20 compartido {len(t_v & t_n)}/20')
    print('  mayores diferencias:', ', '.join(f'{k} {viejo[k]:.0f}→{nuevo[k]["valor"]}' for _, k in dif[:6]))


def escribir(E, hoy, val):
    L = E.lit
    vals = ', '.join(f"('{hoy}', {L(k)}, {'NULL' if v['valor'] is None else v['valor']}, "
                     f"{L(json.dumps({x: y for x, y in v.items() if x != 'valor'}, ensure_ascii=False))}::jsonb)" for k, v in val.items())
    fuente = f'stockfish_supa {VERSION} (regla 2.6) sobre biblioteca.ventas + comercial.*'
    E.supa('BEGIN; SET LOCAL ROLE loki; '
           f"DELETE FROM motores.stockfish_valor WHERE foto='{hoy}'; "
           f'INSERT INTO motores.stockfish_valor (foto, crm_id, valor, componentes) VALUES {vals}; '
           f"UPDATE motores.stockfish_valor s SET version={L(REGLA + '/' + VERSION)}, pesos={L(json.dumps(PESOS))}::jsonb, fuente={L(fuente)}, "
           "cuit11=CASE WHEN s.crm_id LIKE 'cuit:%' THEN substr(s.crm_id,6) ELSE nullif(o.cuit11,'') END, empresa=o.empresa "
           f"FROM (SELECT s2.crm_id, o2.cuit11, o2.empresa FROM motores.stockfish_valor s2 LEFT JOIN comercial.oportunidad o2 ON o2.id=s2.crm_id "
           f"WHERE s2.foto='{hoy}') o WHERE o.crm_id=s.crm_id AND s.foto='{hoy}'; "
           "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
           f"(now(), 'loki', 'motores.stockfish_valor', 'insert', '{hoy}', 'stockfish_supa', '{VERSION}', {len(val)}, "
           f"{L(json.dumps({'regla': REGLA}))}::jsonb); COMMIT;", solo_lectura=False)
    r = E.supa(f"SELECT count(*) n, count(valor) con_valor, count(cuit11) con_cuit FROM motores.stockfish_valor WHERE foto='{hoy}'", solo_lectura=True)[0]
    ok = int(r['n']) == len(val) and int(r['con_valor']) == sum(1 for v in val.values() if v['valor'] is not None)
    print(f"escrito foto {hoy}: {r} · {'PASA' if ok else 'FALLA'}")


def autotest():
    v = [{'fecha': '2026-10-01', 'cuit': '30-11111111-1', 'doc': 'FACTVENELEC - 1', 'importe': '1000', 'moneda': 'Dólares', 'cotizacion_tc': '1', 'familia': 'FTTH', 'marca': 'FiberHome'},
         {'fecha': '2026-10-05', 'cuit': '30-11111111-1', 'doc': 'NCVEE - 1', 'importe': '-1000', 'moneda': 'Dólares', 'cotizacion_tc': '1', 'familia': 'FTTH', 'marca': 'FiberHome'},
         {'fecha': '2026-09-01', 'cuit': '30-11111111-1', 'doc': 'FACTVENELEC - 2', 'importe': '500', 'moneda': 'Dólares', 'cotizacion_tc': '1', 'familia': 'Fibra', 'marca': 'FiberHome'},
         {'fecha': '2026-09-02', 'cuit': '30-11111111-1', 'doc': 'NDVDC - 9', 'importe': '77', 'moneda': 'Dólares', 'cotizacion_tc': '1', 'familia': '', 'marca': ''},
         {'fecha': '2025-01-01', 'cuit': '30-22222222-2', 'doc': 'FACTVENELEC - 3', 'importe': '1500000', 'moneda': 'Pesos', 'cotizacion_tc': '1000', 'familia': 'ONU', 'marca': 'Huawei'},
         {'fecha': '2026-11-01', 'cuit': '30-33333333-3', 'doc': 'FACTVENELEC - 4', 'importe': '9', 'moneda': 'Dólares', 'cotizacion_tc': '1', 'familia': 'X', 'marca': 'Y'},
         {'fecha': '2026-11-01', 'cuit': '30-71493161-6', 'doc': 'FACTVENELEC - 5', 'importe': '9', 'moneda': 'Dólares', 'cotizacion_tc': '1', 'familia': 'X', 'marca': 'Y'}]
    fichas = {'a': [], 'c': ['otroVendedor']}
    datos, restr = armar(v, fichas, {'30111111111': 'a', '30333333333': 'c'}, [{'oportunidad_id': 'a', 'estado': 'enviada', 'total': 300}],
                         '2026-12-01', {'30222222222': 'D07: no prospectar (x)'})
    val = puntuar(datos, restr)
    a = datos['a']
    casos = [('NC anula la factura de igual monto', a['frecuencia'] == 1),
             ('compras netas sin dif. de cambio', a['compras24'] == 500),
             ('recencia desde la factura válida', a['recencia'] == 91),
             ('amplitud familias + marcas', a['amplitud'] == 3),
             ('abierta suma cotización viva', a['abierta'] == 300),

             ('sin ficha = cuenta por CUIT', 'cuit:30222222222' in val),
             ('D07 sin ficha queda sin valor', val['cuit:30222222222']['valor'] is None),
             ('otro vendedor sin valor', val['c']['valor'] is None and val['c']['motivo'] == ['otroVendedor']),
             ('Horizon fuera', not any('30714931616' in k for k in val)),
             ('valor 0-100', all(0 <= x['valor'] <= 100 for x in val.values() if x['valor'] is not None))]
    for n, b in casos:
        print(('  OK    ' if b else '  FALLA ') + n)
    ok = sum(b for _, b in casos)
    print(f'autotest stockfish_supa: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    hoy = a[a.index('--hoy') + 1] if '--hoy' in a else (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=3)).date().isoformat()
    E = _espejo()
    ventas, fichas, cuenta_de, cots, bloqueo = leer(E)
    datos, restr = armar(ventas, fichas, cuenta_de, cots, hoy, bloqueo)
    val = puntuar(datos, restr)
    pos = sum(1 for v in val.values() if v['valor'])
    print(f'STOCKFISH VALOR {VERSION} (regla {REGLA}) · hoy {hoy} · {len(ventas)} líneas de venta · {len(val)} cuentas '
          f'({len(datos)} elegibles, {len(restr)} con restricción) · {pos} con valor>0')
    comparar(E, val)
    if '--escribir' in a:
        escribir(E, hoy, val)
    else:
        print('en seco: no se escribió nada (--escribir para grabar la foto de hoy)')
