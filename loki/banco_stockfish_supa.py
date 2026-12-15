#!/usr/bin/env python3
"""banco_stockfish_supa.py 0.1 · 14/12/2026 · banco de pruebas de stockfish_supa.py (nota in del PM, Nicolás 14/12 «armalo vos»).

Para qué: que un cambio en la regla del valor (motores.stockfish_valor) no salga sin un caso que lo cubra (L-284).

Cada caso arma datos sintéticos, corre armar() + puntuar() de stockfish_supa.py y exige la salida EXACTA de la cuenta
(los cinco datos, el valor o el motivo, y qué cuentas aparecen). Hay dos clases:
  SALTA     la regla tiene que actuar (la NC anula, la venta vieja queda afuera, la cuenta restringida no puntúa…)
  NO SALTA  falso positivo: la regla NO tiene que actuar (NC de otro monto, cotización aceptada, ficha sin restricción…)

Prueba sin efecto = FALLA. Cada caso trae su mutante: el mismo código de stockfish_supa.py con ESA regla rota a propósito
(un reemplazo de texto que tiene que aparecer una sola vez). El caso tiene que pasar con el código real y fallar con el
mutante; si el mutante también pasa, el caso no prueba nada y el banco da FALLA. Si el texto del mutante ya no está en
stockfish_supa.py (alguien cambió la regla), también FALLA: hay que actualizar el caso junto con la regla.

Uso: python -I -X utf8 loki/banco_stockfish_supa.py [--ci] [--detalle]     → RESULTADO PASA | FALLA (salida 0 / 1)
Sin datos reales ni red: corre en GitHub (verificar.py) en cada cambio.
"""
import os, sys, types

VERSION = '0.1'
AQUI = os.path.dirname(os.path.abspath(__file__))
MOTOR = os.path.join(AQUI, 'stockfish_supa.py')
HOY = '2026-12-01'                      # ventana de 730 días: desde 2024-12-01 (inclusive)


def cargar(mutacion=None):
    with open(MOTOR, encoding='utf-8') as fh:
        src = fh.read()
    if mutacion:
        viejo, nuevo = mutacion
        n = src.count(viejo)
        if n != 1:
            raise LookupError(f'el texto del mutante aparece {n} veces en stockfish_supa.py (tiene que ser 1)')
        src = src.replace(viejo, nuevo)
    m = types.ModuleType('stockfish_supa_banco')
    m.__file__ = MOTOR
    exec(compile(src, MOTOR, 'exec'), m.__dict__)
    return m


def V(fecha, cuit, doc, importe, moneda='Dólares', tc='1', familia='X', marca='Y'):
    return {'fecha': fecha, 'cuit': cuit, 'doc': doc, 'importe': str(importe), 'moneda': moneda,
            'cotizacion_tc': str(tc), 'familia': familia, 'marca': marca}


def Q(estado, total, oportunidad_id='', cuit='', cuit11='', archivada=0, neto=None):
    return {'oportunidad_id': oportunidad_id, 'cuit': cuit, 'cuit11': cuit11, 'estado': estado,
            'total': total, 'neto': round(total / 1.105, 2) if neto is None else neto, 'archivada': archivada}


def D(compras24=0.0, recencia=None, frecuencia=0, amplitud=0, abierta=0.0):
    return {'compras24': compras24, 'recencia': recencia, 'frecuencia': frecuencia, 'amplitud': amplitud, 'abierta': abierta}


A = '30-11111111-1'; KA = 'cuit:30111111111'
B = '30-22222222-2'; KB = 'cuit:30222222222'
C = '30-33333333-3'; KC = 'cuit:30333333333'
F = 'FACTVENELEC - '


def correr(m, e):
    datos, restr = m.armar(e.get('ventas', []), e.get('fichas', {}), e.get('cuenta_de', {}), e.get('cots', []),
                           e.get('hoy', HOY), e.get('bloqueo'))
    return datos, restr, m.puntuar(datos, restr)


def orden(val):
    """Orden de llamados: de mayor a menor valor; las cuentas sin valor (restricción) no entran."""
    return [k for k, _ in sorted(((k, v['valor']) for k, v in val.items() if v['valor'] is not None), key=lambda x: (-x[1], x[0]))]


