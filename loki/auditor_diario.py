#!/usr/bin/env python3
"""auditor_diario.py 0.1 · 02/12/2026 · auditor diario del datacenter, después del respaldo (M5, Nicolás 02/12 «Sí, en nuestro repo»).

Corre solo en GitHub Actions del repo Horizon-Motores (.github/workflows/auditor_diario.yml), lunes a viernes 19:45 de
Argentina, media hora después del respaldo del PM (19:13, repo Motores-Horizon: Loki no lo toca, lo lee en control.mudanza).
Solo lee el datacenter; escribe A1 en control.auditoria (auditado pm) y A1-A6 en control.registro (motor auditor_diario). Si algo da FALLA,
el workflow queda en rojo y GitHub avisa por mail.

Controles:
  A1 respaldo   el último respaldo (control.mudanza modulo=respaldo) dio PASA: hoy = PASA · hasta 3 días = AVISO · más = FALLA
  A2 catálogo   conocimiento.motor: cada motor de Loki con la huella del código del repo (catalogo_motores verificar)
  A3 columnas   motores.*: todas las columnas descriptas (diccionario_motores verificar)
  A4 recompra   banco P2/P3: Novi excluida · ninguna cuenta con compra en 180 días sale dormida · foto = última venta
  A5 comercial  cada cotización cuelga de una ficha que existe · el próximo NM libre es mayor que el último usado
  A6 turso      ninguna carga con origen Turso en control.registro en los últimos 2 días (Turso es archivo; 02/12 pisó el datacenter);
                no cuentan archivo.* ni las de TURSO_AUTORIZADAS (0.1.2, 17/12)
Uso (python -I): auditor_diario.py [--escribir] · auditor_diario.py --autotest
"""
import contextlib, datetime as D, importlib.util, io, json, os, sys

VERSION = 'auditor_diario 0.1.2 · 2026-12-17'
# Cargas desde Turso que Nicolás pidió (A6 no las cuenta): id de control.registro → motivo.
TURSO_AUTORIZADAS = {1697: 'PM 16/12: producto.ficha_resumen (48 fichas) desde el respaldo Turso nicom90, pedido de Nicolás 16/12'}
AQUI = os.path.dirname(os.path.abspath(__file__))
ART = D.timezone(D.timedelta(hours=-3))


