"""Generador usado para datos-soria.json (v1.15). PLANTILLA: los números de página, columnas y textos
fijos son los del PDF de Soria; para otra provincia hay que revisarlos (ver CLAUDE.md).
Uso: pip install pdfplumber; pdftotext -layout catalogo.pdf catalogo.txt
     python3 herramientas/generar_provincia.py catalogo.pdf catalogo.txt"""
import sys, os, json, re, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdfplumber, flow

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
pdf = pdfplumber.open(sys.argv[1])
TXT = open(sys.argv[2]).read().split('\f')
SEG = json.load(open(REPO + 'datos-segovia.json'))
SEGP = {p[0]: p[1] for s in SEG['sec'] for p in s['p']}
E = lambda s: html.escape(s, quote=False)


def tl(num):
    d = re.sub(r'\D', '', num)
    return '<a class="tl" href="tel:%s">%s</a>' % (d, E(num))


def tels_in(text):
    """Escapa y enlaza teléfonos de 9 cifras (con o sin espacios)."""
    out, last = [], 0
    for m in re.finditer(r'(?<![\d/])(\d{3} ?\d{2,3} ?\d{2,3}(?: ?\d{2})?)(?!\d)', text):
        if len(re.sub(r'\D', '', m.group(1))) != 9:
            continue
        out.append(E(text[last:m.start()]))
        out.append(tl(m.group(1)))
        last = m.end()
    out.append(E(text[last:]))
    return ''.join(out)


def cap(s):
    s = s.strip()
    return s[:1].upper() + s[1:].lower()


# ---------------------------------------------------------------- FLOW (cuadro / urgencias / nacional)
def flow_html(items):
    h, first, prev = [], True, None
    for st, tx in items:
        if st in ('H', 'h', 'r', 'P', 'S'):
            cls = 'fh' + ('' if first else ' gp')
            h.append('<div class="%s">%s</div>' % (cls, E(tx)))
        elif st == 'B':
            cls = 'fb' + (' gp' if prev != 'B' else '')
            h.append('<div class="%s">%s</div>' % (cls, E(tx)))
        else:
            h.append('<div class="fl">%s</div>' % tels_in(tx))
        first = False
        prev = st
    return '<div class="flow">' + ''.join(h) + '</div>'


NCOLS = {11: 1, 15: 3, 16: 3, 17: 2}
cuadro_items = {}
for pn in (11, 15, 16, 17):
    items = []
    for col in flow.page_lines(pdf.pages[pn], NCOLS[pn]):
        items += flow.merge(col)
    cuadro_items[pn] = items

# ---------------------------------------------------------------- ENTS (fichas del buscador)
CENTRE = re.compile(r'^(CENTRO|CLINICA|CLÍNICA|HOSPITAL|LABORATORIO|ADESLAS|TELÉFONO|Teléfono|INSTITUTO|POLICL)', re.I)
NOTE_B = re.compile(r'(PREVIA PRESCRIPCION|AUTORIZACION|SOLO PROCESOS)')
ents = []


def norm_s(s):
    s = re.sub(r',\s*VER TAMBIÉN.*$', '', s)
    return cap(s)


def build_ents(items, pg, k0, z='Soria capital'):
    k, s, cp, spec_notes = k0, '', '', []
    i = 0
    while i < len(items):
        st, tx = items[i]
        if st == 'H':
            if tx in ('PRUEBAS DIAGNÓSTICAS', 'TRATAMIENTOS ESPECIALES'):
                k = cap(tx)
            else:
                s, cp, spec_notes = norm_s(tx), '', []
            i += 1
            continue
        if st in ('h', 'r'):
            if re.fullmatch(r'\d{5}', tx):
                cp = tx
            else:
                s, cp, spec_notes = norm_s(tx), '', []
            i += 1
            continue
        if st == 'B' and NOTE_B.search(tx):
            spec_notes = spec_notes + [cap(tx)]
            i += 1
            continue
        # bloque: B... L...
        names = []
        while i < len(items) and items[i][0] == 'B' and not NOTE_B.search(items[i][1]):
            names.append(items[i][1]); i += 1
        ls = []
        while i < len(items) and items[i][0] == 'L':
            ls.append(items[i][1]); i += 1
        if not names and not ls:
            i += 1; continue
        c = ''
        m = []
        for n in names:
            if not c and not m and (CENTRE.match(n) or not flow.PERSON.match(n) and len(names) > 1):
                c = n.upper() if n.startswith('Teléfono') else n
            else:
                m.append(n)
        d, t, notes, seen_tel = '', [], [], False
        for l in ls:
            if flow.is_tel(l):
                num = re.sub(r'\D', '', l)
                if notes and seen_tel:
                    notes[-1] += ': ' + num
                else:
                    t.append(num)
                seen_tel = True
            elif not seen_tel:
                d = (d + ' ' + l).strip()
            else:
                notes.append(l)
        ents.append({'k': k, 'z': z, 's': s, 'p': [], 'c': c, 'm': m, 'd': d, 't': t,
                     'n': spec_notes + notes, 'cp': cp, 'pg': pg})


