"""Generador de datos-madrid.json (v1.30) a partir del «Catálogo de Servicios 2026 Madrid» (502 págs.).
Uso: python3 herramientas/generar_madrid.py catalogo-madrid.pdf catalogo-madrid.txt   (txt = pdftotext -layout)
Reutiliza flow.py. Páginas de Madrid (índice del PDF, portada = 0):
  1-9 oficinas · 11-13 sumario · 15 urgencias 24 h · 17-24 urgencias · 25-29 hospitales · 31-184 cuadro capital
  185-376 cuadro de la provincia (por población) · 377-378 Nivel IV · 379-380 mutualidades · 381-422 asistencia nacional
  423-426 cartera · 427-482 índices · 483-494 normas · 495-500 convenio rural.
Las páginas de asistencia nacional (I-XLII) y siguientes llevan otra numeración impresa: se pasa a índice del PDF."""
import sys, os, json, re, html, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdfplumber, flow

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
pdf = pdfplumber.open(sys.argv[1])
TXT = open(sys.argv[2], encoding='utf8').read().split('\f')
VA = json.load(open(REPO + 'datos-valladolid.json'))
VAP = {p[0]: p[1] for s in VA['sec'] for p in s['p']}
E = lambda s: html.escape(s, quote=False)

# columnas fijas: páginas pares 51/178/306, impares 62/189/317
_cols = flow.columns
flow.columns = lambda page, n: ([62, 189, 317] if page.page_number % 2 == 0 else [51, 178, 306]) if n == 3 and 33 <= page.page_number - 1 <= 376 else _cols(page, n)


def tl(num):
    d = re.sub(r'\D', '', num)
    return '<a class="tl" href="tel:%s">%s</a>' % (d, E(num))


def tels_in(text):
    out, last = [], 0
    for m in re.finditer(r'(?<![\d/])(\d{3} ?\d{2,3} ?\d{2,3}(?: ?\d{2})?)(?!\d)', text):
        if len(re.sub(r'\D', '', m.group(1))) != 9:
            continue
        out.append(E(text[last:m.start()])); out.append(tl(m.group(1))); last = m.end()
    out.append(E(text[last:]))
    return ''.join(out)


def cap(s):
    s = s.strip()
    return s[:1].upper() + s[1:].lower()


MIN = {'de', 'del', 'la', 'las', 'los', 'el', 'y'}


ACC = {'Alcala': 'Alcalá', 'Alcorcon': 'Alcorcón', 'Mostoles': 'Móstoles', 'Torrejon': 'Torrejón', 'Alarcon': 'Alarcón', 'Leganes': 'Leganés',
       'Agustin': 'Agustín', 'Martin': 'Martín', 'Sebastian': 'Sebastián', 'Odon': 'Odón', 'Griñon': 'Griñón', 'Baztan': 'Baztán',
       'Salvanes': 'Salvanés', 'Alamo': 'Álamo', 'Rivas-vaciamadrid': 'Rivas-Vaciamadrid', 'Escoria': 'Escorial', 'Pozuelo': 'Pozuelo'}


def town(s):
    w = s.lower().split()
    t = ' '.join(x if (i and x in MIN) else x[:1].upper() + x[1:] for i, x in enumerate(w))
    t = ' '.join(ACC.get(x, x) for x in t.split())
    t = t.replace('San Lorenzo de el Escorial', 'San Lorenzo de El Escorial')
    return 'Madrid capital' if t == 'Madrid' else t


def flow_html(items):
    h, first, prev = [], True, None
    for st, tx in items:
        if st in ('H', 'h', 'r', 'P', 'S'):
            h.append('<div class="%s">%s</div>' % ('fh' + ('' if first else ' gp'), E(tx)))
        elif st == 'B':
            h.append('<div class="%s">%s</div>' % ('fb' + (' gp' if prev != 'B' else ''), E(tx)))
        else:
            h.append('<div class="fl">%s</div>' % tels_in(tx))
        first = False; prev = st
    return '<div class="flow">' + ''.join(h) + '</div>'