# ── esperas: devuelven (ok, detalle) ──────────────────────────────────────────────────────────────────────────────
def cuenta(k, esperado, claves=None):
    def f(datos, restr, val):
        if datos.get(k) != esperado:
            return False, f'{k}: {datos.get(k)} ≠ {esperado}'
        if claves is not None and set(val) != set(claves):
            return False, f'cuentas {sorted(val)} ≠ {sorted(claves)}'
        return True, ''
    return f


def sin_valor(k, motivo, fuera_de_datos=True, claves=None):
    def f(datos, restr, val):
        if val.get(k) != {'valor': None, 'motivo': motivo}:
            return False, f'{k}: {val.get(k)} ≠ sin valor {motivo}'
        if fuera_de_datos and k in datos:
            return False, f'{k} quedó en los datos puntuables'
        if claves is not None and set(val) != set(claves):
            return False, f'cuentas {sorted(val)} ≠ {sorted(claves)}'
        return True, ''
    return f


def puntos(esperado):
    """esperado: {cuenta: {componente: puntos}} exacto (al décimo, como lo graba el motor)."""
    def f(datos, restr, val):
        for k, comp in esperado.items():
            got = {c: v['puntos'] for c, v in (val.get(k) or {}).get('componentes', {}).items()}
            if got != comp:
                return False, f'{k}: {got} ≠ {comp}'
        return True, ''
    return f


def y(*fs):
    def f(*a):
        for g in fs:
            ok, det = g(*a)
            if not ok:
                return ok, det
        return True, ''
    return f


def con_valor(k):
    return lambda datos, restr, val: ((val.get(k) or {}).get('valor') is not None, f'{k}: {val.get(k)}')


def ordenado(esperado):
    return lambda datos, restr, val: (orden(val) == esperado, f'orden {orden(val)} ≠ {esperado}')


def pesos_100(datos, restr, val):
    tot = sum(v['max'] for v in next(iter(x for x in val.values() if x['valor'] is not None))['componentes'].values())
    malos = [k for k, v in val.items() if v['valor'] is not None and not 0 <= v['valor'] <= 100]
    return tot == 100 and not malos, f'pesos suman {tot} · fuera de 0-100: {malos}'


# ── entradas compartidas ──────────────────────────────────────────────────────────────────────────────────────────
NC_DOBLE = {'ventas': [V('2026-10-01', A, F + '1', 1000), V('2026-11-01', A, F + '2', 1000), V('2026-11-10', A, 'NCVEE - 3', -1000)]}
AMPLITUD = {'ventas': [V('2024-01-01', A, F + '1', 100, familia='OLT', marca='FiberHome'),
                       V('2026-11-01', A, F + '2', 200, familia='ONU', marca='FiberHome'),
                       V('2026-11-02', A, F + '3', 50, familia='ONU', marca='Huawei')]}
VIVAS4 = {'fichas': {'a': []}, 'cots': [Q('borrador', 100, 'a'), Q('enviada', 200, 'a'), Q('espera_decision', 300, 'a'),
                                        Q('espera_aprobacion', 400, 'a')]}
MUERTAS = {'ventas': [V('2026-11-01', A, F + '1', 10)],
           'cots': [Q('aceptada', 500, cuit=A), Q('perdida', 700, cuit=A), Q('enviada', 900, cuit=A, archivada=1), Q('enviada', 50, cuit=A)]}
TRES = {'ventas': [V('2026-11-01', A, F + '1', 1000), V('2026-10-01', B, F + '2', 500), V('2026-09-01', C, F + '3', 100)]}
TRES_PUNTOS = {KA: {'compras24': 33.3, 'recencia': 16.7, 'frecuencia': 7.5, 'amplitud': 5.0, 'abierta': 0.0},
               KB: {'compras24': 20.0, 'recencia': 10.0, 'frecuencia': 7.5, 'amplitud': 5.0, 'abierta': 0.0},
               KC: {'compras24': 6.7, 'recencia': 3.3, 'frecuencia': 7.5, 'amplitud': 5.0, 'abierta': 0.0}}

