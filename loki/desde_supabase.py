#!/usr/bin/env python3
"""desde_supabase.py 0.1 · 28/11/2026 · los motores de Loki leen del datacenter (Regla 0 de Nicolás, notas PM-s y PM-t).

Arma una base local (SQLite) SOLO con datos de Supabase, con las tablas y columnas que cada motor espera (mismo nombre que
en Turso), y corre los motores sobre esa base con LOKI_SQL_LOCAL. Los motores no cambian. Al final compara lo calculado con
lo publicado en Supabase y, con --escribir, lo publica con el Espejo (verificado fila por fila, queda en control.registro).

Motores que ya pueden correr desde el datacenter: puntaje y portada (leen crm, rec_cliente, cue_cuentas, pun_fichas).
Cuentas y recompra siguen en Turso hasta que el PM publique su limpieza en Supabase (nota bh).
0.2 (30/11, «hacelo» de Nicolás): Turso quedó de archivo, así que la tabla crm se arma desde comercial.* (oportunidad, cotizacion,
cotizacion_item, historial, muestra: lo vigente) sobre la foto cruda comercial.crm_ficha del 28/11 para lo que falta. Sin esto
la portada quedaba del 27/11 («no es de hoy»).

Uso (python3 -I):  desde_supabase.py correr [--hoy AAAA-MM-DD] [--escribir] [--base RUTA.sqlite] · desde_supabase.py --autotest
"""
import datetime as D, importlib.util, json, os, re, sqlite3, subprocess, sys, tempfile

VERSION = 'desde_supabase 0.2 · 2026-11-30'
AQUI = os.path.dirname(os.path.abspath(__file__))
EXTRA = {'dueno', 'mudado', 'cuit11', 'foto'}          # columnas que agregó la mudanza: no son del motor
# tabla que espera el motor → origen en Supabase
ORIGEN = {'rec_cliente': 'motores.recompra_cliente', 'cue_cuentas': 'clientes.cuenta', 'pun_fichas': 'motores.puntaje'}
MOTORES = ['puntaje.py', 'portada.py']                  # en orden: portada lee el pun_fichas que deja puntaje
SALIDA = {'puntaje.py': ('pun_fichas', 'motores.puntaje'), 'portada.py': ('por_dia', 'motores.portada')}


def _mod(nombre):
    sp = importlib.util.spec_from_file_location(nombre[:-3], os.path.join(AQUI, nombre))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _json(x):
    if isinstance(x, dict):
        return x
    try:
        d = json.loads(x) if isinstance(x, str) and x.strip().startswith('{') else {}
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def _pon(d, k, v):
    if v is not None:
        d[k] = v


def docs_comercial(supa):
    """0.2 (30/11): documentos del CRM armados desde comercial.* (lo vigente, lo escribe Loki), sobre la foto cruda
    comercial.crm_ficha (28/11) para los campos que comercial.* no tiene. Lo que esté en comercial.* manda."""
    foto = {(f['coleccion'], f['id']): _json(f['data']) for f in
            supa("SELECT coleccion, id, data::text AS data FROM comercial.crm_ficha WHERE coleccion IN ('oportunidades','cotizaciones','muestras')")}
    hist, items = {}, {}
    for h in supa('SELECT oportunidad_id, n, t, txt FROM comercial.historial ORDER BY oportunidad_id, n'):
        hist.setdefault(h['oportunidad_id'], []).append({'t': h['t'], 'txt': h['txt']})
    for i in supa('SELECT cotizacion_id, n, codigo, articulo, descripcion, marca, cantidad, precio FROM comercial.cotizacion_item ORDER BY cotizacion_id, n'):
        items.setdefault(i['cotizacion_id'], []).append({k: i[k] for k in ('codigo', 'articulo', 'descripcion', 'marca', 'cantidad', 'precio')})
    out = {}
    for o in supa('SELECT * FROM comercial.oportunidad'):
        d = dict(foto.get(('oportunidades', o['id']), {}))
        d.update(_json(o.get('extra')))
        for k, col in (('empresa', 'empresa'), ('etapa', 'etapa'), ('contacto', 'contacto'), ('telefono', 'telefono'), ('email', 'email'),
                       ('productos', 'productos'), ('notas', 'notas'), ('cuit', 'cuit'), ('monto', 'monto')):
            _pon(d, k, o.get(col))
        d['proximaAccion'] = o.get('proxima_accion') or ''
        d['proximaFecha'] = o.get('proxima_fecha') or ''
        d['ultimoContacto'] = o.get('ultimo_contacto') or ''
        d['archivada'] = bool(o.get('archivada'))
        if o.get('no_prospectar'):
            d['noProspectar'] = 'si'
        elif d.get('noProspectar') == 'si':
            d['noProspectar'] = 'no'
        if o['id'] in hist:
            d['historial'] = hist[o['id']]
        out[('oportunidades', o['id'])] = d
    for c in supa('SELECT * FROM comercial.cotizacion'):
        d = dict(foto.get(('cotizaciones', c['id']), {}))
        for k, col in (('numero', 'numero'), ('oportunidadId', 'oportunidad_id'), ('cliente', 'cliente'), ('estado', 'estado'), ('fecha', 'fecha'),
                       ('fechaGanada', 'fecha_ganada'), ('familia', 'familia'), ('total', 'total')):
            _pon(d, k, c.get(col))
        d['archivada'] = bool(c.get('archivada'))
        if c['id'] in items:
            d['items'] = items[c['id']]
        op = dict(d.get('hz_operacion') or {})
        for k in ('pago', 'despacho', 'entrega'):
            _pon(op, k, c.get(k))
        if str(c.get('pedido') or '').lower() in ('true', '1', 'si'):
            op['pedidoConfirmado'] = True
        if op:
            d['hz_operacion'] = op
        out[('cotizaciones', c['id'])] = d
    for m in supa('SELECT * FROM comercial.muestra'):
        d = dict(foto.get(('muestras', m['id']), {}))
        for k, col in (('oportunidadId', 'oportunidad_id'), ('productos', 'productos'), ('estado', 'estado')):
            _pon(d, k, m.get(col))
        out[('muestras', m['id'])] = d
    return [(col, i, json.dumps(d, ensure_ascii=False, default=str)) for (col, i), d in out.items()]


