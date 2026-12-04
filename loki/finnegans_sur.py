#!/usr/bin/env python3
"""finnegans_sur.py 0.1 · 04/12/2026 · carga a finnegans.* los reportes de SUR TECHNOLOGY que el PM dejó en pm.archivo (nota fy).

Desde el 27/11 Horizon factura por SUR TECHNOLOGY (empresa_fin.py). El PM subió las cabeceras de SUR a pm.archivo, pero el rol pm
no puede crear tablas en finnegans. Este script las crea igual que las del PM (r19_pedido, r22_comprobante): columnas del CSV
tal cual (texto), _fila, dueno 'pm', mudado; RLS con leer (crm2, loki, pm) y escribir_dueno (pm). Queda dueno 'pm': el PM las
mantiene; Loki solo las crea y las carga la primera vez.
  r54_pedido_sur   ← finnegans_Reporte_54_2026-12-04_SUR_pedido_venta   (Pedido de Venta de SUR, cabecera)
  r55_factura_sur  ← finnegans_Reporte_55_2026-12-04_SUR_factura_venta  (Factura de Venta de SUR, cabecera)
No traen producto ni cantidad: el cruce pedido ↔ NM por renglón sigue esperando el pedido de venta por renglón.

Control: filas en la tabla = filas del CSV · suma de Total igual · sha256 del archivo anotado en finnegans.reporte.
Uso (python -I -X utf8): finnegans_sur.py [--escribir] · finnegans_sur.py --autotest
"""
import base64, csv, hashlib, importlib.util, io, json, os, sys

VERSION = 'finnegans_sur 0.1 · 2026-12-04'
CARGAS = [
    ('r54_pedido_sur', 'finnegans_Reporte_54_2026-12-04_SUR_pedido_venta', 'Reporte_54 (Pedido de Venta, cabecera, SUR TECHNOLOGY, Finnegans)'),
    ('r55_factura_sur', 'finnegans_Reporte_55_2026-12-04_SUR_factura_venta', 'Reporte_55 (Factura de Venta, cabecera, SUR TECHNOLOGY, Finnegans)'),
]
NOTA = ('Cabecera de SUR TECHNOLOGY. Desde el 27/11/2026 Horizon factura por SUR: filtrar con empresa_fin (Horizon siempre, '
        'SUR desde 2026-11-27). Sin producto ni cantidad. Creada por Loki (nota fy del PM, «hacelo» de Nicolás 04/12); la mantiene el PM.')


def leer_csv(b):
    t = b.decode('utf-8') if _es_utf8(b) else b.decode('latin-1')
    filas = list(csv.reader(io.StringIO(t.lstrip('﻿')), delimiter=';'))
    cab = [c.strip() for c in filas[0]]
    datos = [f + [''] * (len(cab) - len(f)) for f in filas[1:] if any(x.strip() for x in f)]
    if any(len(f) > len(cab) for f in datos):
        raise ValueError('fila con más columnas que la cabecera')
    return cab, datos


def _es_utf8(b):
    try:
        b.decode('utf-8'); return True
    except UnicodeDecodeError:
        return False


def num(s):
    try:
        return float(str(s).replace(',', '.'))
    except ValueError:
        return 0.0


def q_ident(c):
    return '"' + c.replace('"', '""') + '"'


def ddl(tabla, cab):
    cols = ', '.join(f'{q_ident(c)} text' for c in cab)
    t = f'finnegans.{tabla}'
    return (f"CREATE TABLE {t} (_fila integer PRIMARY KEY, {cols}, dueno text DEFAULT 'pm', mudado date DEFAULT CURRENT_DATE); "
            f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY; "
            f"CREATE POLICY leer ON {t} FOR SELECT TO crm2, loki, pm USING (true); "
            f"CREATE POLICY escribir_dueno ON {t} FOR ALL TO pm USING (true) WITH CHECK (true); "
            f"GRANT SELECT ON {t} TO loki, crm2; GRANT SELECT, INSERT, UPDATE, DELETE ON {t} TO pm; ")


