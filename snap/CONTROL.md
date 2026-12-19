# Control y Seguimiento Operativo · actualización diaria (9:00, Managua)

Lo ejecuta la tarea programada «Actualizar y publicar Control y Seguimiento Operativo (diario 9:00)»
con los conectores **Zoho Books** y **Zoho CRM**. Solo lecturas en Zoho. Hora: America/Managua (UTC-6).

La página `tableros/control.html` es la copia del artifact de Claude «Centro de Control Operativo»
(https://claude.ai/artifact/H2josDh29oAf2F7vXioGQw) con los datos dentro. Cada día:
- se trae la versión actual del artifact (diseño y las fuentes que aquí no se pueden leer: SalesIQ, People, Survey, Creator);
- se renueva el **mes en curso** con Books y CRM (`snap/control.py`): ventas por asesor, plan al corte, CMV,
  por cobrar, anuladas, clientes, venta diaria y oportunidades del CRM. Se guarda en `src/control/renovado.json`
  y `snap/armar.py` lo aplica en cada corte. Si el artifact trae una fecha de corte más nueva, se usa el artifact.
- «Comisiones e incentivos» sigue oculta (`OCULTAR_COMISIONES` en `snap/armar.py`; no lo cambies).

## Pasos
```bash
cd <repositorio> && git pull --rebase origin main && mkdir -p /tmp/snap
```
1. **Artifact.** Lee el artifact completo con `read_artifact` (todas sus partes, misma versión, sin agregar ni
   quitar saltos de línea) y guárdalo tal cual en `src/originales/control.html`. No modifiques el artifact.
2. **Facturas al día.** `datos/` ya trae el corte por hora de las facturas (`datos/meta.json`). Si
   `python3 snap/control.py renovar` dice que las facturas no traen `customer_id` y `balance`, o falta el mes,
   importa el mes con el paso 1 de `snap/ACTUALIZAR.md` (`list_invoices` + `snap/zoho.py facturas`).
3. **Costos (CMV).** `python3 snap/control.py faltan` → ids sin costo. Para cada id: Zoho Books `get_invoice`
   `{path_variables: {invoice_id: ID}, query_params: {organization_id: "872034702"}}`. Si la respuesta quedó en
   archivo, anota la ruta; si llegó en pantalla, agrega una línea a `/tmp/snap/lineas.jsonl` como indica
   `snap/ACTUALIZAR.md` 1b, con `"c"` = suma de `quantity × purchase_rate` de TODAS las líneas (también las de precio 0).
   Luego `python3 snap/lineas.py agregar /tmp/snap/lineas.jsonl <archivos…>`. Repite hasta que `faltan` diga 0.
4. **CRM.** Zoho CRM `executeCOQLQuery` (MES = mes en curso, ULT = último día):
   `select Owner, Stage, COUNT(id), SUM(Amount) from Deals where Created_Time between 'MES-01T00:00:00-06:00' and 'MES-ULTT23:59:59-06:00' group by Owner, Stage`
   Guarda la respuesta (o cópiala tal cual a `/tmp/snap/crm.json`) y corre `python3 snap/control.py crm <archivo>`.
5. **Renovar y armar.**
```bash
python3 snap/control.py renovar     # debe decir OK; si dice NO SE RENOVÓ, corrige lo que lista o publica solo el artifact
python3 snap/armar.py               # debe decir «control: renovación aplicada …»
python3 snap/verificar.py           # OK
git add src/originales/control.html src/control tableros/control.html datos/costos.json datos/lineas.json
git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit -q -m "Control Operativo: renovar con Zoho al DD/MM/AAAA HH:MM"
git push origin HEAD:main           # si se rechaza: git pull --rebase origin main y vuelve a subir (hasta 3 veces)
```
6. Comprueba la página en línea (`/tableros/control.html`): «Corte ventas» debe mostrar la fecha nueva.

## Informe
Una o dos líneas: fecha de corte publicada (antes → ahora), venta acumulada del mes, si la verificación pasó y
qué fuentes quedaron con foto anterior (SalesIQ, People, Survey, Creator, con su fecha).

## Cambio de mes
La renovación necesita que el artifact tenga filas de ventas del mes en curso (plan por asesor y grupos).
El día 1, si el artifact aún no tiene el mes nuevo, `renovar` lo avisa y se publica el artifact tal cual.