# urgencias (pág. 11): solo el hospital
ents.append({'k': 'Urgencias', 'z': 'Soria capital', 's': 'Urgencias generales hospitalarias', 'p': [],
             'c': 'HOSPITAL SANTA BARBARA', 'm': [], 'd': 'Pº SANTA BARBARA, S/N', 't': ['975234300'],
             'n': ['DIARIO 24 HORAS'], 'cp': '', 'pg': 11})
# cuadro: las columnas siguen de una página a otra, así que se arrastra el contexto
k_state = 'Médicos'
for pn in (15, 16, 17):
    before = len(ents)
    build_ents(cuadro_items[pn] if pn == 15 else carry + cuadro_items[pn], pn, k_state)
    # contexto que pasa a la página siguiente: último k, especialidad y CP
    last = ents[-1]
    k_state = last['k']
    carry = [('H', last['s'].upper())] + ([('h', last['cp'])] if last['cp'] else [])
    # build_ents con carry vuelve a leer el H: corrige k (H normal no cambia k)
# Ajuste: «Pruebas diagnósticas» de pág. 16 en adelante ya lo pone build_ents al leer el H.

# ---------------------------------------------------------------- NIVEL IV (pág. 19)
lines = [l for l in TXT[19].splitlines() if re.match(r'\s+(CASTILLA LEON|Castilla y León)\s', l)]
hdr = [l for l in TXT[19].splitlines() if 'COMUNIDAD AUTONOMA' in l][0]
cols = ['COMUNIDAD', 'PROVINCIA', 'POBLACION', 'PROFESIONAL', 'ESPECIALIDAD', 'DOMICILIO']
n4 = []
for l in lines:
    parts = re.split(r'\s{2,}', l.strip())
    # comunidad, provincia, poblacion, profesional, especialidad, domicilio, cp, telefono, [obs]
    com, prov, pob, prof, esp, dom, cp, tel = parts[:8]
    obs = ' '.join(parts[8:])
    n4.append([com, prov, pob, prof, esp, dom, cp, tel, obs])
# observaciones largas se cortan en el texto plano: se leen completas con pdfplumber (página girada)
full = pdf.pages[19].extract_text()
n4_html = '<div class="tw"><table class="t9"><thead><tr><th>Comunidad</th><th>Provincia</th><th>Población</th><th>Profesional / centro</th><th>Especialidad</th><th>Domicilio</th><th>C.P.</th><th>Teléfono</th><th>Observaciones</th></tr></thead><tbody>'
for r in n4:
    n4_html += '<tr>' + ''.join('<td>%s</td>' % (tl(x) if j == 7 else E(x)) for j, x in enumerate(r)) + '</tr>'
    ents.append({'k': 'Atención especializada Nivel IV', 'z': cap(r[1]) if r[1].isupper() else r[1], 's': cap(r[4]),
                 'p': [], 'c': r[3], 'm': [], 'd': r[5], 't': [r[7]], 'n': [r[8]] if r[8] else [], 'cp': r[6], 'pg': 19})
n4_html += '</tbody></table></div>'

# ---------------------------------------------------------------- NACIONAL (págs. 25-64)
nac_pages, prov = [], {}
for pn in range(25, 65):
    items = []
    for col in flow.page_lines(pdf.pages[pn], 2, nac=True):
        items += flow.merge(col)
    pre = []
    for st, tx in items:  # «SANTA CRUZ» + «DE TENERIFE (Cont.)»
        if st == 'P' and pre and pre[-1][0] == 'P' and tx.startswith('DE '):
            pre[-1] = ('P', pre[-1][1] + ' ' + tx)
        else:
            pre.append((st, tx))
    items = pre
    clean = []
    for st, tx in items:
        if st == 'h' and tx == '(Cont.)':
            continue
        if st == 'P':
            name = re.sub(r'\s*\(Cont\.\)\s*$', '', tx).strip()
            if '(Cont.)' not in tx and name not in prov:
                prov[name] = pn
            tx = name + (' (cont.)' if '(Cont.)' in tx or name in prov and prov[name] != pn else '')
        clean.append((st, tx))
    nac_pages.append([pn, flow_html(clean)])

