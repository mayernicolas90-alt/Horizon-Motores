#!/usr/bin/env python3
"""catalogo_motores.py 0.1 · 01/12/2026 · cada motor con su código ubicado y su huella en el datacenter (P1 del PM, nota dn).

Falla del 01/12: el Stockfish figuraba en conocimiento.motor como «Motores-Horizon motores/stockfish_auditor.py» y el código
estaba solo en la página del CRM. Regla: ningún motor de Loki sin archivo en el repo y huella en el catálogo.

  actualizar [--escribir]   recorre el repo, arma archivo / versión / commit / sha256 de cada motor de MOTORES y lo deja en
                            conocimiento.motor (columnas archivo, commit, sha256, verificado). En seco muestra qué cambia.
  verificar                 control: la huella del catálogo = la del archivo del repo, y ningún motor de Loki sin archivo → PASA
  --autotest
"""
import datetime as D, hashlib, importlib.util, json, os, re, subprocess, sys

VERSION = 'catalogo_motores 0.1 · 2026-12-01'
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# id del catálogo → (nombre, archivo en el repo, qué hace, estado)   (archivo None = no vive en este repo: se informa)
MOTORES = {
    'auditar': ('Auditor de reportes', 'loki/auditar.py', None, 'en GitHub'),
    'auditor': ('Auditor del datacenter', 'loki/auditor_dc.py', None, 'en GitHub'),
    'bitacora2': ('Bitácora 2', 'loki/bitacora2.py', None, 'en GitHub'),
    'cuentas': ('Cuentas', 'loki/cuentas.py', None, 'en GitHub'),
    'dc': ('Orquestador dc.py', 'loki/dc.py', None, 'en GitHub'),
    'enlace': ('Enlace Finnegans → CRM', 'loki/enlace.py', None, 'en GitHub'),
    'limpieza': ('Limpieza', 'loki/importar.py', None, 'en GitHub'),
    'loki_sql': ('loki_sql', 'loki/loki_sql.py', None, 'archivo (Turso)'),
    'motor_pm': ('Motor PM / motor.py', 'loki/motor.py', None, 'en GitHub'),
    'portada': ('Portada', 'loki/portada.py', None, 'en GitHub'),
    'publicador': ('Publicador', 'loki/publicador.py', None, 'en GitHub'),
    'puntaje': ('Puntaje', 'loki/puntaje.py', None, 'en GitHub'),
    'recompra': ('Recompra', 'loki/recompra.py', None, 'en GitHub'),
    'stockfish': ('Stockfish valor (regla 2.6 sobre Supabase)', 'loki/stockfish_supa.py',
                  'Valor 0-100 de cada cuenta (compras 24 meses, recencia, frecuencia, amplitud, cotización abierta) → motores.stockfish_valor. '
                  'Código original del CRM (motor 1.0 y auditor 2.6) en conocimiento.documento. El ORDEN de llamados es el Stockfish 2.0 del PM (columna orden).',
                  'en GitHub'),
    'cargar_stockfish': ('Carga del Stockfish del CRM', 'loki/cargar_stockfish.py', 'Foto 23/11 y código del Stockfish del CRM a Supabase.', 'en GitHub'),
    'desde_supabase': ('Puntaje y portada desde Supabase', 'loki/desde_supabase.py',
                       'Corre puntaje.py y portada.py sobre comercial.* (sin Turso) y publica motores.puntaje / motores.portada.', 'en GitHub'),
    'crm_desde_datacenter': ('CRM ← datacenter', 'loki/crm_desde_datacenter.py',
                             'Copia comercial.* al CRM 5SPm (estado, vence, revisión, motivo; último contacto, próxima fecha y acción).', 'en GitHub'),
    'seguimiento': ('Motor de Seguimiento', 'crm/seguimiento/MANIFIESTO.json',
                    'Pestaña Seguimiento del CRM (Para hoy, Postventa, Próximos, Base) y rueda de la base (10/día, ciclo 3-5-10-15). '
                    'Corre en la página; copia versionada en crm/seguimiento/js con huella por bloque.', 'en GitHub (corre en la página)'),
    'seguimiento_a_supa': ('Foto del seguimiento al datacenter', 'loki/seguimiento_a_supa.py',
                           'Carga seguimientoFoto/<fecha> del CRM en motores.seguimiento.', 'en GitHub'),
    'sincronizar_loki': ('Sincronizar .loki con el repo', 'loki/sincronizar_loki.py', 'La PC corre lo mismo que el repo.', 'en GitHub'),
    'catalogo_motores': ('Catálogo de motores', 'loki/catalogo_motores.py', 'Este catálogo: archivo, commit y huella de cada motor.', 'en GitHub'),
}
FUERA = {'conciliador', 'sales_engine', 'posventa'}   # no viven en este repo: se informan, no se pisan


