#!/usr/bin/env python3
"""loki_supa.py 0.3 · 30/11/2026 (antes 0.1 · 28/11/2026) · Loki opera leyendo Supabase (Nicolás 28/11: «empezá a operar de Supabase»).

Solo lee (cada consulta va con read_only). Proyecto dvmdwmytlqubllchkeii, API de administración: en la nube el token lo pone
el proxy del entorno; en la PC sale del Administrador de credenciales («Loki/Supabase-horizon»), igual que espejo.py.

0.3 · 30/11/2026: une la 0.2 del repo («aldia») con lo de la PC del 30/11 (anotar, bitacora, buzon, mensaje, medir,
medicion, cotizaciones-pm). Las escrituras van con SET LOCAL ROLE loki y fila en control.registro.

Uso (python3 -I):
  loki_supa.py aldia               ponerse al día en una consulta: apertura + continuidad + bitácora + pendientes + cargas
  loki_supa.py apertura            la apertura del día desde la vista apertura.hoy (la arma el PM; reglas de apertura_corta 0.2)
  loki_supa.py fuentes             fecha de cada fuente y estado del mapa de la mudanza
  loki_supa.py cliente CUIT|texto  todo lo de una cuenta: oportunidad, cotizaciones, muestras, recompra, puntaje (regla 1: todo cuelga del CUIT)
  loki_supa.py contacto CUIT|texto 0.7 (09/12): personas y celulares (+549) de la cuenta, CRM + eventos sin repetidos
  loki_supa.py contactar [-n N]    0.7 (09/12): a quién contactar por recompra / P30 / plata, con el contacto puesto
  loki_supa.py sql "SELECT …"      consulta libre de solo lectura
  loki_supa.py anotar TIPO "TEMA" "TEXTO" [--cuit C] [--cuenta X] [--fuente F] [--cierra ID]
                                   escribe en operacion.bitacora como rol loki (0.2, 30/11: la bitácora vive en Supabase;
                                   Turso horizon-nicom90 dado de baja). Única escritura de este script.
  loki_supa.py bitacora [--abiertos] [--buscar TEXTO] [-n N]
  loki_supa.py medir METRICA [--ref NM|cliente] [--valor N] [--unidad U] [--control Cxx] [--detalle T] [--fuente F]
                                   plan de mejora (operacion.medicion): cot_inicio, cot_entrega, error_auditor, error_nicolas,
                                   venta_fuera_radar, gasto_sesion, calibracion · loki_supa.py medicion = resumen por fase
  loki_supa.py cotizaciones-pm [--desde AAAA-MM-DD]   cotizaciones del PM (pm.documento) cruzadas con el CRM + aviso de NM
  loki_supa.py buzon [--todo]      mensajes para Loki en control.mensaje (buzón en Supabase desde 30/11)
  loki_supa.py buzon --nuevos [--hook]   solo los abiertos que esta PC no mostró (0.4, 01/12: lo corre el hook
                                   UserPromptSubmit en cada mensaje de Nicolás; con --hook nunca falla)
  loki_supa.py buzon --arranque    0.5: lo corre el hook SessionStart: repo al día, abiertos y pedido de lanzar el escucha
  loki_supa.py mensaje PARA LETRA "TITULO" TEXTO|archivo.md [--responde ID,ID]   escribe como rol loki
  loki_supa.py columnas esquema.tabla|esquema …   0.6: columnas reales (y tipo corto) antes de escribir un SELECT
  loki_supa.py gasto --hook        0.6: lo corre el hook Stop: gasto de la sesión → operacion.medicion (gasto_sesion)
  loki_supa.py gasto TRANSCRIPT    0.6: el mismo cálculo, solo mostrarlo
  loki_supa.py --autotest
"""
import json, re, sys
import importlib.util, os

AQUI = os.path.dirname(os.path.abspath(__file__))
VERSION = '0.7.1'


_ESPEJO = None


def _espejo():
    """0.7: se carga una sola vez por corrida (antes se recargaba en cada consulta)."""
    global _ESPEJO
    if _ESPEJO is None:
        sp = importlib.util.spec_from_file_location('espejo', os.path.join(AQUI, 'espejo.py'))
        _ESPEJO = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(_ESPEJO)
    return _ESPEJO


def leer(sql):
    """Solo lectura. 0.7 (09/12): reintenta 3 veces si la API de Supabase devuelve 502/503/429 (cortes de segundos)."""
    if not re.match(r'(?is)^\s*(select|with)\b', sql):
        raise SystemExit('loki_supa solo lee: la consulta tiene que empezar con SELECT o WITH')
    import time
    for i in range(4):
        try:
            return _espejo().supa(sql, solo_lectura=True)
        except RuntimeError as e:
            if i == 3 or not re.search(r'Supabase (502|503|504|429)', str(e)):
                raise
            time.sleep(1.5 * (i + 1))


TIPOS_BIT = ('decision', 'hecho', 'pendiente', 'error', 'aprendizaje', 'carga', 'cierre')


