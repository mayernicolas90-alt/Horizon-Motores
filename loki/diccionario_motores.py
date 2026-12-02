#!/usr/bin/env python3
"""diccionario_motores.py 0.1 · 02/12/2026 · qué es cada columna de las tablas de motores.* (P4 del PM, nota dn).

Falla que corrige: se adivinaba qué significan s, valor, estado_global o foto. Cada columna queda descripta EN el datacenter
(COMMENT ON COLUMN, lo ve cualquiera con \\d+ o col_description) con: qué es · unidad · fuente · de qué fecha es el dato.

Uso (python -I):
  diccionario_motores.py verificar          → PASA si todas las columnas de motores.* tienen descripción (control de P4)
  diccionario_motores.py aplicar [--escribir]   (sin --escribir: muestra el SQL) · Nicolás 02/12 «pediselo y avancemos»
  diccionario_motores.py --autotest
"""
import importlib.util, json, os, sys

VERSION = 'diccionario_motores 0.2 · 2026-12-02'

COMUNES = {
    'dueno': 'Quién escribe la fila (RLS escribir_dueno). Texto: loki.',
    'mudado': 'Fecha (date) en que la fila se mudó o recalculó en Supabase. No es la fecha del dato: ver foto.',
    'foto': 'De qué corte es el dato: fuente y fecha del origen (p. ej. «biblioteca.ventas hasta 2026-11-25 · calculado 2026-12-02»).',
    'cuit11': 'CUIT en 11 dígitos sin guiones: la clave para cruzar con clientes.cuenta, comercial.* y biblioteca.ventas.',
    'crm_id': 'Id de la ficha en comercial.oportunidad / CRM 5SPm (oportunidades/<id>).',
    'calculado': 'Fecha AAAA-MM-DD (texto) en que corrió el motor.',
    'excluida': '1 = cuenta que no se trabaja (no prospectar, otro vendedor o archivada). Fuente única: clientes.cuenta trabajar=0 y comercial.oportunidad.',
    'empresa': 'Nombre de la cuenta como figura en la ficha del CRM.',
}