def armar(base, supa):
    """Base local con crm (documentos del CRM desde comercial.*, sin datos bancarios) y las tablas de ORIGEN."""
    c = sqlite3.connect(base)
    c.execute('CREATE TABLE crm (coleccion TEXT, id TEXT, data TEXT, PRIMARY KEY (coleccion, id))')
    filas = docs_comercial(supa)
    c.executemany('INSERT INTO crm VALUES (?,?,?)', filas)
    n = {'crm': len(filas)}
    for t, o in ORIGEN.items():
        esq, tab = o.split('.')
        cols = [r['column_name'] for r in supa(f"SELECT column_name FROM information_schema.columns WHERE table_schema='{esq}' "
                                                f"AND table_name='{tab}' ORDER BY ordinal_position") if r['column_name'] not in EXTRA]
        c.execute(f'CREATE TABLE {t} ({", ".join(chr(34) + x + chr(34) for x in cols)})')
        rows = supa(f'SELECT {", ".join(chr(34) + x + chr(34) for x in cols)} FROM {o}')
        c.executemany(f'INSERT INTO {t} VALUES ({",".join("?" * len(cols))})',
                      [tuple(json.dumps(r[x], ensure_ascii=False) if isinstance(r[x], (dict, list)) else r[x] for x in cols) for r in rows])
        n[t] = len(rows)
    c.commit()
    c.close()
    return n


def correr(hoy, escribir=False, base=None):
    E = _mod('espejo.py')
    base = base or os.path.join(tempfile.mkdtemp(prefix='loki_dc_'), 'datacenter.sqlite')
    n = armar(base, E.supa)
    env = dict(os.environ, LOKI_SQL_LOCAL=base)
    print(f'{VERSION} · base armada solo desde Supabase: ' + ' · '.join(f'{k} {v}' for k, v in n.items()))
    malas = 0
    for m in MOTORES:
        r = subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(AQUI, m), 'correr', '--hoy', hoy,
                            '--loki', os.path.join(AQUI, 'loki_sql.py')], capture_output=True, text=True, cwd=AQUI, env=env)
        if r.returncode:
            print(f'  {m:11} FALLA · {(r.stderr or r.stdout)[-300:]}')
            return 1
        t, dest = SALIDA[m]
        c = sqlite3.connect(base)
        cur = c.execute(f'SELECT * FROM {t}')
        cols = [d[0] for d in cur.description]
        filas = [dict(zip(cols, x)) for x in cur.fetchall()]
        c.close()
        comunes = [x for x in cols if x in E.columnas_supa(dest)]
        actual = E.supa(f'SELECT {", ".join(chr(34) + x + chr(34) for x in comunes)} FROM {dest}')
        ig, a, b = E.comparar(filas, actual, comunes)
        estado = 'IGUAL A SUPABASE' if not a and not b else f'CAMBIA ({a} nuevas/cambiadas, {b} salen)'
        if escribir and (a or b):
            h, sql = E.sql_publicar(dest, filas, E.columnas_supa(dest), m[:-3], f'{m[:-3]} desde Supabase · {VERSION}', hoy, origen='Supabase (desde_supabase)')
            E.supa(sql, solo_lectura=False)
            despues = E.supa(f'SELECT {", ".join(chr(34) + x + chr(34) for x in comunes)} FROM {dest}')
            _, a2, b2 = E.comparar(filas, despues, comunes)
            estado = 'PUBLICADO PASA' if not a2 and not b2 else 'PUBLICADO FALLA'
            malas += bool(a2 or b2)
        print(f'  {m:11} → {t:11} {len(filas):4} filas · {estado} · {r.stdout.strip().splitlines()[-1][:120]}')
    print('RESUMEN ' + json.dumps({'base': base, 'falla': malas}))
    return 1 if malas else 0