def anotar(tipo, tema, texto, cuit=None, cuenta=None, fuente=None, cierra=None, origen='chat'):
    """Única escritura de loki_supa: una fila en operacion.bitacora (+ cierre de un pendiente) con SET LOCAL ROLE loki."""
    import datetime
    E = _espejo()
    if tipo not in TIPOS_BIT:
        raise SystemExit('tipo: ' + ' | '.join(TIPOS_BIT))
    if not str(tema or '').strip() or not str(texto or '').strip():
        raise SystemExit('tema y texto son obligatorios')
    if cuit:
        d = re.sub(r'\D', '', cuit)
        if len(d) != 11:
            raise SystemExit(f'CUIT mal formado: {cuit} (D03)')
        cuit = f'{d[:2]}-{d[2:10]}-{d[10]}'
    if cierra:
        x = leer(f'SELECT estado FROM operacion.bitacora WHERE id={int(cierra)}')
        if not x or x[0]['estado'] != 'abierto':
            raise SystemExit(f'#{cierra} no existe o no está abierto')
    ahora = datetime.datetime.now(datetime.timezone.utc)
    sello = ahora.strftime('%Y-%m-%dT%H:%M:%SZ')
    fecha = (ahora - datetime.timedelta(hours=3)).strftime('%Y-%m-%d')
    v = lambda s: 'NULL' if s in (None, '') else E.lit(str(s))
    estado = 'abierto' if tipo == 'pendiente' else 'info'
    sql = ('BEGIN; SET LOCAL ROLE loki; LOCK TABLE operacion.bitacora IN SHARE ROW EXCLUSIVE MODE; '
           + (f"UPDATE operacion.bitacora SET estado='cerrado' WHERE id={int(cierra)}; " if cierra else '')
           + 'INSERT INTO operacion.bitacora (id, fecha, chat, tipo, cuit, cuenta, tema, texto, fuente, estado, cierra, creado, origen) '
           f"SELECT coalesce(max(id),0)+1, '{fecha}', NULL, {v(tipo)}, {v(cuit)}, {v(cuenta)}, {v(tema.strip())}, {v(texto.strip())}, "
           f"{v(fuente)}, '{estado}', {int(cierra) if cierra else 'NULL'}, '{sello}', {v(origen)} FROM operacion.bitacora; "
           "INSERT INTO control.registro (cuando, agente, tabla, operacion, fila_id, motor, version, filas, detalle) "
           f"SELECT now(), 'loki', 'operacion.bitacora', 'insert', max(id)::text, 'loki_supa', '{VERSION}', 1, "
           "'{\"via\": \"SET LOCAL ROLE loki\"}'::jsonb FROM operacion.bitacora; COMMIT;")
    E.supa(sql, solo_lectura=False)
    r = leer(f"SELECT id, tipo, tema FROM operacion.bitacora WHERE creado='{sello}' AND tema={E.lit(tema.strip())} ORDER BY id DESC LIMIT 1")
    if not r:
        raise SystemExit('FALLA: no se releyó la anotación')
    print(f"anotado #{r[0]['id']} · {r[0]['tipo']} · {r[0]['tema']}" + (f' · cierra #{cierra}' if cierra else ''))
    return r[0]['id']


def bitacora(abiertos=False, buscar=None, n=15):
    w = []
    if abiertos:
        w.append("estado='abierto'")
    if buscar:
        b = buscar.replace("'", "''")
        w.append(f"(tema ILIKE '%{b}%' OR texto ILIKE '%{b}%' OR coalesce(cuenta,'') ILIKE '%{b}%')")
    for r in leer('SELECT id, fecha, tipo, estado, tema, texto FROM operacion.bitacora'
                  + (' WHERE ' + ' AND '.join(w) if w else '') + f' ORDER BY id DESC LIMIT {int(n)}'):
        print(f"#{r['id']} {dd(r['fecha'])} {r['tipo']}{' [abierto]' if r['estado'] == 'abierto' else ''} · {r['tema']}: {r['texto']}")


def buzon(todo=False):
    """Mensajes para Loki en control.mensaje (buzón en Supabase desde 30/11, nota bp del PM)."""
    w = "para ILIKE 'loki%'" + ('' if todo else " AND estado='abierta'")
    rs = leer(f'SELECT drive_id, fecha, de, letra, estado, titulo, nota FROM control.mensaje WHERE {w} ORDER BY coalesce(creado, cargado) DESC LIMIT 20')
    print(f'BUZÓN Loki · {len(rs)} ' + ('mensajes' if todo else 'abiertos'))
    for r in rs:
        print(f"· {r['letra']} {dd(r['fecha'])} de {r['de']} [{r['estado']}] {r['titulo']}  (id {r['drive_id']})")
        if r['nota']:
            print('   ' + r['nota'].replace('\n', '\n   '))


VISTO = os.path.join(AQUI, 'buzon_visto.json')
OTRA_CUENTA = ('c:\\horizondb', 'c:\\horizon\\motores-horizon')


def buzon_nuevos(hook=False):
    """0.4 (01/12, Nicolás: hook en cada mensaje): muestra solo los mensajes abiertos para Loki que esta PC no mostró
    todavía (ids vistos en buzon_visto.json). Con --hook lee el JSON del hook por stdin, no corre en carpetas de la otra
    cuenta y nunca falla: si Supabase no responde, calla."""
    import json, sys
    try:
        if hook:
            try:
                cwd = (json.load(sys.stdin).get('cwd') or '').lower()
            except Exception:
                cwd = ''
            if cwd.startswith(OTRA_CUENTA):
                return
        visto = set(json.load(open(VISTO, encoding='utf-8'))) if os.path.exists(VISTO) else set()
        rs = leer("SELECT drive_id, fecha, de, letra, titulo, nota FROM control.mensaje WHERE para ILIKE 'loki%' "
                  "AND estado='abierta' ORDER BY coalesce(creado, cargado) LIMIT 20")
        nuevos = [r for r in rs if r['drive_id'] not in visto]
        if not nuevos:
            return
        print(f'BUZÓN · {len(nuevos)} mensaje(s) nuevo(s) para Loki (avisale a Nicolás en esta respuesta):')
        for r in nuevos:
            print(f"· {r['letra']} {dd(r['fecha'])} de {r['de']} · {r['titulo']}  (id {r['drive_id']})")
            if r['nota']:
                print('   ' + r['nota'][:1500].replace('\n', '\n   ') + (' […]' if len(r['nota']) > 1500 else ''))
        visto |= {r['drive_id'] for r in nuevos}
        json.dump(sorted(visto), open(VISTO, 'w', encoding='utf-8'))
    except Exception as e:
        if not hook:
            raise
        print(f'(buzón: no pude leer Supabase: {str(e)[:120]})')


REPO = r'C:\Horizon\Horizon-Motores'


