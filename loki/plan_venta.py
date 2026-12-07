#!/usr/bin/env python3
"""plan_venta.py 0.1 · 07/12/2026 · a quién llamar hoy y qué ofrecerle, con parámetros medidos sobre las ventas reales.

Nicolás 07/12: «empezá a automatizar los seguimientos y lo que ofrecés para vender; con la información que tenés mejorá
los parámetros». Solo lee el datacenter (Supabase). No escribe nada: la salida es una lista y un JSON.

Qué midió (python -I loki/plan_venta.py medir, prueba hacia atrás sobre biblioteca.ventas):
  · Recompra. La regla de recompra 4.4 («le toca» = de 15 días antes a 30 después de la próxima según la mediana del ciclo)
    pone arriba cuentas que compran poco: en el último año y medio, de cada 20 cuentas que propone por mes compraron 4 en los
    30 días siguientes. La probabilidad de compra baja de forma pareja con los días desde la última compra y sube con la
    cantidad de compras del último año; el ciclo no tiene un pico en 1,0. Este motor ordena por P(compra en 30 días) según
    una tabla recencia × frecuencia que aprende de la historia (suavizada) y encuentra el doble de compradores con el mismo cupo.
  · Qué ofrecer. Cuando un cliente vuelve a comprar, en 2 de cada 3 compras es la última línea que compró o la segunda que
    más compra. La venta cruzada casi nunca anticipa la compra siguiente: va como sugerencia, no como oferta principal.
  · Cotizaciones. De las 31 ganadas, 9 de cada 10 se cerraron en 12 días y la más lenta en 21. La cadencia de toques va a
    los días 2, 5, 10, 14 y 21; pasados los 21 días se pide decidir (renovar, en espera con fecha o perdida con motivo:
    las cotizaciones nunca se pierden solas). Cierre por monto: < USD 2.000 73 %, > USD 20.000 20 %.
Reglas de Nicolás que se respetan: no se llama por recompra al que compró hace menos de 15 días (24/11); excluidas de una
sola fuente (clientes.cuenta trabajar=0 + no prospectar / otro vendedor), igual que recompra 4.4; el datacenter manda en la
revisión de la cotización (01/12); ventas solo de Horizon (+ SUR desde el 27/11, empresa_fin).

Uso (python -I):  plan_venta.py hoy [--hoy AAAA-MM-DD] [--cupo 10] [--salida ARCHIVO.json]
                  plan_venta.py medir           prueba hacia atrás: regla actual vs recencia × frecuencia
                  plan_venta.py --autotest
"""
import collections as C, datetime as D, importlib.util, json, os, re, statistics, sys

VERSION = 'plan_venta 0.1 · 2026-12-07'
AQUI = os.path.dirname(os.path.abspath(__file__))

# ── parámetros (cada uno con su medición en el docstring) ──────────────────────────────────────────────────────────────
HORIZONTE = 30                    # días: «compra en los próximos 30 días»
FUSION = 15                       # compras a menos de 15 días = una sola (entregas partidas), igual que recompra 4.4
MIN_DIAS_RECOMPRA = 15            # Nicolás 24/11: no llamar por recompra al que acaba de comprar
SUAVIZADO = 5                     # peso de la tasa general en cada casilla de la tabla
CADENCIA = [2, 5, 10, 14, 21]     # días desde el envío de la cotización
DECIDIR = 21                      # pasado esto, decidir: renovar / en espera con fecha / perdida con motivo
CUPO_RECOMPRA = 10
MIN_TICKET_USD = 250             # tickets chicos van al final (no ocupan cupo)
REC = [(30, '≤30'), (60, '31-60'), (120, '61-120'), (180, '121-180'), (365, '181-365'), (730, '366-730'), (10 ** 6, '>730')]
FRE = [(0, '0'), (1, '1'), (3, '2-3'), (6, '4-6'), (10 ** 6, '7+')]
ABIERTAS = {'enviada', 'espera_aprobacion'}
GANADAS, PERDIDAS = {'aceptada', 'ganada'}, {'rechazada', 'perdida', 'cancelada'}
# No se ofrece tal cual (se ofrece el reemplazo): HFC (cable modem, CMTS, placas Cisco), marcas discontinuadas. L-287 del PM.
NO_OFRECER = re.compile(r'^(MODEM HFC|CMTS|PARTES)$|^HFC|CATV', re.I)
DISC = {'I-con', 'Zte', 'ZTE', 'Netconn', 'Intelbras', 'Cisco', 'Compal', 'Arris', 'Wolk', 'China Mobile'}
CISCO = re.compile(r'UBR|ESR|C7200|CMTS|ERB', re.I)
NOPROD = re.compile(r'Hi-Care|Series Basic SW|upgrade RTU|Intereses|Servicios Admin|Gastos de Admin|Anticipo|Flete|Licencia|'
                    r'Descuento|Diferencia de cambio|Muestras|Honorarios', re.I)

