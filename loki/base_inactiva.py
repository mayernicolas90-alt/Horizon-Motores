#!/usr/bin/env python3
"""base_inactiva.py 0.2 · 04/12/2026 · segmentos de la base inactiva (A2) y partidas de la rueda (B2). Nicolás 02/12 «Sí, hacelo».
0.2 (04/12, nota fy): ex-cliente y última OLT solo con ventas de Horizon, y de SUR desde el 27/11 (empresa_fin.py).

Plan dw (01/12, prioridad de Nicolás: mover la base que no está activa), con lo acordado con el PM en dy/eb:
  segmentar → motores.base_segmento (una fila por ficha inactiva, foto del día)
    base inactiva = ficha no archivada, sin no_prospectar ni otro_vendedor, etapa prospecto/contactado/calificado/pausa/perdido,
                    sin contacto desde antes del 01/11 (o nunca).
    S1 ex-cliente (su CUIT tiene compras en biblioteca.ventas) · S4 pausa/perdido · S2 contactada hace 30-90 días y con teléfono o
    mail · S3 el resto (más de 90 días, nunca, o sin dato de contacto).
    orden dentro del segmento: orden del Stockfish 2.0 (PM) donde hay; si no, el contacto más viejo primero.
    tecnología (eb): primero la ficha (olt_fh / marca_olt / tecnologia); si falta, la marca de la última OLT comprada en
    biblioteca.ventas por CUIT; siempre con la fuente al lado. Sin CUIT: «sin dato» (A1: se pide al responder).
  partidas → motores.partida (cada toque de la rueda): sale de la foto diaria motores.seguimiento (grupo base, en_rueda). El
    resultado arranca «pendiente» y pasa a respondio / sin_respuesta / no_corresponde cuando se marca. Control: toques del día =
    fichas de la rueda hechas en la foto.
Uso (python -I): base_inactiva.py segmentar [--escribir] · base_inactiva.py partidas [--fecha AAAA-MM-DD] [--escribir]
                 base_inactiva.py --ddl · base_inactiva.py --autotest
"""
import datetime as D, importlib.util, json, os, re, sys

VERSION = 'base_inactiva 0.2 · 2026-12-04'
ETAPAS = ('prospecto', 'contactado', 'calificado', 'pausa', 'perdido')
CORTE = '2026-11-01'
RESULTADOS = ('pendiente', 'respondio', 'sin_respuesta', 'no_corresponde')
DDL = """BEGIN;
CREATE TABLE IF NOT EXISTS motores.base_segmento (
  fecha date NOT NULL, crm_id text NOT NULL, cuit11 text, empresa text, etapa text, segmento text NOT NULL, orden int NOT NULL,
  orden_fuente text, ultimo_contacto text, con_contacto boolean, tecnologia text, tecnologia_fuente text, version text,
  cargado timestamptz DEFAULT now(), dueno text DEFAULT 'loki', PRIMARY KEY (fecha, crm_id));
CREATE TABLE IF NOT EXISTS motores.partida (
  fecha date NOT NULL, crm_id text NOT NULL, cuit11 text, empresa text, segmento text, toque int, resultado text NOT NULL DEFAULT 'pendiente'
  CHECK (resultado IN ('pendiente','respondio','sin_respuesta','no_corresponde')), jugada text, fuente text, nota text, version text,
  cargado timestamptz DEFAULT now(), dueno text DEFAULT 'loki', PRIMARY KEY (fecha, crm_id));
ALTER TABLE motores.base_segmento ENABLE ROW LEVEL SECURITY;
ALTER TABLE motores.partida ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS leer ON motores.base_segmento; CREATE POLICY leer ON motores.base_segmento FOR SELECT TO crm2, loki, pm USING (true);
DROP POLICY IF EXISTS escribir_dueno ON motores.base_segmento; CREATE POLICY escribir_dueno ON motores.base_segmento FOR ALL TO loki USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS leer ON motores.partida; CREATE POLICY leer ON motores.partida FOR SELECT TO crm2, loki, pm USING (true);
DROP POLICY IF EXISTS escribir_dueno ON motores.partida; CREATE POLICY escribir_dueno ON motores.partida FOR ALL TO loki USING (true) WITH CHECK (true);
GRANT SELECT ON motores.base_segmento, motores.partida TO crm2, loki, pm;
GRANT INSERT, UPDATE, DELETE ON motores.base_segmento, motores.partida TO loki;
COMMENT ON TABLE motores.base_segmento IS 'Base inactiva por segmento (A2 del plan dw): S1 ex-cliente · S2 contactada 30-90 días con dato · S3 resto · S4 pausa/perdido; orden Stockfish 2.0 o antigüedad; tecnología con fuente. loki/base_inactiva.py. Nicolás 02/12 «Sí, hacelo».';
COMMENT ON TABLE motores.partida IS 'Cada toque de la rueda de la base (B2 del plan dw): resultado pendiente/respondio/sin_respuesta/no_corresponde. loki/base_inactiva.py. Nicolás 02/12 «Sí, hacelo».';
INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle)
VALUES (now(), 'loki', 'motores.base_segmento', 'carga', NULL, 'base_inactiva', '0.1', 0, '{"tipo": "ddl", "que": "base_segmento y partida"}'::jsonb);
COMMIT;"""