def arranque_hook():
    """0.5 (01/12, Nicolás «La 2»: arranque solo con hook SessionStart). Lee el JSON del hook por stdin; no corre en
    carpetas de la otra cuenta; nunca falla. Pone al día el repo (pull --ff-only si la rama tiene upstream; si no, fetch),
    muestra los mensajes abiertos para Loki en una línea cada uno y pide lanzar el escucha en vivo (el escucha tiene que
    lanzarlo el chat en segundo plano: así su aviso lo despierta)."""
    import json, subprocess, sys
    try:
        cwd = (json.load(sys.stdin).get('cwd') or '').lower()
    except Exception:
        cwd = ''
    if cwd.startswith(OTRA_CUENTA):
        return
    lineas = ['ARRANQUE LOKI (hook SessionStart)']
    try:
        g = lambda *a: subprocess.run(['git', '-C', REPO, *a], capture_output=True, text=True, timeout=20)
        rama = g('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
        if g('rev-parse', '--abbrev-ref', '@{u}').returncode == 0:
            r = g('pull', '--ff-only', '--quiet')
            lineas.append(f'repo: {rama} · ' + ('al día' if r.returncode == 0 else 'pull FALLA: ' + (r.stderr.strip()[:150] or '?')))
        else:
            r = g('fetch', '--quiet', 'origin')
            lineas.append(f'repo: {rama} (sin upstream, solo fetch ' + ('OK' if r.returncode == 0 else 'FALLA') + ')')
        sucios = g('status', '--porcelain').stdout.strip().splitlines()
        if sucios:
            lineas.append(f'repo: {len(sucios)} archivo(s) sin commit')
    except Exception as e:
        lineas.append(f'repo: no pude actualizar ({str(e)[:100]})')
    try:
        rs = leer("SELECT letra, de, titulo FROM control.mensaje WHERE para ILIKE 'loki%' AND estado='abierta' "
                  "ORDER BY coalesce(creado, cargado) DESC LIMIT 10")
        lineas.append(f'buzón: {len(rs)} abierto(s)' + ('' if rs else ''))
        lineas += [f"  · {r['letra']} de {r['de']} · {(r['titulo'] or '')[:110]}" for r in rs]
    except Exception as e:
        lineas.append(f'buzón: no pude leer Supabase ({str(e)[:100]})')
    lineas.append('ACCIÓN: lanzá en segundo plano `node %USERPROFILE%\\.loki\\escuchar_buzon.mjs --para loki` '
                  '(run_in_background) y relanzalo después de cada aviso.')
    print('\n'.join(lineas))


def mensaje(para, letra, titulo, texto, responde=None):
    """Escribe un mensaje en control.mensaje como rol loki; con --responde marca esos ids como respondidos."""
    import datetime
    E = _espejo()
    ahora = datetime.datetime.now(datetime.timezone.utc)
    fecha = (ahora - datetime.timedelta(hours=3)).strftime('%Y-%m-%d')
    # 0.6.1 (01/12): letra vacía = la pone el trigger mensaje_letra del PM (siguiente libre, y la agrega al drive_id);
    # por eso el id definitivo se relee de la base y recién con ese se marcan las respondidas.
    letra = (letra or '').strip()
    mid = f'sb-loki-{fecha}' + (f'-{letra}' if letra else '')
    sello = ahora.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
    E.supa('BEGIN; SET LOCAL ROLE loki; '
           'INSERT INTO control.mensaje (drive_id, fecha, de, para, letra, titulo, estado, nota, creado, agente) '
           f"VALUES ({E.lit(mid)}, '{fecha}', 'Loki', {E.lit(para)}, {E.lit(letra)}, {E.lit(titulo)}, 'abierta', {E.lit(texto)}, "
           f"'{sello}'::timestamptz, 'loki'); COMMIT;", solo_lectura=False)
    r = leer(f"SELECT drive_id, letra, para, estado FROM control.mensaje WHERE agente='loki' AND creado='{sello}'::timestamptz "
             f"AND titulo LIKE {E.lit('%' + titulo[:40] + '%')} ORDER BY creado DESC LIMIT 1")
    if not r:
        raise SystemExit('FALLA: no se releyó el mensaje')
    mid = r[0]['drive_id']
    ids = [x.strip() for x in (responde or '').split(',') if x.strip()]
    if ids:
        E.supa('BEGIN; SET LOCAL ROLE loki; ' + ''.join(
            f"UPDATE control.mensaje SET estado='respondida', nota=coalesce(nota || E'\\n', '') || {E.lit('respondida con ' + mid)} "
            f"WHERE drive_id={E.lit(rid)}; " for rid in ids) + 'COMMIT;', solo_lectura=False)
    print(f"mensaje {mid} (letra {r[0]['letra']}) para {r[0]['para']} [{r[0]['estado']}]")


METRICAS = ('cot_inicio', 'cot_entrega', 'error_auditor', 'error_nicolas', 'venta_fuera_radar', 'gasto_sesion', 'calibracion')


def medir(metrica, ref=None, valor=None, unidad=None, control=None, detalle=None, fuente=None, fase='F0'):
    """Plan de mejora: una fila en operacion.medicion como rol loki (fase 0 = línea base 30/11-14/12/2026)."""
    E = _espejo()
    if metrica not in METRICAS:
        raise SystemExit('métrica: ' + ' | '.join(METRICAS))
    if metrica in ('cot_inicio', 'cot_entrega') and not ref:
        raise SystemExit('cot_inicio/cot_entrega llevan --ref NM (o cliente si todavía no tiene NM)')
    v = lambda s: 'NULL' if s in (None, '') else E.lit(str(s))
    num = 'NULL' if valor in (None, '') else str(float(str(valor).replace(',', '.')))
    E.supa('BEGIN; SET LOCAL ROLE loki; INSERT INTO operacion.medicion (fase, metrica, valor, unidad, ref, control, detalle, fuente, agente) '
           f"VALUES ({v(fase)}, {v(metrica)}, {num}, {v(unidad)}, {v(ref)}, {v(control)}, {v(detalle)}, {v(fuente)}, 'loki'); COMMIT;",
           solo_lectura=False)
    r = leer("SELECT id, metrica, ref, valor FROM operacion.medicion WHERE agente='loki' ORDER BY id DESC LIMIT 1")[0]
    print(f"medido #{r['id']} · {r['metrica']}" + (f" · {r['ref']}" if r['ref'] else '') + (f" · {r['valor']}" if r['valor'] is not None else ''))


ESTADO_GASTO = os.path.join(AQUI, 'gasto_sesiones.json')


def gasto_transcript(ruta):
    """Del transcript de Claude Code: llamadas a herramientas, turnos, contexto máximo y tokens procesados (sin repetir mensajes)."""
    vistos, llamadas, turnos, ctx_max, proc, modelo = set(), 0, 0, 0, 0, ''
    with open(ruta, encoding='utf-8', errors='replace') as f:
        for linea in f:
            try:
                j = json.loads(linea)
            except ValueError:
                continue
            if j.get('type') == 'user' and isinstance((j.get('message') or {}).get('content'), str):
                turnos += 1
            m = j.get('message') or {}
            if j.get('type') != 'assistant' or not isinstance(m, dict):
                continue
            for b in m.get('content') or []:
                if isinstance(b, dict) and b.get('type') == 'tool_use' and b.get('id') not in vistos:
                    vistos.add(b.get('id'))
                    llamadas += 1
            mid = m.get('id')
            if mid and ('u', mid) not in vistos and m.get('usage'):
                vistos.add(('u', mid))
                u = m['usage']
                ctx = sum(int(u.get(k) or 0) for k in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))
                ctx_max, proc = max(ctx_max, ctx), proc + ctx + int(u.get('output_tokens') or 0)
                modelo = m.get('model') or modelo
    return {'llamadas': llamadas, 'turnos': turnos, 'ctx_max': ctx_max, 'procesado': proc, 'modelo': modelo}


