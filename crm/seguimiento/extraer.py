#!/usr/bin/env python3
"""extraer.py 1.0 · 01/12/2026 · Motor de Seguimiento del CRM 5SPm al repo (Nicolás 01/12: «pasá el motor de seguimiento al repo»).

El motor vivía solo dentro de la página del CRM (artifact 5SPm), sin versión ni repositorio (falla P1 del PM, nota dn).
Este script saca de la página, tal cual, los bloques <script> que arman el Seguimiento y los deja en crm/seguimiento/js/
con un MANIFIESTO.json (bloque, líneas, sha256). No cambia nada del CRM: solo lee el HTML.

Bloques que entran: los que definen o envuelven hzSegBuild / renderSeguimientoV2 o la rueda de la base (HZR_).

Uso (python -I):
  extraer.py extraer PAGINA.html [--version-crm VER]   → escribe js/*.js + MANIFIESTO.json
  extraer.py verificar PAGINA.html                      → PASA si la página trae el mismo código que el repo (sha por bloque)
  extraer.py --autotest
"""
import hashlib, json, os, re, sys

VERSION = 'extraer 1.0 · 2026-12-01'
MOTOR = 'seguimiento 1.1'  # 1.1 (01/12): la revisión del datacenter manda sobre la fecha de seguimiento propia
AQUI = os.path.dirname(os.path.abspath(__file__))
JS = os.path.join(AQUI, 'js')
MANI = os.path.join(AQUI, 'MANIFIESTO.json')
CLAVES = re.compile(r'\bhzSegBuild\b|\brenderSeguimientoV2\b|\bHZR_[A-Z]+\b')
DEFINE = re.compile(r'function\s+hzSegBuild\s*\(|function\s+renderSeguimientoV2\s*\(|hzSegBuild\s*=\s*f\b|renderSeguimientoV2\s*=\s*[a-z]\b|const\s+HZR_')
BLOQUE = re.compile(r'<script(?P<attrs>[^>]*)>(?P<code>.*?)</script>', re.S)


def sha(t):
    return hashlib.sha256(t.encode('utf-8')).hexdigest()


def bloques(html):
    """Bloques <script> ejecutables que definen o envuelven el Seguimiento, en orden de la página."""
    out, n = [], 0
    for m in BLOQUE.finditer(html):
        attrs, code = m.group('attrs'), m.group('code')
        if 'application/json' in attrs or not DEFINE.search(code):
            continue
        n += 1
        ident = (re.search(r'id="([^"]+)"', attrs) or [None, f'sin-id-{n}'])[1]
        desde = html.count('\n', 0, m.start('code')) + 1
        hasta = desde + code.count('\n')
        out.append({'orden': n, 'id': ident, 'lineas': [desde, hasta], 'code': code})
    return out


def nombre(b):
    return f"{b['orden']:02d}_{b['id']}.js"


def extraer(pagina, version_crm=None):
    html = open(pagina, encoding='utf-8').read()
    bs = bloques(html)
    if not bs:
        print('FALLA: la página no trae el motor de Seguimiento'); return 1
    os.makedirs(JS, exist_ok=True)
    for f in os.listdir(JS):
        if f.endswith('.js'):
            os.remove(os.path.join(JS, f))
    filas = []
    for b in bs:
        cab = (f"/* Motor de Seguimiento · bloque <script id=\"{b['id']}\"> del CRM 5SPm · líneas {b['lineas'][0]}-{b['lineas'][1]} "
               f"de la página{' versión ' + version_crm if version_crm else ''} · extraído tal cual por crm/seguimiento/extraer.py "
               f"(no editar acá: el que corre es el de la página) */\n")
        open(os.path.join(JS, nombre(b)), 'w', encoding='utf-8', newline='\n').write(cab + b['code'])
        filas.append({'archivo': 'js/' + nombre(b), 'bloque': b['id'], 'lineas_pagina': b['lineas'],
                      'sha256': sha(b['code']), 'caracteres': len(b['code']),
                      'funciones': sorted(set(re.findall(r'function\s+([A-Za-z_$][\w$]*)\s*\(', b['code'])))})
    mani = {'motor': 'Motor de Seguimiento (Horizon CRM 5SPm)', 'version': MOTOR,
            'que_hace': 'Arma la pestaña Seguimiento: vencidos y atrasados, hoy y próximos, postventa y base para trabajar; '
                        'rueda de la base con cupo diario y ciclo sin respuesta 3-5-10-15 días.',
            'origen': {'artifact': 'claude.ai/artifact/5SPm4UZTgiF5JXx7GKTybq', 'version_pagina': version_crm,
                       'sha256_pagina': sha(html)},
            'extraido_por': VERSION, 'bloques': filas,
            'sha256_motor': sha(''.join(b['code'] for b in bs))}
    json.dump(mani, open(MANI, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for f in filas:
        print(f"  {f['archivo']:40} líneas {f['lineas_pagina'][0]}-{f['lineas_pagina'][1]} · {f['caracteres']} car · sha {f['sha256'][:12]}")
    print(f"{MOTOR}: {len(filas)} bloques · huella del motor {mani['sha256_motor'][:12]}")
    return 0


def verificar(pagina):
    mani = json.load(open(MANI, encoding='utf-8'))
    bs = bloques(open(pagina, encoding='utf-8').read())
    ok = True
    for f, b in zip(mani['bloques'], bs):
        igual = f['bloque'] == b['id'] and f['sha256'] == sha(b['code'])
        repo = open(os.path.join(AQUI, f['archivo']), encoding='utf-8').read().split('\n', 1)[1]
        en_repo = sha(repo) == f['sha256']
        ok &= igual and en_repo
        print(f"  {f['bloque']:32} página {'=' if igual else '≠'} manifiesto · repo {'=' if en_repo else '≠'} manifiesto")
    if len(bs) != len(mani['bloques']):
        ok = False; print(f"  bloques: página {len(bs)} · manifiesto {len(mani['bloques'])}")
    print('verificar seguimiento:', 'PASA' if ok else 'FALLA (la página cambió: volver a extraer y subir la versión)')
    return 0 if ok else 1


def autotest():
    html = ('<script id="a">function hzSegBuild(){return 1}</script>\n<script id="x" type="application/json">{"hzSegBuild":1}</script>\n'
            '<script>var y=2</script>\n<script id="b">\nconst orig=hzSegBuild;const f=function(){};hzSegBuild=f;\n</script>\n'
            '<script id="c">const HZR_CUPO=5;</script><script id="d">hzSegBuild()</script>')
    bs = bloques(html)
    casos = [('toma el que define hzSegBuild', bs[0]['id'] == 'a'),
             ('saltea JSON', all(b['id'] != 'x' for b in bs)),
             ('saltea scripts sin el motor', all('var y' not in b['code'] for b in bs)),
             ('toma el envoltorio', any(b['id'] == 'b' for b in bs)),
             ('toma la rueda', any(b['id'] == 'c' for b in bs)),
             ('no toma el que solo lo llama', all(b['id'] != 'd' for b in bs)),
             ('líneas del bloque b', next(b for b in bs if b['id'] == 'b')['lineas'] == [4, 6]),
             ('orden de la página', [b['id'] for b in bs] == ['a', 'b', 'c'])]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest extraer: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if len(a) >= 2 and a[0] == 'extraer':
        sys.exit(extraer(a[1], a[a.index('--version-crm') + 1] if '--version-crm' in a else None))
    if len(a) >= 2 and a[0] == 'verificar':
        sys.exit(verificar(a[1]))
    print(__doc__); sys.exit(2)
