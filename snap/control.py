#!/usr/bin/env python3
"""
Renovación diaria de Control y Seguimiento Operativo con datos de Zoho Books y Zoho CRM.

La página (tableros/control.html) es una copia del artifact de Claude con los datos dentro.
Este script renueva, para el MES EN CURSO, lo que sale de Books y CRM:
  · Ventas por asesor: venta acumulada, plan al corte, venta del mes anterior al mismo día, CMV,
    transacciones, por cobrar, anuladas y clientes.
  · Venta diaria acumulada contra el plan.
  · Oportunidades del CRM por dueño y fase.
Lo demás (chats de SalesIQ, asistencia de People, encuestas de Survey, publicaciones de Creator)
se queda como venga en el artifact, con su propia fecha de foto.

  python3 snap/control.py faltan              -> ids de facturas del mes sin costo (pedirlas con get_invoice
                                                 y guardarlas con snap/lineas.py agregar)
  python3 snap/control.py crm ARCHIVO         -> guarda la respuesta COQL de oportunidades del mes
                                                 (src/control/crm.json). Consulta:
     select Owner, Stage, COUNT(id), SUM(Amount) from Deals
     where Created_Time between 'MES-01T00:00:00-06:00' and 'MES-ULTT23:59:59-06:00' group by Owner, Stage
  python3 snap/control.py renovar             -> calcula src/control/renovado.json (sale con 1 si falta algo)
  python3 snap/control.py renovar --parcial   -> igual, pero acepta facturas sin costo y marca «CMV parcial»
  python3 snap/control.py aplicar HTML        -> (lo usa snap/armar.py) devuelve el HTML con la renovación

La renovación usa datos/facturas_AAAA-MM.json.gz (corte de datos/meta.json), datos/costos.json
(costo = cantidad × costo de compra de cada línea, de get_invoice) y src/control/crm.json.
Solo se aplica si su fecha de corte es igual o posterior a la del artifact para ese mes.
"""
import datetime, gzip, json, os, re, sys, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, 'datos')
CARPETA = os.path.join(RAIZ, 'src', 'control')
RENOVADO = os.path.join(CARPETA, 'renovado.json')
CRM = os.path.join(CARPETA, 'crm.json')
COSTOS = os.path.join(DATOS, 'costos.json')
ORIGINAL = os.path.join(RAIZ, 'src', 'originales', 'control.html')
EXCLUDE = re.compile(r'mayorista|luis|artola|bryan|carballo', re.I)  # igual que lineas.py y el Dashboard de Ventas
FERIADOS = {'01-01', '12-25'}  # días sin cuota (el plan se reparte de lunes a sábado sin estos días)
ANCLA = '<script>\n(function () {\n  const D = window.__SC_DATA;'


def leer_json(p, defecto=None):
    if not os.path.exists(p):
        return defecto
    op = gzip.open if p.endswith('.gz') else open
    with op(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


def guardar_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\(.*?\)', ' ', s)
    return set(re.findall(r'[a-z]+', s))


def num(x):
    x = round(float(x), 2)
    return str(int(x)) if x == int(x) else str(x)


def leer_artifact(h):
    i = h.index('window.__SC_DATA = ') + len('window.__SC_DATA = ')
    d, _ = json.JSONDecoder().raw_decode(h, i)
    return d


def corte_artifact(h, mes):
    m = re.search(r'"%s":\s*\{corte_ventas:\s*"(\d\d)/(\d\d)/(\d{4})' % re.escape(mes), h)
    return f'{m.group(3)}-{m.group(2)}-{m.group(1)}' if m else ''


def dias_habiles(mes, hasta=None):
    a, m = int(mes[:4]), int(mes[5:7])
    d = datetime.date(a, m, 1); n = 0
    while d.month == m and (hasta is None or d.day <= hasta):
        if d.weekday() != 6 and d.strftime('%m-%d') not in FERIADOS:
            n += 1
        d += datetime.timedelta(days=1)
    return n


def mes_anterior(mes):
    d = datetime.date(int(mes[:4]), int(mes[5:7]), 1) - datetime.timedelta(days=1)
    return d.strftime('%Y-%m')


def corte():
    meta = leer_json(os.path.join(DATOS, 'meta.json'), {})
    c = meta.get('corte')
    if not c:
        raise SystemExit('ERROR: datos/meta.json no tiene corte')
    return c[:10], c[11:16]


def facturas(mes):
    o = leer_json(os.path.join(DATOS, f'facturas_{mes}.json.gz'))
    return None if o is None else o['invoices']


def incluidas(inv, hasta):
    return [i for i in inv if i['date'] <= hasta and i['status'] not in ('draft',)
            and not EXCLUDE.search(i.get('salesperson_name') or '')]


def faltan(imprimir=True):
    fecha, _ = corte(); mes = fecha[:7]
    inv = facturas(mes) or []
    c = leer_json(COSTOS, {})
    ids = [i['invoice_id'] for i in incluidas(inv, fecha) if i['status'] != 'void' and i['invoice_id'] not in c]
    if imprimir:
        print(f'# {len(ids)} facturas de {mes} sin costo')
        for i in ids:
            print(i)
    return ids


def crm(archivo):
    txt = open(archivo, encoding='utf-8').read().strip()
    obj = json.loads(txt)
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and 'text' in obj[0]:
        obj = json.loads(''.join(x.get('text', '') for x in obj))
    if isinstance(obj, dict) and isinstance(obj.get('data'), dict):
        obj = obj['data']
    if not isinstance(obj, dict) or not isinstance(obj.get('data'), list):
        raise SystemExit(f'ERROR: {archivo} no parece una respuesta COQL')
    ahora = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=6))
    guardar_json(CRM, {'mes': ahora.strftime('%Y-%m'), 'consultado': ahora.strftime('%Y-%m-%d %H:%M'),
                       'respuesta': {'data': obj['data'], 'info': obj.get('info', {})}})
    print(f'OK {os.path.relpath(CRM, RAIZ)}: {len(obj["data"])} filas')


