# Motor de Seguimiento · seguimiento 1.0

Copia versionada del Motor de Seguimiento del Horizon CRM (artifact 5SPm). Hasta el 01/12/2026 vivía solo dentro de la página, sin repositorio. Lo pidió Nicolás el 01/12: «pasá el motor de seguimiento al repo».

**El que corre sigue siendo el de la página.** Los `js/` son el mismo código, sacado tal cual, para tenerlo con versión, huella y revisión. Si se cambia el Seguimiento en la página, hay que volver a extraer y subir la versión.

## Qué hace
- Arma la pestaña Seguimiento con cuatro grupos:
  - vencidos y atrasados;
  - hoy y próximos;
  - postventa (pago, despacho, entrega y control a los 7–10 días);
  - base para trabajar.
- Cada fila tiene un puntaje que suma fecha, tipo de gestión, desarrollo de la cuenta y riesgo.
- **Rueda de la base** (`02_hz-rueda.js`):
  - toma un cupo de fichas por día;
  - si la ficha no responde, la vuelve a poner en la rueda a los 3, 5, 10 y 15 días, y después cada 15;
  - si responde, vuelve a 3 días;
  - si no corresponde, sale de la rueda;
  - no toca `proximaFecha` ni `proximaAccion`.
- Los bloques `r65` a `r73` son capas que se agregaron después:
  - oportunidades del motor;
  - recompra hecha o en espera;
  - postventa;
  - limpieza;
  - buscador.

## Archivos
- `js/NN_<bloque>.js`: un archivo por bloque `<script>` de la página, en el orden en que se cargan.
- `MANIFIESTO.json`: para cada bloque, sus líneas en la página y su sha256. También trae la huella del motor (sha de todos los bloques juntos).
- `extraer.py`:
  - `extraer PAGINA.html --version-crm VER` vuelve a sacar los bloques;
  - `verificar PAGINA.html` da PASA si la página y el repo tienen el mismo código;
  - `--autotest` corre las pruebas del propio script.

## Ojo
- `03_hz-r65.js` trae datos embebidos de cuentas (80 CUIT). Son de la página, no de este repo.
- Pendiente: que el motor deje sus fichas del día en el datacenter (`motores.seguimiento`) y anotarlo en `conocimiento.motor` con su huella. Las dos cosas van con el «hacelo» de Nicolás.

## Foto diaria al datacenter (seg-foto 1.0, 01/12/2026)
- `seg_foto.html` es el bloque `<script id="hz-seg-foto">` que se sumó a la página del CRM (versión 202). Al abrir el CRM, y después solo si algo cambió, guarda en `seguimientoFoto/<fecha>` lo que propone `hzSegBuild`: grupo, puesto, ficha, tipo, acción, fecha, puntaje y atraso, más la rueda del día. No cambia lo que se ve ni toca las fichas. Prueba: 7/7, con datos inventados.
- `loki/seguimiento_a_supa.py cargar ARCHIVO.json --escribir` carga esa foto en `motores.seguimiento` (dueño loki). Autotest 8/8.

## seguimiento 1.1 (01/12/2026, página versión 203)
- Para las cotizaciones enviadas, la revisión del datacenter (`revisionFecha`) manda cuando es más nueva que la fecha de seguimiento propia (`hz_resultado.fechaSeguimiento`). Antes, una revisión cargada en el datacenter no movía el seguimiento: NM29 seguía vencida desde el 10/11 aunque tenía revisión el 07/12. Nicolás 01/12: «el datacenter es el que manda». Prueba: 5/5. Mueve 15 cotizaciones vivas a su fecha de revisión.

## rueda 1.1 (07/12/2026, página versión 207)
- Nicolás 07/12: «vos deberías leer el datacenter» → «copia diaria». La rueda toma su orden del datacenter: `config/ruedaOrden`, que Loki escribe cada mañana con `loki/rueda_desde_datacenter.py` desde `motores.contactar` (orden único del PM: FiberHome → fibra → ONU → resto, y dentro de cada nivel la probabilidad de `loki/plan_venta.py`). Posventa (ganada sin entregar o hace ≤ 30 días) y cuentas que no se trabajan ya vienen fuera.
- Orden del cupo: 1) arrastre del cupo anterior; 2) las que vuelven por `ruedaFecha`; 2b) el orden del datacenter (entra también el cliente ganado: es recompra); 3) el orden viejo (contacto más viejo) para completar.
- Si `config/ruedaOrden` falta o tiene más de 3 días, la rueda sigue como la 1.0. Espera hasta 8 s a que cargue antes de armar el cupo.
- «Ofrecer»: primero lo del datacenter (última línea + la más comprada, sin HFC ni discontinuados), después la regla de siempre.
- Prueba con datos inventados: 10/10 (arrastre, ruedaFecha, ganados, perdido, sin teléfono, próxima fecha futura, documento viejo o ausente, espera de 8 s, oferta).
