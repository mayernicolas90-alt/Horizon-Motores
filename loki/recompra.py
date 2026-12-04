#!/usr/bin/env python3
"""recompra.py 4.4 · motor Recompra del datacenter (24/11/2026, DEC-1124a/b). Solo biblioteca estándar.
4.4 (04/12, nota fy): ventas solo de Horizon, y de SUR TECHNOLOGY desde el 27/11 (empresa_fin.py).

Recompra por cliente (CUIT) + SKU sobre las compras limpias del motor Limpieza (limpia_renglones + limpia_comprobantes).
Las reglas de negocio son las de la v3.1 (09-13/11), que leía el R10 crudo y neteaba las notas de crédito por su cuenta:
  · líneas vigentes FiberHome / Ousent / Huawei / ZTT (HW sin Cisco = Huawei; HW Cisco = HFC discontinuado)
  · las ONT/ONU FiberHome se miden juntas (el cliente cambia de modelo, no deja de comprar); ONU Huawei = reemplazo por FH,
    y «Ya migró a FH» si compró ONT FiberHome después
  · switches S5735/S6730 = campaña, fuera del motor · marcas discontinuadas = reemplazo
  · compras a menos de 15 días = una sola compra (entregas partidas) · ciclo = mediana de días entre compras
  · estados: Le toca (de 15 días antes a 30 después de la próxima) · Atrasado (hasta el doble del ciclo o 180 días) · Se fue
    · En ciclo · Sin ciclo (1 compra) · Dormido (1 compra y más de 540 días)
Lo que cambia en la 4.0: la fuente (compras ya limpias: NC vinculadas a su factura, sin anticipos ni diferencias de cambio)
y la salida (tablas rec_sku y rec_cliente en Turso en lugar de Excel/JSON). Calcula para todos los clientes y marca con
«excluida» las cuentas de otros vendedores según la lista de la v3.1: el que usa el resultado decide.

4.3 (02/12/2026, P2 del PM, Nicolás «ok, haganlo»): corre desde el datacenter (Supabase), no desde Turso.
  · fuente: biblioteca.ventas (Finnegans R10). Facturas (FACTVENELEC, FCEVTAELEC, FACTVEN, FACT-CTAORD) menos sus notas de
    crédito (NCVEE, NCV, FCENCVTAELEC): la NC se descuenta de su factura según limpieza_pm.fin_vinculo_nc (firme) y, si no
    está vinculada, de la última factura anterior del mismo CUIT y producto. Fuera: anticipos y diferencias de cambio.
  · exclusiones de UNA sola fuente: clientes.cuenta trabajar=0 (junta no prospectar, otro vendedor y fichas archivadas del
    CRM y la lista D07) más las fichas de comercial.oportunidad con no_prospectar u otro_vendedor, por CUIT. La lista de
    nombres NOPROS queda solo para la corrida vieja de Turso.
  · salida: motores.recompra_sku y motores.recompra_cliente (dueño loki, foto con la fecha de la última venta).

Uso (python3 -I): recompra.py --contrato · recompra.py --autotest
                  recompra.py supa [--escribir] [--hoy AAAA-MM-DD]        4.3: desde el datacenter (sin --escribir: en seco)
                  recompra.py correr|simular [--loki ruta] [--hoy …]     (Turso, de archivo)
"""
import datetime as D, importlib.util, json, os, re, statistics, sys

VERSION = 'recompra 4.4 · 2026-12-04'
AQUI = os.path.dirname(os.path.abspath(__file__))
NOPROS = ['pogliotti', 'itsa', 'amma', 'mutual mercantil', 'obercom', 'wiltel', 'gigared', 'astesano', 'generaci', 'itc comunic',
          'ax internet', 'fibrazo', 'tv music', 'support internet', 'itelsa', 'comworks',
          'fesacom', 'sur technology', 'presupuesto horizon', 'horizon trading']