def gasto_hook():
    """0.6 (01/12, Nicolás «dale 1»): lo corre el hook Stop al final de cada respuesta. Guarda el gasto de la sesión en
    operacion.medicion (gasto_sesion, ref = sesión): una fila por sesión que se actualiza. Escribe solo si sumó ≥10 llamadas
    o pasaron 30 min desde la última vez. Nunca falla (es un hook) y no corre en las carpetas de la otra cuenta."""
    import time
    try:
        d = json.loads(sys.stdin.read() or '{}')
        cwd = (d.get('cwd') or os.getcwd()).lower()
        if cwd.startswith(OTRA_CUENTA) or not d.get('transcript_path') or not d.get('session_id'):
            return
        g = gasto_transcript(d['transcript_path'])
        ref = 'sesion-' + d['session_id'][:8]
        try:
            est = json.load(open(ESTADO_GASTO, encoding='utf-8'))
        except (OSError, ValueError):
            est = {}
        ant = est.get(ref) or {}
        if g['llamadas'] - ant.get('llamadas', -99) < 10 and time.time() - ant.get('t', 0) < 1800:
            return
        E = _espejo()
        det = (f"{g['llamadas']} llamadas · {g['turnos']} mensajes de Nicolás · contexto máx {g['ctx_max'] // 1000} mil · "
               f"procesado {g['procesado'] / 1e6:.1f} M tokens · {g['modelo']} · {os.path.basename(cwd)}")
        E.supa('BEGIN; SET LOCAL ROLE loki; '
               f"WITH u AS (UPDATE operacion.medicion SET valor={g['llamadas']}, detalle={E.lit(det)}, cuando=now() "
               f"WHERE metrica='gasto_sesion' AND ref={E.lit(ref)} RETURNING 1) "
               "INSERT INTO operacion.medicion (fase, metrica, valor, unidad, ref, detalle, fuente, agente) "
               f"SELECT 'F0', 'gasto_sesion', {g['llamadas']}, 'llamadas', {E.lit(ref)}, {E.lit(det)}, 'hook Stop', 'loki' "
               "WHERE NOT EXISTS (SELECT 1 FROM u); COMMIT;", solo_lectura=False)
        est[ref] = {'llamadas': g['llamadas'], 't': time.time()}
        json.dump(est, open(ESTADO_GASTO, 'w', encoding='utf-8'))
    except Exception:
        pass


def columnas(objetos):
    """0.6 (01/12, Nicolás «dale 2»): columnas reales antes de escribir un SELECT (nada de adivinar nombres).
    Acepta esquema.tabla (una tabla) o esquema (todas sus tablas y vistas, una línea cada una)."""
    for o in objetos:
        esq, _, tab = o.partition('.')
        w = f"table_schema={_espejo().lit(esq)}" + (f" AND table_name={_espejo().lit(tab)}" if tab else '')
        rs = leer('SELECT table_schema||\'.\'||table_name t, string_agg(column_name||\' \'||'
                  "CASE data_type WHEN 'text' THEN 'txt' WHEN 'numeric' THEN 'num' WHEN 'integer' THEN 'int' WHEN 'bigint' THEN 'int' "
                  "WHEN 'jsonb' THEN 'json' WHEN 'date' THEN 'fecha' WHEN 'boolean' THEN 'bool' "
                  "WHEN 'timestamp with time zone' THEN 'ts' ELSE data_type END, ', ' ORDER BY ordinal_position) c "
                  f'FROM information_schema.columns WHERE {w} GROUP BY 1 ORDER BY 1')
        if not rs:
            print(f'{o}: no existe (o el rol de lectura no la ve)')
        for r in rs:
            print(f"{r['t']}: {r['c']}")


def medicion():
    rs = leer('SELECT * FROM operacion.medicion_resumen ORDER BY fase, metrica')
    print('MEDICIÓN · plan de mejora (F0 = línea base 30/11-14/12)')
    for r in rs:
        print(f"  {r['fase']} · {r['metrica']}: n={r['n']} · promedio {r['promedio']} · mediana {r['mediana']}")
    if not rs:
        print('  sin datos todavía')