def c11(c):
    d = re.sub(r'\D', '', str(c or ''))
    return d if len(d) == 11 else None


def dias(desde, hoy):
    try:
        return (hoy - D.date.fromisoformat(str(desde)[:10])).days
    except ValueError:
        return None


def tecnologia(f, olt_venta):
    """(tecnologia, fuente) · eb: ficha primero; si falta, última OLT comprada (ventas); si no, sin dato."""
    for k, etiqueta in (('olt_fh', 'ficha (olt_fh)'), ('marca_olt', 'ficha (marca_olt)'), ('tecnologia', 'ficha (tecnologia)')):
        v = (f.get(k) or '').strip()
        if v and v.lower() not in ('no', 'n/a', '-'):
            return ('FiberHome' if k == 'olt_fh' and v.lower() in ('si', 'sí', '1', 'true') else v), etiqueta
    if olt_venta:
        return olt_venta[0], f'ventas (última OLT {olt_venta[1]})'
    return None, 'sin dato'


def segmentar(fichas, ventas_cuit, olt, sf_orden, hoy):
    """fichas: filas de comercial.oportunidad → filas de base_segmento (sin fecha)."""
    out = []
    for f in fichas:
        if int(f.get('archivada') or 0) or int(f.get('no_prospectar') or 0) or int(f.get('otro_vendedor') or 0):
            continue
        if (f.get('etapa') or '') not in ETAPAS:
            continue
        uc = (f.get('ultimo_contacto') or '')[:10]
        if uc and uc >= CORTE:
            continue
        cuit = f.get('cuit11') or c11(f.get('cuit'))
        con = bool((f.get('telefono') or '').strip() or (f.get('email') or '').strip())
        d = dias(uc, hoy) if uc else None
        if cuit and cuit in ventas_cuit:
            seg = 'S1'
        elif f['etapa'] in ('pausa', 'perdido'):
            seg = 'S4'
        elif d is not None and 30 <= d <= 90 and con:
            seg = 'S2'
        else:
            seg = 'S3'
        tec, fuente = tecnologia(f, olt.get(cuit))
        o = sf_orden.get(f['id']) or (sf_orden.get('cuit:' + cuit) if cuit else None)
        out.append(dict(crm_id=f['id'], cuit11=cuit, empresa=f.get('empresa'), etapa=f['etapa'], segmento=seg,
                        _sf=o, ultimo_contacto=uc or None, con_contacto=con, tecnologia=tec, tecnologia_fuente=fuente))
    for seg in ('S1', 'S2', 'S3', 'S4'):
        grupo = [x for x in out if x['segmento'] == seg]
        grupo.sort(key=lambda x: (x['_sf'] is None, x['_sf'] if x['_sf'] is not None else 0, x['ultimo_contacto'] or '0000'))
        for i, x in enumerate(grupo, 1):
            x['orden'] = i
            x['orden_fuente'] = 'stockfish 2.0' if x['_sf'] is not None else 'antigüedad del contacto'
    for x in out:
        x.pop('_sf')
    return out


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def val(L, v):
    return 'NULL' if v is None else ('true' if v is True else 'false' if v is False else str(v) if isinstance(v, int) else L(str(v)))