def items_of(pn, n=3):
    it = []
    for col in flow.page_lines(pdf.pages[pn], n):
        it += flow.merge(col)
    out = []
    for st, tx in it:  # «917089900 / 901088212» -> dos teléfonos
        if st == 'L' and re.fullmatch(r'(\d{9}\s*/\s*)+\d{9}', tx):
            out += [('L', x) for x in re.findall(r'\d{9}', tx)]
        else:
            out.append((st, tx))
    if 25 <= pn <= 29:  # hospitales: la población va en negrita gris, antes del centro
        out = [('H', tx) if st == 'B' and not CENTRE.match(tx) and j + 1 < len(out) and out[j + 1][0] == 'B' and CENTRE.match(out[j + 1][1]) else (st, tx)
               for j, (st, tx) in enumerate(out)]
    return out


def same(a, b):
    return difflib.SequenceMatcher(None, re.sub(r'\s+', ' ', a), re.sub(r'\s+', ' ', b)).ratio()


def body(pn):
    return '\n'.join(l for l in TXT[pn].splitlines()[1:] if 'Centro Coordinador' not in l)



# ---------------------------------------------------------------- FICHAS
CENTRE = re.compile(r'^(CENTRO|CLINICA|CLÍNICA|HOSPITAL|LABORATORIO|ADESLAS|TELÉFONO|Teléfono|INSTITUTO|POLICL|POLICLÍN|UNIDAD|SANATORIO|FUNDACI|GABINETE|CONSULTORIO|ASOCIACI|RESIDENCIA|SERVICIO|HM |VITHAS|QUIRON|QUIRÓN|AFFIDEA|SANITAS|RUBER)', re.I)
NOTE_B = re.compile(r'(PREVIA PRESCRIPCION|PREVIA PRESCRIPCIÓN|AUTORIZACION|AUTORIZACIÓN|SOLO PROCESOS)')
GROUPS = {'PRUEBAS DIAGNÓSTICAS': 'Pruebas diagnósticas', 'TRATAMIENTOS ESPECIALES': 'Tratamientos especiales',
          'CENTROS HOSPITALARIOS': 'Centros hospitalarios', 'MÉDICOS CONSULTORES': 'Médicos'}
ents = []
ITEMS = {pn: items_of(pn, 2 if pn == 24 else 3) for pn in list(range(19, 30)) + list(range(33, 185)) + list(range(187, 377))}


def norm_s(s):
    s = re.sub(r',?\s*VER TAMBI[ÉE]N.*$', '', s)
    return cap(s)


class Parser:
    def __init__(self, k, z, mode):
        self.k, self.z, self.mode, self.s, self.cp, self.sn = k, z, mode, '', '', []

    def run(self, items, pg):
        i = 0
        while i < len(items):
            st, tx = items[i]
            if st == 'P':
                i += 1; continue
            if st == 'H':
                if tx in GROUPS:
                    self.k, self.s, self.cp, self.sn = GROUPS[tx], '', '', []
                elif self.mode == 'prov':
                    self.z, self.s, self.cp, self.sn = town(tx), '', '', []
                else:
                    self.s, self.cp, self.sn = norm_s(tx), '', []
                i += 1; continue
            if st in ('h', 'r'):
                if re.fullmatch(r'\d{5}', tx):
                    self.cp = tx
                elif tx.upper() in GROUPS:
                    self.k, self.s, self.cp, self.sn = GROUPS[tx.upper()], '', '', []
                else:
                    self.s, self.cp, self.sn = norm_s(tx), '', []
                i += 1; continue
            if st == 'B' and NOTE_B.search(tx):
                self.sn = self.sn + [cap(tx)]; i += 1; continue
            names = []
            while i < len(items) and items[i][0] == 'B' and not NOTE_B.search(items[i][1]):
                names.append(items[i][1]); i += 1
            ls = []
            while i < len(items) and items[i][0] == 'L':
                ls.append(items[i][1]); i += 1
            if not names and not ls:
                i += 1; continue
            names = [y.strip() for x in names for y in x.split(';') if y.strip()]
            c, m = '', []
            for n in names:
                if not c and not m and (CENTRE.match(n) or not flow.PERSON.match(n) and len(names) > 1):
                    c = n
                else:
                    m.append(n)
            if not names and ents and ents[-1]['pg'] in (pg, pg - 1) and not ents[-1]['t'] and ls:
                pass
            d, t, notes, seen = '', [], [], False
            for l in ls:
                if flow.is_tel(l):
                    num = re.sub(r'\D', '', l)
                    if notes and seen:
                        notes[-1] += ': ' + num
                    else:
                        t.append(num)
                    seen = True
                elif not seen and not re.match(r'^(CITA PREVIA|PREVIA CITA|DE L\.|L\.|M\.|X\.|J\.|V\.|LUNES|MARTES|MIERCOLES|MIÉRCOLES|JUEVES|VIERNES|SABADO|SÁBADO|CONSULTA|HORARIO)', l, re.I):
                    d = (d + ' ' + l).strip()
                else:
                    seen = seen or bool(d)
                    notes.append(l)
            k = self.k
            if k == 'Médicos' and self.s.lower().startswith('urgencias'):
                k = 'Urgencias'
            ents.append({'k': k, 'z': self.z, 's': self.s, 'p': [], 'c': c, 'm': m, 'd': d, 't': t,
                         'n': self.sn + notes, 'cp': self.cp, 'pg': pg})


