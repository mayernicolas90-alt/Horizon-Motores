#!/usr/bin/env python3
"""pedidos_nm.py 0.2 · 04/12/2026 · cruza cada cotización NM con su pedido de venta de Finnegans (pedido del PM eh, Nicolás «Sí, arrancá»).
0.2 (04/12, nota fy): suma los pedidos de SUR TECHNOLOGY desde el 27/11 (finnegans.r54_pedido_sur, doc «SUR PEDVTA - N»).

Fuente de pedidos: biblioteca.pedidos (Finnegans «Pedido de Venta», la que mantiene el PM; cabecera: cliente, fecha, bruto,
total). No trae CUIT ni producto: el CUIT sale del nombre EXACTO del cliente en biblioteca.ventas (mismo Finnegans, mismo
nombre) y el cruce es por CUIT + importe neto (bruto del pedido = neto de la NM, tolerancia 0,5 % o USD 1) + fecha (el pedido
entre 3 días antes y 90 después de la NM). Nunca solo por cliente (L-208: Infinitel 8.000 m Totalmente Seco ≠ NM59 Seco).
Cada pedido se usa una sola vez: si hay varios, gana el más cercano en fecha (compras repetidas del mismo importe).

Escribe en comercial.cotizacion (columnas pedido_doc, pedido_fecha, pedido_bruto, pedido_cruce). No toca «pedido» (la marca
del CRM), ni el estado: si una NM rechazada tiene pedido, lo informa como conflicto para que decida Nicolás.

Uso (python -I): pedidos_nm.py [--escribir] · pedidos_nm.py --ddl · pedidos_nm.py --autotest
"""
import datetime as D, importlib.util, json, os, re, sys

VERSION = 'pedidos_nm 0.2 · 2026-12-04'
DDL = """BEGIN;
ALTER TABLE comercial.cotizacion ADD COLUMN IF NOT EXISTS pedido_doc text, ADD COLUMN IF NOT EXISTS pedido_fecha text,
  ADD COLUMN IF NOT EXISTS pedido_bruto double precision, ADD COLUMN IF NOT EXISTS pedido_cruce text;
COMMENT ON COLUMN comercial.cotizacion.pedido_doc IS 'Pedido de venta de Finnegans de esta NM (biblioteca.pedidos «Doc-nro int», p. ej. PEDVTA - 2105). Lo escribe loki/pedidos_nm.py.';
COMMENT ON COLUMN comercial.cotizacion.pedido_fecha IS 'Fecha del pedido de venta (AAAA-MM-DD).';
COMMENT ON COLUMN comercial.cotizacion.pedido_bruto IS 'Bruto del pedido (USD sin IVA): igual al neto de la NM ± 0,5 %.';
COMMENT ON COLUMN comercial.cotizacion.pedido_cruce IS 'Cómo se cruzó: «CUIT + importe + fecha (pedidos_nm 0.1)» o vacío si no hay pedido.';
INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle)
VALUES (now(), 'loki', 'comercial.cotizacion', 'carga', NULL, 'pedidos_nm', '0.1', 0, '{"tipo": "ddl", "que": "pedido_doc, pedido_fecha, pedido_bruto, pedido_cruce"}'::jsonb);
COMMIT;"""


def c11(c):
    return re.sub(r'\D', '', str(c or ''))


def fd(s):
    return D.date.fromisoformat(str(s)[:10])


