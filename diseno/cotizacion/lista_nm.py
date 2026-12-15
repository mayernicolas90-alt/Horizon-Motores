"""Lista de precios Horizon · base del PDF lista-de-precios-2026-12-15 (Nicolás 15/12/2026: «cuando te pida lista
de precio copia ese formato»; «hasta validez»), pulida con el motor gráfico de Horizon (Nicolás 15/12: «con nuestro motor
gráfico mejoralo manteniendo la base»): Poppins, panal de hexágonos, viñetas hexagonales y la franja de colores de fibra.

La base no cambia: HORIZON + dirección, raya azul, «Lista de Precios» + fecha, tabla Producto | ISP | IVA con cabecera azul
y filas alternadas, «CONDICIONES DE PAGO» (precios en USD y validez 7 días) y pie «Horizon Trading S.A. · Página N de M».

Uso: python -I -X utf8 lista_nm.py lista.json SALIDA_SIN_EXTENSION   -> SALIDA.pdf, SALIDA.png (1.ª hoja), SALIDA.html
     python -I -X utf8 lista_nm.py --autotest
lista.json: {fecha (dd/mm/aaaa), items [{producto, isp (número o null = «—»), iva (número), grupo?, codigo?, unidad?}],
             condiciones [..] (opcional)}
  grupo: título de sección (las filas seguidas con el mismo grupo van juntas) · codigo y unidad: línea chica bajo el producto.
Salida 0 = «Control PDF: APROBADO»: cada producto y cada precio impreso, Poppins embebida, páginas = las armadas, nada toca
el borde. Precios: los de la lista vigente del datacenter (pm.documento config/listaVigente); acá no se calcula ningún precio.
Fuente Poppins desde fonts.googleapis.com (necesita internet; si no carga, el control FALLA).
"""
import json, sys, subprocess, pathlib, html, os

VERSION = 'lista_nm 1.1 · 2026-12-15'
AZUL = '#2563d4'
TINTA = '#1a1a2e'
GRIS = '#7a7f8c'
FIBRA = ('#1f5fbf', '#e07a12', '#2e9b4f', '#8a5a3b', '#8a8f98', '#ececea', '#cc3434', '#3a3a3a', '#e8c21e', '#7d4fc4',
         '#e46fa6', '#3fb8c9')   # código de colores de fibra del motor V8 (--fib)
FILAS_HOJA = 18                  # filas con subtítulo; un título de grupo cuenta como media fila
CONDICIONES = ['Precios expresados en USD.', 'Validez de la oferta: 7 días corridos.']   # Nicolás 15/12: hasta validez
NAVEGADORES = (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               "/usr/bin/google-chrome", "/usr/bin/chromium")


def navegador():
    for p in NAVEGADORES:
        if os.path.exists(p):
            return p
    sys.exit('FALLA: no encuentro Chrome ni Edge')


def precio(v):
    """0.66 → 0,66 · 1.2531 → 1,2531 · 1234.5 → 1.234,50 · None → —"""
    if v is None:
        return '—'
    s = f"{float(v):.4f}".rstrip('0')
    ent, dec = s.split('.')
    return f"{int(ent):,}".replace(',', '.') + ',' + dec.ljust(2, '0')


def pct(v):
    return f"{float(v):g}".replace('.', ',') + '%'


def hexa(cx, cy, r, extra=''):
    import math
    pts = ' '.join(f"{cx + r * math.cos(math.pi / 3 * i - math.pi / 2):.1f},{cy + r * math.sin(math.pi / 3 * i - math.pi / 2):.1f}"
                   for i in range(6))
    return f"<polygon points='{pts}' {extra}/>"


# panal de la cabecera: el mismo trío de hexágonos de fondo del motor V8 (grande, chico y mediano), en azul muy claro
PANAL = ("<svg class='panal' viewBox='0 0 260 150' xmlns='http://www.w3.org/2000/svg'>"
         + hexa(250, 5, 65, "fill='none' stroke='#e6edfb' stroke-width='7'")
         + hexa(150, 25, 12, "fill='none' stroke='#e6edfb' stroke-width='3.5'")
         + hexa(222, 124, 20, "fill='none' stroke='#eef3fc' stroke-width='4.5'") + "</svg>")   # sin tocar textos
VINETA = ("<svg class='vin' viewBox='0 0 20 20' xmlns='http://www.w3.org/2000/svg'>"
          + hexa(10, 10, 9, f"fill='{AZUL}'") + "</svg>")
FRANJA = ''.join(f"<i style='background:{c}'></i>" for c in FIBRA)