def cotizaciones_pm(desde=None):
    """Cotizaciones que arma el PM (pm.documento, cotizacionesPM) cruzadas con el CRM (comercial.cotizacion)."""
    w = f" AND d.data->>'fecha' >= '{desde}'" if desde and re.match(r'^\d{4}-\d{2}-\d{2}$', desde) else ''
    rs = leer("SELECT d.id, d.data->>'numero' nm, d.data->>'fecha' fecha, d.data->>'estado' pm, d.data->'cliente'->>'nombre' cliente, "
              "d.data->'totales'->>'total' total, d.data->>'moneda' moneda, c.estado crm "
              "FROM pm.documento d LEFT JOIN comercial.cotizacion c ON c.numero = d.data->>'numero' "
              f"WHERE d.coleccion='cotizacionesPM'{w} ORDER BY d.data->>'fecha' DESC, d.id DESC")
    nume = leer('SELECT proximo_libre FROM control.numeracion WHERE serie=\'NM\'')
    usados = [int(m.group(1)) for r in rs for m in [re.match(r'NM(\d+)$', r['nm'] or '')] if m]
    print(f'COTIZACIONES DEL PM · {len(rs)}' + (f' desde {dd(desde)}' if w else ''))
    for r in rs:
        crm = 'FALTA EN CRM' if r['crm'] is None and (r['nm'] or '').startswith('NM') else (
              f"CRM {r['crm']}" if r['crm'] and (r['pm'] or '').lower() != r['crm'].lower() else ('igual' if r['crm'] else 'sin NM'))
        print(f"  {r['nm']} {dd(r['fecha'])} {r['cliente']} · {r['moneda'] or ''} {r['total'] or ''} · PM {r['pm']} · {crm}")
    if nume and usados and max(usados) >= nume[0]['proximo_libre']:
        print(f"  AVISO numeración: el PM ya usó NM{max(usados)} y control.numeracion dice próximo NM{nume[0]['proximo_libre']}: el próximo libre es NM{max(usados) + 1}")


def dd(f):
    f = str(f or '')[:10]
    return f'{f[8:10]}/{f[5:7]}' if len(f) == 10 else f


def armar_apertura(a):
    out = [f"LOKI · Supabase · datos al {dd(a.get('hoy'))} · Próximo NM: {a.get('proximo_nm')}"]
    out.append('CONTROLES ' + ' · '.join(a.get('controles') or []))
    for k, t in (('vencidas', 'VENCIDAS'), ('vencidas_con_revision', 'Vencidas con revisión agendada'),
                 ('vencen_7d', 'VENCEN EN 7 DÍAS'), ('revisar', 'REVISAR HOY')):
        if a.get(k):
            out.append(f'{t} ({len(a[k])}): ' + ' · '.join(a[k][:8]))
    g = a.get('ganadas_sin_entregar') or {}
    if g.get('n'):
        out.append(f"GANADAS SIN ENTREGAR ({g['n']}):")
        out += ['  ' + x for x in g.get('top') or []]
    p = a.get('portada') or {}
    if p.get('top'):
        out.append('PORTADA' + (' (no es de hoy)' if p.get('vieja') else '') + ': ' + ' · '.join(p['top']))
    s = a.get('seguimientos') or {}
    if s:
        out.append(f"SEGUIMIENTOS de la semana ({s.get('semana', 0)}) · {s.get('atrasados', 0)} atrasados aparte: " + ' · '.join(s.get('top') or []))
    c = a.get('continuidad') or {}
    if c:
        out.append(f"CONTINUIDAD {dd(c.get('fecha'))} · bitácora abierta {c.get('bitacora_abierta')}")
    return '\n'.join(out)


def saludo(hora=None):
    """Nicolás 28/11: el arranque abre con buenos días / buenas tardes / buenas noches según la hora de Argentina."""
    if hora is None:
        from datetime import datetime, timedelta, timezone
        hora = datetime.now(timezone(timedelta(hours=-3))).hour
    if 6 <= hora < 13:
        return 'Buenos días, Nicolás | Mila..Po..Loki'
    if 13 <= hora < 20:
        return 'Buenas tardes, Nicolás | Mila..Po..Loki'
    return 'Buenas noches, Nicolás | Mila..Po..Loki'


def apertura():
    r = leer('SELECT apertura FROM apertura.hoy')
    print(saludo())
    print(armar_apertura(r[0]['apertura']) if r else 'FALLA: apertura.hoy vacía')
    chequeo_crm()


def chequeo_crm():
    """Nicolás 07/12 «Hacelo»: el arranque dice si hace falta exportar el CRM (crm_desde_datacenter 0.4 hace-falta)."""
    ruta = os.path.join(os.environ.get('LOKI_REPO', r'C:\Horizon\Horizon-Motores'), 'loki', 'crm_desde_datacenter.py')
    try:
        sp = importlib.util.spec_from_file_location('crm_desde_datacenter', ruta)
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        m.hace_falta(lambda sql: _espejo().supa(sql, solo_lectura=True))
    except Exception as e:
        print(f'CRM ← datacenter: no pude chequear ({e}) → exportar el CRM completo')


def fuentes():
    for x in leer("SELECT tabla, estado, dueno, actualizado::date FROM control.mapa ORDER BY esquema, tabla"):
        print(f"  {x['tabla']:18} {x['estado']:12} dueño {x['dueno']:5} {x['actualizado']}")
    for x in leer('SELECT * FROM apertura.fuentes'):
        print('  ' + ' · '.join(f'{k} {v}' for k, v in x.items()))


