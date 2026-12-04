#!/usr/bin/env python3
"""empresa_fin.py 0.1 · 04/12/2026 · qué comprobante de Finnegans es una venta de Horizon (regla única, nota fy del PM).

Nicolás 04/12: «hoy por hoy las facturas salen por sur technology». Desde el 27/11/2026 Horizon factura por SUR TECHNOLOGY S.A.
(serie A-00012, desde la FA 631). Misma regla que horizon-db/empresa_fin.py del PM (PR #77, commit e9a5866):
  HORIZON TRADING S.A.        → siempre es Horizon
  SUR TECHNOLOGY S.A.         → es Horizon si fecha >= 2026-11-27 (antes era otra empresa: afuera)
  PRESUPUESTO HORIZON …       → nunca
Ojo: las NC de Horizon del 01-02/12 (NCVEE 480-482) son refacturación por SUR, no devoluciones.

Uso desde un motor: es_horizon(empresa, fecha) en Python · sql() devuelve el mismo filtro para un WHERE.
  python -I -X utf8 empresa_fin.py --autotest
"""
import sys

VERSION = 'empresa_fin 0.1 · 2026-12-04'
CORTE_SUR = '2026-11-27'
HORIZON = 'HORIZON TRADING'
SUR = 'SUR TECHNOLOGY'


def es_horizon(empresa, fecha):
    e = ' '.join(str(empresa or '').upper().split())
    if e.startswith(HORIZON):
        return True
    if e.startswith(SUR):
        return str(fecha or '')[:10] >= CORTE_SUR
    return False


def sql(col_empresa='empresa', col_fecha='fecha'):
    """Filtro SQL equivalente a es_horizon (fecha como texto AAAA-MM-DD o date)."""
    e = f"upper(btrim({col_empresa}))"
    return (f"({e} LIKE '{HORIZON}%' OR ({e} LIKE '{SUR}%' AND left({col_fecha}::text, 10) >= '{CORTE_SUR}'))")


def autotest():
    casos = [
        (('HORIZON TRADING S.A.', '2021-01-01'), True),
        (('HORIZON TRADING S.A.', '2026-12-02'), True),
        (('SUR TECHNOLOGY S.A.', '2026-11-26'), False),
        (('SUR TECHNOLOGY S.A.', '2026-11-27'), True),
        (('SUR TECHNOLOGY S.A.', '2026-12-03 00:00:00'), True),
        (('PRESUPUESTO HORIZON TRADING S.A.', '2026-12-01'), False),
        ((' horizon  trading s.a. ', '2025-05-05'), True),
        ((None, '2026-12-01'), False),
    ]
    ok = sum(es_horizon(*a) == r for a, r in casos)
    s = sql('x.emp', 'x.f')
    ok_sql = "'2026-11-27'" in s and "LIKE 'HORIZON TRADING%'" in s and 'x.emp' in s
    print(f'autotest empresa_fin: {ok + ok_sql}/{len(casos) + 1}')
    return 0 if ok == len(casos) and ok_sql else 1


if __name__ == '__main__':
    if '--autotest' in sys.argv[1:]:
        sys.exit(autotest())
    print(VERSION, '·', sql())