def inserts(tabla, cab, datos, L, tam=400):
    cols = '_fila, ' + ', '.join(q_ident(c) for c in cab)
    for i in range(0, len(datos), tam):
        vals = ', '.join('(' + str(i + j + 1) + ', ' + ', '.join(L(x) for x in f) + ')' for j, f in enumerate(datos[i:i + tam]))
        yield f'INSERT INTO finnegans.{tabla} ({cols}) VALUES {vals};'


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espejo.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def correr(escribir=False):
    E = _espejo()
    q = lambda s: E.supa(s, solo_lectura=True)
    L = E.lit
    ok_total = True
    for tabla, aid, nombre in CARGAS:
        a = q(f"SELECT nombre, sha256, encode(contenido, 'base64') b FROM pm.archivo WHERE id={L(aid)}")
        if not a:
            print(f'{tabla}: falta {aid} en pm.archivo · FALLA'); ok_total = False; continue
        b = base64.b64decode(a[0]['b'])
        sha = hashlib.sha256(b).hexdigest()
        cab, datos = leer_csv(b)
        fechas = sorted(f[cab.index('Fecha')][:10] for f in datos if f[cab.index('Fecha')])
        tot = round(sum(num(f[cab.index('Total')]) for f in datos), 2)
        print(f"{tabla} ← {a[0]['nombre']} · {len(datos)} filas · {len(cab)} columnas · {fechas[0]} a {fechas[-1]} · Total {tot:,.2f} · "
              f"sha {'igual' if sha == a[0]['sha256'] else 'DISTINTO'}")
        if sha != a[0]['sha256']:
            ok_total = False; continue
        existe = q(f"SELECT to_regclass('finnegans.{tabla}') r")[0]['r']
        if existe:
            print(f'  ya existe finnegans.{tabla}: no se pisa')
        elif escribir:
            sql = 'BEGIN; ' + ddl(tabla, cab) + ' '.join(inserts(tabla, cab, datos, L)) + (
                f" INSERT INTO finnegans.reporte (tabla, archivo, asset_pm, sha256, desde, hasta, filas, nombre, notas, dueno, mudado) VALUES "
                f"({L(tabla)}, {L(a[0]['nombre'])}, {L(aid)}, {L(sha)}, {L(fechas[0])}, {L(fechas[-1])}, {len(datos)}, {L(nombre)}, {L(NOTA)}, 'pm', CURRENT_DATE); "
                "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
                f"(now(), 'loki', {L('finnegans.' + tabla)}, 'carga', NULL, 'finnegans_sur', '0.1', {len(datos)}, "
                f"{L(json.dumps({'archivo': aid, 'sha256': sha, 'pedido': 'PM nota fy', 'hacelo': 'Nicolás 04/12'}))}::jsonb); COMMIT;")
            E.supa(sql, solo_lectura=False)
        else:
            print('  en seco: no se escribió nada (--escribir para crear y cargar)'); continue
        r = q(f'SELECT count(*) n, round(sum(replace("Total", \',\', \'.\')::numeric), 2) t FROM finnegans.{tabla}')[0]
        ok = int(r['n']) == len(datos) and abs(float(r['t'] or 0) - tot) < 0.01
        print(f"  control: {r['n']} filas · Total {float(r['t'] or 0):,.2f} · {'PASA' if ok else 'FALLA'}")
        ok_total &= ok
    return 0 if ok_total else 1


def autotest():
    b = 'Empresa;Fecha;Nro comp;Cliente;Total\nSUR TECHNOLOGY S.A.;2026-12-03;00000511;Fibernext;1827.6\n\nSUR;2026-12-02;510;D\xf3lares SA;10\n'.encode('latin-1')
    cab, datos = leer_csv(b)
    L = lambda x: "'" + str(x).replace("'", "''") + "'"
    ins = list(inserts('t', cab, datos, L, tam=1))
    d = ddl('t', cab)
    casos = [cab == ['Empresa', 'Fecha', 'Nro comp', 'Cliente', 'Total'], len(datos) == 2, datos[1][3] == 'Dólares SA',
             len(ins) == 2 and ins[1].startswith('INSERT INTO finnegans.t (_fila, "Empresa"') and '(2, ' in ins[1],
             '"Nro comp" text' in d and 'TO pm USING (true)' in d and 'GRANT SELECT ON finnegans.t TO loki, crm2' in d,
             leer_csv('A;B\n1;2\n'.encode('utf-8'))[1] == [['1', '2']], num('1,5') == 1.5]
    print(f'autotest finnegans_sur: {sum(casos)}/{len(casos)}')
    return 0 if all(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    sys.exit(correr('--escribir' in a))