fd = lambda s: D.date.fromisoformat(str(s)[:10]) if str(s or '')[:4].isdigit() else None
c11 = lambda c: re.sub(r'\D', '', str(c or ''))


def bin_(x, tabla):
    return next(i for i, (lim, _) in enumerate(tabla) if x <= lim)


def linea(subfamilia, familia, producto):
    s = (subfamilia or '').upper().strip()
    if s.startswith('ONU') or re.match(r'^(ONT|ONU)\b', producto or '', re.I):
        return 'ONU'
    if s.startswith('MODEM'):
        return 'MODEM HFC'
    if (familia or '').upper().strip() == 'HFC':      # placas, CMTS y partes de HFC: no se ofrecen (reemplazo FTTH)
        return ('HFC ' + s).strip()
    return s or (familia or '').upper().strip() or 'OTROS'


# ── historia de compras por cliente ────────────────────────────────────────────────────────────────────────────────────
def compras(renglones):
    """renglones netos (recompra.netear + usd) → {cuit: [{'f': fecha, 'lineas': set, 'usd': x, 'modelos': {...}}]} fusionando 15 días."""
    por = C.defaultdict(list)
    for r in sorted(renglones, key=lambda r: r['fecha']):
        if not r['cuit'] or (r.get('cantidad_neta') or 0) <= 0 or NOPROD.search(r['producto'] or ''):
            continue
        por[r['cuit']].append(r)
    out = {}
    for cuit, rs in por.items():
        ev = []
        for r in rs:
            f = fd(r['fecha'])
            lin = linea(r.get('subfamilia'), r.get('familia'), r['producto'])
            if not ev or (f - ev[-1]['f0']).days >= FUSION:
                ev.append({'f0': f, 'f': f, 'lineas': set(), 'usd': 0.0, 'modelos': {}})
            e = ev[-1]
            e['f'] = f; e['lineas'].add(lin); e['usd'] += r.get('usd') or 0
            if (r.get('marca') or '') not in DISC and not CISCO.search(r['producto'] or ''):
                e['modelos'][lin] = r['producto']
            else:
                e.setdefault('disc', set()).add(lin)
        out[cuit] = ev
    return out


def rasgos(ev, hoy):
    """Recencia (días desde la última compra) y frecuencia (compras en los últimos 365 días) con lo anterior a hoy."""
    past = [e for e in ev if e['f0'] < hoy]
    if not past:
        return None
    return {'du': (hoy - past[-1]['f']).days, 'n365': sum(1 for e in past if (hoy - e['f0']).days <= 365), 'past': past}


def regla_actual(past, du):
    """Estado de recompra 4.4 a nivel cliente (para comparar)."""
    fs = [e['f0'] for e in past]
    if len(fs) < 2:
        return 'Sin ciclo' if du <= 540 else 'Dormido'
    cic = statistics.median([(b - a).days for a, b in zip(fs, fs[1:])])
    at = du - cic
    return 'Le toca' if -15 <= at <= 30 else 'En ciclo' if at < -15 else 'Atrasado' if du <= max(2 * cic, 180) else 'Se fue'


def filas_historicas(hist, desde, hasta, paso=30):
    filas, s = [], desde
    while s <= hasta:
        for cuit, ev in hist.items():
            r = rasgos(ev, s)
            if not r:
                continue
            y = any(s <= e['f0'] < s + D.timedelta(days=HORIZONTE) for e in ev)
            filas.append({'s': s, 'cuit': cuit, 'du': r['du'], 'n365': r['n365'], 'y': y, 'est': regla_actual(r['past'], r['du'])})
        s += D.timedelta(days=paso)
    return filas


