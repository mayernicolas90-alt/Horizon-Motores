#!/usr/bin/env python3
"""sincronizar_loki.py 0.1 · 01/12/2026 · la PC corre lo mismo que está en el repo.

%USERPROFILE%\\.loki tenía scripts distintos al repo (Horizon-Motores/loki), porque se copiaban a mano. Regla: manda el repo.
  estado               → lista igual / distinto / solo en la PC / solo en el repo (compara sin diferencias de fin de línea)
  aplicar              → copia del repo a .loki los que están en los dos y difieren (guarda la versión de la PC en
                         .loki/respaldos/<fecha>/) y mueve a .loki/respaldos/ los respaldos viejos (*_respaldo*.py)
  --autotest
Nunca borra nada: lo que sale de .loki queda en .loki/respaldos/. Los scripts que solo están en la PC (credenciales) no se tocan.
"""
import datetime as D, glob, hashlib, os, shutil, sys, tempfile

VERSION = 'sincronizar_loki 0.1 · 2026-12-01'
REPO = os.path.dirname(os.path.abspath(__file__))
PC = os.path.expanduser('~/.loki')
EXT = ('.py', '.mjs')


def huella(p):
    return hashlib.sha256(open(p, 'rb').read().replace(b'\r\n', b'\n')).hexdigest()


def es_respaldo(n):
    return '_respaldo' in n


def estado(repo=REPO, pc=PC):
    r = {n for n in os.listdir(repo) if n.endswith(EXT)}
    p = {n for n in os.listdir(pc) if n.endswith(EXT) and os.path.isfile(os.path.join(pc, n))}
    out = {'igual': [], 'distinto': [], 'solo_pc': [], 'solo_repo': [], 'respaldos': []}
    for n in sorted(r | p):
        if n in p and n not in r and es_respaldo(n):   # partir_respaldo.py es un script, no un respaldo
            out['respaldos'].append(n)
        elif n in r and n in p:
            out['igual' if huella(os.path.join(repo, n)) == huella(os.path.join(pc, n)) else 'distinto'].append(n)
        elif n in p:
            out['solo_pc'].append(n)
        else:
            out['solo_repo'].append(n)
    return out


def aplicar(repo=REPO, pc=PC, hoy=None):
    e = estado(repo, pc)
    dest = os.path.join(pc, 'respaldos', hoy or D.date.today().isoformat())
    if e['distinto'] or e['respaldos']:
        os.makedirs(dest, exist_ok=True)
    for n in e['distinto']:
        shutil.copy2(os.path.join(pc, n), os.path.join(dest, n))
        shutil.copyfile(os.path.join(repo, n), os.path.join(pc, n))
    for n in e['respaldos']:
        shutil.move(os.path.join(pc, n), os.path.join(dest, n))
    despues = estado(repo, pc)
    return e, despues


def imprimir(e):
    for k in ('distinto', 'solo_pc', 'respaldos'):
        if e[k]:
            print(f"  {k}: {', '.join(e[k])}")
    print(f"  igual {len(e['igual'])} · distinto {len(e['distinto'])} · solo en la PC {len(e['solo_pc'])} · "
          f"solo en el repo {len(e['solo_repo'])} · respaldos viejos en .loki {len(e['respaldos'])}")


def autotest():
    d = tempfile.mkdtemp(); repo, pc = os.path.join(d, 'repo'), os.path.join(d, 'pc')
    os.makedirs(repo); os.makedirs(pc)
    w = lambda p, t: open(p, 'wb').write(t)
    w(os.path.join(repo, 'a.py'), b'x=1\n'); w(os.path.join(pc, 'a.py'), b'x=1\r\n')       # igual salvo fin de línea
    w(os.path.join(repo, 'b.py'), b'v=2\n'); w(os.path.join(pc, 'b.py'), b'v=1\n')         # distinto: manda el repo
    w(os.path.join(pc, 'c.py'), b'clave\n')                                                 # solo PC: no se toca
    w(os.path.join(pc, 'b_1.0_respaldo.py'), b'viejo\n')                                    # respaldo viejo: se mueve
    w(os.path.join(repo, 'd.py'), b'solo repo\n')
    w(os.path.join(repo, 'partir_respaldo.py'), b'p\n'); w(os.path.join(pc, 'partir_respaldo.py'), b'p\n')  # script con respaldo en el nombre
    antes, despues = aplicar(repo, pc, '2026-12-01')
    casos = [('fin de línea no cuenta como diferencia', 'a.py' in antes['igual']),
             ('distinto: se copia el del repo', open(os.path.join(pc, 'b.py'), 'rb').read() == b'v=2\n'),
             ('la versión de la PC queda en respaldos', open(os.path.join(pc, 'respaldos', '2026-12-01', 'b.py'), 'rb').read() == b'v=1\n'),
             ('solo en la PC no se toca', os.path.exists(os.path.join(pc, 'c.py'))),
             ('respaldo viejo se mueve, no se borra', not os.path.exists(os.path.join(pc, 'b_1.0_respaldo.py'))
              and os.path.exists(os.path.join(pc, 'respaldos', '2026-12-01', 'b_1.0_respaldo.py'))),
             ('un script del repo con «respaldo» en el nombre no se mueve', os.path.exists(os.path.join(pc, 'partir_respaldo.py'))),
             ('después: nada distinto', not despues['distinto'] and not despues['respaldos'])]
    for n, v in casos:
        print(('  OK    ' if v else '  FALLA ') + n)
    ok = sum(v for _, v in casos)
    print(f'autotest sincronizar_loki: {ok}/{len(casos)}')
    return 0 if ok == len(casos) else 1


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--autotest' in a:
        sys.exit(autotest())
    if a[:1] == ['estado']:
        imprimir(estado()); sys.exit(0)
    if a[:1] == ['aplicar']:
        antes, despues = aplicar()
        print('antes:'); imprimir(antes); print('después:'); imprimir(despues)
        sys.exit(0 if not despues['distinto'] else 1)
    print(__doc__); sys.exit(2)