# urgencias (19-24): cabeceras de grupo («URGENCIAS») y localidad en mayúsculas
pu = Parser('Urgencias', 'Madrid capital', 'cap')
for pn in range(19, 25):
    pu.run([x for x in ITEMS[pn] if x[1] not in ('URGENCIAS',)], pn)
# hospitales concertados (25-29): fichas de centros
# hospitales concertados (25-29): se leen las líneas sin unir (dirección, CP, teléfonos, especialidades)
hz, cur = 'Madrid capital', None
for pn in range(25, 30):
    raw = [x for col in flow.page_lines(pdf.pages[pn], 3) for x in col]
    for j, (top, st, tx, x0) in enumerate(raw):
        if st == 'P':
            continue
        nxt = raw[j + 1] if j + 1 < len(raw) else None
        if st == 'H' or (st == 'B' and not CENTRE.match(tx) and nxt and nxt[1] == 'B' and CENTRE.match(nxt[2])):
            hz = town(tx); cur = None; continue
        if st == 'B':
            if cur and not cur['d'] and not cur['t']:
                cur['c'] += ' ' + tx; continue
            cur = {'k': 'Centros hospitalarios', 'z': hz, 's': '', 'p': [], 'c': tx, 'm': [], 'd': '', 't': [], 'n': [], 'cp': '', 'pg': pn}
            ents.append(cur); continue
        if cur is None:
            continue
        tels = re.findall(r'(?<!\d)(\d{9}|\d{2} \d{3} \d{2} \d{2}|\d{3} \d{2} \d{2} \d{2})(?!\d)', tx)
        if tels and re.fullmatch(r'[\d /]+', tx):
            cur['t'] += [re.sub(r'\D', '', t) for t in tels]
        elif not cur['t']:
            cur['d'] = (cur['d'] + ' ' + tx).strip()
        elif cur['n'] and not tx.startswith('Especialidades'):
            cur['n'][-1] += (' ' if cur['n'][-1].endswith(':') else ', ') + tx
        else:
            cur['n'].append(tx)
for e in ents:
    if e['k'] == 'Centros hospitalarios' and e['n']:
        e['n'] = [re.sub(r'hospitalización:?,?\s*', 'hospitalización: ', re.sub(r'régimen de,? hospitalización', 'régimen de hospitalización', ' '.join(e['n'])))]
pc = Parser('Médicos', 'Madrid capital', 'cap')
for pn in range(33, 185):
    pc.run(ITEMS[pn], pn)
pp = Parser('Médicos', '', 'prov')
for pn in range(187, 377):
    pp.run(ITEMS[pn], pn)
