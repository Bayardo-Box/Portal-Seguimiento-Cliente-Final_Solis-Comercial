#!/usr/bin/env python3
"""
Arma las páginas de tableros/ a partir de src/ (copia fiel de los tableros de Claude).

  tableros/plan.html      Plan de Ventas (src/plan/*)
  tableros/cashback.html  Dashboard Cashback / Trade-in (src/cashback/*)
  tableros/ventas.html    Dashboard de Ventas (src/originales/ventas.html, tal cual)
  tableros/winback.html   Win-Back · Recontacto (src/originales/winback.html, tal cual)
  tableros/control.html   Control y Seguimiento Operativo (src/originales/control.html, foto congelada)

Los dos últimos son el HTML original del artifact de Claude; solo se les agrega
<script src="conexion.js">, que les entrega los datos de /datos en lugar de Zoho en vivo.
Para traer una versión nueva desde Claude basta con reemplazar el archivo en
src/originales/ y volver a correr este script.
"""
import json, os, re, shutil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
ORG = '872034702'
COQL_CASHBACK = ("select Numero_de_Cash_Back, Fecha, Owner.first_name, Owner.last_name, Cliente.Full_Name, Marca, Modelo, IMEI, Color, Valoraci_n, "
                 "Marca_2, Modelo_2, IMEI_2, Color_2, Valoraci_n_2, Marca_3, Modelo_3, IMEI_3, Color_3, Valoraci_n_3, Total_valoraci_n, "
                 "Factura_CashBack, Estatus, Recibido_en_caja1, Recibido_en_operaciones from Cash_Back where id is not null order by Fecha desc limit 2000")