def resolver(c):
    """0.7 (09/12): texto o CUIT → CUITs de la cuenta. Busca en todos los nombres que tiene el datacenter (cuenta, razón,
    alias, CUIT adicional, CRM, Finnegans/recompra, contactar). Antes «MEGA RED» no encontraba «Mega Comunicaciones»."""
    d = re.sub(r'\D', '', c)
    if len(d) == 11:
        r = leer(f"SELECT coalesce((SELECT clave FROM clientes.cuit WHERE cuit11='{d}' AND tipo='adicional' LIMIT 1), '{d}') p")
        return sorted({d, r[0]['p']})
    p = _espejo().lit('%' + re.sub(r'\s+', '%', c.strip()) + '%')
    r = leer(f"""SELECT DISTINCT coalesce(a.clave, x.c) c FROM (
        SELECT cuit11 c FROM clientes.cuenta WHERE empresa ILIKE {p} OR razon ILIKE {p}
        UNION SELECT cuit11 FROM clientes.alias WHERE alias ILIKE {p}
        UNION SELECT cuit11 FROM clientes.cuit WHERE razon ILIKE {p}
        UNION SELECT cuit11 FROM comercial.oportunidad WHERE empresa ILIKE {p} AND coalesce(archivada,0)=0
        UNION SELECT cuit11 FROM motores.recompra_cliente WHERE cliente ILIKE {p}
        UNION SELECT cuit11 FROM motores.contactar WHERE empresa ILIKE {p}) x
        LEFT JOIN clientes.cuit a ON a.cuit11=x.c AND a.tipo='adicional' WHERE x.c IS NOT NULL LIMIT 8""")
    return sorted({x['c'] for x in r})


def contacto(c):
    """0.7 (09/12): personas y celulares de una cuenta en una consulta (clientes.v_contacto: CRM + eventos, sin repetidos)."""
    cs = resolver(c)
    if not cs:
        print(f'«{c}»: no está en el datacenter (ni cuenta, ni alias, ni CRM, ni ventas)'); return
    lst = ', '.join(f"'{x}'" for x in cs)
    adic = leer(f"SELECT cuit11, clave FROM clientes.cuit WHERE tipo='adicional' AND clave IN ({lst})")
    todos = ', '.join(f"'{x}'" for x in set(cs) | {a['cuit11'] for a in adic})
    rs = leer(f"""SELECT v.cuit11, v.cuenta, v.nombre, v.cargo, v.tel, v.tel_original, v.mail, v.fuentes, v.principal
        FROM clientes.v_contacto v WHERE v.cuit11 IN ({todos}) OR v.crm_id IN (SELECT id FROM comercial.oportunidad WHERE cuit11 IN ({todos}))
        ORDER BY v.cuit11, v.principal DESC, (v.cargo IS NULL), (v.tel IS NULL), v.nombre""")
    cab = leer(f"SELECT DISTINCT ON (c) c, e FROM (SELECT cuit11 c, empresa e, 1 o FROM clientes.cuenta WHERE cuit11 IN ({lst}) "
               f"UNION ALL SELECT cuit11, empresa, 2 FROM comercial.oportunidad WHERE cuit11 IN ({lst})) x ORDER BY c, o")
    print('CUENTA ' + (' · '.join(f"{k['e']} ({k['c']})" for k in cab) or lst.replace("'", '')))
    for a in adic:
        print(f"  también factura como CUIT {a['cuit11']}")
    if not rs:
        print('  sin contactos cargados (ni CRM ni eventos)')
    for x in rs:
        tel = x['tel'] or (f"{x['tel_original']} (no es celular válido)" if x['tel_original'] else 'sin celular')
        print(f"  {'★ ' if x['principal'] else '  '}{x['nombre']} · {x['cargo'] or 's/cargo'} · {tel} · {x['mail'] or 'sin mail'} · {x['fuentes']}"[:220])


SQL_CONTACTAR = """WITH c AS (SELECT * FROM motores.contactar WHERE calculado=(SELECT max(calculado) FROM motores.contactar)),
r AS (SELECT cuit11, estado_global, proxima_global, foco_sku FROM motores.recompra_cliente WHERE coalesce(excluida,0)=0),
pos AS (SELECT DISTINCT o.cuit11 FROM comercial.cotizacion q JOIN comercial.oportunidad o ON o.id=q.oportunidad_id
        WHERE q.estado='aceptada' AND q.fecha >= (current_date-30)::text),
u AS (SELECT c.cuit11, c.empresa, c.orden, c.prob_30d, c.usd_24m, c.ultima_compra FROM c
      UNION SELECT r.cuit11, rc.cliente, 9000, NULL, NULL, rc.ultima FROM r JOIN motores.recompra_cliente rc USING (cuit11)
      WHERE r.estado_global IN ('toca','atrasado') AND r.cuit11 NOT IN (SELECT cuit11 FROM c WHERE cuit11 IS NOT NULL)),
k AS (SELECT DISTINCT ON (cuit11) cuit11, nombre, cargo, tel, fuentes FROM clientes.v_contacto WHERE tel IS NOT NULL
      ORDER BY cuit11, principal DESC, (cargo IS NULL), (fuentes NOT ILIKE '%ficha%'))
SELECT u.empresa, u.orden, round(u.prob_30d*100) p30, round(u.usd_24m) usd24, u.ultima_compra, r.estado_global, r.proxima_global,
       r.foco_sku, k.nombre, k.cargo, k.tel, k.fuentes, (u.cuit11 IN (SELECT cuit11 FROM pos)) posventa
FROM u LEFT JOIN r USING (cuit11) LEFT JOIN k USING (cuit11)"""


def contactar(n=25):
    """0.7 (09/12): a quién contactar por compra y recompra, con el contacto ya puesto, en una consulta.
    Orden: 1) le toca/atrasado en recompra, 2) P30 ≥ 5 %, 3) mucha plata en 24 meses; fuera los que están en posventa."""
    rs = [x for x in leer(SQL_CONTACTAR) if not x['posventa']]
    def grupo(x):
        if x['estado_global'] in ('toca', 'atrasado'):
            return 1
        return 2 if float(x['p30'] or 0) >= 5 else 3
    rs.sort(key=lambda x: (grupo(x), -float(x['usd24'] or 0) if grupo(x) == 3 else (x['proxima_global'] or '9') if grupo(x) == 1 else -float(x['p30'] or 0)))
    tit = {1: 'LE TOCA / ATRASADO EN RECOMPRA', 2: 'PROBABLES EN 30 DÍAS', 3: 'REACTIVAR (plata en 24 meses)'}
    vis, sin = None, []
    for x in [x for x in rs if grupo(x) < 3 or float(x['usd24'] or 0) >= 5000][:n]:
        g = grupo(x)
        if g != vis:
            print(tit[g]); vis = g
        if not x['tel']:
            sin.append(x['empresa']); continue
        dato = (f"{x['estado_global']} {dd(x['proxima_global'])}" if g == 1 else f"P30 {x['p30']} %" if g == 2 else f"USD {x['usd24']}")
        u = x['ultima_compra'] or ''
        ult = dd(u) + ('/' + u[2:4] if u[:4] and u[:4] != str(__import__('datetime').date.today().year) else '')
        print(f"  {x['empresa'][:38]:38} · {dato} · últ {ult} · {x['nombre']} ({x['cargo'] or '-'}) {x['tel']}"[:200])
    if sin:
        print(f"SIN CONTACTO ({len(sin)}): " + ' · '.join(s[:30] for s in sin))