for e in ents:
    if e['k'] == 'Centros hospitalarios' and e['pg'] >= 183:
        e['s'] = e['s'] or ''

# urgencias (págs. 19-24): la población se deduce del nombre, de la dirección o de la tabla de hospitales; si no, «Madrid»
import unicodedata as _u, collections
_n = lambda x: _u.normalize('NFD', x.upper()).encode('ascii', 'ignore').decode()
TOWNS = sorted({e['z'] for e in ents if e['z'] not in ('Madrid capital', '')}, key=len, reverse=True)
HOSPZ = {_n(e['c']): e['z'] for e in ents if e['k'] == 'Centros hospitalarios' and e['pg'] < 30}
for e in ents:
    if e['k'] == 'Urgencias' and e['pg'] < 25:
        txt = _n(e['c'] + ' ' + e['d'])
        z = next((t for t in TOWNS if re.search(r'\b' + re.escape(_n(t)) + r'\b', txt)), None)
        if not z:
            z = next((v for k, v in HOSPZ.items() if k in _n(e['c']) or _n(e['c']) in k), None)
        for k2, v2 in (('ADESLAS DENTAL MADRID', 'Madrid capital'), ('TORREJON', 'Torrejón de Ardoz'), ('LAS ROZAS', 'Las Rozas de Madrid')):
            if not z and k2 in txt:
                z = v2
        if not z:  # misma dirección en el cuadro de la capital o de un pueblo
            c = collections.Counter(f['z'] for f in ents if f['k'] != 'Urgencias' and f['d'] and _n(f['d']) == _n(e['d']))
            z = c.most_common(1)[0][0] if c else 'Madrid'
        e['z'] = z

# direcciones que arrastran teléfonos u horarios (líneas unidas en el PDF): se separan
for e in ents:
    m = re.search(r'\s(\d{9})\b', e['d'])
    if m and e['k'] != 'Centros hospitalarios':
        cola = e['d'][m.start():].strip()
        e['d'] = e['d'][:m.start()].strip()
        tels = re.findall(r'\b\d{9}\b', cola)
        e['t'] = e['t'] + [t for t in tels if t not in e['t']]
        resto = re.sub(r'\b\d{9}\b', '', cola).strip()
        if resto:
            e['n'] = e['n'] + [resto]

# erratas del catálogo: se deja el dato y se explica en la nota
for e in ents:
    if e['c'] == 'HOSPITAL SAN RAFAEL' and e['d'] == '91549944':
        e['d'] = ''
        e['n'] = e['n'] + ['El catálogo pone «91549944» (le falta una cifra). El teléfono del Hospital San Rafael en el resto del catálogo es 915649944.']

# ---------------------------------------------------------------- NIVEL IV (377-378, páginas giradas)
import girada
n4 = []
for pn in (377, 378):
    for t in girada.tabla(pdf.pages[pn]):
        for r in t:
            if len(r) < 9 or not r[7] or not re.search(r'\d{9}', r[7].replace(' ', '')):
                continue
            n4.append([x or '' for x in r[:9]] + [pn])
N4H = ('<div class="tw"><table class="t9"><thead><tr><th>Comunidad</th><th>Provincia</th><th>Población</th><th>Profesional / centro</th>'
           '<th>Especialidad</th><th>Domicilio</th><th>C.P.</th><th>Teléfono</th><th>Observaciones</th></tr></thead><tbody>')
n4_html = {377: N4H, 378: N4H}
for r in n4:
    n4_html[r[9]] += '<tr>' + ''.join('<td>%s</td>' % (tels_in(x) if j == 7 else E(x)) for j, x in enumerate(r[:9])) + '</tr>'
    ents.append({'k': 'Atención especializada Nivel IV', 'z': town(r[2]), 's': cap(r[4]), 'p': [], 'c': r[3], 'm': [], 'd': r[5],
                 't': re.findall(r'\d{9}', r[7].replace(' ', '')), 'n': [r[8]] if r[8] else [], 'cp': r[6], 'pg': r[9]})
n4_html = [[pn, h + '</tbody></table></div>'] for pn, h in n4_html.items()]