TABLAS = {
    'base_segmento': ('Base inactiva por segmento (A2 del plan dw, loki/base_inactiva.py): una foto por día.', {
        'fecha': 'Día de la foto (date).',
        'etapa': 'Etapa de la ficha en comercial.oportunidad.',
        'segmento': 'S1 ex-cliente (compró según biblioteca.ventas) · S2 contactada hace 30-90 días con teléfono o mail · S3 resto · S4 pausa/perdido.',
        'orden': 'Orden de llamado dentro del segmento (1 = primero).',
        'orden_fuente': 'De dónde sale el orden: «stockfish 2.0» (motores.stockfish_valor.orden) o «antigüedad del contacto».',
        'ultimo_contacto': 'Último contacto de la ficha (AAAA-MM-DD, comercial.oportunidad).',
        'con_contacto': 'true = la ficha tiene teléfono o mail.',
        'tecnologia': 'Tecnología/marca de OLT probable (FiberHome, Huawei, ZTE…), nula si no hay dato.',
        'tecnologia_fuente': 'Fuente de la tecnología: ficha (olt_fh/marca_olt/tecnologia), ventas (última OLT con fecha) o «sin dato».',
        'version': 'Versión del motor que armó la foto.',
        'cargado': 'Cuándo se cargó en Supabase (timestamptz).',
    }),
    'partida': ('Cada toque de la rueda de la base (B2 del plan dw, loki/base_inactiva.py).', {
        'fecha': 'Día del toque (date).',
        'segmento': 'Segmento de la ficha en motores.base_segmento al momento del toque.',
        'toque': 'Número de toque del ciclo sin respuesta (3-5-10-15 días), si se conoce.',
        'resultado': 'pendiente · respondio · sin_respuesta · no_corresponde.',
        'jugada': 'Jugada ofrecida (pm.documento fishtest/jugadasBase).',
        'fuente': 'De dónde salió el toque (foto del Seguimiento del día).',
        'nota': 'Comentario del toque.',
        'version': 'Versión del motor que lo cargó.',
        'cargado': 'Cuándo se cargó en Supabase (timestamptz).',
    }),
    'portada': ('Portada del Sales Engine: las fichas del día en orden, para el arranque y la página del CRM. Motor portada (Loki, desde_supabase).', {
        'puesto': 'Orden en la portada (1 = la primera a trabajar).',
        'tipo': 'Tipo de jugada: consultiva, recompra, posventa…',
        's': 'Puntaje S del Sales Engine (0-100) con el valor en juego incluido.',
        's_sin_monto': 'Puntaje S sin el componente de monto (0-100): compara cuentas chicas y grandes.',
        'valor_en_juego': 'USD sin IVA de las cotizaciones abiertas de la ficha (comercial.cotizacion).',
        'motivo': 'Por qué está en la portada (texto armado por el motor).',
        'accion': 'Qué hacer con la cuenta hoy (texto armado por el motor).',
        'proxima_fecha': 'Próxima fecha de contacto de la ficha (AAAA-MM-DD, de comercial.oportunidad.proxima_fecha).',
    }),
    'puntaje': ('Puntaje del Sales Engine por ficha (motor puntaje de Loki, desde_supabase).', {
        'cuit': 'CUIT tal como está en la ficha (con o sin guiones).',
        'etapa': 'Etapa de la ficha en comercial.oportunidad (prospecto, contactado, calificado, cotizado, negociacion, ganado, pausa, perdido).',
        'elegible': '1 = entra al ranking (no excluida, con dato suficiente).',
        's': 'Puntaje S (0-100) con valor en juego.',
        's_sin_monto': 'Puntaje S sin monto (0-100).',
        'valor_en_juego': 'USD sin IVA de las cotizaciones abiertas.',
        'nivel': 'Nivel del puntaje (alto, medio, bajo).',
        'objetivo': 'Objetivo comercial de la cuenta según el motor.',
        'funding': 'Estado de la financiación de la cuenta, si aplica.',
        'evidencia': 'Cantidad de evidencias (contactos, cotizaciones, compras) que sostienen el puntaje.',
        'recompra': 'Estado de recompra de la cuenta tomado de motores.recompra_cliente.',
        'razones': 'Razones del puntaje (texto o JSON del motor).',
        'motivo_exclusion': 'Por qué quedó excluida (si excluida=1).',
    }),
    'recompra_cliente': ('Recompra por cliente (motor recompra 4.3 de Loki): biblioteca.ventas facturas menos NC, exclusiones de una fuente.', {
        'cuit': 'CUIT en 11 dígitos (mismo valor que cuit11).',
        'cliente': 'Razón social de la última venta (biblioteca.ventas.cliente).',
        'estado': 'Estado del SKU más urgente del cliente: Le toca, Atrasado, Se fue, Reemplazo, Sin ciclo, En ciclo, Dormido…',
        'foco_sku': 'El SKU que define el estado (el más urgente).',
        'ciclo_dias': 'Días entre compras del SKU foco (mediana).',
        'ultima': 'Fecha de la última compra de cualquier producto (AAAA-MM-DD).',
        'proxima': 'Próxima compra esperada del SKU foco (última + ciclo).',
        'skus': 'Cantidad de SKU que compró.',
        'skus_le_toca': 'SKU en estado «Le toca».',
        'skus_atrasados': 'SKU en estado «Atrasado».',
        'estado_global': 'Patrón de compra del cliente sin equipos de inversión: toca, atrasado, en_ciclo, inactivo, sin_patron, dormido (sin compras de nada en más de 365 días).',
        'ciclo_global': 'Días entre compras de reposición del cliente (mediana, entre 7 y 365; nulo sin patrón).',
        'proxima_global': 'Próxima compra de reposición esperada (AAAA-MM-DD).',
    }),
    'recompra_sku': ('Recompra por cliente y SKU (motor recompra 4.3 de Loki).', {
        'cuit': 'CUIT en 11 dígitos.',
        'cliente': 'Razón social de la última venta.',
        'sku': 'Producto o familia medida (las ONT FiberHome van juntas: «ONT FiberHome (cualquier modelo)»).',
        'ultimo_modelo': 'Último modelo comprado dentro del SKU.',
        'linea': 'Línea de marca: FiberHome, Ousent, Huawei, ZTT, HFC disc u otra.',
        'compras': 'Cantidad de compras (entregas a menos de 15 días = una).',
        'primera': 'Fecha de la primera compra (AAAA-MM-DD).',
        'ultima': 'Fecha de la última compra (AAAA-MM-DD).',
        'dias_desde_ultima': 'Días desde la última compra hasta «calculado».',
        'ciclo_dias': 'Mediana de días entre compras (nulo con 1 compra).',
        'proxima': 'Próxima compra esperada (última + ciclo).',
        'cant_prom': 'Unidades por compra, promedio (unidad del producto: unidades o metros).',
        'cant_ult': 'Unidades de la última compra.',
        'cant_total': 'Unidades totales netas de NC.',
        'estado': 'Le toca · Atrasado · Se fue · En ciclo · Sin ciclo (1 compra) · Dormido · Reemplazo · Ya migró a FH · Switch (campaña) · Otra marca · Sin marca.',
    }),
    'seguimiento': ('Foto diaria del Motor de Seguimiento del CRM 5SPm (seguimiento_a_supa.py).', {
        'fecha': 'Día de la foto (date).',
        'grupo': 'Grupo de la pestaña Seguimiento: vencidos, agenda, postventa, base.',
        'puesto': 'Orden dentro del grupo.',
        'tipo': 'Tipo de acción: cotizacion, cuenta, prospectar…',
        'accion': 'Texto de la acción propuesta.',
        'fecha_accion': 'Fecha en que vence la acción (date).',
        'puntaje': 'Puntaje que usa el seguimiento para ordenar (0-100).',
        'atraso': 'Días de atraso respecto de fecha_accion (0 = al día).',
        'en_rueda': 'true = la ficha está en la rueda de la base de hoy (cupo 10 por día).',
        'rueda_hecha': 'true = esa ficha de la rueda ya se trabajó hoy.',
        'version': 'Versión del bloque de la página que sacó la foto (hz-seg-foto).',
        'generado': 'Cuándo la página generó la foto (timestamptz).',
        'cargado': 'Cuándo se cargó en Supabase (timestamptz).',
    }),
    'status': ('Status de cuenta («status de X») en HTML, armado por el motor status de Loki.', {
        'cuit': 'CUIT de la cuenta (con guiones).',
        'razon': 'Razón social.',
        'html': 'La tarjeta de status completa (HTML).',
        'historial': 'Historial usado para armar el status (texto o JSON).',
        'control': 'Resultado del control de la tarjeta (PASA/FALLA y detalle).',
        'resumen': 'Resumen corto del status.',
        'crm_corte': 'Fecha del CRM con la que se armó.',
        'r10_corte': 'Fecha de las ventas (R10) con la que se armó.',
        'motor': 'Motor y versión que lo armó.',
    }),
    'stockfish_valor': ('Stockfish: valor de cuenta (2.6, Loki) y orden de llamado (2.0, PM). Una foto por día.', {
        'foto': 'Día de la foto (date).',
        'valor': 'Valor de cuenta 0-100 del Stockfish 2.6 (suma de componentes).',
        'componentes': 'JSON por componente {max, dato, puntos}: compras24 (USD 24 meses), recencia (días), frecuencia, amplitud (familias), abierta (cotización abierta).',
        'version': 'Versiones del motor y de la carga (p. ej. 2.6/0.1).',
        'pesos': 'Peso máximo de cada componente (JSON).',
        'fuente': 'De dónde salió la foto (CRM 5SPm datacenter/stockfish_valor).',
        'cargado': 'Cuándo se cargó en Supabase (timestamptz).',
        'orden': 'Orden de llamado del Stockfish 2.0 del PM (número; menor = antes).',
        'orden_motor': 'Motor y documento del que sale el orden (pm.documento fishtest/…).',
    }),
}