EXACTOS = {'itel s.a.', 'sion s.a.'}
VIG = {'FiberHome', 'Ousent', 'Huawei', 'ZTT'}
DISC = {'I-con', 'Zte', 'ZTE', 'Netconn', 'Intelbras', 'Cisco', 'Compal', 'Arris', 'Wolk', 'China Mobile'}
CISCO = re.compile(r'UBR|ESR|C7200|CMTS|ERB', re.I)
NOPROD = re.compile(r'Hi-Care|Series Basic SW|upgrade RTU|Intereses|Servicios Admin|Gastos de Admin|Anticipo|Flete|Licencia|Descuento', re.I)
ONT = re.compile(r'^(Ont|Onu)\b', re.I)
SWITCH = re.compile(r'^Switch S5735|^Switch S6730', re.I)
ORDEN = {'Le toca': 0, 'Atrasado': 1, 'Se fue': 2, 'Reemplazo (ONU Huawei → FH)': 3, 'Sin ciclo (1 compra)': 4, 'En ciclo': 5,
         'Reemplazo (discontinuado)': 6, 'Sin marca (revisar)': 6, 'Otra marca': 6, 'Ya migró a FH': 7,
         'Switch (campaña, fuera del motor)': 7, 'Dormido': 8}
CONTRATO = {'id': 'recompra', 'nombre': 'Recompra', 'disparo': 'finnegans', 'lee': ['limpia_renglones', 'limpia_comprobantes'],
            'escribe': ['rec_sku', 'rec_cliente'],
            'que_hace': 'Ciclo de compra por cliente y SKU sobre las compras limpias: le toca, atrasado, se fue, reemplazo.'}
COLS_SKU = ['cuit', 'cliente', 'sku', 'ultimo_modelo', 'linea', 'compras', 'primera', 'ultima', 'dias_desde_ultima', 'ciclo_dias',
            'proxima', 'cant_prom', 'cant_ult', 'cant_total', 'estado', 'excluida']
COLS_CLI = ['cuit', 'cliente', 'estado', 'foco_sku', 'ciclo_dias', 'ultima', 'proxima', 'skus', 'skus_le_toca', 'skus_atrasados', 'excluida', 'calculado',
            'estado_global', 'ciclo_global', 'proxima_global']
# 4.1: ciclo global del cliente (compra «algo» de reposición cada N días), con la regla del patrón de compra de la página del CRM:
# sin equipos de inversión (OLT, placas, switches…), fechas de los últimos 730 días, al menos 3, mediana entre 7 y 365 días.
INV = re.compile(r'^(OLT|PLACAS|SWITCH|CMTS|NOTEBOOKS?|SERVER|FUENTES|PARTES|INFRAESTRUCTURA|EDFA|MULTIPLEXOR|ODF|UBR|INTERLOCKS|COMPONENTES|PRODUCTOS GBC)', re.I)
INVP = re.compile(r'\b(OLT|AN5516|AN6000|MA56\d\d|EA5800|C300|C320|C600|PLACA|GPOA|GPHF|GPFD|GPSF|HSCA|PIBA|CIOA|SCUN|MPWC|SWITCH|S57\d\d|S67\d\d|NE8000|EDFA|ODF|CHASIS|RECTIFICADOR|ETP48)', re.I)