# ---------------------------------------------------------------- CARTERA (págs. 67-70, giradas)
from collections import defaultdict
LEVELS = [(243, 'Nivel 1'), (203, 'Nivel 2'), (164, 'Nivel 3'), (124, 'Nivel 4'), (80, 'Centros médicos / otros profesionales')]
cart = []
for pn in range(67, 71):
    pg = pdf.pages[pn]
    rows = defaultdict(list)
    for c in pg.chars:
        if not c.get('upright', True):
            rows[round(c['x0'])].append(c)
    raw = []
    for x in sorted(rows):
        cs = sorted(rows[x], key=lambda c: -c['top'])
        segs, prev = [], None
        for c in cs:
            if prev is None or prev['top'] - c['bottom'] > 3:
                segs.append([c])
            else:
                segs[-1].append(c)
            prev = c
        c1 = c2 = ''
        marks = []
        for sg in segs:
            txt = ''.join(c['text'] for c in sg).strip()
            top = sg[0]['top']
            if txt == 'X' and top < 260:
                marks.append(min(LEVELS, key=lambda L: abs(L[0] - top))[1])
            elif top > 470 and txt not in ('SORIA', 'Especialidad/servicio'):
                c1 = txt
            elif 260 < top <= 470 and txt != 'Especificaciones':
                c2 = txt
        if c1 or c2:
            raw.append([x, c1, c2, marks])
    for i, (x, c1, c2, marks) in enumerate(raw):
        if c2:
            cart.append((c2, marks)); continue
        prv = raw[i - 1] if i else None
        nxt = raw[i + 1] if i + 1 < len(raw) else None
        if prv and nxt and prv[2] and not prv[1] and nxt[2] and not nxt[1] and not marks:
            continue  # cabecera de grupo con subfilas
        cart.append((c1, marks))
cart_html = ('<div class="tw"><table class="tc"><thead><tr><th>Especialidad / servicio</th><th>En Soria</th></tr></thead><tbody>' +
             ''.join('<tr><td>%s</td><td>%s</td></tr>' % (E(re.sub(r'/', ' / ', n)), ('✔ Sí (' + ', '.join(m) + ')') if m else '— No (ver Nivel IV / otras provincias)') for n, m in cart) +
             '</tbody></table></div>')
# se reparte en 2 bloques para que el buscador por página funcione igual que en otras provincias
cart_intro = ('<h4 class="h">Cartera de servicios</h4><p>Tabla del catálogo para Soria: indica, para cada especialidad o servicio, si hay '
              'atención concertada en la provincia y en qué columna la marca el catálogo (niveles 1 a 4 o «Centros médicos / otros profesionales»). '
              'Lo que no está marcado se presta en centros de referencia de otras provincias (ver Atención especializada Nivel IV y Asistencia nacional).</p>')

# ---------------------------------------------------------------- CONVENIO RURAL (págs. 90-95)
rural = []
for pn in range(90, 96):
    rows = []
    for l in TXT[pn].splitlines():
        if not l.strip() or 'MUNICIPIO' in l or 'DIRECCIÓN' in l or 'CONSULTORIO' in l:
            continue
        p = re.split(r'\s{2,}', l.strip())
        if len(p) == 5:
            rows.append(p)
    html_rows = ''.join('<tr>' + ''.join('<td>%s</td>' % (tels_in(x) if j == 4 else E(x)) for j, x in enumerate(r)) + '</tr>' for r in rows)
    rural.append([pn, '<div class="tw"><table class="tr"><thead><tr><th>Municipio</th><th>Zona básica de salud</th><th>Dirección centro de salud / consultorio</th><th>Localidad</th><th>Teléfono</th></tr></thead><tbody>' +
                  html_rows + '</tbody></table></div><p class="aviso">(*) Exclusivamente asistencia de urgencias.</p>'])
    rural_n = sum(1 for _ in rows)

# ---------------------------------------------------------------- ÍNDICES
def dotted(pn):
    out = []
    for l in TXT[pn].splitlines():
        m = re.match(r'\s*(.+?)\.{3,}\s*([\dIVXL\-]+)\s*$', l)
        if m:
            out.append([m.group(1).strip(), m.group(2)])
    return out