def aprender(filas):
    """Tabla P(compra en 30 días | recencia, frecuencia), suavizada hacia la tasa general."""
    g = sum(f['y'] for f in filas) / max(1, len(filas))
    t = C.defaultdict(lambda: [0, 0])
    for f in filas:
        k = (bin_(f['du'], REC), bin_(f['n365'], FRE)); t[k][0] += 1; t[k][1] += f['y']
    return {k: (y + SUAVIZADO * g) / (n + SUAVIZADO) for k, (n, y) in t.items()}, g


def prob(tabla, g, du, n365):
    return tabla.get((bin_(du, REC), bin_(n365, FRE)), g)


def oferta(past):
    """Qué ofrecer: la última línea que compró y la que más compra (2 de cada 3 recompras caen ahí), con el último modelo."""
    modelos = {}
    for e in past:
        modelos.update(e['modelos'])
    vale = lambda l: not NO_OFRECER.search(l) and l in modelos     # sin HFC ni discontinuados (se ofrece el reemplazo)
    frec = C.Counter(l for e in past for l in e['lineas'] if vale(l))
    ult = next((e for e in reversed(past) if any(vale(l) for l in e['lineas'])), None)
    if not ult:
        return [{'linea': 'REEMPLAZO FTTH', 'ultimo_modelo': None, 'veces': 0}]
    ult_lin = max((l for l in ult['lineas'] if vale(l)), key=lambda l: frec[l])
    lineas = [ult_lin] + [l for l, _ in frec.most_common() if l != ult_lin][:1]
    return [{'linea': l, 'ultimo_modelo': modelos.get(l), 'veces': frec[l]} for l in lineas]


def cruzada(past, co, cnt):
    tiene = {l for e in past for l in e['lineas']}
    cand = C.Counter()
    for l in tiene:
        for m, k in co.get(l, {}).items():
            if m not in tiene and cnt.get(l, 0) >= 15:
                cand[m] = max(cand[m], k / cnt[l])
    return [(m, round(x, 2)) for m, x in cand.most_common(1) if x >= 0.5]


def pares(hist):
    co, cnt = C.defaultdict(C.Counter), C.Counter()
    for ev in hist.values():
        tiene = set()
        for e in ev:
            for l in e['lineas']:
                if l not in tiene:
                    cnt[l] += 1
            tiene |= e['lineas']
        for l in tiene:
            for m in tiene - {l}:
                co[l][m] += 1
    return co, cnt


# ── cotizaciones abiertas ──────────────────────────────────────────────────────────────────────────────────────────────
def familia_q(f):
    f = str(f or '').lower()
    return 'onu' if re.search(r'\bont\b|\bonu\b', f) else 'cable' if 'cable' in f or 'fibra' in f or 'drop' in f \
        else 'olt' if 'olt' in f or 'placa' in f else 'cajas' if 'caja' in f or 'nap' in f else 'otros'


def tasas_cierre(cots):
    g = sum(c['estado'] in GANADAS for c in cots); p = sum(c['estado'] in PERDIDAS for c in cots)
    gen = (g + 1) / (g + p + 2)
    out = {}
    for fam in ('onu', 'cable', 'olt', 'cajas', 'otros'):
        gf = sum(familia_q(c['familia']) == fam and c['estado'] in GANADAS for c in cots)
        pf = sum(familia_q(c['familia']) == fam and c['estado'] in PERDIDAS for c in cots)
        out[fam] = (gf + 2 * gen) / (gf + pf + 2)
    return out


def toque_cotizacion(c, hoy, tasas):
    """Próximo toque de una cotización abierta: la revisión del datacenter si es de hoy en adelante; si no, la cadencia."""
    f = fd(c['fecha']); dias = (hoy - f).days if f else 0
    rev = fd(c.get('revision'))
    if dias > DECIDIR:
        accion, cuando = 'decidir: renovar, en espera con fecha o perdida con motivo', rev if rev and rev > hoy else hoy
    else:
        prox = next((d for d in CADENCIA if f + D.timedelta(days=d) >= hoy), DECIDIR)
        cuando = f + D.timedelta(days=prox)
        if rev and rev >= hoy:
            cuando = min(cuando, rev) if rev > hoy else hoy
        accion = f'toque del día {prox}: ¿la recibió? ¿qué falta para cerrar?'
    fres = 1.0 if dias <= 14 else 0.5 if dias <= 21 else 0.1
    p = tasas[familia_q(c['familia'])] * fres
    return {'numero': c['numero'], 'cliente': c['cliente'], 'cuit': c11(c.get('cuit11') or c.get('cuit')), 'dias': dias,
            'neto': round(c.get('neto') or 0), 'prob': round(p, 2), 'valor': round(p * (c.get('neto') or 0)),
            'cuando': cuando.isoformat(), 'hoy': cuando <= hoy, 'accion': accion, 'revision': c.get('revision')}


