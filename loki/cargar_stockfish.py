"""Carga de la foto Stockfish del CRM 5SPm (exportación 24/11, C:\\Loki\\entrada\\crm_2026-11-24\\datacenter) a Supabase.
Nicolás 01/12: «Sí, cargala». Tabla nueva motores.stockfish_valor (como las otras de motores: RLS leer/escribir_dueno) +
código y ficha de los motores en conocimiento.documento. Control: sha del código = huellaCodigo; filas y suma releídas."""
import json, hashlib, importlib.util, sys
DIR = r'C:\Loki\entrada\crm_2026-11-24\datacenter'
sp = importlib.util.spec_from_file_location('espejo', r'C:\Users\horiz\.loki\espejo.py'); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E)
ESCRIBIR = '--escribir' in sys.argv
L = E.lit
ld = lambda f: json.load(open(f'{DIR}\\{f}', encoding='utf-8'))
sf, au, va = ld('stockfish.json'), ld('stockfish_auditor.json'), ld('stockfish_valor.json')

for n, d in (('stockfish 1.0', sf), ('auditor 2.6', au)):
    h = hashlib.sha256(d['codigo'].encode()).hexdigest()[:12]
    hu = d['huellaCodigo'].split()[0]
    print(f"{n}: huella {hu} · calculada {h} · {'PASA' if h == hu else 'FALLA'}")
    assert h == hu

foto, ver = va['hoy'], va['version']
cuentas = va['cuentas']
suma = round(sum(float(c['valor'] or 0) for c in cuentas.values()), 2)
print(f"valor {ver} foto {foto}: {len(cuentas)} cuentas · {sum(1 for c in cuentas.values() if c['valor'])} con valor>0 · suma {suma}")
if not ESCRIBIR:
    print('en seco: no se escribió nada (--escribir para cargar)'); sys.exit(0)

DDL = """BEGIN;
CREATE TABLE IF NOT EXISTS motores.stockfish_valor (
  foto date NOT NULL, crm_id text NOT NULL, cuit11 text, empresa text, valor numeric, componentes jsonb,
  version text, pesos jsonb, fuente text, cargado timestamptz DEFAULT now(), dueno text DEFAULT 'loki',
  PRIMARY KEY (foto, crm_id));
ALTER TABLE motores.stockfish_valor ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS leer ON motores.stockfish_valor;
CREATE POLICY leer ON motores.stockfish_valor FOR SELECT TO crm2, loki, pm USING (true);
DROP POLICY IF EXISTS escribir_dueno ON motores.stockfish_valor;
CREATE POLICY escribir_dueno ON motores.stockfish_valor FOR ALL TO loki USING (true) WITH CHECK (true);
GRANT SELECT ON motores.stockfish_valor TO crm2, loki, pm;
GRANT INSERT, UPDATE, DELETE ON motores.stockfish_valor TO loki;
COMMENT ON TABLE motores.stockfish_valor IS 'Foto del Stockfish valor (CRM 5SPm datacenter/stockfish_valor). Dueño loki. Carga 01/12/2026 por «cargala» de Nicolás.';
INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle)
VALUES (now(), 'loki', 'motores.stockfish_valor', 'carga', NULL, 'cargar_stockfish', '1.0', 0, '{"tipo": "ddl", "por": "Nicolás 01/12 «Sí, cargala»"}'::jsonb);
COMMIT;"""
E.supa(DDL, solo_lectura=False)

fuente = 'CRM 5SPm datacenter/stockfish_valor · exportación 24/11 (C:\\Loki\\entrada\\crm_2026-11-24)'
vals = []
for cid, c in cuentas.items():
    vals.append(f"('{foto}', {L(cid)}, {c['valor'] if c['valor'] is not None else 'NULL'}, {L(json.dumps({k: v for k, v in c.items() if k != 'valor'}, ensure_ascii=False))}::jsonb)")
docs = []
for did, d, tit in (('stockfish_motor_1.0', sf, 'Stockfish 1.0 · motor comercial (código y ficha, CRM datacenter/stockfish 08/11)'),
                    ('stockfish_auditor_2.6', au, 'Stockfish auditor 2.6 · Horizon CRM (código y ficha, CRM datacenter/stockfish_auditor 13/11)')):
    docs.append(f"({L(did)}, {L(tit)}, {L(json.dumps(d, ensure_ascii=False, indent=1))}, 'stockfish', {L(str(d.get('version')))}, {L(str(d.get('actualizado')))})")
sql = ('BEGIN; SET LOCAL ROLE loki; '
       'INSERT INTO motores.stockfish_valor (foto, crm_id, valor, componentes) VALUES ' + ', '.join(vals) + ' ON CONFLICT (foto, crm_id) DO NOTHING; '
       f"UPDATE motores.stockfish_valor s SET version={L(ver)}, pesos={L(json.dumps(va['pesos']))}::jsonb, fuente={L(fuente)}, "
       "cuit11=nullif(regexp_replace(coalesce(o.cuit,''),'\\D','','g'),''), empresa=o.empresa "
       f"FROM comercial.oportunidad o WHERE o.id=s.crm_id AND s.foto='{foto}'; "
       f"UPDATE motores.stockfish_valor SET version={L(ver)}, pesos={L(json.dumps(va['pesos']))}::jsonb, fuente={L(fuente)} WHERE foto='{foto}' AND version IS NULL; "
       'INSERT INTO conocimiento.documento (id, titulo, texto, tema, version, fecha) VALUES ' + ', '.join(docs) + ' ON CONFLICT DO NOTHING; '
       "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
       f"(now(), 'loki', 'motores.stockfish_valor', 'carga', '{foto}', 'cargar_stockfish', '1.0', {len(vals)}, {L(json.dumps({'fuente': fuente, 'suma_valor': suma}))}::jsonb), "
       "(now(), 'loki', 'conocimiento.documento', 'carga', 'stockfish_motor_1.0,stockfish_auditor_2.6', 'cargar_stockfish', '1.0', 2, "
       f"{L(json.dumps({'huellas': [sf['huellaCodigo'], au['huellaCodigo']]}))}::jsonb); COMMIT;")
E.supa(sql, solo_lectura=False)

r = E.supa(f"SELECT count(*) n, count(cuit11) con_cuit, round(sum(valor),2) s, count(*) FILTER (WHERE valor>0) pos FROM motores.stockfish_valor WHERE foto='{foto}'", solo_lectura=True)[0]
print('relectura:', r, '·', 'PASA' if int(r['n']) == len(cuentas) and float(r['s']) == suma else 'FALLA')
for did, d in (('stockfish_motor_1.0', sf), ('stockfish_auditor_2.6', au)):
    t = E.supa(f"SELECT texto FROM conocimiento.documento WHERE id={L(did)}", solo_lectura=True)[0]['texto']
    h = hashlib.sha256(json.loads(t)['codigo'].encode()).hexdigest()[:12]
    print(did, 'código releído', h, 'PASA' if h == d['huellaCodigo'].split()[0] else 'FALLA')
