#!/usr/bin/env python3
"""seguimiento_a_supa.py 0.1 · 01/12/2026 · la foto diaria del Motor de Seguimiento del CRM pasa al datacenter.

Nicolás 01/12 («Sí, arrancá»): que el seguimiento deje sus fichas del día en el datacenter. La página del CRM (bloque
hz-seg-foto, crm/seguimiento/seg_foto.html) guarda cada día en su base seguimientoFoto/<fecha> lo que propone hzSegBuild;
este script toma ese documento (ArtifactData get con out_dir) y lo carga en motores.seguimiento (dueño loki), una fila por
acción: grupo, puesto, ficha, tipo, acción, fecha, puntaje, atraso y si la ficha está en la rueda del día.

Uso (python -I):
  seguimiento_a_supa.py cargar ARCHIVO.json [--escribir]     (sin --escribir: en seco)
  seguimiento_a_supa.py --ddl                                 crea la tabla (una vez, como administrador)
  seguimiento_a_supa.py --autotest
"""
import importlib.util, json, os, sys

VERSION = 'seguimiento_a_supa 0.1 · 2026-12-01'
GRUPOS = ('vencidos', 'agenda', 'postventa', 'base')
DDL = """BEGIN;
CREATE TABLE IF NOT EXISTS motores.seguimiento (
  fecha date NOT NULL, grupo text NOT NULL, puesto int NOT NULL, crm_id text, empresa text, tipo text, accion text,
  fecha_accion date, puntaje int, atraso int, en_rueda boolean DEFAULT false, rueda_hecha boolean DEFAULT false,
  version text, generado timestamptz, cargado timestamptz DEFAULT now(), dueno text DEFAULT 'loki',
  PRIMARY KEY (fecha, grupo, puesto));
ALTER TABLE motores.seguimiento ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS leer ON motores.seguimiento;
CREATE POLICY leer ON motores.seguimiento FOR SELECT TO crm2, loki, pm USING (true);
DROP POLICY IF EXISTS escribir_dueno ON motores.seguimiento;
CREATE POLICY escribir_dueno ON motores.seguimiento FOR ALL TO loki USING (true) WITH CHECK (true);
GRANT SELECT ON motores.seguimiento TO crm2, loki, pm;
GRANT INSERT, UPDATE, DELETE ON motores.seguimiento TO loki;
COMMENT ON TABLE motores.seguimiento IS 'Foto diaria del Motor de Seguimiento del CRM 5SPm (hz-seg-foto → seguimientoFoto/<fecha>). Dueño loki. Nicolás 01/12 «Sí, arrancá».';
INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle)
VALUES (now(), 'loki', 'motores.seguimiento', 'carga', NULL, 'seguimiento_a_supa', '0.1', 0, '{"tipo": "ddl", "por": "Nicolás 01/12 «Sí, arrancá»"}'::jsonb);
COMMIT;"""