def sha(ruta):
    return hashlib.sha256(open(ruta, 'rb').read().replace(b'\r\n', b'\n')).hexdigest()


def version_de(ruta):
    if ruta.endswith('.json'):
        try:
            return json.load(open(ruta, encoding='utf-8')).get('version')
        except ValueError:
            return None
    m = re.search(r"^VERSION\s*=\s*['\"]([^'\"]+)['\"]", open(ruta, encoding='utf-8', errors='replace').read(), re.M)
    return m.group(1).split('·')[0].strip() if m else None


def commit_de(rel, raiz=RAIZ):
    try:
        return subprocess.run(['git', '-C', raiz, 'log', '-1', '--format=%h', '--', rel], capture_output=True, text=True, timeout=20).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def armar(raiz=RAIZ, commit=commit_de):
    filas, faltan = [], []
    for mid, (nombre, rel, que, estado) in MOTORES.items():
        p = os.path.join(raiz, rel)
        if not os.path.exists(p):
            faltan.append(f'{mid}: no está {rel}'); continue
        filas.append({'id': mid, 'nombre': nombre, 'archivo': rel, 'version': version_de(p), 'commit': commit(rel, raiz),
                      'sha256': sha(p), 'que_hace': que, 'estado': estado, 'donde': f'Horizon-Motores {rel}'})
    return filas, faltan


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.expanduser('~/.loki/espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


DDL = """BEGIN;
ALTER TABLE conocimiento.motor ADD COLUMN IF NOT EXISTS archivo text, ADD COLUMN IF NOT EXISTS commit text,
  ADD COLUMN IF NOT EXISTS sha256 text, ADD COLUMN IF NOT EXISTS verificado timestamptz;
COMMENT ON COLUMN conocimiento.motor.sha256 IS 'sha256 del archivo del motor en el repo (fin de línea LF). Lo escribe y controla loki/catalogo_motores.py (P1).';
INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle)
VALUES (now(), 'loki', 'conocimiento.motor', 'carga', NULL, 'catalogo_motores', '0.1', 0, '{"tipo": "ddl", "que": "archivo, commit, sha256, verificado"}'::jsonb);
COMMIT;"""


def actualizar(escribir=False):
    filas, faltan = armar()
    E = _espejo()
    cols = {r['column_name'] for r in E.supa("SELECT column_name FROM information_schema.columns WHERE table_schema='conocimiento' AND table_name='motor'", solo_lectura=True)}
    hoy = {r['id']: r for r in E.supa('SELECT * FROM conocimiento.motor', solo_lectura=True)}
    for f in filas:
        h = hoy.get(f['id'])
        cambia = 'NUEVO' if not h else ', '.join(k for k in ('version', 'donde', 'sha256', 'commit') if str(h.get(k)) != str(f[k])) or 'igual'
        print(f"  {f['id']:22} {str(f['version']):28} {f['commit'] or '-':9} {f['sha256'][:12]} · {cambia}")
    for x in faltan:
        print('  FALTA', x)
    for mid in FUERA & set(hoy):
        print(f"  fuera del repo: {mid} · {hoy[mid].get('donde')}")
    if not escribir:
        print('en seco (--escribir para grabar)'); return 0 if not faltan else 1
    if 'sha256' not in cols:
        E.supa(DDL, solo_lectura=False)
    L = E.lit
    sets = []
    for f in filas:
        q = lambda v: 'NULL' if v is None else L(v)
        sets.append(f"INSERT INTO conocimiento.motor (id, nombre, version, donde, estado, dueno, archivo, commit, sha256, verificado{', que_hace' if f['que_hace'] else ''}) "
                    f"VALUES ({L(f['id'])}, {L(f['nombre'])}, {q(f['version'])}, {L(f['donde'])}, {L(f['estado'])}, 'loki', {L(f['archivo'])}, {q(f['commit'])}, {L(f['sha256'])}, now()"
                    f"{', ' + L(f['que_hace']) if f['que_hace'] else ''}) ON CONFLICT (id) DO UPDATE SET version=EXCLUDED.version, donde=EXCLUDED.donde, estado=EXCLUDED.estado, "
                    f"archivo=EXCLUDED.archivo, commit=EXCLUDED.commit, sha256=EXCLUDED.sha256, verificado=now()"
                    f"{', que_hace=EXCLUDED.que_hace, nombre=EXCLUDED.nombre' if f['que_hace'] else ''};")
    E.supa('BEGIN; SET LOCAL ROLE loki; ' + ' '.join(sets) +
           " INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
           f"(now(), 'loki', 'conocimiento.motor', 'update', NULL, 'catalogo_motores', '0.1', {len(filas)}, '{{\"que\": \"archivo, commit, sha256\"}}'::jsonb); COMMIT;",
           solo_lectura=False)
    return verificar(E)


def verificar(E=None):
    E = E or _espejo()
    cat = {r['id']: r for r in E.supa('SELECT id, archivo, sha256, estado FROM conocimiento.motor', solo_lectura=True)}
    mal = []
    for mid, r in cat.items():
        if mid in FUERA:
            continue
        if not r.get('archivo') or not r.get('sha256'):
            mal.append(f'{mid}: sin archivo o huella'); continue
        p = os.path.join(RAIZ, r['archivo'])
        if not os.path.exists(p):
            mal.append(f"{mid}: no está {r['archivo']}")
        elif sha(p) != r['sha256']:
            mal.append(f"{mid}: el archivo cambió y el catálogo no (correr actualizar)")
    print(f"verificar catálogo: {len(cat) - len(FUERA & set(cat)) - len(mal)}/{len(cat) - len(FUERA & set(cat))} con código y huella al día · "
          + ('PASA' if not mal else 'FALLA: ' + '; '.join(mal)))
    return 0 if not mal else 1


def autotest():
    import tempfile
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'loki')); os.makedirs(os.path.join(d, 'crm', 'seguimiento'))
    open(os.path.join(d, 'loki', 'x.py'), 'wb').write(b"VERSION = 'x 1.2 \xc2\xb7 2026-12-01'\r\nprint(1)\r\n")
    json.dump({'version': 'seguimiento 1.1'}, open(os.path.join(d, 'crm', 'seguimiento', 'MANIFIESTO.json'), 'w'))
    global MOTORES
    viejo = MOTORES
    MOTORES = {'x': ('X', 'loki/x.py', None, 'en GitHub'), 'seguimiento': ('S', 'crm/seguimiento/MANIFIESTO.json', 'q', 'e'),
               'y': ('Y', 'loki/no.py', None, 'en GitHub')}
    try:
        filas, faltan = armar(d, commit=lambda rel, raiz: 'abc1234')
    finally:
        MOTORES = viejo
    f = {x['id']: x for x in filas}
    casos = [('versión del VERSION del script', f['x']['version'] == 'x 1.2'),
             ('versión del manifiesto', f['seguimiento']['version'] == 'seguimiento 1.1'),
             ('huella sin fin de línea de Windows', f['x']['sha256'] == hashlib.sha256(b"VERSION = 'x 1.2 \xc2\xb7 2026-12-01'\nprint(1)\n").hexdigest()),
             ('motor sin archivo se informa', faltan and faltan[0].startswith('y:')),
             ('commit del archivo', f['x']['commit'] == 'abc1234')]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(bool(v) for _, v in casos)
    print(f'autotest catalogo_motores: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if a[:1] == ['actualizar']:
        sys.exit(actualizar('--escribir' in a))
    if a[:1] == ['verificar']:
        sys.exit(verificar())
    print(__doc__); sys.exit(2)