# ── plan del día ───────────────────────────────────────────────────────────────────────────────────────────────────────
def plan(hist, cots, excl, hoy, cupo=CUPO_RECOMPRA, usd_cli=None):
    filas = filas_historicas(hist, D.date(2022, 1, 1), hoy - D.timedelta(days=HORIZONTE))
    tabla, g = aprender(filas)
    co, cnt = pares(hist)
    tasas = tasas_cierre(cots)
    q = sorted((toque_cotizacion(c, hoy, tasas) for c in cots if c['estado'] in ABIERTAS and not c.get('archivada')),
               key=lambda x: (not x['hoy'], -x['valor']))
    con_cot = {x['cuit'] for x in q}
    # ganadas sin entregar o de los últimos 30 días: están en posventa, no en recompra
    con_cot |= {c11(c.get('cuit11') or c.get('cuit')) for c in cots if c['estado'] in GANADAS
                and (str(c.get('entrega') or 'pendiente').startswith('pendiente') or (fd(c.get('fecha_ganada')) and (hoy - fd(c['fecha_ganada'])).days <= 30))}
    rec = []
    for cuit, ev in hist.items():
        if cuit in excl or cuit in con_cot:
            continue
        r = rasgos(ev, hoy + D.timedelta(days=1))
        if not r or r['du'] < MIN_DIAS_RECOMPRA:
            continue
        p = prob(tabla, g, r['du'], r['n365'])
        tickets = [e['usd'] for e in r['past'] if (hoy - e['f0']).days <= 730 and e['usd'] > 0]
        tk = statistics.median(tickets) if tickets else 0
        rec.append({'cuit': cuit, 'cliente': (usd_cli or {}).get(cuit, cuit), 'dias': r['du'], 'compras_365': r['n365'],
                    'prob': round(p, 2), 'ticket_usd': round(tk), 'valor': round(p * tk), 'regla_actual': regla_actual(r['past'], r['du']),
                    'ofrecer': oferta(r['past']), 'cruzada': cruzada(r['past'], co, cnt)})
    rec.sort(key=lambda x: (x['ticket_usd'] < MIN_TICKET_USD, -x['prob'], -x['valor']))
    return {'version': VERSION, 'hoy': hoy.isoformat(), 'tasa_general': round(g, 3),
            'tabla': {f'{REC[i][1]}|{FRE[j][1]}': round(v, 3) for (i, j), v in sorted(tabla.items())},
            'tasas_cierre': {k: round(v, 2) for k, v in tasas.items()},
            'cotizaciones': q, 'recompra': rec[:cupo], 'recompra_resto': len(rec) - min(cupo, len(rec))}


def medir(hist, hoy, corte=D.date(2025, 6, 1), cupos=(10, 20, 30)):
    filas = filas_historicas(hist, D.date(2022, 1, 1), hoy - D.timedelta(days=HORIZONTE))
    tr = [f for f in filas if f['s'] < corte]; te = [f for f in filas if f['s'] >= corte]
    tabla, g = aprender(tr)
    ORD = {'Le toca': 0, 'Atrasado': 1, 'Se fue': 2, 'Sin ciclo': 4, 'En ciclo': 5, 'Dormido': 8}
    def topk(key, K):
        by = C.defaultdict(list)
        for f in te:
            by[f['s']].append(f)
        hit = tot = allb = 0
        for s, fs in by.items():
            fs2 = [f for f in fs if f['du'] >= MIN_DIAS_RECOMPRA]
            top = sorted(fs2, key=key)[:K]; hit += sum(f['y'] for f in top); tot += len(top); allb += sum(f['y'] for f in fs2)
        return hit / max(1, tot), hit / max(1, allb)
    res = {}
    for K in cupos:
        res[K] = {'regla_actual': topk(lambda f: (ORD[f['est']], f['du']), K),
                  'recencia_x_frecuencia': topk(lambda f: -prob(tabla, g, f['du'], f['n365']), K)}
    return res, len(tr), len(te)