def ciclo_global(fechas, hoy, ult_cualquiera=None):
    """4.2 (P3 del PM, 01/12): «dormido» mira la última compra de CUALQUIER cosa (también OLT y placas); el ciclo sigue
    midiéndose sin equipos de inversión. Antes Genovesio (placa 01/10) y Gómez (06/10) salían dormidos."""
    rec = sorted(f for f in set(fechas) if (hoy - f).days <= 730)
    if not fechas:
        return None, None, 'sin_patron'
    ult = max(list(fechas) + ([ult_cualquiera] if ult_cualquiera else []))
    if len(rec) < 3:
        return None, None, 'dormido' if (hoy - ult).days > 365 else 'sin_patron'
    gaps = sorted(g for g in ((b - a).days for a, b in zip(rec, rec[1:])) if g > 0)
    g = gaps[len(gaps) // 2] if gaps else None
    if not g or not 7 <= g <= 365:
        return None, None, 'dormido' if (hoy - ult).days > 365 else 'sin_patron'
    prox = rec[-1] + D.timedelta(days=g)
    dias = (prox - hoy).days
    est = 'en_ciclo' if dias > 7 else 'toca' if dias >= -max(7, round(g * .5)) else 'atrasado' if -dias <= g * 3 else 'inactivo'
    return g, prox.isoformat(), est


def fd(s):
    return D.date.fromisoformat(s[:10])


def linea(marca, prod):
    if marca in VIG:
        return marca
    if marca == 'HW':
        return 'HFC disc' if CISCO.search(prod) else 'Huawei'
    return 'otra'


def excluida(cli):
    c = cli.lower().strip()
    return c in EXACTOS or any(k in c for k in NOPROS)


def calcular(renglones, hoy, excluidas=None):
    """renglones: dicts {cuit, cliente, fecha, tid, producto, marca, cantidad_neta} de compras firmes. Devuelve (skus, clientes).
    excluidas (4.3): conjunto de CUIT (11 dígitos) de una sola fuente; sin él, la lista de nombres de la v3.1."""
    hoy = fd(hoy)
    excl = (lambda cuit, nom: re.sub(r'\D', '', str(cuit)) in excluidas) if excluidas is not None else (lambda cuit, nom: excluida(nom))
    nombre, grupos, marca_de, glob, ult_any = {}, {}, {}, {}, {}
    for r in sorted(renglones, key=lambda r: (r['fecha'], int(re.sub(r'\D', '', str(r['tid'])) or 0))):
        prod, marca = (r['producto'] or '').strip(), (r['marca'] or '').strip()
        if not r['cuit'] or (r['cantidad_neta'] or 0) <= 0 or NOPROD.search(prod):
            continue
        lin = linea(marca, prod)
        fam = ('ONT FiberHome (cualquier modelo)' if lin == 'FiberHome' else 'ONU Huawei → reemplazo FH' if lin == 'Huawei' else prod) if ONT.search(prod) else prod
        nombre[r['cuit']] = (r['cliente'] or '').strip()
        ult_any[r['cuit']] = max(ult_any.get(r['cuit'], fd(r['fecha'])), fd(r['fecha']))
        if not INV.search(str(r.get('subfamilia') or r.get('familia') or prod)) and not INVP.search(prod):
            glob.setdefault(r['cuit'], []).append(fd(r['fecha']))
        marca_de[(r['cuit'], fam)] = marca
        grupos.setdefault((r['cuit'], fam, lin), []).append({'fecha': fd(r['fecha']), 'cant': float(r['cantidad_neta']), 'modelo': prod,
                                                             'switch': bool(SWITCH.search(prod))})
    skus = []
    for (cuit, fam, lin), vivas in grupos.items():
        ev = []
        for x in vivas:
            if ev and (x['fecha'] - ev[-1]['f0']).days < 15:
                ev[-1]['cant'] += x['cant']; ev[-1]['f'] = x['fecha']; ev[-1]['modelo'] = x['modelo']
            else:
                ev.append({'f0': x['fecha'], 'f': x['fecha'], 'cant': x['cant'], 'modelo': x['modelo']})
        fechas = [e['f0'] for e in ev]
        n, ult = len(ev), ev[-1]['f']
        dias_ult = (hoy - ult).days
        ciclo = int(statistics.median([(b - a).days for a, b in zip(fechas, fechas[1:])])) if n >= 2 else None
        if any(x['switch'] for x in vivas):
            estado = 'Switch (campaña, fuera del motor)'
        elif fam.startswith('ONU Huawei'):
            estado = 'Reemplazo (ONU Huawei → FH)'
        elif lin not in VIG and lin != 'Huawei':
            mc = marca_de.get((cuit, fam), '')
            estado = 'Reemplazo (discontinuado)' if (lin == 'HFC disc' or mc in DISC) else ('Sin marca (revisar)' if mc == '' else 'Otra marca')
        elif ciclo is None:
            estado = 'Sin ciclo (1 compra)' if dias_ult <= 540 else 'Dormido'
        else:
            atraso = (hoy - (ult + D.timedelta(days=ciclo))).days
            estado = 'En ciclo' if atraso < -15 else 'Le toca' if atraso <= 30 else 'Atrasado' if dias_ult <= max(2 * ciclo, 180) else 'Se fue'
        cants = [e['cant'] for e in ev]
        skus.append(dict(cuit=cuit, cliente=nombre[cuit], sku=fam, ultimo_modelo=ev[-1]['modelo'], linea=lin, compras=n,
                         primera=fechas[0].isoformat(), ultima=ult.isoformat(), dias_desde_ultima=dias_ult, ciclo_dias=ciclo,
                         proxima=(ult + D.timedelta(days=ciclo)).isoformat() if ciclo else None,
                         cant_prom=round(sum(cants) / n), cant_ult=round(cants[-1]), cant_total=round(sum(cants)), estado=estado,
                         excluida=int(excl(cuit, nombre[cuit]))))
    # ONU Huawei ya migradas a ONT FH no son reemplazo
    fh = {s['cuit']: s['ultima'] for s in skus if s['sku'].startswith('ONT FiberHome')}
    for s in skus:
        if s['estado'] == 'Reemplazo (ONU Huawei → FH)' and s['cuit'] in fh and fh[s['cuit']] > s['ultima']:
            s['estado'] = 'Ya migró a FH'
    skus.sort(key=lambda s: (ORDEN.get(s['estado'], 9), s['dias_desde_ultima']))
    clientes = []
    for cuit in sorted({s['cuit'] for s in skus}):
        ss = [s for s in skus if s['cuit'] == cuit]
        f = ss[0]
        clientes.append(dict(cuit=cuit, cliente=f['cliente'], estado=f['estado'], foco_sku=f['sku'], ciclo_dias=f['ciclo_dias'],
                             ultima=max(s['ultima'] for s in ss), proxima=f['proxima'], skus=len(ss),
                             skus_le_toca=sum(s['estado'] == 'Le toca' for s in ss), skus_atrasados=sum(s['estado'] == 'Atrasado' for s in ss),
                             excluida=f['excluida'], calculado=hoy.isoformat(),
                             **dict(zip(('ciclo_global', 'proxima_global', 'estado_global'), ciclo_global(glob.get(cuit, []), hoy, ult_any.get(cuit))))))
    return skus, clientes


def loki(ruta=None):
    ruta = ruta or os.path.join(AQUI, 'loki_sql.py')
    sp = importlib.util.spec_from_file_location('loki_sql', ruta)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def leer(db):
    cols, filas = db.run([("SELECT c.cuit, c.cliente, c.fecha, c.tid, r.producto, r.marca, r.familia, r.subfamilia, r.cantidad_neta FROM limpia_renglones r "
                           "JOIN limpia_comprobantes c ON c.tid = r.tid WHERE c.tipo = 'FA' AND r.clase = 'producto' AND r.cantidad_neta > 0.0001", [])])[0]
    return [dict(zip(cols, f)) for f in filas]


def escribir(db, skus, clientes):
    st = [('DROP TABLE IF EXISTS rec_sku', []), ('DROP TABLE IF EXISTS rec_cliente', []),
          ('CREATE TABLE rec_sku(' + ', '.join(COLS_SKU) + ')', []), ('CREATE TABLE rec_cliente(' + ', '.join(COLS_CLI) + ')', [])]
    st += [('INSERT INTO rec_sku VALUES(' + ','.join('?' * len(COLS_SKU)) + ')', [s[c] for c in COLS_SKU]) for s in skus]
    st += [('INSERT INTO rec_cliente VALUES(' + ','.join('?' * len(COLS_CLI)) + ')', [c[k] for k in COLS_CLI]) for c in clientes]
    db.run(st)


def resumen(skus, clientes):
    est = {}
    for s in skus:
        if not s['excluida']:
            est[s['estado']] = est.get(s['estado'], 0) + 1
    return {'skus': len(skus), 'clientes': len(clientes), 'por_estado': est}


# ---------------------------------------------------------------- 4.3: datacenter
FA_TIPOS = {'FACTVENELEC', 'FCEVTAELEC', 'FACTVEN', 'FACT-CTAORD'}
NC_TIPOS = {'NCVEE', 'NCV', 'FCENCVTAELEC'}


def c11(c):
    return re.sub(r'\D', '', str(c or ''))


def netear(ventas, vinculos):
    """ventas: filas de biblioteca.ventas · vinculos: {(empresa, nc_doc): factura_doc} firmes → renglones con cantidad_neta.
    Devuelve (renglones, nc_sin_factura)."""
    tipo = lambda d: (d or '').split(' - ')[0].strip()
    lin, sin = {}, 0
    for v in sorted(ventas, key=lambda v: v['fecha'] or ''):
        if tipo(v['doc']) in FA_TIPOS and float(v['cantidad'] or 0) > 0:
            k = (v['empresa'], v['doc'], (v['producto'] or '').strip())
            if k not in lin:
                lin[k] = dict(cuit=c11(v['cuit']), cliente=v['cliente'], fecha=v['fecha'], tid=v['doc'], producto=k[2], marca=v['marca'],
                              familia=v['familia'], subfamilia=v['subfamilia'], cantidad_neta=0.0)
            lin[k]['cantidad_neta'] += float(v['cantidad'])
    for v in ventas:
        if tipo(v['doc']) not in NC_TIPOS:
            continue
        q, prod = abs(float(v['cantidad'] or 0)), (v['producto'] or '').strip()
        k = (v['empresa'], vinculos.get((v['empresa'], v['doc'])), prod)
        if k not in lin:
            cand = [x for x in lin.values() if x['cuit'] == c11(v['cuit']) and x['producto'] == prod and x['fecha'] <= (v['fecha'] or '')]
            k = None
            if cand:
                ult = max(cand, key=lambda x: x['fecha'])
                k = next(kk for kk, x in lin.items() if x is ult)
        if k is None:
            sin += 1
            continue
        lin[k]['cantidad_neta'] -= q
    return [r for r in lin.values() if r['cantidad_neta'] > 0.0001], sin


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.expanduser('~/.loki/espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _regla():
    """empresa_fin.py (regla única: Horizon + SUR desde el 27/11), al lado de este script."""
    sp = importlib.util.spec_from_file_location('empresa_fin', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'empresa_fin.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def leer_supa(E):
    q = lambda sql: E.supa(sql, solo_lectura=True)
    ventas = q("SELECT empresa, doc, fecha, cliente, cuit, producto, cantidad, marca, familia, subfamilia FROM biblioteca.ventas WHERE "
               + _regla().sql())   # solo Horizon (+ SUR desde el 27/11)
    vinc = {(r['empresa'], r['nc_doc']): r['factura_doc'] for r in q("SELECT empresa, nc_doc, factura_doc FROM limpieza_pm.fin_vinculo_nc WHERE estado='firme'")}
    excl = {r['c'] for r in q("SELECT cuit11 c FROM clientes.cuenta WHERE trabajar=0 AND cuit11 IS NOT NULL UNION "
                              "SELECT cuit11 FROM comercial.oportunidad WHERE (no_prospectar=1 OR otro_vendedor=1) AND cuit11 IS NOT NULL")}
    ren, sin = netear(ventas, vinc)
    return ren, excl, max(v['fecha'] for v in ventas), sin


def escribir_supa(E, skus, clientes, foto):
    L = E.lit
    val = lambda v: 'NULL' if v is None else str(v) if isinstance(v, (int, float)) else L(str(v))
    def ins(tabla, cols, filas):
        return ''.join(f"INSERT INTO {tabla} ({', '.join(cols)}, cuit11, foto, dueno) VALUES "
                       + ', '.join('(' + ', '.join(val(f[c]) for c in cols) + f", {L(f['cuit'])}, {L(foto)}, 'loki')" for f in filas[i:i + 400]) + '; '
                       for i in range(0, len(filas), 400))
    det = json.dumps({'motor': VERSION, 'foto': foto, 'skus': len(skus), 'clientes': len(clientes)}, ensure_ascii=False)
    E.supa('BEGIN; SET LOCAL ROLE loki; DELETE FROM motores.recompra_sku; DELETE FROM motores.recompra_cliente; '
           + ins('motores.recompra_sku', COLS_SKU, skus) + ins('motores.recompra_cliente', COLS_CLI, clientes)
           + "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) VALUES "
           f"(now(), 'loki', 'motores.recompra_cliente', 'insert', NULL, 'recompra', '4.3', {len(skus) + len(clientes)}, {L(det)}::jsonb); COMMIT;",
           solo_lectura=False)
    r = E.supa("SELECT (SELECT count(*) FROM motores.recompra_sku) s, (SELECT count(*) FROM motores.recompra_cliente) c", solo_lectura=True)[0]
    ok = int(r['s']) == len(skus) and int(r['c']) == len(clientes)
    print(f"grabado: recompra_sku {r['s']} · recompra_cliente {r['c']} · {'PASA' if ok else 'FALLA'}")
    return ok


def correr_supa(hoy, escribir_=False):
    E = _espejo()
    ren, excl, hasta, sin = leer_supa(E)
    skus, cli = calcular(ren, hoy, excl)
    novi = next((c for c in cli if c['cuit'] == '23921386389'), None)
    print(f"{VERSION} · ventas hasta {hasta} · {len(ren)} renglones netos · NC sin factura {sin} · excluidas por CUIT {len(excl)}")
    print('RESUMEN ' + json.dumps(resumen(skus, cli), ensure_ascii=False))
    print(f"clientes {len(cli)} · excluidos {sum(c['excluida'] for c in cli)} · estado_global "
          + json.dumps({e: sum(c['estado_global'] == e for c in cli) for e in sorted({c['estado_global'] for c in cli})}, ensure_ascii=False))
    print(f"caso Novi (23-92138638-9): {'excluida' if novi and novi['excluida'] else 'NO excluida' if novi else 'sin compras'}")
    if not escribir_:
        print('en seco: no se escribió nada (--escribir para grabar)'); return 0
    return 0 if escribir_supa(E, skus, cli, f'biblioteca.ventas hasta {hasta} · calculado {hoy}') else 1


# ---------------------------------------------------------------- autotest (sin datos reales)
def autotest():
    hoy = '2026-11-24'
    R = lambda cuit, cli, f, prod, marca, q, tid=1: dict(cuit=cuit, cliente=cli, fecha=f, tid=tid, producto=prod, marca=marca, cantidad_neta=q)
    ren = [
        # A: ONT FH cada ~30 días, cambia de modelo; entrega partida a 5 días = una compra; última 25/10 → le toca
        R('1', 'Cliente A', '2026-07-27', 'Ont Gpon HG6145F3', 'FiberHome', 100), R('1', 'Cliente A', '2026-08-26', 'Ont Gpon HG6145F3', 'FiberHome', 100),
        R('1', 'Cliente A', '2026-09-25', 'Ont Gpon HG6543D', 'FiberHome', 50), R('1', 'Cliente A', '2026-09-30', 'Ont Gpon HG6543D', 'FiberHome', 50),
        R('1', 'Cliente A', '2026-10-25', 'Ont Gpon HG6543D', 'FiberHome', 80),
        # B: cada ~30 días, última 03/03 (266 días > 180) → se fue · C: cada 30 días, última 05/09 (próxima 05/10, 50 días tarde, 80 días) → atrasado
        R('2', 'Cliente B', '2026-01-02', 'Caja FitDP', 'FiberHome', 10), R('2', 'Cliente B', '2026-02-01', 'Caja FitDP', 'FiberHome', 10),
        R('2', 'Cliente B', '2026-03-03', 'Caja FitDP', 'FiberHome', 10),
        R('3', 'Cliente C', '2026-07-07', 'Drop', 'ZTT', 5), R('3', 'Cliente C', '2026-08-06', 'Drop', 'ZTT', 5), R('3', 'Cliente C', '2026-09-05', 'Drop', 'ZTT', 5),
        # D: ONU Huawei y después ONT FH → ya migró · E: ONU Huawei sola → reemplazo
        R('4', 'Cliente D', '2026-03-01', 'Onu EG8145V5', 'HW', 20), R('4', 'Cliente D', '2026-09-01', 'Ont Gpon HG6145F3', 'FiberHome', 20),
        R('5', 'Cliente E', '2026-09-01', 'Onu EG8145V5', 'HW', 20),
        # F: switch · G: marca discontinuada · H: compra única reciente · I: compra única vieja · J: otro vendedor
        R('6', 'Cliente F', '2026-10-01', 'Switch S5735-L', 'HW', 1), R('7', 'Cliente G', '2026-10-01', 'Ont X', 'I-con', 10),
        R('8', 'Cliente H', '2026-10-01', 'Cable ADSS', 'FiberHome', 1000), R('9', 'Cliente I', '2024-01-10', 'Cable ADSS', 'FiberHome', 1000),
        R('10', 'Comworks SA', '2026-10-01', 'Ont Gpon HG6145F3', 'FiberHome', 500),
        # no son compras: descuento y cantidad 0 (anulada por NC en Limpieza)
        R('1', 'Cliente A', '2026-10-25', 'Descuento Comercial', '', 1), R('2', 'Cliente B', '2026-11-20', 'Caja FitDP', 'FiberHome', 0),
    ]
    skus, cli = calcular(ren, hoy)
    S = lambda cuit, sku=None: next((s for s in skus if s['cuit'] == cuit and (sku is None or s['sku'] == sku)), None)
    a = S('1')
    casos = [
        ('ONT FiberHome juntas aunque cambie el modelo', a['sku'] == 'ONT FiberHome (cualquier modelo)' and a['ultimo_modelo'] == 'Ont Gpon HG6543D'),
        ('entrega partida a menos de 15 días = una compra', a['compras'] == 4 and a['cant_total'] == 380),
        ('ciclo = mediana de días entre compras; le toca', a['ciclo_dias'] == 30 and a['proxima'] == '2026-11-24' and a['estado'] == 'Le toca'),
        ('pasado el doble del ciclo y 180 días: se fue', S('2')['estado'] == 'Se fue'),
        ('atrasado dentro de los 180 días', S('3')['estado'] == 'Atrasado'),
        ('ONU Huawei con ONT FH después: ya migró', S('4', 'ONU Huawei → reemplazo FH')['estado'] == 'Ya migró a FH'),
        ('ONU Huawei sola: reemplazo', S('5')['estado'] == 'Reemplazo (ONU Huawei → FH)'),
        ('switch fuera del motor', S('6')['estado'] == 'Switch (campaña, fuera del motor)'),
        ('marca discontinuada: reemplazo', S('7')['estado'] == 'Reemplazo (discontinuado)'),
        ('compra única: sin ciclo o dormido', S('8')['estado'] == 'Sin ciclo (1 compra)' and S('9')['estado'] == 'Dormido'),
        ('otro vendedor queda calculado y marcado excluida', S('10')['excluida'] == 1),
        ('descuentos y cantidades anuladas no son compras', not any(s['sku'].startswith('Descuento') for s in skus) and S('2')['ultima'] == '2026-03-03'),
        ('resumen por cliente: el estado más urgente primero', next(c for c in cli if c['cuit'] == '1')['estado'] == 'Le toca'),
        ('ciclo global: compra algo cada ~30 días aunque cada producto tenga 1 compra', (lambda c: c['ciclo_global'] == 30 and c['estado_global'] == 'toca')(
            next(c for c in calcular([R('20', 'Cliente Z', f, p, 'FiberHome', 1) for f, p in (('2026-08-25', 'Drop'), ('2026-09-24', 'Caja FitDP'), ('2026-10-24', 'Cable ADSS'))], hoy)[1]))),
        ('P3: compró una placa hace 2 meses → no es dormido aunque las ONT sean de 2024', next(c for c in calcular([R('22', 'Cliente G', '2024-03-01', 'Ont Gpon HG8245', 'HW', 50), R('22', 'Cliente G', '2026-10-01', 'PLACA GPCMM', 'HW', 1)], hoy)[1])['estado_global'] != 'dormido'),
        ('P3: sin compras en más de un año sigue dormido', next(c for c in calcular([R('23', 'Cliente H', '2024-03-01', 'Ont Gpon HG8245', 'HW', 50)], hoy)[1])['estado_global'] == 'dormido'),
        ('4.3: excluidas por CUIT de una sola fuente (Novi = excluida)', (lambda sk: next(s for s in sk if c11(s['cuit']) == '23921386389')['excluida'] == 1
            and next(s for s in sk if s['cuit'] == '1')['excluida'] == 0)(calcular([R('23-92138638-9', 'Arturo Andrés Novi Gambardella', '2026-10-01', 'Drop', 'ZTT', 5),
            R('1', 'Cliente A', '2026-10-01', 'Drop', 'ZTT', 5)], hoy, {'23921386389'})[0])),
        ('4.3: la NC se descuenta de su factura vinculada', (lambda r: len(r[0]) == 1 and r[0][0]['cantidad_neta'] == 60 and r[1] == 0)(netear(
            [dict(empresa='H', doc='FACTVENELEC - 1', fecha='2026-10-01', cliente='X', cuit='30-1', producto='Ont A', cantidad='100', marca='FiberHome', familia='', subfamilia=''),
             dict(empresa='H', doc='FACTVENELEC - 2', fecha='2026-10-05', cliente='X', cuit='30-1', producto='Ont B', cantidad='10', marca='FiberHome', familia='', subfamilia=''),
             dict(empresa='H', doc='NCVEE - 9', fecha='2026-10-10', cliente='X', cuit='30-1', producto='Ont A', cantidad='-40', marca='FiberHome', familia='', subfamilia=''),
             dict(empresa='H', doc='NCVEE - 8', fecha='2026-10-11', cliente='X', cuit='30-1', producto='Ont B', cantidad='-10', marca='FiberHome', familia='', subfamilia='')],
            {('H', 'NCVEE - 9'): 'FACTVENELEC - 1'}))),
        ('4.3: NC sin vínculo va a la última factura del mismo CUIT y producto; anticipos fuera', (lambda r: [x['cantidad_neta'] for x in r[0]] == [5.0])(netear(
            [dict(empresa='H', doc='FACTVENELEC - 1', fecha='2026-09-01', cliente='X', cuit='30-1', producto='Drop', cantidad='5', marca='ZTT', familia='', subfamilia=''),
             dict(empresa='H', doc='FACTVENELEC - 3', fecha='2026-10-01', cliente='X', cuit='30-1', producto='Drop', cantidad='5', marca='ZTT', familia='', subfamilia=''),
             dict(empresa='H', doc='NCV - 4', fecha='2026-10-02', cliente='X', cuit='30-1', producto='Drop', cantidad='-5', marca='ZTT', familia='', subfamilia=''),
             dict(empresa='H', doc='FACTANTI - 5', fecha='2026-10-03', cliente='X', cuit='30-1', producto='Anticipo', cantidad='1', marca='', familia='', subfamilia='')], {}))),
        ('ciclo global sin equipos de inversión (OLT, placas)', next(c for c in calcular([R('21', 'Cliente W', f, 'OLT AN6000-2', 'FiberHome', 1) for f in ('2026-08-25', '2026-09-24', '2026-10-24')], hoy)[1])['estado_global'] == 'sin_patron'),
    ]
    for t, ok in casos:
        print(('  OK    ' if ok else '  FALLA ') + t)
    ok = sum(1 for _, x in casos if x)
    print(f'autotest recompra: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    arg = lambda k, dflt=None: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else dflt
    hoy = arg('--hoy', D.date.today().isoformat())
    if '--autotest' in a:
        sys.exit(autotest())
    if '--contrato' in a:
        print(json.dumps(dict(CONTRATO, version=VERSION), ensure_ascii=False))
        sys.exit(0)
    if a[:1] == ['supa']:
        sys.exit(correr_supa(hoy, '--escribir' in a))
    if a[:1] in (['correr'], ['simular']):
        db = loki(arg('--loki')).conectar()
        skus, cli = calcular(leer(db), hoy)
        if a[0] == 'correr':
            escribir(db, skus, cli)
        db.close()
        if a[0] == 'simular':
            print(json.dumps(skus, ensure_ascii=False, default=str))
        print('RESUMEN ' + json.dumps(resumen(skus, cli), ensure_ascii=False))
        sys.exit(0)
    print(__doc__)