# (id, regla, clase, qué prueba, entrada, espera, mutante (texto real → texto roto))
CASOS = [
    # compras 24 meses
    ('C01', 'compras24', 'SALTA', 'venta de hace más de 730 días queda afuera; el día 730 entra',
     {'ventas': [V('2026-06-01', A, F + '1', 1000), V('2024-11-30', A, F + '2', 400), V('2024-12-01', A, F + '3', 100)]},
     cuenta(KA, D(1100.0, 183, 2, 2)), ('VENTANA = 730', 'VENTANA = 7300')),
    ('C02', 'compras24', 'SALTA', 'pesos al TC del comprobante',
     {'ventas': [V('2026-11-01', A, F + '1', 1500000, 'Pesos', 1500), V('2026-11-01', A, F + '2', 200)]},
     cuenta(KA, D(1200.0, 30, 2, 2)), ('    return imp / tc if tc > 1 else 0.0', '    return imp')),
    ('C03', 'compras24', 'NO SALTA', 'pesos sin TC no se inventan dólares',
     {'ventas': [V('2026-11-01', A, F + '1', 5000, 'Pesos', 1, '', '')]},
     cuenta(KA, D(0.0, None, 0, 0)), ('if tc > 1 else 0.0', 'if tc > 0 else 0.0')),
    ('C04', 'compras24', 'SALTA', 'diferencia de cambio (NDVDC/NCVDC) no es compra',
     {'ventas': [V('2026-11-01', A, F + '1', 1000), V('2026-11-02', A, 'NDVDC - 2', 77, familia='', marca=''),
                 V('2026-11-03', A, 'NCVDC - 3', -50, familia='', marca='')]},
     cuenta(KA, D(1000.0, 30, 1, 2)), ("DIF_CAMBIO = ('NDVDC', 'NCVDC')", 'DIF_CAMBIO = ()')),
    ('C05', 'compras24', 'SALTA', 'la NC parcial descuenta de las compras',
     {'ventas': [V('2026-10-01', A, F + '1', 1000), V('2026-10-10', A, 'NCVEE - 2', -300)]},
     cuenta(KA, D(700.0, 61, 1, 2)), ("tipo(r['doc']) != 'DC']", "tipo(r['doc']) not in ('DC', 'NC')]")),
    ('C06', 'compras24', 'SALTA', 'venta futura (después de hoy) no cuenta',
     {'ventas': [V('2026-11-01', A, F + '1', 100), V('2026-12-05', A, F + '2', 900)]},
     cuenta(KA, D(100.0, 30, 1, 2)), (" or (r['fecha'] or '') > hoy", '')),
    ('C07', 'compras24', 'SALTA', 'Horizon (CUIT interno) no es cliente',
     {'ventas': [V('2026-11-01', '30-71493161-6', F + '1', 999), V('2026-11-01', A, F + '2', 10)]},
     cuenta(KA, D(10.0, 30, 1, 2), claves=[KA]), ("INTERNO = '30714931616'", "INTERNO = 'x'")),
    ('C08', 'compras24', 'SALTA', 'CUIT que no tiene 11 dígitos queda afuera',
     {'ventas': [V('2026-11-01', '30-1234', F + '1', 999), V('2026-11-01', A, F + '2', 10)]},
     cuenta(KA, D(10.0, 30, 1, 2), claves=[KA]), ('len(c) != 11 or ', '')),
    ('C09', 'compras24', 'SALTA', 'dos CUIT de la misma ficha suman en una cuenta',
     {'fichas': {'b': []}, 'cuenta_de': {'30111111111': 'b', '30222222222': 'b'},
      'ventas': [V('2026-11-01', A, F + '1', 300), V('2026-10-01', B, F + '2', 200)]},
     cuenta('b', D(500.0, 30, 2, 2), claves=['b']), ("key = lambda c: cuenta_de.get(c) or f'cuit:{c}'", "key = lambda c: f'cuit:{c}'")),
    # recencia
    ('R01', 'recencia', 'SALTA', 'la factura anulada por NC no cuenta para la última compra',
     {'ventas': [V('2026-09-01', A, F + '1', 500), V('2026-11-01', A, F + '2', 1000), V('2026-11-05', A, 'NCVEE - 3', -1000)]},
     cuenta(KA, D(500.0, 91, 1, 2)), ('validas = [(f, d) for f, d in facts if d not in anuladas]', 'validas = facts')),
    ('R02', 'recencia', 'SALTA', 'la NC anula la factura MÁS RECIENTE de igual monto',
     NC_DOBLE, cuenta(KA, D(1000.0, 61, 1, 2)), ('for f_fa, fa in reversed(facts):', 'for f_fa, fa in facts:')),
    ('R03', 'recencia', 'NO SALTA', 'compra vieja: sin frecuencia pero con recencia',
     {'ventas': [V('2024-06-01', A, F + '1', 300)]},
     cuenta(KA, D(0.0, 913, 0, 2)), ('validas[-1][0] if validas else None', 'validas[-1][0] if validas and validas[-1][0] >= desde else None')),
    ('R04', 'recencia', 'SALTA', 'menos días = más puntos',
     TRES, puntos(TRES_PUNTOS), ("c == 'recencia'", 'False')),
    # frecuencia
    ('F01', 'frecuencia', 'SALTA', 'la NC de igual monto anula la factura',
     {'ventas': [V('2026-11-01', A, F + '1', 1000), V('2026-11-05', A, 'NCVEE - 2', -995)]},
     cuenta(KA, D(5.0, None, 0, 2)), ('<= 0.01 * max', '<= 0.001 * max')),
    ('F02', 'frecuencia', 'NO SALTA', 'NC de otro monto (2 %) no anula',
     {'ventas': [V('2026-11-01', A, F + '1', 1000), V('2026-11-05', A, 'NCVEE - 2', -980)]},
     cuenta(KA, D(20.0, 30, 1, 2)), ('<= 0.01 * max', '<= 0.05 * max')),
    ('F03', 'frecuencia', 'NO SALTA', 'una NC anula una sola factura',
     NC_DOBLE, cuenta(KA, D(1000.0, 61, 1, 2)), ('anuladas.add(fa); break', 'anuladas.add(fa)')),
    ('F04', 'frecuencia', 'NO SALTA', 'NC anterior a la factura no la anula',
     {'ventas': [V('2026-10-01', A, 'NCVEE - 1', -1000), V('2026-11-01', A, F + '2', 1000)]},
     cuenta(KA, D(0.0, 30, 1, 2)), ('f_fa <= f_nc and ', '')),
    ('F05', 'frecuencia', 'SALTA', 'el anticipo cuenta como factura',
     {'ventas': [V('2026-11-01', A, 'FACTANTI - 1', 800)]},
     cuenta(KA, D(800.0, 30, 1, 2)), ("tip[d] in ('F', 'ANT')", "tip[d] in ('F',)")),
    ('F06', 'frecuencia', 'NO SALTA', 'la nota de débito suma compras pero no es factura',
     {'ventas': [V('2026-09-01', A, F + '1', 1000), V('2026-11-01', A, 'NDVEE - 2', 50)]},
     cuenta(KA, D(1050.0, 91, 1, 2)), ("tip[d] in ('F', 'ANT')", "tip[d] in ('F', 'ANT', 'ND')")),
    ('F07', 'frecuencia', 'SALTA', 'solo facturas de los últimos 730 días',
     {'ventas': [V('2024-06-01', A, F + '1', 300), V('2026-11-01', A, F + '2', 100)]},
     cuenta(KA, D(100.0, 30, 1, 2)), ('sum(1 for f, d in validas if f >= desde)', 'len(validas)')),
    ('F08', 'frecuencia', 'NO SALTA', 'factura de varias líneas cuenta una vez',
     {'ventas': [V('2026-11-01', A, F + '7', 600, familia='A', marca='M'), V('2026-11-01', A, F + '7', 400, familia='B', marca='M')]},
     cuenta(KA, D(1000.0, 30, 1, 3)), ('sum(1 for f, d in validas if f >= desde)', "sum(1 for r in en24 if tipo(r['doc']) in ('F', 'ANT'))")),
    # amplitud
    ('A01', 'amplitud', 'SALTA', 'amplitud es histórica (también fuera de los 730 días)',
     AMPLITUD, cuenta(KA, D(250.0, 29, 2, 4)), ("for r in ls if (r.get('familia')", "for r in en24 if (r.get('familia')")),
    ('A02', 'amplitud', 'SALTA', 'amplitud = familias + marcas',
     AMPLITUD, cuenta(KA, D(250.0, 29, 2, 4)), ("+ len({r['marca']", "+ 0 * len({r['marca']")),
    ('A03', 'amplitud', 'NO SALTA', 'familia o marca vacía no suma',
     {'ventas': [V('2026-11-01', A, F + '1', 10, familia='  ', marca=''), V('2026-11-01', A, F + '2', 10, familia='ONU', marca='ZTT')]},
     cuenta(KA, D(20.0, 30, 2, 2)), ("{r['familia'] for r in ls if (r.get('familia') or '').strip()}", "{r['familia'] for r in ls}")),
    # cotización abierta
    ('B01', 'abierta', 'SALTA', 'cotización viva suma el total CON IVA',
     VIVAS4, cuenta('a', D(abierta=1000.0), claves=['a']), ("num(q.get('total'))", "num(q.get('neto'))")),
    ('B02', 'abierta', 'SALTA', 'los cuatro estados vivos suman',
     VIVAS4, cuenta('a', D(abierta=1000.0), claves=['a']),
     ("VIVAS = ('borrador', 'enviada', 'espera_decision', 'espera_aprobacion')", "VIVAS = ('borrador', 'enviada', 'espera_decision')")),
    ('B03', 'abierta', 'NO SALTA', 'cotización archivada no suma',
     MUERTAS, cuenta(KA, D(10.0, 30, 1, 2, 50.0)), (" or q.get('archivada'):", ':')),
    ('B04', 'abierta', 'NO SALTA', 'cotización aceptada o perdida no suma',
     MUERTAS, cuenta(KA, D(10.0, 30, 1, 2, 50.0)), ('not in VIVAS or', "not in VIVAS + ('aceptada',) or")),
    ('B05', 'abierta', 'SALTA', 'la cotización va a su ficha aunque el CUIT sea otro',
     {'fichas': {'a': []}, 'cots': [Q('enviada', 300, 'a', cuit='30-99999999-9')]},
     cuenta('a', D(abierta=300.0), claves=['a']), ("q.get('oportunidad_id') if q.get('oportunidad_id') in fichas else ", '')),
    # restricciones
    ('X01', 'restricción', 'SALTA', 'ficha de otro vendedor: sin valor y con motivo',
     {'fichas': {'c': ['otroVendedor']}, 'cuenta_de': {'30333333333': 'c'},
      'ventas': [V('2026-11-01', C, F + '1', 1000), V('2026-11-01', A, F + '2', 10)], 'cots': [Q('enviada', 500, 'c')]},
     sin_valor('c', ['otroVendedor'], claves=['c', KA]), ('restr = {k: v for k, v in fichas.items() if v}', 'restr = {}')),
    ('X02', 'restricción', 'SALTA', 'la cotización de una cuenta restringida no la vuelve puntuable',
     {'fichas': {'c': ['archivada']}, 'cots': [Q('enviada', 500, 'c')], 'ventas': [V('2026-11-01', A, F + '1', 10)]},
     sin_valor('c', ['archivada'], claves=['c', KA]),
     ('        if k in restr:\n            continue\n        d = datos.setdefault', '        d = datos.setdefault')),
    ('X03', 'restricción', 'SALTA', 'trabajar=0 sin ficha: sin valor (D07)',
     {'bloqueo': {'30222222222': 'D07: x'}, 'ventas': [V('2026-11-01', B, F + '1', 1000)]},
     sin_valor(KB, ['noTrabajar: D07: x'], claves=[KB]), ('for c, motivo in (bloqueo or {}).items():', 'for c, motivo in {}.items():')),
    ('X04', 'restricción', 'NO SALTA', 'trabajar=0 no pisa el motivo de la ficha',
     {'fichas': {'c': ['noProspectar']}, 'cuenta_de': {'30333333333': 'c'}, 'bloqueo': {'30333333333': 'x'},
      'ventas': [V('2026-11-01', C, F + '1', 1000)]},
     sin_valor('c', ['noProspectar'], claves=['c']),
     ("restr.setdefault(key(c), ['noTrabajar: ' + motivo])", "restr[key(c)] = ['noTrabajar: ' + motivo]")),
    ('X05', 'restricción', 'NO SALTA', 'ficha sin restricción sí tiene valor',
     {'fichas': {'a': []}, 'cuenta_de': {'30111111111': 'a'}, 'ventas': [V('2026-11-01', A, F + '1', 10)]},
     y(con_valor('a'), cuenta('a', D(10.0, 30, 1, 2), claves=['a'])), ('fichas.items() if v}', 'fichas.items()}')),
    # puntaje y orden de llamados
    ('P01', 'puntaje', 'SALTA', 'percentil con empate al medio',
     TRES, puntos(TRES_PUNTOS), ('0.5 * igual', '1.0 * igual')),
    ('P02', 'puntaje', 'SALTA', 'peso de compras 40',
     TRES, puntos(TRES_PUNTOS), ("'compras24': 40", "'compras24': 30")),
    ('P03', 'puntaje', 'NO SALTA', 'el cero no puntúa ni entra en la distribución',
     {'fichas': {'b': []}, 'ventas': [V('2026-11-01', A, F + '1', 1000)], 'cots': [Q('enviada', 100, 'b')]},
     puntos({KA: {'compras24': 20.0, 'recencia': 10.0, 'frecuencia': 7.5, 'amplitud': 5.0, 'abierta': 0.0},
             'b': {'compras24': 0.0, 'recencia': 0.0, 'frecuencia': 0.0, 'amplitud': 0.0, 'abierta': 7.5}}),
     ('(menor_mejor or x[comp] > 0)', 'True')),
    ('P04', 'orden de llamados', 'SALTA', 'más compra, más reciente → primero; restringida no entra',
     {**TRES, 'fichas': {'z': ['otroVendedor']}, 'cots': [Q('enviada', 5000, 'z')]},
     ordenado([KA, KB, KC]), ('(x > v if menor_mejor else x < v)', '(x < v if menor_mejor else x > v)')),
    ('P05', 'puntaje', 'SALTA', 'los pesos suman 100 y el valor queda en 0-100',
     {**TRES, 'cots': [Q('enviada', 900, cuit=A)]}, pesos_100, ("'abierta': 15", "'abierta': 25")),
]