CSS = f"""@page{{size:A4;margin:0}}*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:Poppins,sans-serif;color:{TINTA};-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.hoja{{width:210mm;height:297mm;position:relative;padding:14mm 17mm 0;page-break-after:always;overflow:hidden}}
.hoja:last-child{{page-break-after:auto}}
.panal{{position:absolute;right:0;top:0;width:68mm;z-index:0}}
.cab{{position:relative;z-index:1;display:flex;justify-content:space-between;align-items:center;padding-bottom:5mm;border-bottom:.9mm solid {AZUL}}}
.logo{{font-weight:600;font-size:22pt;letter-spacing:.2em;color:{AZUL};line-height:1}}
.dir{{text-align:right;font-size:7.8pt;color:{GRIS};line-height:1.6}}
.tit{{display:flex;justify-content:space-between;align-items:flex-end;margin-top:5mm}}
h1{{font-size:17pt;font-weight:700;letter-spacing:-.01em;line-height:1.1}}
.sub{{font-size:8.6pt;color:{GRIS};margin-top:1.3mm}}
.mon{{font-size:7pt;font-weight:600;letter-spacing:.22em;color:{AZUL};border:.35mm solid {AZUL};border-radius:10mm;padding:1.3mm 3.2mm}}
table{{width:100%;border-collapse:separate;border-spacing:0;margin-top:6mm}}
th{{background:{AZUL};color:#fff;font-size:7.6pt;font-weight:600;letter-spacing:.14em;text-transform:uppercase;text-align:left;padding:2.8mm 3.5mm}}
th:first-child{{border-radius:1.6mm 0 0 1.6mm}}th:last-child{{border-radius:0 1.6mm 1.6mm 0}}
th.n,td.n{{text-align:right}}th.i,td.i{{text-align:center}}
td{{padding:2.4mm 3.5mm;vertical-align:middle;border-bottom:.25mm solid #eef0f4}}tr.z td{{background:#f5f7fb}}
.p{{font-size:9.6pt;font-weight:500;line-height:1.25}}.c{{font-size:6.8pt;color:{GRIS};margin-top:.6mm;letter-spacing:.02em}}
td.n{{font-size:10.5pt;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}}
.iva{{display:inline-block;font-size:7.6pt;font-weight:600;color:{AZUL};background:#eaf0fc;border-radius:10mm;padding:.8mm 2.6mm}}
tr.g td{{background:none;border-bottom:none;padding:4.2mm 0 1.6mm}}
.gt{{display:flex;align-items:center;gap:2mm;font-size:7.2pt;font-weight:600;letter-spacing:.2em;text-transform:uppercase;color:{AZUL}}}
.gt .vin{{width:3.2mm;height:3.2mm}}.gt:after{{content:'';flex:1;height:.25mm;background:#dfe6f5}}
.cond{{margin-top:6mm;border-top:.3mm solid #e2e5ec;padding-top:3.5mm}}
.cond .t{{color:{AZUL};font-weight:600;font-size:7.6pt;letter-spacing:.2em;margin-bottom:2.4mm}}
.cond p{{display:flex;align-items:center;gap:2.2mm;font-size:8.6pt;line-height:1.5}}.cond .vin{{width:2.6mm;height:2.6mm;flex:none}}
.pie{{position:absolute;left:17mm;right:17mm;bottom:9mm;display:flex;justify-content:space-between;align-items:center;font-size:7.2pt;color:{GRIS}}}
.franja{{position:absolute;left:17mm;right:17mm;bottom:15mm;height:1mm;display:flex;border-radius:1mm;overflow:hidden}}.franja i{{flex:1}}"""


