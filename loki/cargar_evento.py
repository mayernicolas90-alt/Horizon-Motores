"""cargar_evento.py 1.1 · 17/12/2026 (1.0 · 30/11) · carga una base de inscriptos/asistentes de un evento (CAPPI, Nplay…)
a Supabase, tabla clientes.evento_asistente (dueño loki). Nicolás 30/11: «hacelo, cargá la base de cappi».

Uso (python -I -X utf8):
  cargar_evento.py ARCHIVO.xlsx --evento "CAPPI 2026"            control, no escribe
  cargar_evento.py ARCHIVO.xlsx --evento "CAPPI 2026" --escribir  crea la tabla si falta, carga como rol loki,
                                                                   relee y compara fila por fila, deja control.registro
Nunca pisa: si el evento ya tiene filas, FALLA (para recargar, otro nombre de evento o borrar a mano con «hacelo»).
"""
import sys, os, json, hashlib, re, argparse, importlib.util, datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location('espejo', os.path.join(AQUI, 'espejo.py'))
E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E)
VERSION = '1.1'
TABLA = 'clientes.evento_asistente'

CAMPOS = ['codigo', 'nombre', 'apellido', 'dni', 'email', 'telefono', 'empresa', 'cargo',
          'localidad', 'provincia', 'pais', 'categoria', 'socio', 'sponsor', 'estado']
ALIAS = {'codigo': 'codigo', 'nombre': 'nombre', 'apellido': 'apellido', 'dni': 'dni',
         'email': 'email', 'e@mail': 'email', 'mail': 'email', 'telefono': 'telefono', 'teléfono': 'telefono',
         'celular': 'telefono', 'empresa': 'empresa', 'cargo': 'cargo', 'localidad': 'localidad',
         'provincia': 'provincia', 'pais': 'pais', 'país': 'pais', 'categoria': 'categoria',
         'categoría': 'categoria', 'socio': 'socio', 'sponsor': 'sponsor', 'estado': 'estado',
         # 1.1 (17/12, FUNDETEC Encuentro 3-12): encabezados del sistema de acreditación
         'correo electrónico': 'email', 'correo electronico': 'email', 'teléfono de contacto': 'telefono',
         'telefono de contacto': 'telefono', 'institución, empresa u organización': 'empresa',
         'institucion, empresa u organizacion': 'empresa', 'apellido y nombre': 'nombre_completo'}
# «Apellido y nombre» en una sola columna (orden mezclado): va entero a nombre, apellido queda vacío.

DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLA} (
  evento text NOT NULL, fila integer NOT NULL,
  codigo text, nombre text, apellido text, dni text, email text, telefono text, empresa text, cargo text,
  localidad text, provincia text, pais text, categoria text, socio text, sponsor text, estado text,
  archivo text, hash_archivo text, cuit11 text,
  dueno text NOT NULL DEFAULT 'loki', mudado date NOT NULL DEFAULT current_date,
  PRIMARY KEY (evento, fila));