def cruzar(cots, peds):
    """cots: {numero, cuit11, fecha, neto, estado} · peds: {doc, f, cuit, b, m} → {numero: (pedido|None, nota)}"""
    cand = []
    for c in cots:
        if not c.get('cuit11') or not c.get('fecha') or c.get('neto') in (None, 0):
            continue
        tol = max(1.0, 0.005 * float(c['neto']))
        for p in peds:
            if p.get('cuit') != c['cuit11'] or p.get('m') != 'Dólares':
                continue
            dd = (fd(p['f']) - fd(c['fecha'])).days
            if -3 <= dd <= 90 and abs(float(p['b']) - float(c['neto'])) <= tol:
                cand.append((abs(dd), c['numero'], p['doc'], p))
    usados, asign = set(), {}
    for dd, nm, doc, p in sorted(cand, key=lambda x: (x[0], x[1], x[2])):   # el más cercano en fecha primero
        if nm in asign or doc in usados:
            continue
        asign[nm] = p
        usados.add(doc)
    out = {}
    for c in cots:
        p = asign.get(c['numero'])
        nota = ''
        if p and c.get('estado') == 'rechazada':
            nota = 'conflicto: NM rechazada con pedido'
        elif not p and c.get('estado') == 'aceptada':
            nota = 'aceptada sin pedido encontrado'
        out[c['numero']] = (p, nota)
    return out


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _regla():
    """empresa_fin.py (regla única: Horizon + SUR desde el 27/11), al lado de este script."""
    sp = importlib.util.spec_from_file_location('empresa_fin', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'empresa_fin.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def correr(escribir=False):
    E = _espejo()
    q = lambda s: E.supa(s, solo_lectura=True)
    n2c = {r['cliente'].strip().lower(): c11(r['cuit']) for r in q("SELECT cliente, cuit FROM biblioteca.ventas GROUP BY 1, 2")}
    peds = q('SELECT "Doc-nro int" doc, "Fecha" f, "Cliente" c, "Bruto" b, "Moneda" m FROM biblioteca.pedidos')
    corte = _regla().CORTE_SUR   # desde el 27/11 los pedidos salen por SUR TECHNOLOGY (finnegans.r54_pedido_sur)
    peds += [dict(r, doc='SUR PEDVTA - ' + str(int(r['nro']))) for r in q(
        'SELECT "Nro comp" nro, "Fecha" f, "Cliente" c, "Bruto" b, "Moneda" m FROM finnegans.r54_pedido_sur '
        f"WHERE \"Fecha\" >= '{corte}' AND coalesce(\"Estado\", '') <> 'Anulada'")]
    for p in peds:
        p['cuit'] = n2c.get((p['c'] or '').strip().lower())
    cots = q("SELECT id, numero, cliente, cuit11, fecha, neto, estado FROM comercial.cotizacion WHERE coalesce(archivada,0)=0 AND numero IS NOT NULL")
    res = cruzar(cots, peds)
    con = [(c, res[c['numero']]) for c in cots if res[c['numero']][0]]
    print(f"{VERSION} · {len(peds)} pedidos ({sum(1 for p in peds if not p['cuit'])} sin CUIT por nombre) · {len(cots)} NM · con pedido {len(con)}")
    for c in sorted(cots, key=lambda c: c['numero']):
        p, nota = res[c['numero']]
        if p or nota:
            print(f"  {c['numero']:24} {str(c['cliente'])[:28]:28} {c['estado']:9} neto {c['neto']:>9} → "
                  + (f"{p['doc']} {p['f']} {float(p['b']):.2f}" if p else '—') + (f" · {nota}" if nota else ''))
    if not escribir:
        print('en seco: no se escribió nada (--escribir para grabar)'); return 0
    L = E.lit
    ups = ' '.join(f"UPDATE comercial.cotizacion SET pedido_doc={L(p['doc'])}, pedido_fecha={L(str(p['f'])[:10])}, pedido_bruto={float(p['b'])}, "
                   f"pedido_cruce={L('CUIT + importe + fecha (' + VERSION + ')')} WHERE id={L(c['id'])};" for c, (p, _) in con)
    E.supa('BEGIN; SET LOCAL ROLE loki; UPDATE comercial.cotizacion SET pedido_doc=NULL, pedido_fecha=NULL, pedido_bruto=NULL, pedido_cruce=NULL '
           "WHERE pedido_cruce IS NOT NULL; " + ups + " INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) "
           f"VALUES (now(), 'loki', 'comercial.cotizacion', 'update', NULL, 'pedidos_nm', '0.2', {len(con)}, "
           f"{L(json.dumps({'fuente': 'biblioteca.pedidos + finnegans.r54_pedido_sur (desde el 27/11) + biblioteca.ventas (nombre → CUIT)', 'con_pedido': len(con)}))}::jsonb); COMMIT;", solo_lectura=False)
    n = q("SELECT count(*) n FROM comercial.cotizacion WHERE pedido_doc IS NOT NULL")[0]['n']
    inf = q("SELECT pedido_doc FROM comercial.cotizacion WHERE numero='NM59'")
    ok = int(n) == len(con) and (not inf or inf[0]['pedido_doc'] is None)
    print(f"grabado: {n} NM con pedido · NM59 Infinitel sin pedido = {'sí' if inf and inf[0]['pedido_doc'] is None else 'no'} · {'PASA' if ok else 'FALLA'}")
    return 0 if ok else 1


def autotest():
    P = lambda doc, f, cuit, b, m='Dólares': dict(doc=doc, f=f, cuit=cuit, b=b, m=m)
    C = lambda nm, cuit, f, neto, est='aceptada': dict(numero=nm, cuit11=cuit, fecha=f, neto=neto, estado=est)
    cots = [C('NM59', '30715647954', '2026-11-24', 6180), C('NM37', '30715647954', '2026-10-16', 8480),
            C('NM20', '1', '2026-09-22', 510), C('NM35', '1', '2026-10-20', 510), C('NM56', '1', '2026-11-17', 510),
            C('NM07', '2', '2026-08-27', 3825, 'rechazada'), C('NM99', '3', '2026-11-01', 100)]
    peds = [P('PEDVTA - 2105', '2026-11-27', '30715647954', 6360), P('PEDVTA - 2066', '2026-10-16', '30715647954', 8480),
            P('PEDVTA - 2045', '2026-09-22', '1', 510), P('PEDVTA - 2062', '2026-10-21', '1', 510), P('PEDVTA - 2094', '2026-11-17', '1', 510),
            P('PEDVTA - 2025', '2026-08-31', '2', 3825), P('PEDVTA - 9', '2026-11-01', '3', 100, 'Pesos')]
    r = cruzar(cots, peds)
    doc = lambda nm: r[nm][0] and r[nm][0]['doc']
    casos = [('Infinitel: el pedido 8.000 m Totalmente Seco (6.360) no es la NM59 (6.180)', doc('NM59') is None),
             ('Infinitel NM37: mismo CUIT e importe = su pedido', doc('NM37') == 'PEDVTA - 2066'),
             ('compras repetidas del mismo importe: cada NM con su pedido más cercano',
              (doc('NM20'), doc('NM35'), doc('NM56')) == ('PEDVTA - 2045', 'PEDVTA - 2062', 'PEDVTA - 2094')),
             ('NM rechazada con pedido = conflicto (no cambia el estado)', r['NM07'][1].startswith('conflicto')),
             ('pedido en pesos no cruza', doc('NM99') is None),
             ('aceptada sin pedido queda avisada', r['NM59'][1] == 'aceptada sin pedido encontrado')]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest pedidos_nm: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if '--ddl' in a:
        _espejo().supa(DDL, solo_lectura=False); print('columnas de pedido creadas'); sys.exit(0)
    sys.exit(correr('--escribir' in a))