# ---------------------------------------------------------------- NACIONAL (381-422)
nac_pages, prov = [], {}
for pn in range(383, 423):
    items = []
    for col in flow.page_lines(pdf.pages[pn], 2, nac=True):
        col = [(a, ('r' if b2.startswith('SERVICIOS') else 'P') if b == 'H' else b, b2, c) for a, b, b2, c in col]
        items += flow.merge(col)
    pre = []
    for st, tx in items:
        if st == 'P' and pre and pre[-1][0] == 'P' and tx.startswith('DE '):
            pre[-1] = ('P', pre[-1][1] + ' ' + tx)
        else:
            pre.append((st, tx))
    clean = []
    for st, tx in pre:
        if st == 'h' and tx == '(Cont.)':
            continue
        if st == 'P':
            name = re.sub(r'\s*\(Cont\.\)\s*$', '', tx).strip()
            if '(Cont.)' not in tx and name not in prov:
                prov[name] = pn
            tx = name + (' (cont.)' if '(Cont.)' in tx or name in prov and prov[name] != pn else '')
        clean.append((st, tx))
    nac_pages.append([pn, flow_html(clean)])

# ---------------------------------------------------------------- CARTERA (423-426, giradas)
# filas: especialidad, especificación, niveles 1-4 y una columna por hospital; una X = el hospital da ese servicio
cart = []
for pn in range(424, 427):
    for t in girada.tabla(pdf.pages[pn]):
        if len(t) < 3 or len(t[1]) < 7 or not str(t[1][0]).startswith('Especialidad'):
            continue
        hdr = t[1]
        serv = ''
        for r in t[2:]:
            if r[0]:
                serv = r[0]
            esp = r[1] or ''
            donde = [re.sub(r'\s+', ' ', h.replace('NIVEL', 'Nivel ')) for h, v in zip(hdr[2:], r[2:]) if (v or '').strip() == 'X']
            cart.append([serv, esp, donde, pn])
cart_html = ''.join('<p><b>%s</b>%s<br>%s</p>' % (E(sv), (' · ' + E(e)) if e else '',
                    ('🏥 ' + E(' · '.join(d))) if d else '— Sin centro marcado en el catálogo') for sv, e, d, pn in cart)
cart_intro = ('<h4 class="h">Cartera de servicios</h4><p>Tabla del catálogo de Madrid: para cada especialidad o servicio, qué hospitales o clínicas '
              'concertados lo prestan (en el catálogo, una «X» en su columna). Lo que no tiene centro marcado se presta en centros de referencia '
              '(ver Atención especializada Nivel IV y Asistencia nacional).</p>')

# ---------------------------------------------------------------- CONVENIO RURAL (496-500)
rural = []
for pn in range(496, 501):
    rows = []
    for l in TXT[pn].splitlines():
        if not l.strip() or 'MUNICIPIO' in l or 'DIRECCIÓN' in l or 'CONSULTORIO' in l:
            continue
        p = re.split(r'\s{2,}', l.strip())
        if len(p) == 5:
            rows.append(p)
        elif len(p) == 4 and rows:
            rows.append(p[:3] + [''] + p[3:])
    rural.append([pn, '<div class="tw"><table class="tr"><thead><tr><th>Municipio</th><th>Zona básica de salud</th><th>Dirección centro de salud / consultorio</th><th>Localidad</th><th>Teléfono</th></tr></thead><tbody>' +
                  ''.join('<tr>' + ''.join('<td>%s</td>' % (tels_in(x) if j == 4 else E(x)) for j, x in enumerate(r)) + '</tr>' for r in rows) +
                  '</tbody></table></div><p class="aviso">(*) Exclusivamente asistencia de urgencias.</p>'])


# ---------------------------------------------------------------- ÍNDICES
def roman(s):
    v = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}; t = 0
    for a, b in zip(s, s[1:] + ' '):
        t += -v[a] if b in v and v[b] > v[a] else v[a]
    return t


