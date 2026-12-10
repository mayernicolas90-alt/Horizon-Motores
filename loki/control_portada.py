#!/usr/bin/env python3
"""control_portada.py 0.1 · 10/12/2026 · control de la corrida diaria de portada y puntaje (desde_supabase).

Nicolás 10/12 («yo quiero que todo se arme del datacenter» → «Sí, armalo»; nota PM hy): portada y puntaje se calculan desde el
datacenter de lunes a viernes 07:35 Argentina. Este control falla (exit 1, el workflow queda en rojo y GitHub avisa) si
motores.portada o motores.puntaje no quedaron enteros con calculado = hoy, o vacíos.

Uso (python3 -I):  control_portada.py [--hoy AAAA-MM-DD] · control_portada.py --autotest
"""
import datetime as D, importlib.util, os, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
SQL = ("SELECT (SELECT count(*) FROM motores.portada) pn, (SELECT min(calculado) FROM motores.portada) pmin, "
       "(SELECT max(calculado) FROM motores.portada) pmax, (SELECT count(*) FROM motores.puntaje) un, "
       "(SELECT min(calculado) FROM motores.puntaje) umin, (SELECT max(calculado) FROM motores.puntaje) umax")


def hoy_ar():
    return (D.datetime.now(D.timezone.utc) - D.timedelta(hours=3)).strftime('%Y-%m-%d')


def evaluar(r, hoy):
    """r: fila de SQL → lista de (control, PASA|FALLA, detalle)."""
    out = []
    for nom, n, a, b in (('portada', r['pn'], r['pmin'], r['pmax']), ('puntaje', r['un'], r['umin'], r['umax'])):
        ok = int(n or 0) > 0 and a == b == hoy
        out.append((f'motores.{nom}', 'PASA' if ok else 'FALLA', f'{n} filas · calculado {a}..{b} · hoy {hoy}'))
    return out


def autotest():
    bien = {'pn': 10, 'pmin': '2026-12-10', 'pmax': '2026-12-10', 'un': 494, 'umin': '2026-12-10', 'umax': '2026-12-10'}
    assert all(e == 'PASA' for _, e, _ in evaluar(bien, '2026-12-10'))
    assert evaluar(dict(bien, pmin='2026-12-02'), '2026-12-10')[0][1] == 'FALLA'      # foto vieja mezclada
    assert evaluar(dict(bien, umax='2026-12-09', umin='2026-12-09'), '2026-12-10')[1][1] == 'FALLA'
    assert evaluar(dict(bien, pn=0, pmin=None, pmax=None), '2026-12-10')[0][1] == 'FALLA'
    print('autotest PASA')


def main(a):
    if '--autotest' in a:
        return autotest()
    hoy = a[a.index('--hoy') + 1] if '--hoy' in a else hoy_ar()
    sp = importlib.util.spec_from_file_location('espejo', os.path.join(AQUI, 'espejo.py'))
    E = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(E)
    import re, time
    for i in range(4):     # la API corta a veces (502/544): reintenta como leer() de loki_supa 0.7
        try:
            fila = E.supa(SQL, solo_lectura=True)[0]
            break
        except RuntimeError as e:
            if i == 3 or not re.search(r'Supabase (429|502|503|504|544)', str(e)):
                raise
            time.sleep(5 * (i + 1))
    res = evaluar(fila, hoy)
    for c, e, d in res:
        print(f'{e} {c}: {d}')
    falla = [c for c, e, _ in res if e != 'PASA']
    print('control portada/puntaje: ' + ('PASA' if not falla else 'FALLA ' + ', '.join(falla)))
    sys.exit(1 if falla else 0)


if __name__ == '__main__':
    main(sys.argv[1:])