def descripcion(tabla, col):
    return TABLAS[tabla][1].get(col) or COMUNES.get(col)


def _espejo():
    sp = importlib.util.spec_from_file_location('espejo', os.path.expanduser('~/.loki/espejo.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def columnas(E):
    return E.supa("SELECT table_name t, column_name c, col_description(('motores.'||table_name)::regclass, ordinal_position) d "
                  "FROM information_schema.columns WHERE table_schema='motores' ORDER BY 1, ordinal_position", solo_lectura=True)


def armar_sql(cols, L):
    faltan, st = [], []
    tablas = sorted({r['t'] for r in cols})
    for t in tablas:
        if t in TABLAS:
            st.append(f"COMMENT ON TABLE motores.{t} IS {L(TABLAS[t][0] + ' Columnas: ' + VERSION + '.')};")
    for r in cols:
        d = descripcion(r['t'], r['c']) if r['t'] in TABLAS else None
        if not d:
            faltan.append(f"{r['t']}.{r['c']}")
            continue
        st.append(f"COMMENT ON COLUMN motores.{r['t']}.{r['c']} IS {L(d)};")
    return st, faltan


def aplicar(escribir=False):
    E = _espejo()
    cols = columnas(E)
    st, faltan = armar_sql(cols, E.lit)
    if faltan:
        print('FALLA: columnas sin descripción en el diccionario: ' + ', '.join(faltan)); return 1
    print(f'{len(st)} comentarios para {len(cols)} columnas de {len({r["t"] for r in cols})} tablas')
    if not escribir:
        print('\n'.join(st[:5]) + '\n…\nen seco: no se escribió nada (--escribir)'); return 0
    det = json.dumps({'tipo': 'ddl', 'que': 'COMMENT ON (P4 del PM)', 'por': 'Nicolás 02/12 «pediselo y avancemos»'}, ensure_ascii=False)
    E.supa('BEGIN; ' + ' '.join(st) + " INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) "
           f"VALUES (now(), 'loki', 'motores.*', 'carga', NULL, 'diccionario_motores', '0.1', {len(st)}, {E.lit(det)}::jsonb); COMMIT;", solo_lectura=False)
    return verificar(E)


def verificar(E=None):
    cols = columnas(E or _espejo())
    sin = [f"{r['t']}.{r['c']}" for r in cols if not r['d']]
    print(f"diccionario motores.*: {len(cols) - len(sin)}/{len(cols)} columnas descriptas · " + ('PASA' if not sin else 'FALLA: ' + ', '.join(sin)))
    return 0 if not sin else 1


def autotest():
    L = lambda s: "'" + s.replace("'", "''") + "'"
    st, faltan = armar_sql([{'t': 'recompra_sku', 'c': 'estado'}, {'t': 'recompra_sku', 'c': 'foto'}, {'t': 'portada', 'c': 'nueva'},
                            {'t': 'otra', 'c': 'x'}], L)
    casos = [('columna propia', any('recompra_sku.estado' in s for s in st)),
             ('columna común (foto) sale de COMUNES', any('recompra_sku.foto' in s and 'corte' in s for s in st)),
             ('columna nueva sin descripción frena', 'portada.nueva' in faltan),
             ('tabla desconocida frena', 'otra.x' in faltan),
             ('comillas escapadas', "''" in L("o'k")),
             ('toda columna conocida tiene texto', all(descripcion(t, c) for t, (_, cs) in TABLAS.items() for c in cs))]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest diccionario_motores: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if a[:1] == ['verificar']:
        sys.exit(verificar())
    if a[:1] == ['aplicar']:
        sys.exit(aplicar('--escribir' in a))
    print(__doc__); sys.exit(2)
