"""transferencias.py 0.1 · 01/12/2026 · reconoce comprobantes de transferencia y los cruza con las cotizaciones (Nicolás 01/12: «armalo ahora»).

Lee el comprobante (PDF de home banking, o los datos a mano si vino como foto), saca pagador, monto, fecha e id de la
operación, y lo cruza con comercial.cotizacion en Supabase: ganadas del mismo CUIT con pago sin confirmar. Dice si el
monto cierra con el TC de la cotización o qué TC implica, y avisa si la operación ya estaba cargada.

Sin --escribir solo muestra (no toca nada). Con --escribir --nm NMxx graba pago (confirmado o parcial), pago_at = fecha del
comprobante, nota con los datos, fila en control.registro (SET LOCAL ROLE loki) y anotación en la bitácora.

Uso (python -I -X utf8):
  transferencias.py COMPROBANTE.pdf [más.pdf …]
  transferencias.py --manual --cuit 30-71766729-4 --monto 1105000 --fecha 27/11/2026 [--op ID] [--usd] [--receptor CUIT]
  … --escribir --nm NM61 [--parcial] [--motivo "se respeta el TC de la factura"]
  transferencias.py --autotest
"""
import argparse, datetime, importlib.util, json, os, re, sys

VERSION = '0.1'
AQUI = os.path.dirname(os.path.abspath(__file__))
TOLERANCIA = 0.015          # 1,5 % entre el TC implícito y el de la cotización
RECEPTORES = {              # cuentas propias ya vistas en comprobantes (se suman a medida que aparecen)
    '30714041440': 'Espacio Tecno SA / Sur Technology S.A.',
}