index = dotted(73)
mat = [[cap(n), p] for n, p in dotted(75)]
sumario = dotted(5) + dotted(6)

# ---------------------------------------------------------------- TEXTO FIJO
contacto1 = ('<p>Catálogo de Servicios Soria. Delegaciones y oficinas: C/ Campo, 2 - 42001 Soria.</p>\n'
             '<p>Coordinación general de urgencias 24 h. Urgencias médicas y de enfermería a domicilio. Ambulancias: ' + tl('900 322 237') + '</p>\n'
             '<p>Servicio de atención al cliente 24 h. Autorizaciones telefónicas, información general, contratación de pólizas: ' + tl('900 50 50 40') + ' ' + tl('91 919 18 98') + '</p>\n'
             '<p>Accede a teleconsulta o videoconsulta con tu médico de Adeslas filtrando los resultados de tu búsqueda en el Cuadro Médico desde tu Área Cliente. Consulta el apartado Videoconsulta y servicios de salud en www.segurcaixaadeslas.es</p>')
contacto3 = ('<p>Oficinas de información y atención al cliente. Adeslas Soria: C/ Campo, 2 - 42001 Soria (oficina de atención comercial, ' + tl('975 23 98 35') +
             '; el teléfono figura en el directorio de asistencia nacional).</p>\n'
             '<p>Cita Clínica Dental Adeslas (pólizas con cobertura dental): ' + tl('900 22 99 22') + ' · ' + tl('91 955 19 00') + '</p>')
sumario_html = '<h4 class="h">Índice general</h4>' + ''.join('<div class="idx"><span>%s</span><span>%s</span></div>' % (E(cap(n)), E(p)) for n, p in sumario)

cuadro_pages = [[13, '<div class="flow"><div class="fb">Cuadro Médico capital de provincia</div><div class="fl">Cuadro médico por especialidad (Facultativos)</div></div>']]
for pn in (15, 16, 17):
    cuadro_pages.append([pn, flow_html(cuadro_items[pn])])

sec = [
    {'id': 'contacto', 't': 'Delegaciones y oficinas', 'd': 'Oficina y atención al cliente', 'p': [[1, contacto1], [3, contacto3]]},
    {'id': 'urg24', 't': 'Teléfono de urgencias 24 h', 'd': 'Quién puede llamar, para qué y qué datos dar', 'p': [[7, SEGP[9]]]},
    {'id': 'urgencias', 't': 'Servicios de urgencia', 'd': 'Hospital Santa Bárbara, urgencias a domicilio y enfermería', 'p': [[9, SEGP[11]], [11, flow_html(cuadro_items[11])]]},
    {'id': 'cuadro', 't': 'Cuadro médico por páginas', 'd': 'Capital, página a página', 'p': cuadro_pages},
    {'id': 'nivel4', 't': 'Atención especializada Nivel IV', 'd': 'Castilla y León', 'p': [[19, n4_html]]},
    {'id': 'mutual', 't': 'Cartera de servicios de referencia 2026', 'd': 'Mutualidades: tratamientos complejos y cirugía robotizada', 'p': [[21, SEGP[29]], [22, SEGP[30]]]},
    {'id': 'nacional', 't': 'Asistencia nacional', 'd': 'Urgencias y oficinas en el resto de provincias', 'p': [[23, SEGP[31]]] + nac_pages},
    {'id': 'cartera', 't': 'Cartera de servicios Soria', 'd': 'Qué servicios tienen centro concertado en la provincia', 'p': [[65, cart_intro], [67, cart_html]]},
    {'id': 'normas', 't': 'Información y normas de uso', 'd': 'Concierto, alcance, transporte, reintegros', 'p': [[79 + i, SEGP[85 + i]] for i in range(10)]},
    {'id': 'rural', 't': 'Convenio rural', 'd': 'Centros de salud y consultorios por municipio', 'p': [[89, SEGP[95]]] + rural},
    {'id': 'sumario', 't': 'Índice general del cuadro', 'd': 'Sumario original', 'p': [[5, sumario_html]]},
]
out = {'ver': '1.0', 'ents': ents, 'index': index, 'mat': mat, 'sec': sec, 'prov': prov}
json.dump(out, open(REPO + 'datos-soria.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('ents', len(ents), 'index', len(index), 'mat', len(mat), 'prov', len(prov), 'cartera', len(cart), 'rural filas', sum(r[1].count('<tr>') - 1 for r in rural))
