"""registrar.py 0.1 · 01/12/2026 · registra en el datacenter la cotización que armó cotizacion_nm.py (Nicolás 01/12: «Sí, armalo»).

Usa el mismo cot.json del PDF, así el PDF y comercial.* salen del mismo dato y no pueden diferir.
Controles (sin --escribir no toca nada):
  1. NM: formato NMxx, no usado en comercial.cotizacion ni en pm.documento (cotizacionesPM), y igual al próximo libre de
     control.numeracion (si no, AVISO con cuál es).
  2. CUIT con dígito verificador y una oportunidad de ese CUIT en comercial.oportunidad (o la que diga "oportunidad_id").
  3. Totales: neto, IVA y total calculados igual que el PDF; si el json trae "total" se compara.
  4. TC: la fuente tiene que nombrar la fecha de la cotización (BNA del día); AVISO si se aleja más de 3 % del TC de la
     última cotización registrada.
Con --escribir: comercial.cotizacion (estado enviada, vence a 15 días o "vence_dias") + comercial.cotizacion_item +
control.numeracion + control.registro en una transacción con SET LOCAL ROLE loki; relectura; medición cot_entrega
(operacion.medicion) y anotación en la bitácora. Con FALLA no escribe.

Campos opcionales del cot.json para el registro: razon_social, oportunidad_id, marca, familia, vence_dias, notas.
"""
import datetime, importlib.util, json, os, pathlib, re, unicodedata

VERSION = 'registrar 0.1 · 2026-12-01'
_RAIZ = pathlib.Path(__file__).resolve().parents[2]
_LUGARES = (_RAIZ / 'loki', pathlib.Path(os.environ.get('USERPROFILE', '~')) / '.loki')


def _mod(nombre):
    for d in _LUGARES:
        p = d / (nombre + '.py')
        if p.exists():
            sp = importlib.util.spec_from_file_location(nombre, p)
            m = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(m)
            return m
    raise SystemExit(f'FALLA: no encuentro {nombre}.py')