def _mod(nombre):
    sp = importlib.util.spec_from_file_location(nombre, os.path.join(AQUI, nombre + '.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- lectura del comprobante
def texto_pdf(ruta):
    import pdfplumber
    with pdfplumber.open(ruta) as pdf:
        return '\n'.join((p.extract_text() or '') for p in pdf.pages)


def _cuit(s):
    d = re.sub(r'\D', '', s or '')
    return d if len(d) == 11 else None


def _monto(s):
    return float(s.replace('.', '').replace(',', '.'))


def parsear(t):
    """Datos de un comprobante a partir de su texto. Devuelve dict; los campos que no aparecen quedan en None."""
    r = {'op': None, 'fecha': None, 'monto': None, 'moneda': None, 'cuit_pagador': None, 'pagador': None,
         'cuit_receptor': None, 'receptor': None, 'banco': None}
    m = re.search(r'(?i)(?:identificador de la operaci[oó]n|n[°ºro.]*\s*de\s*(?:operaci[oó]n|transacci[oó]n|comprobante)|'
                  r'c[oó]digo de (?:operaci[oó]n|transacci[oó]n))\s*:?\s*([A-Za-z0-9\-]{5,})', t)
    r['op'] = m.group(1) if m else None
    m = re.search(r'\b(\d{2}/\d{2}/\d{4})\b', t)
    r['fecha'] = m.group(1) if m else None
    m = re.search(r'(U\$S|US\$|USD|u\$s|\$|ARS)\s*([\d.]+,\d{2})', t)
    if m:
        r['moneda'] = 'USD' if re.match(r'(?i)u\$s|us\$|usd', m.group(1)) else 'ARS'
        r['monto'] = _monto(m.group(2))
    # bloques pagador / destinatario
    cuits = [(x.start(), _cuit(x.group(0))) for x in re.finditer(r'\b\d{2}-?\d{8}-?\d\b', t)]
    pos_pag = re.search(r'(?i)pagador|ordenante|origen|cuenta a debitar|titular', t)
    pos_dst = re.search(r'(?i)destinatario|beneficiario|destino|receptor', t)
    if pos_pag and pos_dst:
        pag = [c for p, c in cuits if pos_pag.start() <= p < pos_dst.start()] or \
              [c for p, c in cuits if p >= pos_pag.start() and (p < pos_dst.start() or pos_pag.start() > pos_dst.start())]
        dst = [c for p, c in cuits if p >= pos_dst.start() and (p < pos_pag.start() or pos_dst.start() > pos_pag.start())]
        r['cuit_pagador'] = pag[0] if pag else None
        r['cuit_receptor'] = dst[0] if dst else None
    if not r['cuit_pagador'] and cuits:
        r['cuit_pagador'] = cuits[0][1]
        r['cuit_receptor'] = cuits[1][1] if len(cuits) > 1 else None
    for clave, cuit in (('pagador', r['cuit_pagador']), ('receptor', r['cuit_receptor'])):
        if cuit:
            m = re.search(cuit + r'\s+(.+)', re.sub(r'(\d{2})-(\d{8})-(\d)', r'\1\2\3', t))
            r[clave] = m.group(1).strip() if m else None
    # banco del pagador: lo que aparece antes del bloque destinatario (el banco de destino no cuenta)
    t_banco = t[:pos_dst.start()] if pos_dst else t
    if re.search(r'Office Banking', t):
        t_banco = 'Galicia ' + t_banco
    m = re.search(r'(?i)\b(Galicia|Santander|Naci[oó]n|BBVA|Macro|Credicoop|ICBC|Patagonia|Supervielle|Ciudad|Provincia|'
                  r'Hipotecario|Comafi|Brubank|Mercado ?Pago|Ual[aá])\b', t_banco)
    r['banco'] = m.group(1) if m else None
    return r


# ---------------------------------------------------------------- cruce con Supabase
def candidatos(E, cuit11):
    sql = ("SELECT id, numero, cliente, estado, fecha_ganada, tc, total, pago, pago_at, factura, despacho, entrega "
           f"FROM comercial.cotizacion WHERE cuit11={E.lit(cuit11)} AND coalesce(archivada,0)=0 "
           "AND (estado='aceptada' OR estado='enviada') AND coalesce(pago,'') <> 'confirmado' "
           "ORDER BY (estado='aceptada') DESC, fecha DESC LIMIT 12")
    return E.supa(sql, solo_lectura=True)


def ya_cargada(E, op):
    if not op:
        return []
    return E.supa(f"SELECT numero, cliente FROM comercial.cotizacion WHERE notas ILIKE {E.lit('%' + op + '%')}",
                  solo_lectura=True)


def evaluar(c, monto, moneda):
    """Cómo cierra el pago contra una cotización (total en USD)."""
    total, tc = float(c['total'] or 0), float(c['tc'] or 0)
    if not total:
        return 'sin total', None
    if moneda == 'USD':
        d = monto - total
        return ('cierra en USD' if abs(d) <= max(1, total * 0.005) else f'USD {d:+,.2f} contra el total'), None
    implicito = monto / total
    if tc and abs(implicito / tc - 1) <= TOLERANCIA:
        return f'cierra con el TC de la cotización ({tc:,.0f})', implicito
    falta = total * tc - monto if tc else None
    txt = f'TC implícito {implicito:,.2f}' + (f' (cotización {tc:,.0f}; con ese TC faltarían ARS {falta:,.0f})' if tc else '')
    return txt, implicito


def fmt_ars(x):
    return f'{x:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def mostrar(E, d, origen):
    cuit = d['cuit_pagador']
    print(f"COMPROBANTE {origen}")
    print(f"  operación {d['op'] or '—'} · {d['banco'] or 'banco ?'} · fecha {d['fecha'] or '—'} · "
          f"{d['moneda'] or '?'} {fmt_ars(d['monto']) if d['monto'] else '—'}")
    print(f"  pagador {cuit or '—'} {d['pagador'] or ''}")
    rc = d['cuit_receptor']
    aviso = '' if not rc else (f"(cuenta propia: {RECEPTORES[rc]})" if rc in RECEPTORES else '· AVISO: receptor no visto antes')
    print(f"  receptor {rc or '—'} {d['receptor'] or ''} {aviso}")
    faltan = [k for k in ('cuit_pagador', 'monto', 'fecha') if not d[k]]
    if faltan:
        print(f"  FALLA: no pude leer {', '.join(faltan)} · usá --manual")
        return []
    dup = ya_cargada(E, d['op'])
    if dup:
        print('  AVISO: esta operación ya figura en ' + ', '.join(f"{x['numero']} ({x['cliente']})" for x in dup))
    cs = candidatos(E, cuit)
    if not cs:
        print('  sin cotizaciones abiertas de ese CUIT (ganadas o enviadas con pago sin confirmar)')
        return []
    print('  CANDIDATAS')
    for c in cs:
        txt, _ = evaluar(c, d['monto'], d['moneda'])
        print(f"   {c['numero']} · {c['estado']} · USD {c['total']} · pago {c['pago'] or '—'} · factura {c['factura'] or '—'} → {txt}")
    if len(cs) > 1:
        suma = {'total': sum(float(c['total'] or 0) for c in cs if c['estado'] == 'aceptada'),
                'tc': max(float(c['tc'] or 0) for c in cs)}
        if suma['total']:
            txt, _ = evaluar(suma, d['monto'], d['moneda'])
            print(f"   todas las ganadas juntas · USD {suma['total']:,.2f} → {txt}")
    return cs


# ---------------------------------------------------------------- escritura
def escribir(E, d, nm, parcial, motivo):
    cs = [c for c in candidatos(E, d['cuit_pagador']) if c['numero'] == nm or c['numero'].startswith(nm + ' ')]
    if len(cs) != 1:
        raise SystemExit(f'FALLA: {nm} no es una cotización abierta de {d["cuit_pagador"]} (encontré {len(cs)})')
    c = cs[0]
    if ya_cargada(E, d['op']) if d['op'] else False:
        raise SystemExit(f"FALLA: la operación {d['op']} ya está cargada; no la repito")
    _, implicito = evaluar(c, d['monto'], d['moneda'])
    dd, mm, aa = d['fecha'].split('/')
    pago_at = f'{aa}-{mm}-{dd}T12:00:00.000Z'
    estado = 'parcial' if parcial else 'confirmado'
    hoy = datetime.date.today().strftime('%d/%m')
    nota = (f"\nPago {estado} {hoy} (transferencias.py): operación {d['op'] or 's/id'} {d['banco'] or ''} del {d['fecha']}, "
            f"{d['moneda']} {fmt_ars(d['monto'])} de {d['pagador'] or ''} ({d['cuit_pagador']}) a {d['receptor'] or ''} "
            f"({d['cuit_receptor'] or '?'})." + (f" TC implícito {implicito:,.2f}." if implicito else '')
            + (f" {motivo}." if motivo else ''))
    ts = "to_char(now() at time zone 'utc','YYYY-MM-DD\"T\"HH24:MI:SS.MS\"Z\"')"
    det = json.dumps({'via': 'SET LOCAL ROLE loki', 'cambio': f'pago {estado}', 'op': d['op']}, ensure_ascii=False)
    sql = ("BEGIN; SET LOCAL ROLE loki; "
           f"UPDATE comercial.cotizacion SET pago={E.lit(estado)}, pago_at={E.lit(pago_at)}, "
           f"notas=coalesce(notas,'') || {E.lit(nota)}, actualizado={ts} WHERE id={E.lit(c['id'])}; "
           "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) "
           f"VALUES (now(), 'loki', 'comercial.cotizacion', 'update', {E.lit(c['id'])}, 'transferencias', '{VERSION}', 1, "
           f"{E.lit(det)}::jsonb); COMMIT;")
    E.supa(sql, solo_lectura=False)
    r = E.supa(f"SELECT numero, pago, pago_at FROM comercial.cotizacion WHERE id={E.lit(c['id'])}", solo_lectura=True)[0]
    if r['pago'] != estado:
        raise SystemExit('FALLA: no se releyó el pago')
    print(f"grabado · {r['numero']} · pago {r['pago']} · {r['pago_at']}")
    _mod('loki_supa').anotar('hecho', f"{c['numero']} pago {estado}", nota.strip(), cuit=d['cuit_pagador'],
                             cuenta=c['cliente'], fuente='transferencias.py')


# ---------------------------------------------------------------- autotest
MUESTRA = """Identificador de la operación: LRBSGJa721
Datos del pago
Tipo de transferencia Nro. de Transferencia
Proveedores 1
Fecha de envío Monto
27/11/2026 $ 1.105.000,00
Concepto Descripción
Varios -
Datos del pagador
CUIT/CUIL Razón Social
30717667294 PIXELES IT S.R.L.
Cuenta a debitar
CC$ 2026280080
Datos del destinatario
CUIT/CUIL Razón social
30714041440 Espacio Tecno Sa
Cuenta en Cuenta de destino
Banco Santander 0720014420000003714768
COMPROBANTE DE LA OPERACIÓN
1/1 Impreso 27/11/2026 - 16:18
Office Banking Galicia"""


def autotest():
    d = parsear(MUESTRA)
    casos = [('op', d['op'] == 'LRBSGJa721'), ('fecha', d['fecha'] == '27/11/2026'), ('monto', d['monto'] == 1105000.0),
             ('moneda', d['moneda'] == 'ARS'), ('pagador', d['cuit_pagador'] == '30717667294'),
             ('receptor', d['cuit_receptor'] == '30714041440'), ('banco pagador', d['banco'] == 'Galicia'), ('nombre pagador', d['pagador'] == 'PIXELES IT S.R.L.'),
             ('cierra TC', evaluar({'total': 1000, 'tc': 1500}, 1505000, 'ARS')[0].startswith('cierra')),
             ('no cierra', 'faltarían' in evaluar({'total': 1071.85, 'tc': 1620}, 1105000, 'ARS')[0]),
             ('usd', evaluar({'total': 500, 'tc': 1500}, 500, 'USD')[0] == 'cierra en USD')]
    for n, ok in casos:
        print(('PASA ' if ok else 'FALLA ') + n)
    return all(ok for _, ok in casos)


def main():
    ap = argparse.ArgumentParser(description='reconoce transferencias y las cruza con cotizaciones')
    ap.add_argument('archivos', nargs='*')
    ap.add_argument('--manual', action='store_true')
    ap.add_argument('--cuit'); ap.add_argument('--monto', type=float); ap.add_argument('--fecha'); ap.add_argument('--op')
    ap.add_argument('--usd', action='store_true'); ap.add_argument('--receptor')
    ap.add_argument('--escribir', action='store_true'); ap.add_argument('--nm'); ap.add_argument('--parcial', action='store_true')
    ap.add_argument('--motivo')
    ap.add_argument('--autotest', action='store_true')
    a = ap.parse_args()
    if a.autotest:
        sys.exit(0 if autotest() else 1)
    E = _mod('espejo')
    lotes = []
    if a.manual:
        if not (a.cuit and a.monto and a.fecha):
            raise SystemExit('--manual pide --cuit, --monto y --fecha')
        lotes.append(('(a mano)', {'op': a.op, 'fecha': a.fecha, 'monto': a.monto, 'moneda': 'USD' if a.usd else 'ARS',
                                   'cuit_pagador': _cuit(a.cuit), 'pagador': None, 'cuit_receptor': _cuit(a.receptor),
                                   'receptor': None, 'banco': None}))
    for f in a.archivos:
        lotes.append((os.path.basename(f), parsear(texto_pdf(f))))
    if not lotes:
        ap.print_help(); return
    if a.escribir and (len(lotes) != 1 or not a.nm):
        raise SystemExit('--escribir va con un solo comprobante y --nm NMxx')
    for origen, d in lotes:
        mostrar(E, d, origen)
        if a.escribir:
            escribir(E, d, a.nm.upper(), a.parcial, a.motivo)


if __name__ == '__main__':
    main()