def renovar(parcial=False):
    fecha, hora = corte(); mes = fecha[:7]; dia = int(fecha[8:])
    h = open(ORIGINAL, encoding='utf-8').read()
    D = leer_artifact(h)
    filas = [r for r in D.get('ventas', []) if r.get('periodo') == mes]
    errores = []
    if not filas:
        errores.append(f'el artifact no tiene filas de ventas de {mes} (falta el plan y los grupos del mes)')
    inv = facturas(mes); ant = mes_anterior(mes); inv_ant = facturas(ant)
    if inv is None: errores.append(f'falta datos/facturas_{mes}.json.gz')
    if inv_ant is None: errores.append(f'falta datos/facturas_{ant}.json.gz')
    if inv and any('balance' not in i or 'customer_id' not in i for i in inv):
        errores.append(f'datos/facturas_{mes}.json.gz no trae customer_id y balance (vuelve a importar el mes con snap/zoho.py facturas)')
    sin_costo = faltan(False) if inv else []
    if sin_costo and not parcial: errores.append(f'{len(sin_costo)} facturas del mes sin costo (python3 snap/control.py faltan)')
    cr = leer_json(CRM)
    hoy = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=6)).strftime('%Y-%m-%d')
    if not cr or cr.get('mes') != mes or cr.get('consultado', '')[:10] != hoy:
        errores.append(f'falta la consulta de oportunidades del CRM de hoy ({hoy}) para {mes} (python3 snap/control.py crm ARCHIVO)')
    if errores:
        print('NO SE RENOVÓ Control Operativo:\n  - ' + '\n  - '.join(errores))
        sys.exit(1)

    # vendedor de Books -> fila del artifact
    nombres = {r['asesor']: norm(r['asesor']) for r in filas}
    def asesor(sp):
        if EXCLUDE.search(sp or ''): return None
        t = norm(sp); c = [a for a, k in nombres.items() if k and k <= t]
        return max(c, key=lambda a: len(nombres[a])) if c else None
    costos = leer_json(COSTOS, {})
    acc = {r['asesor']: dict(v=0.0, n=0, cmv=0.0, cob=0.0, an=0, anm=0.0, cli=set(), ant=0.0) for r in filas}
    sin_fila = {}
    for i in incluidas(inv, fecha):
        a = asesor(i.get('salesperson_name'))
        if not a:
            sin_fila[i.get('salesperson_name')] = sin_fila.get(i.get('salesperson_name'), 0) + 1; continue
        x = acc[a]
        if i['status'] == 'void':
            x['an'] += 1; x['anm'] += i['total']; continue
        x['v'] += i['total']; x['n'] += 1; x['cob'] += float(i.get('balance') or 0)
        x['cmv'] += float(costos.get(i['invoice_id'], 0)); x['cli'].add(i.get('customer_id'))
    ult_ant = (datetime.date(int(mes[:4]), int(mes[5:7]), 1) - datetime.timedelta(days=1)).day
    tope_ant = f'{ant}-{min(dia, ult_ant):02d}'
    for i in incluidas(inv_ant, tope_ant):
        a = asesor(i.get('salesperson_name'))
        if a and i['status'] != 'void':
            acc[a]['ant'] += i['total']
    if sin_fila:
        print('AVISO: vendedores sin fila en el artifact (no se cuentan):', sin_fila)

    hab, hab_hoy = dias_habiles(mes), dias_habiles(mes, dia)
    ventas = []; sin_cmv = 0
    for r in filas:
        x = acc[r['asesor']]; r = dict(r)
        if sin_costo:  # parcial: si el CMV ya publicado en el artifact cubre más que los costos bajados, se conserva
            con = sum(1 for i in incluidas(inv, fecha) if i['status'] != 'void' and i['invoice_id'] in costos
                      and asesor(i.get('salesperson_name')) == r['asesor'])
            if float(r.get('cmv') or 0) > x['cmv']:
                x['cmv'] = float(r['cmv']); con = int(r.get('transacciones') or 0)
            sin_cmv += max(0, x['n'] - con)
        pm = r.get('plan_mes') or ''
        r.update(venta_acum=num(x['v']), venta_ant_acum=num(x['ant']), cmv=num(x['cmv']), transacciones=str(x['n']),
                 por_cobrar=num(x['cob']), anuladas_cant=str(x['an']), anuladas_monto=num(x['anm']), clientes=str(len(x['cli'])),
                 plan_acum=num(float(pm) * hab_hoy / hab) if pm else '')
        ventas.append(r)
    plan_total = sum(float(r['plan_mes']) for r in filas if r.get('plan_mes'))
    por_dia = {}
    for i in incluidas(inv, fecha):
        if i['status'] != 'void' and asesor(i.get('salesperson_name')):
            por_dia[i['date']] = por_dia.get(i['date'], 0) + i['total']
    diario, s = [], 0.0
    for d in range(1, dia + 1):
        f = f'{mes}-{d:02d}'; s += por_dia.get(f, 0)
        diario.append({'periodo': mes, 'fecha': f, 'venta_acum': num(s), 'plan_acum': num(plan_total * dias_habiles(mes, d) / hab)})
    fd = f'{fecha[8:]}/{fecha[5:7]}/{fecha[:4]}'
    meses = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
    nota = (f'{meses[int(mes[5:7]) - 1].capitalize()} {mes[:4]} en curso. Ventas, CMV, cartera, anuladas y oportunidades del CRM '
            f'del 1 al {dia}/{mes[5:7]} leídas de Zoho Books y Zoho CRM el {fd} a las {hora} (solo lectura); se comparan contra '
            f'el 1-{min(dia, ult_ant)} de {meses[int(ant[5:7]) - 1]}. Chats (SalesIQ), asistencia (People), encuestas (Survey) y '
            f'publicaciones (Creator) conservan la fecha de su última foto.')
    if sin_costo:
        n_tot = sum(x['n'] for x in acc.values())
        nota = (f'CMV PARCIAL: el CMV suma los costos de {n_tot - sin_cmv} de {n_tot} facturas; faltan {sin_cmv}, así que la utilidad '
                f'bruta y el margen salen más altos de lo real. ') + nota
    nota_art = ''
    m = re.search(r'"%s":\s*\{[^\n]*\n\s*nota:\s*"((?:[^"\\]|\\.)*)"' % re.escape(mes), h)
    if m and 'Plan de' in m.group(1):
        nota_art = ' ' + m.group(1)[m.group(1).index('Plan de'):]
    out = {'mes': mes, 'fecha': fecha, 'hora': hora, 'ventas': ventas, 'diario': diario,
           'crm': cr['respuesta'], 'meta': {'corte_ventas': fd + (' · CMV parcial' if sin_costo else ''), 'consulta_crm': fd, 'nota': nota + nota_art}}
    guardar_json(RENOVADO, out)
    tot = sum(float(r['venta_acum']) for r in ventas)
    print(f'OK {os.path.relpath(RENOVADO, RAIZ)}: {mes} al {fd} {hora} · venta acumulada {tot:,.2f} · {len(ventas)} asesores')