def autotest():
    d = tempfile.mkdtemp(prefix='loki_dc_test_')
    base = os.path.join(d, 'b.sqlite')
    datos = {
        "comercial.crm_ficha": [{'coleccion': 'oportunidades', 'id': 'o1', 'data': '{"empresa": "X", "decisor": "si", "etapa": "contactado", "noProspectar": "si"}'},
                                {'coleccion': 'cotizaciones', 'id': 'c1', 'data': '{"estado": "borrador", "hz_operacion": {"transporte": "T"}}'}],
        'comercial.oportunidad': [{'id': 'o1', 'empresa': 'X', 'etapa': 'cotizado', 'proxima_fecha': '2026-12-03', 'proxima_accion': 'Llamar',
                                   'ultimo_contacto': '2026-11-27', 'archivada': 0, 'no_prospectar': 0, 'extra': '{"plazo": "30"}'}],
        'comercial.historial': [{'oportunidad_id': 'o1', 'n': 1, 't': '2026-11-27', 'txt': 'Contacto registrado'}],
        'comercial.cotizacion_item': [{'cotizacion_id': 'c2', 'n': 1, 'codigo': 'A', 'articulo': 'ONT HG6145F', 'descripcion': '', 'marca': 'FH', 'cantidad': 10, 'precio': 1}],
        'comercial.cotizacion': [{'id': 'c1', 'oportunidad_id': 'o1', 'estado': 'enviada', 'archivada': 0, 'pedido': 'True', 'despacho': 'pendiente', 'total': 5.0},
                                 {'id': 'c2', 'oportunidad_id': 'o1', 'estado': 'enviada', 'archivada': 1, 'pedido': None, 'total': 7.0}],
        'comercial.muestra': [],
        'motores.recompra_cliente': [{'cuit': '30', 'estado': 'Le toca', 'mudado': '2026-11-28', 'dueno': 'loki'}],
        'clientes.cuenta': [{'clave': 'k', 'cuit': '30', 'trabajar': 1, 'cuit11': '30', 'dueno': 'loki'}],
        'motores.puntaje': [{'crm_id': 'o1', 's': 50, 'foto': 'x'}],
    }

    def supa(sql):
        if 'information_schema' in sql:
            t = [k for k in datos if f"table_name='{k.split('.')[1]}'" in sql][0]
            return [{'column_name': c} for c in datos[t][0]]
        t = max((k for k in datos if re.search(re.escape(k) + r'\b', sql)), key=len)
        return datos[t]
    n = armar(base, supa)
    c = sqlite3.connect(base)
    doc = {(r[0], r[1]): json.loads(r[2]) for r in c.execute('SELECT * FROM crm')}
    o1, c1, c2 = doc[('oportunidades', 'o1')], doc[('cotizaciones', 'c1')], doc[('cotizaciones', 'c2')]
    casos = [('crm armado desde comercial.*', n['crm'] == 3),
             ('manda comercial.*: etapa, fecha y acción de hoy', o1['etapa'] == 'cotizado' and o1['proximaFecha'] == '2026-12-03' and o1['proximaAccion'] == 'Llamar'),
             ('la foto cruda completa lo que comercial.* no tiene (decisor) y extra suma (plazo)', o1.get('decisor') == 'si' and o1.get('plazo') == '30'),
             ('no prospectar sacado en comercial.* se respeta', o1.get('noProspectar') != 'si'),
             ('historial desde comercial.historial', o1['historial'] == [{'t': '2026-11-27', 'txt': 'Contacto registrado'}]),
             ('cotización: estado vigente, operación unida y pedido confirmado',
              c1['estado'] == 'enviada' and c1['hz_operacion'] == {'transporte': 'T', 'despacho': 'pendiente', 'pedidoConfirmado': True}),
             ('cotización nueva sin foto (como NM63) entra con sus ítems y archivada como bool', c2['items'][0]['articulo'] == 'ONT HG6145F' and c2['archivada'] is True),
             ('columnas de la mudanza fuera', [x[1] for x in c.execute('PRAGMA table_info(rec_cliente)')] == ['cuit', 'estado']),
             ('cuentas sin cuit11 ni dueño', 'cuit11' not in [x[1] for x in c.execute('PRAGMA table_info(cue_cuentas)')]),
             ('pun_fichas para la portada', c.execute('SELECT s FROM pun_fichas').fetchone()[0] == 50),
             ('solo oportunidades, cotizaciones y muestras (sin config bancaria)', 'config' not in json.dumps(datos['comercial.crm_ficha']))]
    c.close()
    ok = sum(b for _, b in casos)
    for x, b in casos:
        print(('  OK    ' if b else '  FALLA ') + x)
    print(f'autotest desde_supabase: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    if '--autotest' in a:
        sys.exit(autotest())
    if a[:1] == ['correr']:
        hoy = arg('--hoy') or D.datetime.now(D.timezone(D.timedelta(hours=-3))).date().isoformat()
        sys.exit(correr(hoy, '--escribir' in a, arg('--base')))
    print(__doc__)