def cuit_ok(c):
    d = re.sub(r'\D', '', c or '')
    if len(d) != 11:
        return None
    s = sum(int(a) * b for a, b in zip(d[:10], (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    v = 11 - s % 11
    v = 0 if v == 11 else (9 if v == 10 else v)
    return d if v == int(d[10]) else None


def totales(items):
    neto = round(sum(round(i['precio'] * i['cant'], 2) for i in items), 2)
    ivas = {}
    for i in items:
        ivas[i['iva']] = ivas.get(i['iva'], 0) + round(i['precio'] * i['cant'], 2)
    iva = round(sum(round(b * p / 100, 2) for p, b in ivas.items()), 2)
    return neto, iva, round(neto + iva, 2)


def slug(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:40]


def iso(f):
    d, m, a = f.split('/')
    return f'{a}-{m.zfill(2)}-{d.zfill(2)}'


def item_fila(i):
    partes = [p.strip() for p in (i.get('sub') or '').split('·')]
    m = re.match(r'(?i)c[oó]d\.?\s*(\S+)', partes[0]) if partes else None
    codigo = m.group(1) if m else None
    resto = partes[1:] if m else partes
    marca = resto[0] if resto and resto[0] else None
    desc = ' · '.join(resto[1:]) or None
    return codigo, marca, desc


def revisar(C, E):
    """Devuelve (fallas, avisos, contexto) sin escribir."""
    F, A, X = [], [], {}
    nm = (C.get('numero') or '').strip().upper()
    m = re.fullmatch(r'NM(\d+)', nm)
    if not m:
        F.append(f'número «{nm}» no es NMxx')
        return F, A, X
    n = int(m.group(1))
    X['nm'], X['n'] = nm, n
    usado = E.supa("SELECT numero, cliente FROM comercial.cotizacion WHERE "
                   f"(regexp_match(numero,'^NM(\\d+)'))[1]::int = {n}", solo_lectura=True)
    if usado:
        F.append(f"{nm} ya está en el CRM: " + ', '.join(f"{u['numero']} ({u['cliente']})" for u in usado))
    pm = E.supa("SELECT data->'cliente'->>'nombre' c FROM pm.documento WHERE coleccion='cotizacionesPM' "
                f"AND data->>'numero' = {E.lit(nm)}", solo_lectura=True)
    if pm:
        F.append(f"{nm} ya lo usó el PM ({pm[0]['c']})")
    num = E.supa("SELECT proximo_libre FROM control.numeracion WHERE serie='NM'", solo_lectura=True)
    X['proximo'] = num[0]['proximo_libre'] if num else None
    if X['proximo'] and n != X['proximo']:
        (F if n < X['proximo'] else A).append(f"control.numeracion dice próximo NM{X['proximo']}")
    # CUIT y oportunidad
    c11 = cuit_ok(C.get('cuit'))
    if not c11:
        F.append(f"CUIT {C.get('cuit')} mal formado o con dígito verificador inválido")
        return F, A, X
    X['cuit11'], X['cuit'] = c11, f'{c11[:2]}-{c11[2:10]}-{c11[10]}'
    if C.get('oportunidad_id'):
        op = E.supa(f"SELECT id, empresa, cuit11 FROM comercial.oportunidad WHERE id={E.lit(C['oportunidad_id'])}", solo_lectura=True)
        if not op:
            F.append(f"oportunidad {C['oportunidad_id']} no existe")
        elif op[0]['cuit11'] and op[0]['cuit11'] != c11:
            A.append(f"la oportunidad {op[0]['id']} es del CUIT {op[0]['cuit11']}, no {c11} (se factura a otro: dejalo en notas)")
    else:
        op = E.supa("SELECT id, empresa, cuit11 FROM comercial.oportunidad WHERE cuit11="
                    f"{E.lit(c11)} AND coalesce(archivada,0)=0 AND unificada_en IS NULL", solo_lectura=True)
        if len(op) != 1:
            F.append(f"{len(op)} oportunidades con CUIT {X['cuit']}: poné \"oportunidad_id\" en el json"
                     + ('' if not op else ' (' + ', '.join(o['id'] for o in op) + ')'))
    if op:
        X['oportunidad_id'], X['empresa'] = op[0]['id'], op[0]['empresa']
    X['cliente'] = C.get('razon_social') or X.get('empresa') or C.get('cliente')
    # totales
    neto, iva, total = totales(C['items'])
    X['neto'], X['iva'], X['total'] = neto, iva, total
    if C.get('total') is not None and abs(float(C['total']) - total) > 0.01:
        F.append(f"total del json {C['total']} ≠ calculado {total}")
    for k, i in enumerate(C['items']):
        if i['cant'] <= 0 or i['iva'] not in (10.5, 21, 0):
            F.append(f"ítem {k + 1}: cantidad {i['cant']} / IVA {i['iva']} raros")
    # TC
    try:
        X['fecha'] = iso(C['fecha'])
    except Exception:
        F.append(f"fecha {C.get('fecha')} no es dd/mm/aaaa")
        return F, A, X
    dm = C['fecha'][:5]
    if dm not in (C.get('tc_fuente') or ''):
        A.append(f"la fuente del TC («{C.get('tc_fuente')}») no nombra el {dm}: ¿es el BNA del día?")
    ult = E.supa("SELECT numero, tc FROM comercial.cotizacion WHERE tc > 0 ORDER BY fecha DESC, numero DESC LIMIT 1", solo_lectura=True)
    if ult and abs(C['tc'] / ult[0]['tc'] - 1) > 0.03:
        A.append(f"TC {C['tc']} se aleja más de 3 % del de la {ult[0]['numero']} ({ult[0]['tc']})")
    return F, A, X


def escribir(C, E, X):
    hoy = datetime.date.today()
    dias = int(C.get('vence_dias') or 15)
    vence = (datetime.date.fromisoformat(X['fecha']) + datetime.timedelta(days=dias)).isoformat()
    cid = f"{X['fecha']}-{slug(C.get('cliente') or X['cliente'])}-{X['nm'].lower()}"
    marca0 = C.get('marca') or item_fila(C['items'][0])[1]
    nota = (C.get('notas') or '') + (f"\nRegistrada {hoy:%d/%m} con cotizacion_nm.py --registrar ({VERSION}); "
                                     f"PDF a nombre de «{C.get('cliente')}», atención {C.get('atencion') or '—'}. "
                                     f"TC {C['tc']} ({C.get('tc_fuente')}).")
    v = lambda s: 'NULL' if s in (None, '') else E.lit(str(s))
    ts = "to_char(now() at time zone 'utc','YYYY-MM-DD\"T\"HH24:MI:SS.MS\"Z\"')"
    filas = []
    for k, i in enumerate(C['items']):
        cod, mar, desc = item_fila(i)
        filas.append(f"({E.lit(cid)}, {k}, {E.lit(X['cuit'])}, {v(cod)}, {E.lit(i['articulo'])}, {v(desc)}, {v(mar)}, "
                     f"{i['cant']}, {i['precio']}, {i['iva']}, {round(i['precio'] * i['cant'], 2)}, {E.lit(X['cuit11'])})")
    det = json.dumps({'via': 'SET LOCAL ROLE loki', 'nm': X['nm'], 'items': len(filas)}, ensure_ascii=False)
    sql = ("BEGIN; SET LOCAL ROLE loki; "
           "INSERT INTO comercial.cotizacion (id, numero, oportunidad_id, cuit, cliente, estado, fecha, vence, revision, marca, "
           "familia, cond_pago, cond_iva, tc, neto, iva, total, archivada, notas, actualizado, cuit11) VALUES ("
           f"{E.lit(cid)}, {E.lit(X['nm'])}, {v(X.get('oportunidad_id'))}, {E.lit(X['cuit'])}, {E.lit(X['cliente'])}, 'enviada', "
           f"'{X['fecha']}', '{vence}', '{vence}', {v(marca0)}, {v(C.get('familia'))}, {v(C.get('condPago'))}, "
           f"{v(C.get('condIva'))}, {C['tc']}, {X['neto']}, {X['iva']}, {X['total']}, 0, {E.lit(nota.strip())}, {ts}, {E.lit(X['cuit11'])}); "
           "INSERT INTO comercial.cotizacion_item (cotizacion_id, n, cuit, codigo, articulo, descripcion, marca, cantidad, precio, "
           "iva, neto, cuit11) VALUES " + ', '.join(filas) + "; "
           f"UPDATE control.numeracion SET ultimo_usado={X['n']}, ultimo_numero={E.lit(X['nm'])}, ultimo_cliente={E.lit(X['cliente'])}, "
           f"ultima_fecha='{X['fecha']}', proximo_libre={X['n'] + 1}, actualizado=now() WHERE serie='NM' AND proximo_libre <= {X['n']}; "
           "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) "
           f"VALUES (now(), 'loki', 'comercial.cotizacion', 'insert', {E.lit(cid)}, 'cotizacion_nm', '0.1', {1 + len(filas)}, "
           f"{E.lit(det)}::jsonb); COMMIT;")
    E.supa(sql, solo_lectura=False)
    r = E.supa(f"SELECT c.numero, c.total, c.vence, count(i.n) n FROM comercial.cotizacion c JOIN comercial.cotizacion_item i "
               f"ON i.cotizacion_id=c.id WHERE c.id={E.lit(cid)} GROUP BY 1,2,3", solo_lectura=True)
    if not r or abs(r[0]['total'] - X['total']) > 0.01 or r[0]['n'] != len(filas):
        raise SystemExit(f'FALLA: la relectura no coincide: {r}')
    print(f"grabada · {r[0]['numero']} · {X['cliente']} · USD {r[0]['total']} · {r[0]['n']} ítems · vence {r[0]['vence']} · id {cid}")
    L = _mod('loki_supa')
    try:
        L.medir('cot_entrega', ref=X['nm'], detalle='registrar 0.1', fuente='cotizacion_nm')
    except SystemExit as e:
        print(f'AVISO medición: {e}')
    L.anotar('hecho', f"{X['nm']} {X['cliente']} registrada",
             f"USD {X['total']} · {len(filas)} ítems · TC {C['tc']} · vence {vence} · cotizacion_nm.py --registrar",
             cuit=X['cuit'], cuenta=X['cliente'], fuente='cotizacion_nm')
    return cid


def registrar(C, escribir_=False):
    E = _mod('espejo')
    F, A, X = revisar(C, E)
    print(f"REGISTRO {X.get('nm', '?')} · {X.get('cliente') or C.get('cliente')} · CUIT {X.get('cuit', C.get('cuit'))} · "
          f"oportunidad {X.get('oportunidad_id', '—')}")
    if 'total' in X:
        print(f"  neto {X['neto']} · IVA {X['iva']} · total USD {X['total']} · TC {C['tc']}")
    for a in A:
        print('  AVISO ' + a)
    for f in F:
        print('  FALLA ' + f)
    if F:
        print('Registro: FALLA (no se escribió nada)')
        return 1
    if not escribir_:
        print('Registro: PASA · sin --escribir no se grabó (repetí con --escribir después del «hacelo»)')
        return 0
    escribir(C, E, X)
    print('Registro: GRABADO')
    return 0


def autotest():
    casos = [(cuit_ok('30-71766729-4'), '30717667294'), (cuit_ok('30-71766729-5'), None), (cuit_ok('30-57186827-6'), '30571868276'),
             (totales([{'precio': 25, 'cant': 40, 'iva': 10.5}]), (1000.0, 105.0, 1105.0)),
             (item_fila({'sub': 'Cód. 1114 · FiberHome · WiFi 5 doble banda · 4 GE'}), ('1114', 'FiberHome', 'WiFi 5 doble banda · 4 GE')),
             (item_fila({'sub': 'Huawei · 16 puertos'}), (None, 'Huawei', '16 puertos')),
             (slug('Pixeles IT S.R.L.'), 'pixeles-it-s-r-l'), (iso('1/12/2026'), '2026-12-01')]
    mal = [f'{g!r} != {e!r}' for g, e in casos if g != e]
    print(f'{VERSION} · autotest {len(casos) - len(mal)}/{len(casos)}' + ('' if not mal else ' · ' + ' · '.join(mal)))
    return 1 if mal else 0


if __name__ == '__main__':
    import sys
    raise SystemExit(autotest() if sys.argv[1:] == ['--autotest'] else 2)