def fixpg(p):
    if re.fullmatch(r'[IVXLC]+', p):
        return str(380 + roman(p))
    if p.isdigit() and int(p) > 380:
        return str(int(p) + 46)
    return p


def dotted(pn):
    out = []
    for l in TXT[pn].splitlines():
        for part in re.split(r'(?<=\d)\s{4,}(?=\S)', l.strip()):
            m = re.match(r'\s*(.+?)(?:\s*\.\s*){3,}\s*([\dIVXLC\-]+)\s*$', part)
            if m:
                out.append([m.group(1).strip(), fixpg(m.group(2))])
    return out


def index_pages(pns):
    """Índice en 2 columnas; las páginas de una entrada pueden seguir en la línea siguiente."""
    out = []
    for pn in pns:
        pg = pdf.pages[pn]
        for x0, x1 in ((0, pg.width / 2), (pg.width / 2, pg.width)):
            for l in (pg.crop((x0, 70, x1, 600)).extract_text() or '').split('\n'):
                l = l.strip()
                m = re.match(r'(.+?)\s*\.{3,}\s*([\d,\- ]+)$', l)
                if m:
                    out.append([m.group(1).strip(), re.sub(r'\s+', ' ', m.group(2)).replace('- ', '-').strip().rstrip(',')])
                elif out and re.fullmatch(r'[\d,\- ]+', l):
                    out[-1][1] = (out[-1][1] + ', ' + l.strip().rstrip(',')).replace(',,', ',')
    return out


index = index_pages(range(429, 480))
mat = [[x[0], x[1]] for pn in (481, 482) for x in dotted(pn)]
sumario = [x for pn in (11, 12, 13) for x in dotted(pn)]

# ---------------------------------------------------------------- SECCIONES
for pn in range(3, 10):
    ITEMS[pn] = items_of(pn, 2)
contacto1 = ('<p>Catálogo de Servicios Madrid. Delegaciones y oficinas: Príncipe de Vergara, 110 bajo - 28002 Madrid.</p>\n'
             '<p>Horario de invierno: de lunes a jueves de 8:00 a 18:30 h. Viernes de 8:00 a 15:00 h. Horario de verano: de lunes a viernes de 8:00 a 15:00 h.</p>\n'
             '<p>Coordinación general de urgencias 24 h. Urgencias médicas y de enfermería a domicilio. Ambulancias: ' + tl('900 322 237') + '</p>\n'
             '<p>Servicio de atención al cliente 24 h. Autorizaciones telefónicas, información general, contratación de pólizas: ' + tl('900 50 50 40') + ' ' + tl('91 919 18 98') + '</p>\n'
             '<p>Accede a teleconsulta o videoconsulta con tu médico de Adeslas filtrando los resultados de tu búsqueda en el Cuadro Médico desde tu Área Cliente. Consulta el apartado Videoconsulta y servicios de salud en www.segurcaixaadeslas.es</p>')