def aplicar(h):
    """Devuelve el HTML del artifact con la renovación de src/control/renovado.json, si corresponde."""
    r = leer_json(RENOVADO)
    if not r:
        return h
    mes = r['mes']
    ca = corte_artifact(h, mes)
    if ca and ca > r['fecha']:
        print(f'control: el artifact trae datos más nuevos ({ca}) que la renovación ({r["fecha"]}); se usa el artifact', file=sys.stderr)
        return h
    if ANCLA not in h:
        print('AVISO: control: no se encontró dónde aplicar la renovación; se publica el artifact tal cual', file=sys.stderr)
        return h
    js = ('<script>\n// Renovación diaria desde Zoho Books y Zoho CRM (snap/control.py): reemplaza el mes en curso.\n'
          '(function (D, R) {\n'
          '  D.ventas = (D.ventas || []).filter((x) => x.periodo !== R.mes).concat(R.ventas);\n'
          '  D.diario = (D.diario || []).filter((x) => x.periodo !== R.mes).concat(R.diario);\n'
          '  D.crm_por_periodo = D.crm_por_periodo || {}; D.crm_por_periodo[R.mes] = R.crm;\n'
          '  D.meta_periodo = D.meta_periodo || {}; D.meta_periodo[R.mes] = Object.assign({}, D.meta_periodo[R.mes] || {}, R.meta);\n'
          '})(window.__SC_DATA, ' + json.dumps({k: r[k] for k in ('mes', 'ventas', 'diario', 'crm', 'meta')}, ensure_ascii=False)
          .replace('</', '<\\/') + ');\n</script>\n')
    print(f'control: renovación aplicada ({mes} al {r["meta"]["corte_ventas"]} {r["hora"]})', file=sys.stderr)
    return h.replace(ANCLA, js + ANCLA, 1)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(1)
    if a[0] == 'faltan': faltan()
    elif a[0] == 'crm': crm(a[1])
    elif a[0] == 'renovar': renovar('--parcial' in a[1:])
    elif a[0] == 'aplicar': sys.stdout.write(aplicar(open(a[1], encoding='utf-8').read()))
    else: print(__doc__); sys.exit(1)