# ── datacenter ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _mod(nombre, ruta):
    sp = importlib.util.spec_from_file_location(nombre, ruta); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def leer():
    E = _mod('espejo', os.path.expanduser('~/.loki/espejo.py'))
    R = _mod('recompra', os.path.join(AQUI, 'recompra.py'))
    q = lambda sql: E.supa(sql, solo_lectura=True)
    ventas = q("SELECT empresa, doc, fecha, cliente, cuit, producto, cantidad, marca, familia, subfamilia, importe_mon_principal, cotizacion_tc "
               "FROM biblioteca.ventas WHERE " + R._regla().sql())
    vinc = {(r['empresa'], r['nc_doc']): r['factura_doc'] for r in q("SELECT empresa, nc_doc, factura_doc FROM limpieza_pm.fin_vinculo_nc WHERE estado='firme'")}
    excl = {r['c'] for r in q("SELECT cuit11 c FROM clientes.cuenta WHERE trabajar=0 AND cuit11 IS NOT NULL UNION "
                              "SELECT cuit11 FROM comercial.oportunidad WHERE (no_prospectar=1 OR otro_vendedor=1) AND cuit11 IS NOT NULL")}
    ren, _ = R.netear(ventas, vinc)
    usd = C.defaultdict(float)
    for v in ventas:   # importe en USD por factura y producto (para el ticket)
        tc = float(v['cotizacion_tc'] or 0); imp = float(v['importe_mon_principal'] or 0)
        if tc > 0 and imp > 0 and (v['doc'] or '').split(' - ')[0].strip() in R.FA_TIPOS:
            usd[(v['empresa'], v['doc'], (v['producto'] or '').strip())] += imp / tc
    for r in ren:
        r['usd'] = sum(x for (e, d, p), x in usd.items() if d == r['tid'] and p == r['producto'])
    nombres = {c11(v['cuit']): v['cliente'] for v in ventas}
    cots = q("SELECT numero, cliente, cuit, cuit11, estado, fecha, fecha_ganada, entrega, vence, revision, familia, neto, archivada FROM comercial.cotizacion")
    return compras(ren), cots, excl, nombres


def mostrar(p):
    print(f"PLAN DE VENTA · {p['hoy']} · {VERSION}")
    hoy_q = [x for x in p['cotizaciones'] if x['hoy']]
    print(f"\nCOTIZACIONES para hoy ({len(hoy_q)} de {len(p['cotizaciones'])} abiertas)")
    for x in hoy_q:
        print(f"  {x['numero']:<18} {x['cliente'][:26]:<26} {x['dias']:>3} d  USD {x['neto']:>7,}  P {x['prob']:.0%}  · {x['accion']}")
    prox = [x for x in p['cotizaciones'] if not x['hoy']]
    if prox:
        print('  próximas: ' + ' · '.join(f"{x['numero']} {x['cuando'][8:10]}/{x['cuando'][5:7]}" for x in prox))
    print(f"\nRECOMPRA · {len(p['recompra'])} de mayor probabilidad (quedan {p['recompra_resto']})")
    for x in p['recompra']:
        of = ' + '.join(f"{o['linea']}" + (f" ({o['ultimo_modelo'][:28]})" if o['ultimo_modelo'] else '') for o in x['ofrecer'])
        cz = f" · cruzada: {x['cruzada'][0][0]}" if x['cruzada'] else ''
        print(f"  {x['cliente'][:28]:<28} P {x['prob']:.0%}  {x['dias']:>4} d  {x['compras_365']} compras/año  ticket USD {x['ticket_usd']:>6,}  "
              f"[regla 4.4: {x['regla_actual']}] → ofrecer {of}{cz}")


