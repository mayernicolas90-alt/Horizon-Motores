# Cotización Horizon · formato NM60

Este es el formato que Nicolás aprobó el 25/11/2026, tomando como modelo la NM60 de Bertone y corrigiéndolo con la NM61 de CEVIC. Reemplaza al NM-50 del cotizador que exportó el PM el 10/11.

## Usar
```
python -I -X utf8 cotizacion_nm.py cot.json SALIDA     # deja SALIDA.pdf, SALIDA.png y SALIDA.html
python -I -X utf8 cotizacion_nm.py --autotest          # 11/11 = PASA
```
- La salida 0 significa «Control PDF: APROBADO».
- El control verifica estas cosas sobre el PDF:
  - El neto, el IVA, el total y cada precio están impresos.
  - Todo entra en una sola hoja.
  - Ningún texto toca el borde.
  - Las fuentes Manrope e Inter quedaron embebidas.
- A Nicolás se le manda siempre también el PNG, porque la vista lateral de la app no abre PDF.

## Registrar en el datacenter (01/12, `registrar.py`)
**Lo normal (0.2):** el PM arma la cotización y queda en `pm.documento`. Loki solo la registra:
```
python -I -X utf8 registrar.py --desde-pm NM64              # controles, no graba
python -I -X utf8 registrar.py --desde-pm NM64 --escribir   # graba (solo con el «hacelo» de Nicolás)
```
Toma cliente, CUIT, ítems, TC con su fecha, condiciones y total del documento del PM; el id queda `<id del PM>-nmXX`.

Si la cotización la arma Loki con este motor:
```
python -I -X utf8 cotizacion_nm.py cot.json SALIDA --registrar             # PDF + controles de registro, no graba
python -I -X utf8 cotizacion_nm.py cot.json --registrar --escribir         # graba (solo con el «hacelo» de Nicolás)
```
- Usa el mismo `cot.json` del PDF, así el PDF y `comercial.*` no pueden diferir. Si el control del PDF da FALLA, no registra.
- Controles: NM libre (CRM, PM y `control.numeracion`), CUIT con dígito verificador, una oportunidad de ese CUIT, totales y TC del día (la fuente tiene que nombrar la fecha; aviso si se aleja más de 3 % de la última).
- Con `--escribir`: `comercial.cotizacion` (estado enviada, vence a 15 días) + `cotizacion_item` + `control.numeracion` + `control.registro` en una transacción con el rol loki, relectura, medición `cot_entrega` y bitácora.
- Campos opcionales del json: `razon_social`, `oportunidad_id` (si el CUIT tiene varias o se factura a otro), `marca`, `familia`, `vence_dias`, `notas`.

## Contenido (regla de Nicolás, 25/11)
- **Cliente:** el nombre corto (por ejemplo «CEVIC»). En «Atención» va el contacto.
- **Condición de pago:** la de la operación, por ejemplo «Contado (transferencia)» o «30-60-90 días».
- **Artículo:** el nombre comercial, por ejemplo «ONT GPON FiberHome HG6543D». Debajo, una línea con «Cód. · marca · rasgos cortos».
- **Observaciones:**
  - El despacho, con el transporte y el destino.
  - «Los precios no incluyen flete ni seguro.»
  - «Stock sujeto a confirmación al momento de la orden de compra.»
- **No van:**
  - La validez.
  - La financiación (regla L-215).
  - A qué CUIT se factura: eso queda en la ficha del CRM.
- El tipo de cambio va con su fuente y su fecha.

## Requisitos
- Chrome o Edge.
- `pdfplumber`.
- Internet, para bajar Manrope e Inter de fonts.googleapis.com. Si las fuentes no cargan, el control da FALLA, así que el PDF no sale en otra fuente sin que nos enteremos.

## Ejemplo
El archivo `ejemplo_nm61.json` es la NM61 de CEVIC tal cual se aprobó. La regresión del 25/11 dio una imagen idéntica, píxel por píxel, al PDF que vio Nicolás.