def _regla():
    """empresa_fin.py (regla única: Horizon + SUR desde el 27/11), al lado de este script."""
    sp = importlib.util.spec_from_file_location('empresa_fin', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'empresa_fin.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def correr_segmentar(escribir=False):
    E = _espejo()
    q = lambda s: E.supa(s, solo_lectura=True)
    hoy = D.date.today()
    fichas = q("SELECT id, cuit, cuit11, empresa, etapa, telefono, email, ultimo_contacto, archivada, no_prospectar, otro_vendedor, "
               "olt_fh, marca_olt, tecnologia FROM comercial.oportunidad")
    rh = _regla().sql()   # solo Horizon (+ SUR desde el 27/11)
    ventas = {c11(r['cuit']) for r in q("SELECT DISTINCT cuit FROM biblioteca.ventas WHERE " + rh)} - {None}
    olt = {}
    for r in q("SELECT cuit, fecha, marca FROM biblioteca.ventas WHERE subfamilia ILIKE 'OLT%' AND coalesce(marca,'') <> '' AND " + rh + " ORDER BY fecha"):
        olt[c11(r['cuit'])] = ('Huawei' if r['marca'] == 'HW' else r['marca'], r['fecha'][:10])
    sf = {}
    for r in q("SELECT crm_id, cuit11, orden FROM motores.stockfish_valor WHERE orden IS NOT NULL AND foto=(SELECT max(foto) FROM motores.stockfish_valor WHERE orden IS NOT NULL)"):
        sf[r['crm_id']] = float(r['orden'])
        if r.get('cuit11'):
            sf['cuit:' + r['cuit11']] = float(r['orden'])
    filas = segmentar(fichas, ventas, olt, sf, hoy)
    por = {s: sum(1 for x in filas if x['segmento'] == s) for s in ('S1', 'S2', 'S3', 'S4')}
    tec = sum(1 for x in filas if x['tecnologia'])
    print(f"{VERSION} · base inactiva {len(filas)} · " + ' · '.join(f'{s} {n}' for s, n in por.items())
          + f" · con tecnología {tec} · orden Stockfish {sum(1 for x in filas if x['orden_fuente'].startswith('stock'))}")
    if not escribir:
        print('en seco: no se escribió nada (--escribir)'); return 0
    L = E.lit
    cols = ['crm_id', 'cuit11', 'empresa', 'etapa', 'segmento', 'orden', 'orden_fuente', 'ultimo_contacto', 'con_contacto', 'tecnologia', 'tecnologia_fuente']
    vals = ', '.join(f"('{hoy}', " + ', '.join(val(L, x[c]) for c in cols) + f", {L(VERSION)})" for x in filas)
    E.supa(f"BEGIN; SET LOCAL ROLE loki; DELETE FROM motores.base_segmento WHERE fecha='{hoy}'; "
           f"INSERT INTO motores.base_segmento (fecha, {', '.join(cols)}, version) VALUES {vals}; "
           "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
           f"(now(), 'loki', 'motores.base_segmento', 'insert', '{hoy}', 'base_inactiva', '0.2', {len(filas)}, {L(json.dumps({'por_segmento': por, 'origen': 'Supabase'}))}::jsonb); COMMIT;",
           solo_lectura=False)
    r = q(f"SELECT count(*) n FROM motores.base_segmento WHERE fecha='{hoy}'")[0]
    ok = int(r['n']) == len(filas)
    print(f"grabado {hoy}: {r['n']} fichas · {'PASA' if ok else 'FALLA'}")
    return 0 if ok else 1


def correr_partidas(fecha=None, escribir=False):
    E = _espejo()
    q = lambda s: E.supa(s, solo_lectura=True)
    fecha = fecha or q("SELECT max(fecha)::text f FROM motores.seguimiento")[0]['f']
    rueda = q(f"SELECT s.crm_id, s.empresa, s.rueda_hecha, b.segmento, b.cuit11 FROM motores.seguimiento s LEFT JOIN motores.base_segmento b "
              f"ON b.crm_id=s.crm_id AND b.fecha=(SELECT max(fecha) FROM motores.base_segmento) WHERE s.fecha='{fecha}' AND s.en_rueda")
    hechas = [r for r in rueda if r['rueda_hecha']]
    print(f"rueda {fecha}: {len(rueda)} fichas en la rueda · {len(hechas)} hechas (toques)")
    if not escribir:
        print('en seco: no se escribió nada (--escribir)'); return 0
    L = E.lit
    if hechas:
        vals = ', '.join(f"('{fecha}', {L(r['crm_id'])}, {val(L, r['cuit11'])}, {val(L, r['empresa'])}, {val(L, r['segmento'])}, "
                         f"'pendiente', 'motores.seguimiento {fecha} (rueda hecha)', {L(VERSION)})" for r in hechas)
        E.supa("BEGIN; SET LOCAL ROLE loki; INSERT INTO motores.partida (fecha, crm_id, cuit11, empresa, segmento, resultado, fuente, version) "
               f"VALUES {vals} ON CONFLICT (fecha, crm_id) DO NOTHING; INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, "
               f"motor, version, filas, detalle) VALUES (now(), 'loki', 'motores.partida', 'insert', '{fecha}', 'base_inactiva', '0.2', {len(hechas)}, "
               "'{\"origen\": \"Supabase (motores.seguimiento)\"}'::jsonb); COMMIT;", solo_lectura=False)
    n = int(q(f"SELECT count(*) n FROM motores.partida WHERE fecha='{fecha}'")[0]['n'])
    print(f"partidas {fecha}: {n} · toques de la rueda {len(hechas)} · {'PASA' if n == len(hechas) else 'FALLA'}")
    return 0 if n == len(hechas) else 1


def autotest():
    hoy = D.date(2026, 12, 2)
    F = lambda i, etapa, uc=None, cuit=None, tel='', **k: dict(id=i, etapa=etapa, ultimo_contacto=uc, cuit11=cuit, telefono=tel, email='', **k)
    fichas = [F('a', 'contactado', '2026-09-15', '30000000001'), F('b', 'pausa', '2026-06-01'), F('c', 'contactado', '2026-10-01', tel='11'),
              F('d', 'contactado', '2026-10-01'), F('e', 'prospecto'), F('f', 'contactado', '2026-11-20', tel='1'),
              F('g', 'cotizado', '2026-01-01'), F('h', 'contactado', '2026-05-01', no_prospectar=1), F('i', 'contactado', '2026-10-05', tel='1', olt_fh='si'),
              F('j', 'perdido', '2026-03-01', '30000000002', marca_olt='')]
    filas = segmentar(fichas, {'30000000001'}, {'30000000002': ('Huawei', '2025-04-01')}, {'c': 2.0}, hoy)
    s = {x['crm_id']: x for x in filas}
    casos = [('ex-cliente = S1 aunque esté contactado', s['a']['segmento'] == 'S1'),
             ('pausa = S4', s['b']['segmento'] == 'S4'),
             ('contactada hace 30-90 días con teléfono = S2', s['c']['segmento'] == 'S2' and s['i']['segmento'] == 'S2'),
             ('sin dato de contacto = S3 · nunca contactada = S3', s['d']['segmento'] == 'S3' and s['e']['segmento'] == 'S3'),
             ('contacto desde 01/11 o etapa activa o no prospectar: fuera', not {'f', 'g', 'h'} & set(s)),
             ('orden: Stockfish primero', s['c']['orden'] == 1 and s['c']['orden_fuente'] == 'stockfish 2.0'),
             ('tecnología de la ficha y, si falta, de la última OLT comprada', s['i']['tecnologia'] == 'FiberHome' and s['j']['tecnologia'] == 'Huawei'
              and s['j']['tecnologia_fuente'].startswith('ventas')),
             ('sin dato de tecnología queda dicho', s['d']['tecnologia'] is None and s['d']['tecnologia_fuente'] == 'sin dato'),
             ('resultados posibles de la partida', RESULTADOS == ('pendiente', 'respondio', 'sin_respuesta', 'no_corresponde'))]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest base_inactiva: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    if '--autotest' in a:
        sys.exit(autotest())
    if '--ddl' in a:
        _espejo().supa(DDL, solo_lectura=False); print('motores.base_segmento y motores.partida creadas'); sys.exit(0)
    if a[:1] == ['segmentar']:
        sys.exit(correr_segmentar('--escribir' in a))
    if a[:1] == ['partidas']:
        sys.exit(correr_partidas(arg('--fecha'), '--escribir' in a))
    print(__doc__); sys.exit(2)