nohead = lambda it: [x for x in it if x[0] != 'P']
sumario_html = '<h4 class="h">Índice general</h4>' + ''.join('<div class="idx"><span>%s</span><span>%s</span></div>' % (E(n), E(p)) for n, p in sumario)
cover = lambda t, d: '<div class="flow"><div class="fb">%s</div><div class="fl">%s</div></div>' % (E(t), E(d))
sec = [
    {'id': 'contacto', 't': 'Delegaciones y oficinas', 'd': 'Horarios, oficinas de Madrid y atención al cliente',
     'p': [[1, contacto1]] + [[pn, flow_html(nohead(ITEMS[pn]))] for pn in range(3, 10)] + [[501, VAP[121]]]},
    {'id': 'urg24', 't': 'Teléfono de urgencias 24 h', 'd': 'Quién puede llamar, para qué y qué datos dar', 'p': [[15, VAP[7]]]},
    {'id': 'urgencias', 't': 'Servicios de urgencia', 'd': 'Hospitalarias, ambulatorias, dentales, domiciliarias y ambulancias',
     'p': [[17, VAP[9]]] + [[pn, flow_html(ITEMS[pn])] for pn in range(19, 25)]},
    {'id': 'hospitales', 't': 'Clínicas y hospitales concertados', 'd': 'Especialidades en régimen de hospitalización',
     'p': [[pn, flow_html(nohead(ITEMS[pn]))] for pn in range(25, 30)]},
    {'id': 'cuadro', 't': 'Cuadro médico por páginas', 'd': 'Madrid capital, página a página',
     'p': [[31, cover('Cuadro Médico capital de provincia', 'Cuadro médico por especialidad y código postal')]] + [[pn, flow_html(ITEMS[pn])] for pn in range(33, 185)]},
    {'id': 'prov', 't': 'Cuadro médico de la provincia', 'd': 'Por población: Alcalá, Alcorcón, Getafe, Móstoles, Pozuelo…',
     'p': [[185, cover('Cuadro Médico de provincia', 'Poblaciones en orden alfabético')]] + [[pn, flow_html(ITEMS[pn])] for pn in range(187, 377)]},
    {'id': 'nivel4', 't': 'Atención especializada Nivel IV', 'd': 'Comunidad de Madrid', 'p': n4_html},
    {'id': 'mutual', 't': 'Cartera de servicios de referencia 2026', 'd': 'Mutualidades: tratamientos complejos y cirugía robotizada', 'p': [[379, VAP[37]], [380, VAP[38]]]},
    {'id': 'nacional', 't': 'Asistencia nacional', 'd': 'Urgencias y oficinas en el resto de provincias', 'p': [[381, VAP[39]]] + nac_pages},
    {'id': 'cartera', 't': 'Cartera de servicios Madrid', 'd': 'Qué hospitales concertados dan cada servicio', 'p': [[423, cart_intro], [424, cart_html]]},
    {'id': 'normas', 't': 'Información y normas de uso', 'd': 'Concierto, alcance, transporte, reintegros', 'p': [[483 + i, VAP[99 + i]] for i in range(12)]},
    {'id': 'rural', 't': 'Convenio rural', 'd': 'Centros de salud y consultorios por municipio', 'p': [[495, VAP[111]]] + rural},
    {'id': 'sumario', 't': 'Índice general del cuadro', 'd': 'Sumario original', 'p': [[11, sumario_html]]},
]
for a, b in [(15, 7), (17, 9), (381, 39), (501, 121)] + [(483 + i, 99 + i) for i in range(12)] + [(495, 111)]:
    VT = open(sys.argv[2].replace('MADRID', 'VALLADOLID'), encoding='utf8').read().split('\f')
    r = difflib.SequenceMatcher(None, re.sub(r'\s+', ' ', body(a)), re.sub(r'\s+', ' ', '\n'.join(l for l in VT[b].splitlines()[1:] if 'Centro Coordinador' not in l))).ratio()
    assert r > 0.9, (a, b, r)
out = {'ver': '1.0', 'ents': ents, 'index': index, 'mat': mat, 'sec': sec, 'prov': prov}
if not (len(sys.argv) > 3 and sys.argv[3] == 'dump'):
    json.dump(out, open(REPO + 'datos-madrid.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('ents', len(ents), 'index', len(index), 'mat', len(mat), 'prov', len(prov), 'n4', len(n4), 'cartera', len(cart),
          'rural filas', sum(r[1].count('<tr>') - 1 for r in rural), 'KB', os.path.getsize(REPO + 'datos-madrid.json') // 1024)

if __name__ == '__main__' and len(sys.argv) > 3 and sys.argv[3] == 'dump':
    json.dump({'ents': ents, 'n4': n4, 'index': index[:5], 'nidx': len(index), 'mat': mat, 'sum': sumario, 'prov': prov,
               'cart': cart[:60], 'rural': sum(r[1].count('<tr>') - 1 for r in rural)},
              open('/tmp/claude-0/s/404707948451/scratchpad/pdf/dump.json', 'w'), ensure_ascii=False, indent=0)
    print('ents', len(ents), 'n4', len(n4), 'index', len(index), 'mat', len(mat), 'sum', len(sumario), 'prov', len(prov))
