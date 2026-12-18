# Arquitectura «foto programada» del portal

Los asesores abren una URL pública y ven una **foto fija** de cada tablero. La página nunca consulta Zoho:
solo lee archivos estáticos del mismo sitio. Zoho lo lee únicamente la tarea programada de Claude.

## Flujo (por corte)
1. **Despertar.** La tarea programada de Claude arranca cada hora a los :45 (6:45–18:45, Managua).
2. **Decidir.** `python3 snap/debido.py` lee `snap/calendario.json` y dice qué tableros tocan en esa hora. Si ninguno, termina.
3. **Leer Zoho.** Claude, con los conectores (solo lectura), baja los datos que esos tableros necesitan y los guarda con `snap/zoho.py` en `datos/*.json(.gz)`.
4. **Armar.** `snap/armar.py` regenera las páginas desde `src/` y reescribe los enlaces del Hub.
5. **Sellar.** `snap/zoho.py cerrar <tableros>` escribe `datos/meta.json` y `datos/manifest.json` (corte, archivos y huella de cada tablero).
6. **Verificar.** `snap/verificar.py` falla si alguna página llama a Zoho u otro servidor.
7. **Publicar.** `git push` a `main`; Cloudflare publica `portal-seguimiento-cliente-final-solis-comercial.operaciones-soliscomercial.workers.dev` en 1–2 minutos.
8. **Abrir (asesor).** El navegador descarga el HTML y `tableros/conexion.js`, que responde a las consultas del tablero leyendo `/datos/*`. Sin login, sin Zoho, sin Claude.

## Estructura
```
index.html              Hub (4 accesos: plan, ventas, control, cashback)
tableros/*.html         Interfaz (no cambia entre cortes)
tableros/conexion.js    Único punto de lectura: solo pide /datos/* del mismo sitio
datos/*.json(.gz)       Datos de la foto (lo único que cambia en cada corte)
datos/meta.json         Hora del último corte
datos/manifest.json     Foto de cada tablero: corte, archivos, tamaño y huella
snap/calendario.json    Cortes por tablero (editable)
snap/debido.py          Qué toca ahora
snap/zoho.py, lineas.py, armar.py, enlaces.py, manifiesto.py   Herramientas de actualización
snap/verificar.py       Prueba «no consulta Zoho»
snap/ACTUALIZAR.md      Instrucciones que sigue Claude
src/                    Fuentes de los tableros
_headers                Reglas de Cloudflare
```

## Garantía de que el enlace no consulta Zoho
- **En el código:** solo `conexion.js` usa `fetch`, y solo hacia `/datos/`. `verificar.py` lo comprueba en cada corte.
- **En el navegador:** `_headers` envía `Content-Security-Policy: connect-src 'self'`; el navegador bloquea cualquier petición de datos a otro dominio, incluido Zoho.
- **En el sitio:** no hay claves ni tokens de Zoho; el repositorio solo tiene datos ya leídos.
- **En el acceso:** no hay Cloudflare Access ni login; el enlace es abierto.

## Cambiar el calendario
Edita `cortes` de cada tablero en `snap/calendario.json` (hora de Managua) y súbelo. La tarea sigue despertando cada hora; solo actualiza lo que toque.
Si quieres menos corridas, cambia también la hora de la tarea programada.

## Límites conocidos
- El botón «Actualizar» de los tableros dentro de Claude no publica en la web; la web solo cambia con un corte o con «actualizar ahora».
- Cambios de diseño de Plan de Ventas y Cashback se sincronizan a pedido.
- Win-Back en la web es de consulta (sin asignar ni notas). Desde el 14/12/2026 no tiene botón en el Hub,
  pero `tableros/winback.html` y sus datos (`wb_*`) se siguen actualizando en cada corte.
- Control y Seguimiento Operativo (`tableros/control.html`) es una foto congelada del tablero de Claude: sus datos van
  dentro de la página y no cambian con los cortes. Para renovarla, reemplazar `src/originales/control.html` por el HTML
  del artifact y correr `snap/armar.py`. La pestaña «Comisiones e incentivos» NO se publica (`OCULTAR_COMISIONES` en
  `snap/armar.py`): en cada armado se quitan del HTML la pestaña, el modelo de bonificación y el código que calcula los
  incentivos, así que tampoco se pueden ver en el código fuente. La fuente completa queda en `src/originales/`.
  Si una fuente nueva no permite quitarla con seguridad, `armar.py` deja la página anterior y avisa;
  `verificar.py` falla si la pestaña llegara a aparecer.
  Desde el 18/12/2026 una tarea diaria (9:00) trae la versión actual del artifact y renueva el mes en curso con
  Zoho Books y Zoho CRM (ventas, plan al corte, CMV, por cobrar, anuladas, clientes, venta diaria y oportunidades):
  `snap/control.py renovar` → `src/control/renovado.json`, que `armar.py` aplica en cada armado (salvo que el artifact
  traiga un corte más nuevo). SalesIQ, People, Survey y Creator conservan la foto del artifact. Ver `snap/CONTROL.md`.