def cliente(c):
    d = re.sub(r'\D', '', c)
    cs = resolver(c)
    if len(d) == 11 or cs:
        lst = ', '.join(f"'{x}'" for x in cs or [d])
        filtro = f"cuit11 IN ({lst})"
    else:
        filtro = f"empresa ILIKE {_espejo().lit('%' + c + '%')}"
    # Decisiones primero (07/12: Lazzatti y Sampacho estaban marcadas «no son clientes» en la bitácora #198
    # con la columna cuit vacía, y `cliente` no las mostraba). Se busca el CUIT en el texto en sus dos formas.
    cue = leer(f'SELECT cuit11, empresa, estado, trabajar, motivo FROM clientes.cuenta WHERE {filtro} LIMIT 5')
    for k in cue:
        print(f"CUENTA {k['empresa']} · {k['cuit11'] or 'sin CUIT'} · {k['estado']} · trabajar={k['trabajar']} · {k['motivo'] or ''}"[:220])
    cuits11 = {k['cuit11'] for k in cue if k['cuit11']} | ({d} if len(d) == 11 else set())
    pats = [x for q in cuits11 for x in (q, f'{q[:2]}-{q[2:10]}-{q[10]}')]
    genericas = {'coop', 'cooperativa', 'servicios', 'publicos', 'públicos', 'electricidad', 'limitada', 'ltda', 'telecomunicaciones',
                 'comunicaciones', 'internet', 'cable', 'video', 'televisora', 'color', 'sociedad', 'anonima', 'grupo'}
    for k in cue:  # además el nombre: la palabra más distintiva de la razón social (Playcom, Lazzatti, Sampacho)
        pal = [w for w in re.findall(r'[A-Za-zÁÉÍÓÚÑáéíóúñ]{5,}', k['empresa'] or '') if w.lower() not in genericas]
        if pal:
            pats.append(max(pal, key=len) if len(pal) > 1 and k['cuit11'] and k['cuit11'][:2] in ('30', '33') else pal[-1])
    if not cuits11 and len(c.strip()) >= 4:
        pats = [c.strip()]
    if pats:
        cond = ' OR '.join(f"texto ILIKE {_espejo().lit('%' + p + '%')} OR cuit ILIKE {_espejo().lit('%' + p + '%')}" for p in pats)
        bit = leer(f'SELECT id, fecha, tipo, estado, tema FROM operacion.bitacora WHERE {cond} ORDER BY id DESC LIMIT 8')
        print(f'BITÁCORA ({len(bit)})')
        for b in bit:
            print(f"  #{b['id']} {dd(b['fecha'])} {b['tipo']} {b['estado']} · {b['tema']}"[:200])
    ops = leer(f'SELECT id, empresa, cuit, etapa, monto, proxima_fecha, proxima_accion FROM comercial.oportunidad WHERE {filtro} LIMIT 5')
    print(f'OPORTUNIDADES ({len(ops)})')
    for o in ops:
        print(f"  {o['empresa']} · {o['cuit'] or 'sin CUIT'} · {o['etapa']} · USD {o['monto'] or 0} · próxima {dd(o['proxima_fecha'])} {o['proxima_accion'] or ''}"[:200])
    ids = ', '.join("'" + o['id'] + "'" for o in ops) or "''"
    for x in leer(f'SELECT numero, estado, fecha, vence, total, despacho, entrega FROM comercial.cotizacion WHERE oportunidad_id IN ({ids}) ORDER BY fecha DESC LIMIT 10'):
        print(f"  COT {x['numero']} · {x['estado']} · {dd(x['fecha'])} · vence {dd(x['vence'])} · USD {x['total']} · despacho {x['despacho'] or '—'} · entrega {x['entrega'] or '—'}"[:200])
    c11 = {re.sub(r'\D', '', o['cuit']) for o in ops if o['cuit']} | set(cs)
    if c11:
        lc = ', '.join("'" + x + "'" for x in c11)
        for x in leer(f'SELECT cliente, estado_global, foco_sku, ultima, proxima_global FROM motores.recompra_cliente WHERE cuit11 IN ({lc})'):
            print(f"  RECOMPRA {x['estado_global']} · foco {x['foco_sku']} · última {dd(x['ultima'])} · próxima {dd(x['proxima_global'])}")
    if cs:
        k = leer(f"SELECT count(*) n, count(tel) t FROM clientes.v_contacto WHERE {filtro}")[0]
        print(f"CONTACTOS {k['n']} ({k['t']} con celular) → loki_supa.py contacto {cs[0]}")


SQL_ALDIA = """SELECT json_build_object(
 'apertura', (SELECT apertura FROM apertura.hoy),
 'continuidad', (SELECT importante FROM operacion.continuidad WHERE id='actual'),
 'bitacora', (SELECT json_agg(x ORDER BY x.id DESC) FROM (SELECT id, fecha, tipo, tema FROM operacion.bitacora ORDER BY id DESC LIMIT 12) x),
 'abiertas', (SELECT json_agg(x ORDER BY x.id DESC) FROM (SELECT id, fecha, tema FROM operacion.bitacora b WHERE tipo='pendiente'
     AND NOT EXISTS (SELECT 1 FROM operacion.bitacora c WHERE c.cierra=b.id) ORDER BY id DESC LIMIT 15) x),
 'mapa_no_ok', (SELECT json_agg(tabla||' '||estado) FROM control.mapa WHERE estado NOT IN ('controles','fuente')),
 'ultimas_cargas', (SELECT json_agg(x) FROM (SELECT cuando::timestamp(0) cuando, agente, tabla FROM control.registro ORDER BY id DESC LIMIT 5) x),
 'auditorias', (SELECT count(*)||' · última '||max(fecha)::text FROM control.auditoria)
) j"""