def armar(L, out):
    out = pathlib.Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    e = html.escape
    items = L['items']
    # hojas: cada fila pesa 1 y cada título de grupo 0,5
    trozos, actual, peso, ultimo = [], [], 0.0, object()
    for it in items:
        g = it.get('grupo')
        p = 1 + (0.5 if g and g != ultimo else 0)
        if actual and peso + p > FILAS_HOJA:
            trozos.append(actual); actual, peso, ultimo = [], 0.0, object()
            p = 1 + (0.5 if g else 0)
        actual.append(it); peso += p; ultimo = g
    trozos.append(actual)
    n = len(trozos)
    cond = ''.join(f'<p>{VINETA}{e(c)}</p>' for c in (L.get('condiciones') or CONDICIONES))
    hojas = []
    for k, tr in enumerate(trozos, 1):
        filas, ultimo, z = [], object(), 0
        for i in tr:
            g = i.get('grupo')
            if g and g != ultimo:
                filas.append(f"<tr class='g'><td colspan='3'><div class='gt'>{VINETA}{e(g)}</div></td></tr>"); z = 0
            ultimo = g
            det = ' · '.join(x for x in ((f"Cód. {i['codigo']}" if i.get('codigo') else ''), i.get('unidad') or '') if x)
            filas.append(f"<tr class='{'z' if z % 2 == 0 else ''}'><td><div class='p'>{e(i['producto'])}</div>"
                         + (f"<div class='c'>{e(det)}</div>" if det else '')
                         + f"</td><td class='n'>{precio(i.get('isp'))}</td><td class='i'><span class='iva'>{pct(i['iva'])}</span></td></tr>")
            z += 1
        fin = f"<div class='cond'><div class='t'>CONDICIONES DE PAGO</div>{cond}</div>" if k == n else ''
        hojas.append(f"""<div class='hoja'>{PANAL}<div class='cab'><div class='logo'>HORIZON</div>
<div class='dir'>Ciudad de la Paz 2846, CABA<br>horizon-trd.com</div></div>
<div class='tit'><div><h1>Lista de Precios</h1><div class='sub'>{e(L['fecha'])} · Precios en USD sin IVA</div></div><div class='mon'>USD</div></div>
<table><tr><th>Producto</th><th class='n' style='width:30mm'>ISP</th><th class='i' style='width:24mm'>IVA</th></tr>{''.join(filas)}</table>{fin}
<div class='franja'>{FRANJA}</div><div class='pie'><span>Horizon Trading S.A.</span><span>Página {k} de {n}</span></div></div>""")
    H = (f"<!doctype html><html><head><meta charset='utf-8'><link href='https://fonts.googleapis.com/css2?family=Poppins:"
         f"wght@400;500;600;700&display=block' rel='stylesheet'><style>{CSS}</style></head><body>{''.join(hojas)}</body></html>")
    hp = out.with_suffix('.html')
    hp.write_text(H, encoding='utf-8')
    CH = navegador()
    base = [CH, '--headless=new', '--disable-gpu', '--virtual-time-budget=8000']
    subprocess.run(base + ['--no-pdf-header-footer', f'--print-to-pdf={out.with_suffix(".pdf")}', hp.as_uri()],
                   check=True, capture_output=True, timeout=120)
    subprocess.run(base + ['--window-size=794,1123', '--hide-scrollbars', f'--screenshot={out.with_suffix(".png")}', hp.as_uri()],
                   check=True, capture_output=True, timeout=120)

    import pdfplumber
    p = pdfplumber.open(str(out.with_suffix('.pdf')))
    t = ' '.join(' '.join((x.extract_text() or '').split()) for x in p.pages)
    f = [f"«{i['producto']}» no aparece" for i in items if ' '.join(i['producto'].split()) not in t]
    f += [f"precio {precio(i.get('isp'))} de «{i['producto']}» no aparece" for i in items if precio(i.get('isp')) not in t]
    f += [f'falta «{x}»' for x in ('Lista de Precios', 'CONDICIONES DE PAGO', f'Página {n} de {n}') if x not in t]
    if len(p.pages) != n:
        f.append(f'{len(p.pages)} páginas y se armaron {n}')
    for pg in p.pages:
        for w in pg.extract_words():
            if w['x1'] > pg.width - 5 or w['x0'] < 5:
                f.append(f"«{w['text']}» toca el borde")
    fn = {ch.get('fontname', '') for pg in p.pages for ch in pg.chars}
    p.close()
    if not any('Poppins' in x for x in fn):
        f.append('Poppins no quedó embebida: ' + ', '.join(sorted(fn)))
    print(f"{len(items)} productos · {n} hoja(s) · {VERSION}")
    print('Control PDF: APROBADO' if not f else 'Control PDF: FALLA · ' + ' · '.join(f))
    return 1 if f else 0


def autotest():
    casos = [(precio(0.66), '0,66'), (precio(1.2531), '1,2531'), (precio(0.0995), '0,0995'), (precio(25), '25,00'),
             (precio(1234.5), '1.234,50'), (precio(None), '—'), (pct(10.5), '10,5%'), (pct(21), '21%'),
             (CONDICIONES[-1], 'Validez de la oferta: 7 días corridos.')]
    mal = [f'{a} ≠ {b}' for a, b in casos if a != b]
    print(f"autotest lista_nm: {len(casos) - len(mal)}/{len(casos)}" + (' · ' + ' · '.join(mal) if mal else ''))
    return 1 if mal else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if len(a) < 2:
        sys.exit(__doc__)
    sys.exit(armar(json.load(open(a[0], encoding='utf-8')), a[1]))