def main(a):
    detalle = '--detalle' in a
    real = cargar()
    malos, detectados = [], 0
    for cid, regla, clase, que, e, espera, mut in CASOS:
        try:
            ok, det = espera(*correr(real, e))
        except Exception as ex:  # noqa: BLE001  un caso roto es FALLA
            ok, det = False, f'{type(ex).__name__}: {ex}'
        if not ok:
            malos.append(cid); print(f'  FALLA {cid} {regla:<17} {que} · con el código real: {det}'); continue
        try:
            ok_m, det_m = espera(*correr(cargar(mut), e))
        except LookupError as ex:
            malos.append(cid); print(f'  FALLA {cid} {regla:<17} {que} · mutante no aplica: {ex}'); continue
        except Exception as ex:  # noqa: BLE001  el mutante que revienta también queda detectado
            ok_m, det_m = False, f'{type(ex).__name__}'
        if ok_m:
            malos.append(cid); print(f'  FALLA {cid} {regla:<17} {que} · prueba sin efecto: el mutante «{mut[1][:40]}» también pasa'); continue
        detectados += 1
        if detalle:
            print(f'  PASA  {cid} {regla:<17} {clase:<8} {que} · mutante detectado: {det_m}')
    n = len(CASOS); salta = sum(1 for c in CASOS if c[2] == 'SALTA')
    reglas = sorted({c[1] for c in CASOS})
    print(f'banco stockfish_supa {VERSION}: {"PASA" if not malos else "FALLA"} · {n} casos ({salta} salta, {n - salta} no salta) · '
          f'mutantes detectados {detectados}/{n} · reglas: {", ".join(reglas)}' + (f' · fallan {", ".join(malos)}' if malos else ''))
    return 0 if not malos else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