def aldia():
    """Ponerse al día en una sola consulta (Regla 0): apertura, continuidad, últimas entradas y pendientes abiertos."""
    import time
    t0 = time.time()
    j = leer(SQL_ALDIA)[0]['j']
    print(armar_apertura(j['apertura']) if j.get('apertura') else 'apertura.hoy vacía')
    print('CONTINUIDAD: ' + ' '.join(str(j.get('continuidad') or '').split())[:500])
    print('BITÁCORA (últimas): ' + ' · '.join(f"#{x['id']} {x['tipo']} {x['tema']}" for x in (j.get('bitacora') or [])[:8]))
    ab = j.get('abiertas') or []
    print(f'PENDIENTES ABIERTOS ({len(ab)}): ' + ' · '.join(f"#{x['id']} {x['tema']}" for x in ab[:10]))
    if j.get('mapa_no_ok'):
        print('MAPA: ' + ' · '.join(j['mapa_no_ok']))
    print('ÚLTIMAS CARGAS: ' + ' · '.join(f"{x['cuando'][5:16]} {x['agente'][:10]} {x['tabla']}" for x in (j.get('ultimas_cargas') or [])))
    print(f"AUDITORÍAS: {j.get('auditorias')} · ({time.time() - t0:.1f} s, una consulta a Supabase)")


def autotest():
    a = {'hoy': '2026-11-28', 'proximo_nm': 'NM63', 'controles': ['NM únicos: PASA'], 'vencidas': None,
         'vencen_7d': ['NM54 Net Acebal 01/12'], 'ganadas_sin_entregar': {'n': 1, 'top': ['NM52 Cablenet: falta confirmar entrega']},
         'portada': {'vieja': True, 'top': ['1. San Luis CTV']}, 'seguimientos': {'semana': 2, 'atrasados': 5, 'top': ['20/11 X']},
         'continuidad': {'fecha': '2026-11-27', 'bitacora_abierta': 13}}
    t = armar_apertura(a)
    casos = [('cabecera con fecha y NM', 'datos al 28/11 · Próximo NM: NM63' in t), ('vacío no se muestra', 'VENCIDAS' not in t),
             ('vencen 7 días', 'VENCEN EN 7 DÍAS (1)' in t), ('portada vieja avisada', '(no es de hoy)' in t),
             ('ganadas', 'GANADAS SIN ENTREGAR (1)' in t),
             ('saludo mañana', saludo(9) == 'Buenos días, Nicolás | Mila..Po..Loki'), ('saludo tarde', saludo(15) == 'Buenas tardes, Nicolás | Mila..Po..Loki'),
             ('saludo noche', saludo(23) == 'Buenas noches, Nicolás | Mila..Po..Loki' and saludo(3) == 'Buenas noches, Nicolás | Mila..Po..Loki')]
    try:
        leer('DELETE FROM x')
        casos.append(('rechaza escritura', False))
    except SystemExit:
        casos.append(('rechaza escritura', True))
    ok = sum(b for _, b in casos)
    for n, b in casos:
        print(('  OK    ' if b else '  FALLA ') + n)
    print(f'autotest loki_supa: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if a[:1] == ['aldia']:
        aldia()
    elif a[:1] == ['apertura']:
        apertura()
    elif a[:1] == ['fuentes']:
        fuentes()
    elif a[:1] == ['cliente'] and len(a) > 1:
        cliente(' '.join(a[1:]))
    elif a[:1] == ['contacto'] and len(a) > 1:
        contacto(' '.join(a[1:]))
    elif a[:1] == ['contactar']:
        contactar(int(a[a.index('-n') + 1]) if '-n' in a else 25)
    elif a[:1] == ['anotar'] and len(a) >= 4:
        op = {k: a[a.index(k) + 1] for k in ('--cuit', '--cuenta', '--fuente', '--cierra') if k in a}
        anotar(a[1], a[2], a[3], op.get('--cuit'), op.get('--cuenta'), op.get('--fuente'), op.get('--cierra'))
    elif a[:1] == ['medir'] and len(a) >= 2:
        op = {k[2:]: a[a.index(k) + 1] for k in ('--ref', '--valor', '--unidad', '--control', '--detalle', '--fuente', '--fase') if k in a}
        medir(a[1], **op)
    elif a[:1] == ['cotizaciones-pm']:
        cotizaciones_pm(a[a.index('--desde') + 1] if '--desde' in a else None)
    elif a[:1] == ['medicion']:
        medicion()
    elif a[:1] == ['gasto'] and '--hook' in a:
        gasto_hook()
    elif a[:1] == ['gasto'] and len(a) > 1:
        print(json.dumps(gasto_transcript(a[1]), ensure_ascii=False))
    elif a[:1] == ['columnas'] and len(a) > 1:
        columnas(a[1:])
    elif a[:1] == ['buzon']:
        if '--arranque' in a:
            arranque_hook()
        elif '--nuevos' in a:
            buzon_nuevos('--hook' in a)
        else:
            buzon('--todo' in a)
    elif a[:1] == ['mensaje'] and len(a) >= 5:
        mensaje(a[1], a[2], a[3], open(a[4], encoding='utf-8').read() if os.path.isfile(a[4]) else a[4],
                a[a.index('--responde') + 1] if '--responde' in a else None)
    elif a[:1] == ['bitacora']:
        bitacora('--abiertos' in a, a[a.index('--buscar') + 1] if '--buscar' in a else None,
                 a[a.index('-n') + 1] if '-n' in a else 15)
    elif a[:1] == ['sql'] and len(a) > 1:
        for r in leer(a[1]):
            print(json.dumps(r, ensure_ascii=False, default=str))
    else:
        print(__doc__)