def _mod(nombre):
    sp = importlib.util.spec_from_file_location(nombre, os.path.join(AQUI, nombre + '.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def nivel_respaldo(ultimo, resultado, hoy):
    """ultimo: date (Argentina) del último respaldo · → PASA | AVISO | FALLA"""
    if ultimo is None or resultado != 'PASA':
        return 'FALLA'
    dias = (hoy - ultimo).days
    return 'PASA' if dias <= 0 else 'AVISO' if dias <= 3 else 'FALLA'


def num_nm(s):
    d = ''.join(ch for ch in str(s or '') if ch.isdigit())
    return int(d) if d else 0


def controles(q, hoy, E=None):
    """q(sql) → filas · E: espejo para los verificar de catálogo y columnas. Devuelve [(id, nivel, detalle)]."""
    out = []
    r = q("SELECT cuando, resultado FROM control.mudanza WHERE modulo='respaldo' ORDER BY cuando DESC LIMIT 1")
    ult = D.datetime.fromisoformat(str(r[0]['cuando']).replace(' ', 'T')).astimezone(ART).date() if r else None
    out.append(('A1 respaldo', nivel_respaldo(ult, r[0]['resultado'] if r else None, hoy), f'último respaldo {ult} · {r[0]["resultado"] if r else "—"}'))

    for cid, mod in (('A2 catálogo', 'catalogo_motores'), ('A3 columnas', 'diccionario_motores')):
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                m = _mod(mod)
                rc = m.verificar(E)
        except SystemExit as e:
            rc = e.code
        except Exception as e:  # noqa: BLE001 · el auditor informa, no se cae
            rc, buf = 1, io.StringIO(f'{type(e).__name__}: {e}')
        ultima = [l for l in buf.getvalue().splitlines() if l.strip()][-1:] or ['sin salida']
        out.append((cid, 'PASA' if rc in (0, None) and 'FALLA' not in ultima[0] else 'FALLA', ultima[0][:300]))

    novi = q("SELECT excluida FROM motores.recompra_cliente WHERE cuit11='23921386389'")
    dorm = q("SELECT count(*) n FROM motores.recompra_cliente WHERE estado_global='dormido' AND ultima >= "
             f"'{(hoy - D.timedelta(days=180)).isoformat()}'")[0]['n']
    foto = q("SELECT max(foto) f FROM motores.recompra_cliente")[0]['f'] or ''
    vmax = q("SELECT max(fecha) f FROM biblioteca.ventas")[0]['f'] or ''
    ok4 = bool(novi) and int(novi[0]['excluida']) == 1 and int(dorm) == 0
    out.append(('A4 recompra', 'FALLA' if not ok4 else 'PASA' if vmax in foto else 'AVISO',
                f"Novi excluida={novi[0]['excluida'] if novi else '—'} · dormidos con compra en 180 días={dorm} · foto «{foto}» · ventas hasta {vmax}"))

    huerf = q("SELECT count(*) n FROM comercial.cotizacion c WHERE coalesce(c.archivada,0)=0 AND c.oportunidad_id IS NOT NULL "
              "AND NOT EXISTS (SELECT 1 FROM comercial.oportunidad o WHERE o.id=c.oportunidad_id)")[0]['n']
    nums = [num_nm(x['numero']) for x in q("SELECT numero FROM comercial.cotizacion WHERE numero ILIKE 'NM%'")]
    prox = q("SELECT proximo_libre p FROM control.numeracion WHERE serie='NM'")
    p = int(prox[0]['p']) if prox else 0
    ok5 = int(huerf) == 0 and p > max(nums or [0])
    out.append(('A5 comercial', 'PASA' if ok5 else 'FALLA', f'cotizaciones sin ficha={huerf} · último NM usado={max(nums or [0])} · próximo libre={p}'))

    # 0.1.2 (17/12): no cuentan las cargas a archivo.* ni las autorizadas por Nicolás (TURSO_AUTORIZADAS, id de control.registro).
    excl = ','.join(str(i) for i in TURSO_AUTORIZADAS)
    tur = q("SELECT count(*) n FROM control.registro WHERE cuando > now() - interval '2 days' AND detalle->>'origen' ILIKE '%turso%' "
            "AND cuando > '2026-12-02 15:01+00' AND tabla NOT LIKE 'archivo.%' "
            f"AND id NOT IN ({excl})")[0]['n']
    out.append(('A6 turso', 'PASA' if int(tur) == 0 else 'FALLA', f'cargas con origen Turso en 2 días={tur}'))
    return out


def resultado(cs):
    niveles = {n for _, n, _ in cs}
    return 'FALLA' if 'FALLA' in niveles else 'AVISO' if 'AVISO' in niveles else 'PASA'


def correr(escribir=False):
    E = _mod('espejo')
    hoy = D.datetime.now(ART).date()
    cs = controles(lambda sql: E.supa(sql, solo_lectura=True), hoy, E)
    res = resultado(cs)
    for cid, n, det in cs:
        print(f'{n:5} · {cid}: {det}')
    print(f'\n{VERSION} · {hoy} · RESULTADO: {res}')
    if escribir:
        ev = json.dumps({'version': VERSION, 'controles': [{'id': c, 'nivel': n, 'detalle': d} for c, n, d in cs],
                         'disparo': os.environ.get('GITHUB_RUN_ID') and f"GitHub Actions run {os.environ['GITHUB_RUN_ID']}" or 'manual'},
                        ensure_ascii=False)
        # 0.1.1 (02/12): control.auditoria exige auditor ≠ auditado (auditoría cruzada): ahí va solo A1, el respaldo del PM.
        # El resultado completo (A1-A6, casi todo de Loki) queda en control.registro como corrida del motor auditor_diario.
        n1, d1 = next((n, d) for c, n, d in cs if c.startswith('A1'))
        ev1 = json.dumps({'version': VERSION, 'control': 'A1 respaldo', 'detalle': d1}, ensure_ascii=False)
        E.supa("BEGIN; SET LOCAL ROLE loki; INSERT INTO control.auditoria (cuando, fecha, auditor, auditado, modulo, resultado, muestras, evidencia) "
               f"VALUES (now(), '{hoy}', 'loki', 'pm', 'respaldo diario (control.mudanza)', '{n1}', 1, {E.lit(ev1)}::json); "
               "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) "
               f"VALUES (now(), 'loki', 'control.auditoria', 'carga', '{hoy}', 'auditor_diario', '0.1.2', {len(cs)}, "
               f"{E.lit(json.dumps(dict(json.loads(ev), resultado=res), ensure_ascii=False))}::jsonb); COMMIT;", solo_lectura=False)
        print('anotado: A1 en control.auditoria (auditado pm) · A1-A6 en control.registro (motor auditor_diario)')
    return 1 if res == 'FALLA' else 0


def autotest():
    h = D.date(2026, 12, 2)
    falsas = {
        "control.mudanza": [{'cuando': '2026-12-02 22:13:00+00', 'resultado': 'PASA'}],
        "estado_global='dormido'": [{'n': 0}],
        "cuit11='23921386389'": [{'excluida': 1}],
        "max(foto)": [{'f': 'biblioteca.ventas hasta 2026-11-25 · calculado 2026-12-02'}],
        "biblioteca.ventas": [{'f': '2026-11-25'}],
        "NOT EXISTS": [{'n': 0}],
        "numero ILIKE": [{'numero': 'NM63'}, {'numero': 'NM64'}],
        "control.numeracion": [{'p': 65}],
        "control.registro": [{'n': 0}],
    }
    a6sql = []
    q = lambda sql: (a6sql.append(sql) if 'control.registro' in sql else None) or next(v for k, v in falsas.items() if k in sql)
    global _mod
    real = _mod
    _mod = lambda n: type('M', (), {'verificar': staticmethod(lambda E=None: print('… PASA') or 0)})
    try:
        cs = controles(q, h)
        falsas["cuit11='23921386389'"] = [{'excluida': 0}]
        falsas["control.numeracion"] = [{'p': 64}]
        cs2 = controles(q, h)
    finally:
        _mod = real
    d = {c: n for c, n, _ in cs}
    d2 = {c: n for c, n, _ in cs2}
    casos = [('todo bien = PASA', resultado(cs) == 'PASA'),
             ('respaldo de hoy (19:13 ART) = PASA', d['A1 respaldo'] == 'PASA'),
             ('respaldo de hace 2 días = AVISO, de 5 = FALLA', nivel_respaldo(D.date(2026, 11, 30), 'PASA', h) == 'AVISO'
              and nivel_respaldo(D.date(2026, 11, 27), 'PASA', h) == 'FALLA'),
             ('respaldo con FALLA = FALLA', nivel_respaldo(h, 'FALLA', h) == 'FALLA'),
             ('Novi no excluida = FALLA', d2['A4 recompra'] == 'FALLA'),
             ('próximo NM no mayor al último = FALLA', d2['A5 comercial'] == 'FALLA' and resultado(cs2) == 'FALLA'),
             ('número de NM', num_nm('NM064') == 64 and num_nm(None) == 0),
             ('A6: sin cargas desde Turso = PASA', d['A6 turso'] == 'PASA'),
             ('A6: deja afuera archivo.* y las autorizadas', all(x in a6sql[0] for x in ("NOT LIKE 'archivo.%'", 'NOT IN (1697)')))]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest auditor_diario: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    sys.exit(correr('--escribir' in a))