def filas(doc):
    """Documento seguimientoFoto → filas de motores.seguimiento (valida lo mínimo)."""
    fecha = str(doc.get('fecha') or '')[:10]
    if len(fecha) != 10:
        raise ValueError('la foto no trae fecha')
    r = doc.get('rueda') or {}
    ids, hechos = set(r.get('ids') or []), set(r.get('hechos') or [])
    out = []
    for f in doc.get('filas') or []:
        if f.get('g') not in GRUPOS:
            raise ValueError(f"grupo desconocido: {f.get('g')}")
        fa = str(f.get('f') or '')[:10]
        out.append({'fecha': fecha, 'grupo': f['g'], 'puesto': int(f.get('p') or 0), 'crm_id': f.get('id') or None,
                    'empresa': f.get('e') or None, 'tipo': f.get('t') or None, 'accion': f.get('l') or None,
                    'fecha_accion': fa if len(fa) == 10 else None, 'puntaje': int(f.get('s') or 0), 'atraso': int(f.get('d') or 0),
                    'en_rueda': f.get('id') in ids, 'rueda_hecha': f.get('id') in hechos})
    if len(out) != int(doc.get('n') or 0):
        raise ValueError(f"la foto dice {doc.get('n')} filas y trae {len(out)}")
    if len({(x['grupo'], x['puesto']) for x in out}) != len(out):
        raise ValueError('grupo y puesto repetidos')
    return fecha, out


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.expanduser('~/.loki/espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def cargar(archivo, escribir=False):
    doc = json.load(open(archivo, encoding='utf-8'))
    fecha, fs = filas(doc)
    por = {g: sum(1 for x in fs if x['grupo'] == g) for g in GRUPOS}
    print(f"seguimiento {fecha}: {len(fs)} acciones · " + ' · '.join(f'{g} {n}' for g, n in por.items())
          + f" · rueda {sum(x['en_rueda'] for x in fs)} · versión página {doc.get('version')}")
    if not escribir:
        print('en seco: no se escribió nada (--escribir para cargar)'); return 0
    E = _espejo(); L = E.lit
    val = lambda v: 'NULL' if v is None else ('true' if v is True else 'false' if v is False else str(v) if isinstance(v, int) else L(v))
    cols = list(fs[0]) if fs else []
    fechas = {'fecha', 'fecha_accion'}
    vals = ', '.join('(' + ', '.join(val(x[c]) + ('::date' if c in fechas else '') for c in cols) + ')' for x in fs)
    E.supa('BEGIN; SET LOCAL ROLE loki; '
           f"DELETE FROM motores.seguimiento WHERE fecha='{fecha}'; "
           + (f"INSERT INTO motores.seguimiento ({', '.join(cols)}, version, generado) SELECT v.*, {L(doc.get('version'))}, {L(doc.get('generado'))}::timestamptz "
              f"FROM (VALUES {vals}) AS v({', '.join(cols)}); " if fs else '')
           + "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
           f"(now(), 'loki', 'motores.seguimiento', 'insert', '{fecha}', 'seguimiento_a_supa', '0.1', {len(fs)}, "
           f"{L(json.dumps({'fuente': 'CRM 5SPm seguimientoFoto/' + fecha, 'pagina': doc.get('version'), 'por_grupo': por}))}::jsonb); COMMIT;",
           solo_lectura=False)
    r = E.supa(f"SELECT count(*) n, count(*) FILTER (WHERE en_rueda) rueda FROM motores.seguimiento WHERE fecha='{fecha}'", solo_lectura=True)[0]
    print(f"cargado {fecha}: {r} · {'PASA' if int(r['n']) == len(fs) else 'FALLA'}")
    return 0 if int(r['n']) == len(fs) else 1


def autotest():
    doc = {'fecha': '2026-12-01', 'version': 'seg-foto 1.0', 'n': 3, 'rueda': {'ids': ['b'], 'hechos': ['b']},
           'filas': [{'g': 'vencidos', 'p': 1, 'id': 'a', 'e': 'A', 't': 'cotizacion', 'l': 'Seguimiento NM1', 'f': '2026-11-26', 's': 61, 'd': 5},
                     {'g': 'base', 'p': 1, 'id': 'b', 'e': 'B', 't': 'prospectar', 'l': 'x', 'f': '', 's': 12, 'd': 0},
                     {'g': 'base', 'p': 2, 'id': 'c', 'e': 'C', 't': 'cuenta', 'l': 'y', 'f': None, 's': 9}]}
    f, fs = filas(doc)
    def falla(d):
        try:
            filas(d); return False
        except ValueError:
            return True
    casos = [('fecha y 3 filas', f == '2026-12-01' and len(fs) == 3),
             ('fecha de acción vacía queda nula', fs[1]['fecha_accion'] is None and fs[2]['fecha_accion'] is None),
             ('rueda y hecha', fs[1]['en_rueda'] and fs[1]['rueda_hecha'] and not fs[0]['en_rueda']),
             ('atraso y puntaje', fs[0]['atraso'] == 5 and fs[0]['puntaje'] == 61 and fs[2]['atraso'] == 0),
             ('cantidad distinta frena', falla(dict(doc, n=4))),
             ('grupo desconocido frena', falla(dict(doc, n=1, filas=[{'g': 'otro', 'p': 1}]))),
             ('puesto repetido frena', falla(dict(doc, n=2, filas=[doc['filas'][1], doc['filas'][1]]))),
             ('sin fecha frena', falla(dict(doc, fecha='')))]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest seguimiento_a_supa: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if '--ddl' in a:
        _espejo().supa(DDL, solo_lectura=False); print('motores.seguimiento creada'); sys.exit(0)
    if len(a) >= 2 and a[0] == 'cargar':
        sys.exit(cargar(a[1], '--escribir' in a))
    print(__doc__); sys.exit(2)