CREATE INDEX IF NOT EXISTS evento_asistente_email ON {TABLA} (lower(email));
CREATE INDEX IF NOT EXISTS evento_asistente_tel ON {TABLA} (telefono);
ALTER TABLE {TABLA} ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS leer ON {TABLA};
CREATE POLICY leer ON {TABLA} FOR SELECT TO crm2, loki, pm USING (true);
DROP POLICY IF EXISTS escribir_dueno ON {TABLA};
CREATE POLICY escribir_dueno ON {TABLA} FOR ALL TO loki USING (true) WITH CHECK (true);
REVOKE ALL ON {TABLA} FROM anon, authenticated;
GRANT SELECT ON {TABLA} TO crm2, pm;
GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLA} TO loki;
COMMENT ON TABLE {TABLA} IS 'Inscriptos/asistentes de eventos (CAPPI, Nplay…). Dueño loki. Carga: ~/.loki/cargar_evento.py';
"""


def txt(v):
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = re.sub(r'\s+', ' ', str(v)).strip()
    return s or None


def leer(archivo):
    import openpyxl
    wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    filas = list(ws.iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(filas) if sum(1 for c in r if txt(c) and txt(c).lower() in ALIAS) >= 3)
    mapa = {}
    for j, c in enumerate(filas[hi]):
        k = ALIAS.get((txt(c) or '').lower())
        if k and k not in mapa:
            mapa[k] = j
    out = []
    for n, r in enumerate(filas[hi + 1:], start=hi + 2):
        d = {k: txt(r[j]) if j < len(r) else None for k, j in mapa.items()}
        if not any(d.values()):
            continue
        if 'nombre_completo' in d:
            d['nombre'] = d.pop('nombre_completo')
        if d.get('email'):
            d['email'] = d['email'].lower()
        if d.get('telefono'):
            d['telefono'] = re.sub(r'\D', '', d['telefono']) or None
        d['fila'] = n
        out.append(d)
    return mapa, out


def control(filas, mapa):
    av, falla = [], []
    if not filas:
        falla.append('ninguna fila')
    for k in ('nombre', 'apellido', 'empresa'):
        if k not in mapa and not (k in ('nombre', 'apellido') and 'nombre_completo' in mapa):
            falla.append(f'falta columna {k}')
    if 'nombre_completo' in mapa:
        av.append('nombre: «Apellido y nombre» en una columna, va entero a nombre (apellido vacío)')
    if 'email' not in mapa and 'telefono' not in mapa:
        falla.append('sin email ni teléfono')
    for k in ('codigo', 'dni', 'email'):
        if k in mapa:
            vs = [f[k] for f in filas if f.get(k)]
            rep = len(vs) - len(set(vs))
            vac = len(filas) - len(vs)
            av.append(f'{k}: {rep} repetidos, {vac} vacíos')
            if k == 'codigo' and rep:
                falla.append('código repetido')
    sin_contacto = sum(1 for f in filas if not f.get('email') and not f.get('telefono'))
    av.append(f'sin email ni teléfono: {sin_contacto}')
    if sin_contacto > len(filas) * 0.2:
        falla.append('más del 20 % sin contacto')
    return ('FALLA' if falla else 'PASA'), falla, av


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('archivo'); ap.add_argument('--evento', required=True); ap.add_argument('--escribir', action='store_true')
    a = ap.parse_args()
    h = hashlib.sha1(open(a.archivo, 'rb').read()).hexdigest()[:16]
    mapa, filas = leer(a.archivo)
    ver, falla, av = control(filas, mapa)
    print(f'CONTROL {ver} · {a.evento} · {len(filas)} filas · columnas: {", ".join(sorted(mapa))} · hash {h}')
    for x in av: print('  ', x)
    for x in falla: print('   FALLA:', x)
    if ver != 'PASA' or not a.escribir:
        return 0 if ver == 'PASA' else 1
    E.supa(DDL, solo_lectura=False)
    ya = E.supa(f"SELECT count(*) n FROM {TABLA} WHERE evento={E.lit(a.evento)}")[0]['n']
    if int(ya):
        print(f'FALLA: {a.evento} ya tiene {ya} filas cargadas; no se pisa'); return 1
    cols = ['evento', 'fila'] + CAMPOS + ['archivo', 'hash_archivo']
    arch = os.path.basename(a.archivo)
    vals = []
    for f in filas:
        fila = [a.evento, f['fila']] + [f.get(k) for k in CAMPOS] + [arch, h]
        vals.append('(' + ','.join('NULL' if v is None else (str(v) if isinstance(v, int) else E.lit(v)) for v in fila) + ')')
    det = json.dumps({'evento': a.evento, 'archivo': arch, 'via': 'SET LOCAL ROLE loki', 'script': 'cargar_evento.py'}, ensure_ascii=False)
    sql = (f"BEGIN; SET LOCAL ROLE loki; INSERT INTO {TABLA} ({','.join(cols)}) VALUES {','.join(vals)}; "
           f"INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, hash_entrada, filas, detalle) "
           f"VALUES (now(), 'loki', '{TABLA}', 'carga', {E.lit(a.evento)}, 'cargar_evento', '{VERSION}', '{h}', {len(filas)}, {E.lit(det)}::jsonb); COMMIT;")
    E.supa(sql, solo_lectura=False)
    vuelta = E.supa(f"SELECT fila,{','.join(CAMPOS)} FROM {TABLA} WHERE evento={E.lit(a.evento)} ORDER BY fila")
    env = {f['fila']: [f.get(k) for k in CAMPOS] for f in filas}
    dif = [r['fila'] for r in vuelta if env.get(r['fila']) != [r[k] for k in CAMPOS]]
    ok = len(vuelta) == len(filas) and not dif
    print(f'RELECTURA {"PASA" if ok else "FALLA"} · enviadas {len(filas)} · leídas {len(vuelta)} · distintas {len(dif)} {dif[:10]}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
