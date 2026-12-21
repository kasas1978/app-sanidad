"""Lee tablas de páginas giradas (Nivel IV y cartera de Madrid): pdfplumber las da traspuestas y con el texto al revés.
tabla(page) devuelve las filas en el orden de lectura, con el texto de cada celda reconstruido a partir de los caracteres."""
import re


def _txt(chars):
    if not chars:
        return ''
    nu = sum(not c['upright'] for c in chars) > len(chars) / 2
    lines = []
    if nu:  # texto girado 90º: líneas por x (de izquierda a derecha), letras de abajo arriba
        for c in sorted(chars, key=lambda c: c['x0']):
            if lines and abs(lines[-1][0]['x0'] - c['x0']) < 2.5:
                lines[-1].append(c)
            else:
                lines.append([c])
        out = []
        for l in lines:
            l.sort(key=lambda c: -c['top'])
            s = ''
            for i, c in enumerate(l):
                if i and l[i - 1]['top'] - c['bottom'] > 0.8:
                    s += ' '
                s += c['text']
            out.append(s)
    else:  # texto derecho pero escrito de derecha a izquierda: líneas por top (de abajo arriba)
        for c in sorted(chars, key=lambda c: -c['top']):
            if lines and abs(lines[-1][0]['top'] - c['top']) < 2.5:
                lines[-1].append(c)
            else:
                lines.append([c])
        out = []
        for l in lines:
            l.sort(key=lambda c: -c['x0'])
            s = ''
            for i, c in enumerate(l):
                if i and l[i - 1]['x0'] - c['x1'] > 0.8:
                    s += ' '
                s += c['text']
            out.append(s)
    return re.sub(r'\s+', ' ', ' '.join(out)).strip()


def tabla(page):
    res = []
    for t in page.find_tables():
        cols = []
        for row in t.rows:  # cada «fila» de pdfplumber es una columna real
            col = []
            for bb in row.cells:
                if bb is None:
                    col.append(None); continue
                x0, top, x1, bottom = bb
                ch = [c for c in page.chars if x0 <= (c['x0'] + c['x1']) / 2 <= x1 and top <= (c['top'] + c['bottom']) / 2 <= bottom]
                col.append(_txt(ch))
            cols.append(col)
        cols = cols[::-1]
        res.append([list(r) for r in zip(*cols)])
    return res