def autotest():
    h = D.date(2026, 12, 7)
    E = lambda f, l='ONU', usd=1000, m='Ont X': {'f0': fd(f), 'f': fd(f), 'lineas': {l}, 'usd': usd, 'modelos': {l: m}}
    hist = {'A': [E('2026-08-01'), E('2026-09-01'), E('2026-10-01'), E('2026-11-01', 'DROP', m='Drop 1F')],
            'B': [E('2024-01-01')], 'C': [E('2026-12-01')]}
    ren = [dict(cuit='X', fecha='2026-10-01', producto='Ont A', cantidad_neta=5, subfamilia='ONU WIFI', usd=10),
           dict(cuit='X', fecha='2026-10-10', producto='Drop', cantidad_neta=5, subfamilia='DROP', usd=5),
           dict(cuit='X', fecha='2026-11-20', producto='Anticipo de Mercadería', cantidad_neta=1, subfamilia='', usd=99)]
    cv = compras(ren)['X']
    cots = [dict(numero='NM1', cliente='Q', cuit='1', estado='enviada', fecha='2026-12-05', revision=None, familia='ONT / ONU', neto=1000),
            dict(numero='NM2', cliente='R', cuit='2', estado='enviada', fecha='2026-10-01', revision='2026-12-10', familia='Cables de fibra', neto=50000),
            dict(numero='NM3', cliente='S', cuit='3', estado='enviada', fecha='2026-12-01', revision='2026-12-07', familia='Cables', neto=10)]
    t = tasas_cierre(cots)
    q1, q2, q3 = (toque_cotizacion(c, h, t) for c in cots)
    pruebas = [
        ('fusiona compras a menos de 15 días y saca anticipos', len(cv) == 1 and cv[0]['lineas'] == {'ONU', 'DROP'} and cv[0]['usd'] == 15),
        ('rasgos: recencia y compras del último año', rasgos(hist['A'], h) == {'du': 36, 'n365': 4, 'past': hist['A']}),
        ('oferta: última línea + la más comprada con su modelo', [o['linea'] for o in oferta(hist['A'])] == ['DROP', 'ONU']
         and oferta(hist['A'])[1]['ultimo_modelo'] == 'Ont X'),
        ('cotización de 2 días: toque del día 2 hoy', q1['hoy'] and 'día 2' in q1['accion']),
        ('cotización de más de 21 días: decidir, en su revisión', 'decidir' in q2['accion'] and q2['cuando'] == '2026-12-10' and q2['prob'] < .1),
        ('la revisión del datacenter de hoy manda sobre la cadencia', q3['hoy'] and q3['cuando'] == '2026-12-07'),
        ('no se llama por recompra al que compró hace menos de 15 días',
         all(x['cuit'] != 'C' for x in plan(hist, [], set(), h)['recompra'])),
        ('cable modem y Cisco no se ofrecen: se ofrece el reemplazo FTTH',
         oferta([E('2026-01-01', 'MODEM HFC', m='Cable modem 8x4')]) == [{'linea': 'REEMPLAZO FTTH', 'ultimo_modelo': None, 'veces': 0}]
         and [o['linea'] for o in oferta([E('2026-01-01', 'ONU'), E('2026-06-01', 'MODEM HFC')])] == ['ONU']),
        ('excluida no entra', all(x['cuit'] != 'A' for x in plan(hist, [], {'A'}, h)['recompra'])),
        ('más reciente y más frecuente = más probable',
         (lambda p: [x['cuit'] for x in p['recompra']][:1] == ['A'])(plan(hist, [], set(), h))),
    ]
    for n, ok in pruebas:
        print(('PASA ' if ok else 'FALLA ') + n)
    print(f"autotest {sum(ok for _, ok in pruebas)}/{len(pruebas)}")
    return 0 if all(ok for _, ok in pruebas) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); sys.exit(0)
    if a[0] == '--autotest':
        sys.exit(autotest())
    hoy = fd(arg('--hoy')) or D.date.today()
    hist, cots, excl, nombres = leer()
    if a[0] == 'medir':
        res, ntr, nte = medir(hist, hoy)
        print(f"Prueba hacia atrás · aprende hasta 05/2025 ({ntr} filas) · prueba 06/2025 en adelante ({nte} filas) · sin los de < {MIN_DIAS_RECOMPRA} días")
        for K, r in res.items():
            print(f"  cupo {K}/mes: regla 4.4 acierta {r['regla_actual'][0]:.0%} y encuentra {r['regla_actual'][1]:.0%} de los compradores · "
                  f"recencia×frecuencia acierta {r['recencia_x_frecuencia'][0]:.0%} y encuentra {r['recencia_x_frecuencia'][1]:.0%}")
    elif a[0] == 'hoy':
        p = plan(hist, cots, excl, hoy, int(arg('--cupo', CUPO_RECOMPRA)), nombres)
        mostrar(p)
        if arg('--salida'):
            json.dump(p, open(arg('--salida'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
            print(f"\nJSON: {arg('--salida')}")