def leer(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def escribir(p, s):
    with open(p, 'w', encoding='utf-8') as f:
        f.write(s)


def pagina(titulo, fuentes, cuerpo, inline, srcs):
    h = f'''<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{titulo}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="motor.css">
<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>
<script src="conexion.js"></script>
<script>
/* Fuentes de datos del tablero: las mismas consultas a Zoho del tablero de Claude (se responden con /datos) y las tablas fijas del plan */
window.FUENTES = {json.dumps(fuentes, ensure_ascii=False, separators=(',', ':'))};
</script>
<script src="motor.js"></script>
</head>
<body>
<div id="dash-root">
'''
    b = cuerpo + '\n</div>\n' + ''.join('<script>\n' + s + '\n</script>\n' for s in inline) + ''.join(f'<script src="{s}"></script>\n' for s in srcs)
    return h + b + '</body>\n</html>\n'


def con_conexion(html):
    """Agrega conexion.js antes del primer <script> del documento original."""
    if 'src="conexion.js"' in html:
        return html
    i = html.find('<script')
    if i < 0:
        i = html.find('</head>')
    return html[:i] + '<script src="conexion.js"></script>\n' + html[i:]


# ---- Plan de Ventas
F = json.loads(leer('src/plan/fuentes.json'))
logo = F['logo']['filas'][0]['imagen']
for n in ['calculos', 'dibujos', 'pdf']:
    shutil.copy(f'src/plan/{n}.js', f'tableros/plan-{n}.js')
escribir('tableros/plan.html', pagina('Plan de Ventas · Diciembre 2026 · Solís Comercial', F, leer('src/plan/pagina.html'), [],
                                      ['plan-calculos.js', 'plan-dibujos.js', 'plan-pdf.js']))

# ---- Cashback
ex = json.loads(leer('src/cashback/existencias_imei.json'))
FC = {
    'cashback': {'server': 'Zoho CRM', 'tool': 'executeCOQLQuery', 'args': {'body': {'select_query': COQL_CASHBACK}}},
    'ventas': {'server': 'Zoho Books', 'tool': 'list_invoices', 'args': {'query_params': {'date_end': '2099-12-31', 'date_start': '2025-05-01', 'organization_id': ORG, 'per_page': 1, 'response_option': 3}}},
    'existencias_imei': {'filas': ex['filas']},
}
h = pagina('Dashboard de Cashback / Trade-in · Solís Comercial', FC, leer('src/cashback/pagina.html').replace('__LOGO__', logo),
           [leer('src/cashback/datos.js'), leer('src/cashback/dibujo.js'), leer('src/cashback/existencias.js')], [])
# Rótulos honestos: la web muestra una foto programada, no datos en vivo; las existencias vienen de un reporte con fecha propia.
f_ex = '/'.join(reversed(str(ex.get('corte', '')).split('-')))
for a, b in [
    ('Solís Comercial · Datos en vivo de Zoho CRM (Cash Back) y Zoho Books (facturación)', 'Solís Comercial · Foto de Zoho CRM (Cash Back) y Zoho Books (facturación), renovada en cada corte programado'),
    ('reporte de números de serie de Zoho</span>', 'reporte de números de serie de Zoho al ' + f_ex + '</span>'),
    ('</svg>Actualizar desde Zoho','</svg>Recargar último corte'),
    ('Vuelve a leer Cash Back (CRM) y ventas (Books) desde Zoho', 'Vuelve a leer el último corte publicado de Cash Back (CRM) y ventas (Books)'),
]:
    if a in h: h = h.replace(a, b)
    else: print('AVISO: cashback: no se encontró el texto a ajustar:', a[:60])
escribir('tableros/cashback.html', h)

# ---- Ventas y Win-Back: HTML original de Claude + conexion.js
AJUSTES = {
    # El detalle de categorías y marcas se lee factura por factura (get_invoice): solo existe en el tablero de Claude.
    # El desglose por categoría y marca usa datos/lineas.json; las facturas aún sin detalle se completan en la siguiente actualización.
    'ventas': [
        ('${S.linesFailed} facturas no pudieron leerse y no están incluidas; se reintentan la próxima vez que abras el dashboard.','${S.linesFailed} facturas recientes aún no tienen su detalle en esta copia; se suman en la próxima actualización.'),
        # La web lee archivos propios: sin pausas entre consultas ni reintentos con espera cuando falta el detalle de una factura.
        ('async function paced(){ const now = Date.now(), wait = Math.max(0, nextSlot - now); nextSlot = Math.max(now, nextSlot) + 800; if(wait) await sleep(wait); }','async function paced(){ }'),
        ('if(AUTHZ.includes(e && e.code)) throw e;\n          await sleep(','if(AUTHZ.includes(e && e.code)) throw e;\n          if(e && e.code==="sin_detalle_web") break;\n          await sleep('),
        ('Conectando con Zoho Books…','Cargando la última foto de datos…'),
        ('en Zoho Books…`, 0.02)','…`, 0.02)'),
        ('Consultando facturas en Zoho Books…','Cargando facturas…'),
        ('Leyendo detalle de categorías y marcas en Zoho…','Cargando detalle de categorías y marcas…'),
    ],
    'winback': [
        ("setLive('ok', 'En vivo · ' + META.leido.toLocaleTimeString('es-NI', { hour: '2-digit', minute: '2-digit' }));",
         "setLive('ok', 'Foto de Zoho · ' + (window.SolisCorte || META.leido).toLocaleString('es-NI', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }));"),
        ('Fuente: Zoho CRM en vivo (','Fuente: foto de Zoho CRM ('),
        ('Se actualiza solo cada ${AUTO_MIN} minutos mientras está abierto.','Se renueva en cada corte programado (cada hora, de 7:00 a. m. a 6:00 p. m.); al recargar la página ves el último corte.'),
        ('Estatus, asignaciones y oportunidades se guardan para todo el equipo.','Vista de consulta: los estatus y asignaciones se gestionan en Zoho CRM.'),
        ('Leyendo datos actuales de Zoho CRM…','Cargando la última foto de datos…'),
    ],
}
for n in ['ventas', 'winback']:
    h = con_conexion(leer(f'src/originales/{n}.html'))
    for a, b in AJUSTES[n]:
        if a in h:
            h = h.replace(a, b)
        else:
            print(f'AVISO: {n}: no se encontró el texto a ajustar: {a[:60]}')
    escribir(f'tableros/{n}.html', h)

# ---- Control y Seguimiento Operativo: HTML original de Claude (datos congelados dentro de la página)
# Para traer una versión nueva: reemplazar src/originales/control.html por el HTML del artifact
# https://claude.ai/artifact/H2josDh29oAf2F7vXioGQw y volver a correr este script.
# Mientras OCULTAR_COMISIONES sea True, la web publica la página SIN «Comisiones e incentivos»: se quitan del HTML
# la pestaña, su icono, la tarjeta del Resumen, el modelo de bonificación y todo el código que calcula y dibuja los
# incentivos, así que ni se ven ni se pueden leer en el código fuente público. La fuente completa queda en
# src/originales/control.html; para volver a publicarla basta con poner False y armar de nuevo.
OCULTAR_COMISIONES = True
D3_CDN = '<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>'


class SinOcultar(Exception):
    pass


def quitar(h, patron, nombre, n=1):
    h2, k = re.subn(patron, '', h, flags=re.S)
    if k != n:
        raise SinOcultar(f'se esperaba quitar {n} bloque(s) «{nombre}» y se encontraron {k}')
    return h2


h = leer('src/originales/control.html')
# d3 viene incrustado en el artifact; en la web se usa la misma versión (7.9.0) desde el CDN, como en Plan de Ventas,
# para que la página no contenga llamadas de red propias (verificar.py).
h2 = re.sub(r'<script>/\* d3 v7\.9\.0 .*?</script>', lambda m: D3_CDN, h, count=1, flags=re.S)
if h2 == h:
    print('AVISO: control: no se encontró d3 incrustado')
h = h2.replace('<head>', '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
# Renovación diaria del mes en curso con Zoho Books y CRM (snap/control.py renovar → src/control/renovado.json).
import importlib.util as _iu, sys as _sys
_sys.dont_write_bytecode = True
_sp = _iu.spec_from_file_location('control_snap', os.path.join(RAIZ, 'snap', 'control.py'))
_cm = _iu.module_from_spec(_sp); _sp.loader.exec_module(_cm)
h = _cm.aplicar(h)


def armar_control(h):
    if not OCULTAR_COMISIONES:
        return h
    h = quitar(h, r"<button class='cc-sb' data-tab='bono'[^\n]*?</button>\n", 'icono lateral')
    h = quitar(h, r"<button role='tab' data-tab='bono'>[^<]*</button>\n", 'pestaña')
    h = quitar(h, r"<div class='cc-card'><div class='cc-card-t'>Incentivos del mes</div><div data-draw='rx-bono'>—</div></div>\n", 'tarjeta del Resumen')
    h = quitar(h, r"<section class='cc-panel sc-sec' id='tab-bono'.*?</section>\n", 'panel de comisiones')
    h = quitar(h, r"dash\.calc\('bono', \{.*?\n\}\);\n\n(?=dash\.calc\('crm_fases')", 'cálculo de incentivos')
    h = quitar(h, r"dash\.draw\('bono-cards'.*?\n\}\);\n\n(?=dash\.draw\('u',)", 'tablas de incentivos')
    h = quitar(h, r"dash\.draw\('rx-bono'.*?\n\}\);\n\n(?=window\.__SC_RENDER\(\);)", 'resumen de incentivos')
    for a, b in [
        ('Asistencia, puntualidad e incentivos</span>', 'Asistencia y puntualidad</span>'),
        ("'Paga 50 %'", "'Cerca de meta'"),
        ("'meta del bono ≥ 18 %'", "'meta ≥ 18 %'"),
        ('asistencia y puntualidad, y comisiones.', 'y asistencia y puntualidad.'),
        ('/* Tabla de incentivo por asesor: completa en pantalla, sin scroll horizontal */\n', ''),
    ]:
        if a in h:
            h = h.replace(a, b, 1)
        else:
            print('AVISO: control: no se encontró el texto a ajustar:', a[:60])
    resto = re.findall(r"(?i)[^\n]{0,40}(?:'bono'|dash\.data\('bono|incentivo|bonificaci|potenciador|penalizaci)[^\n]{0,40}", h)
    if resto:
        raise SinOcultar('quedan restos de comisiones: ' + ' | '.join(resto[:5]))
    return h


# Si la fuente cambió y no se puede quitar Comisiones con seguridad, NO se reescribe tableros/control.html:
# queda publicada la versión anterior (ya sin comisiones) y el resto de la actualización sigue normal.
try:
    escribir('tableros/control.html', armar_control(h))
except SinOcultar as e:
    print('AVISO: control: no se actualizó tableros/control.html para no exponer Comisiones (' + str(e) + '). '
          'Revisa OCULTAR_COMISIONES en snap/armar.py.')

import subprocess, sys
subprocess.run([sys.executable, os.path.join(RAIZ, 'snap', 'enlaces.py')], check=False)
print('Tableros armados: plan, cashback, ventas, winback, control')
