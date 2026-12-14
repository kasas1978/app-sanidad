"""Extrae páginas en columnas (cuadro médico, urgencias, asistencia nacional) usando la fuente de cada línea."""
import pdfplumber, re

BLUE = (0.0, 0.622, 0.892)


def style(ch, nac=False):
    f = ch['fontname'].split('+')[-1]
    col = tuple(round(x, 3) for x in (ch.get('non_stroking_color') or ()))
    blue = len(col) == 3 and abs(col[2] - 0.892) < 0.05
    sz = round(ch['size'], 1)
    if blue and sz >= 11.5:
        return 'P'          # provincia (asistencia nacional)
    if blue and sz >= 9.5:
        return 'H'          # especialidad / sección
    if blue and 'Bold' in f:
        return 'h'          # subtítulo azul (CP, subsección)
    if blue:
        return 'r'          # azul regular (subtítulo)
    if 'Bold' in f:
        return 'S' if (nac and sz >= 7.9) else 'B'          # nombre (centro o profesional)
    return 'L'              # dirección, teléfono, nota


def columns(page, n):
    """Devuelve los x de inicio de las n columnas."""
    from collections import Counter
    ws = [w for w in page.extract_words() if 50 < w['top'] < 575]
    c = Counter(round(w['x0']) for w in ws)
    starts = []
    for x, k in sorted(c.items(), key=lambda t: -t[1]):
        if all(abs(x - s) > 80 for s in starts):
            starts.append(x)
        if len(starts) == n:
            break
    return sorted(starts)


def page_lines(page, ncols, nac=False):
    """Lista de columnas; cada una es lista de (top, estilo, texto, x0)."""
    if nac:
        sv = sorted(w['x0'] for w in page.extract_words() if w['text'] == 'SERVICIOS' and w['top'] < 80)
        starts = [round(sv[0]), round(sv[-1])]
    else:
        starts = columns(page, ncols)
    bounds = [s - 4 for s in starts] + [10000]
    chars = [c for c in page.chars if 50 < c['top'] < 575 and c.get('upright', True) and c['text'].strip() != '✂']
    cols = [[] for _ in starts]
    for c in chars:
        for i in range(ncols):
            if bounds[i] <= c['x0'] < bounds[i + 1]:
                cols[i].append(c)
                break
    out = []
    for cc in cols:
        cc.sort(key=lambda c: (round(c['top']), c['x0']))
        rows = []
        for c in cc:
            if rows and abs(rows[-1][0]['top'] - c['top']) < 2.5:
                rows[-1].append(c)
            else:
                rows.append([c])
        lines = []
        for r in rows:
            r.sort(key=lambda c: c['x0'])
            # separa trozos por huecos grandes (p. ej. teléfono a la derecha en asistencia nacional)
            segs = [[r[0]]]
            for a, b in zip(r, r[1:]):
                if b['x0'] - a['x1'] > 12:
                    segs.append([b])
                else:
                    segs[-1].append(b)
            for s in segs:
                txt = ''
                for i, c in enumerate(s):
                    if i and c['x0'] - s[i - 1]['x1'] > 1.2:
                        txt += ' '
                    txt += c['text']
                txt = re.sub(r'\s+', ' ', txt).strip()
                if txt:
                    lines.append((s[0]['top'], style(s[0], nac), txt, s[0]['x0']))
        out.append(lines)
    return out


PERSON = re.compile(r'^(DR\.|DRA\.|SR\.|SRA\.|D\.|DÑA\.)\s')
TEL = re.compile(r'^\d{3} ?\d{2,3} ?\d{2,3} ?\d{0,3}$')


def is_tel(s):
    return bool(TEL.match(s)) and len(re.sub(r'\D', '', s)) == 9


def merge(lines):
    """Une líneas partidas del mismo bloque. Devuelve lista de (estilo, texto)."""
    out = []
    for top, st, tx, x in lines:
        if out:
            pst, ptx, ptop = out[-1]
            gap = top - ptop
            same = pst == st and gap < 12.5
            join = False
            if same:
                if st in ('H', 'r', 'P', 'S'):
                    join = True
                elif st == 'h':
                    join = not re.fullmatch(r'\d{5}', tx) and not re.fullmatch(r'\d{5}', ptx)
                elif st == 'B':
                    join = not PERSON.match(tx) and not ptx.startswith('CENTRO MEDICO PAMA') and not re.match(r'^(CENTRO|CLINICA|HOSPITAL|LABORATORIO)', tx)
                    # «CENTRO MEDICO» + «ASISTENCIAL» sí se unen; centro + «DR.» no
                elif st == 'L':
                    join = not is_tel(tx) and not is_tel(ptx) and not re.match(r'^(CITA PREVIA|PREVIA CITA)', tx) \
                        and not re.match(r'^(CITA PREVIA|PREVIA CITA)\.?$', ptx)
            if join:
                sep = '' if ptx.endswith('-') and not ptx.endswith(' -') else ' '
                out[-1] = (st, ptx + sep + tx, top)
                continue
        out.append((st, tx, top))
    return [(s, t) for s, t, _ in out]
