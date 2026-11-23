"""Partitura em SVG (pré-visualização sem programas externos): melodia com cifras, letra e ornamentos,
e uma pauta de harmonia (acordes + baixo). Para editar/imprimir com qualidade, use o MusicXML."""
from xml.sax.saxutils import escape
from .musicxml import _pieces, _spell
from .harmony import SHARP, FLAT

NAT = {'C': 0, 'D': 1, 'E': 2, 'F': 3, 'G': 4, 'A': 5, 'B': 6}
SP = 8  # distância entre linhas da pauta


def _staff_y(m, sharps, clef):
    st, al, oc = _spell(m, sharps)
    d = oc * 7 + NAT[st]
    ref = 4 * 7 + 6 if clef == 'G' else 3 * 7 + 1  # linha do meio: Si4 (sol) / Ré3 (fá)
    return -(d - ref) * SP / 2, al


def _note(x, y0, m, v, t, dot, sharps, clef, key_acc, color='#1d1a17', show_acc=True):
    dy, al = _staff_y(m, sharps, clef); y = y0 + 2 * SP + dy; s = ''
    st = _spell(m, sharps)[0]
    for L in range(1, 8):  # linhas suplementares
        for sgn in (1, -1):
            ly = y0 + 2 * SP + sgn * (2 * SP + L * SP)
            if (sgn > 0 and y >= ly - .1) or (sgn < 0 and y <= ly + .1): s += '<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" class="l"/>' % (x - 8, x + 8, ly, ly)
    if show_acc and al != key_acc.get(st, 0):
        s += '<text x="%.1f" y="%.1f" class="acc">%s</text>' % (x - 15, y + 4, {1: '♯', -1: '♭', 0: '♮'}[al])
    hol = t in ('whole', 'half')
    s += '<ellipse cx="%.1f" cy="%.1f" rx="5.2" ry="3.8" transform="rotate(-20 %.1f %.1f)" %s/>' % (x, y, x, y, 'fill="none" stroke="%s" stroke-width="1.5"' % color if hol else 'fill="%s"' % color)
    if t != 'whole':
        up = y >= y0 + 2 * SP; sx = x + 4.6 if up else x - 4.6; ey = y - 26 if up else y + 26
        s += '<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s" stroke-width="1.2"/>' % (sx, sx, y, ey, color)
        for f in range({'eighth': 1, '16th': 2, '32nd': 3}.get(t, 0)):
            fy = ey + (f * 6 if up else -f * 6)
            s += '<path d="M%.1f %.1f q8 6 6 14" fill="none" stroke="%s" stroke-width="1.6"/>' % (sx, fy, color) if up else '<path d="M%.1f %.1f q8 -6 6 -14" fill="none" stroke="%s" stroke-width="1.6"/>' % (sx, fy, color)
    if dot: s += '<circle cx="%.1f" cy="%.1f" r="1.6" fill="%s"/>' % (x + 9, y - (2 if int(round(dy / (SP / 2))) % 2 == 0 else 0), color)
    return s, y


def _rest(x, y0, v):
    if v >= 4: return '<rect x="%.1f" y="%.1f" width="10" height="4" fill="#1d1a17"/>' % (x - 5, y0 + SP)
    if v >= 2: return '<rect x="%.1f" y="%.1f" width="10" height="4" fill="#1d1a17"/>' % (x - 5, y0 + 2 * SP - 4)
    if v >= 1: return '<path d="M%.1f %.1f l5 6 -5 6 5 6 q-8 -2 -3 7" fill="none" stroke="#1d1a17" stroke-width="2"/>' % (x - 2, y0 + 6)
    n = 1 if v >= .5 else 2
    s = '<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="#1d1a17" stroke-width="1.3"/>' % (x + 2, x - 2, y0 + 10, y0 + 26)
    for k in range(n): s += '<circle cx="%.1f" cy="%.1f" r="2.4" fill="#1d1a17"/><path d="M%.1f %.1f l6 -3" stroke="#1d1a17"/>' % (x - 2 + k * 2, y0 + 11 + k * 6, x - 2 + k * 2, y0 + 11 + k * 6)
    return s


def svg(res, bars_per_line=4, width=1100, title=None, harmony_staff=True):
    key = res['tom']; sharps = key['sustenidos']; f = key['fifths']; meter = res['compasso'][0]
    o8 = 12 if res.get('clave_oitava') else 0  # clave de sol oitavada: escreve uma oitava acima
    order = 'FCGDAEB' if f > 0 else 'BEADGCF'
    key_acc = {c: (1 if f > 0 else -1) for c in order[:abs(f)]}
    notes = sorted(res['notas_q'], key=lambda n: n['b']); chords = res.get('acordes_q', []) if harmony_staff else []
    bars = res['compassos']; lines = (bars + bars_per_line - 1) // bars_per_line
    sys_h = 150 + (90 if chords else 0); top = 70
    left = 70 + abs(f) * 9 + 26; bw = (width - left - 20) / bars_per_line
    H = top + lines * sys_h + 20
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="Georgia,serif">' % (width, H, width, H),
         '<style>.l{stroke:#5b524a;stroke-width:1}.acc{font-size:15px}.ly{font:12px system-ui,sans-serif;text-anchor:middle}.ch{font:bold 13px system-ui,sans-serif}.mn{font:10px system-ui;fill:#8a7f76}.cl{font-size:40px}</style>',
         '<rect width="100%" height="100%" fill="#fffdf9"/>',
         '<text x="%d" y="34" text-anchor="middle" font-size="22">%s</text>' % (width // 2, escape(title or res.get('titulo') or 'Transcrição')),
         '<text x="%d" y="56" text-anchor="middle" class="mn">%s · %s · ♩ = %d · %d compassos</text>' % (width // 2, escape(key['nome_pt']), '%d/%d' % tuple(res['compasso']), round(res['andamento']), bars)]
    ksig = {'G': ([38, 35, 39, 36, 33, 37, 34], [34, 37, 33, 36, 32, 35, 31]), 'F': ([36, 33, 37, 34, 31, 35, 32], [32, 35, 31, 34, 30, 33, 29])}
    for li in range(lines):
        y0 = top + li * sys_h + 30; y1 = y0 + 90
        staves = [(y0, 'G')] + ([(y1, 'G'), (y1 + 58, 'F')] if chords else [])
        for k, (yy, cl) in enumerate(staves):
            if k == 2: yy = y1 + 58
            for i in range(5): o.append('<line x1="20" x2="%d" y1="%.1f" y2="%.1f" class="l"/>' % (width - 20, yy + i * SP, yy + i * SP))
            o.append('<text x="22" y="%.1f" class="cl">%s</text>' % (yy + (30 if cl == 'G' else 24), '𝄞' if cl == 'G' else '𝄢'))
            if cl == 'G' and k == 0 and res.get('clave_oitava'): o.append('<text x="36" y="%.1f" class="mn" font-weight="bold">8</text>' % (yy + 44))
            ref = ksig[cl][0 if f > 0 else 1]
            for j in range(abs(f)):
                st = ref[j]; o.append('<text x="%.1f" y="%.1f" class="acc">%s</text>' % (52 + j * 9, yy + 2 * SP - (st - 34) * SP / 2 + 4, '♯' if f > 0 else '♭'))
            if li == 0: o.append('<text x="%.1f" y="%.1f" font-size="17" font-weight="bold">%d</text><text x="%.1f" y="%.1f" font-size="17" font-weight="bold">%d</text>' % (left - 20, yy + 15, meter, left - 20, yy + 31, res['compasso'][1]))
        if chords: o.append('<line x1="20" x2="20" y1="%.1f" y2="%.1f" stroke="#1d1a17" stroke-width="2"/>' % (y1, y1 + 58 + 4 * SP))
        for b in range(bars_per_line + 1):
            bi = li * bars_per_line + b
            if bi > bars: break
            x = left + b * bw
            o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="#1d1a17" stroke-width="%s"/>' % (x, x, y0, y0 + 4 * SP, 2.5 if bi == bars else 1))
            if chords: o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="#1d1a17" stroke-width="%s"/>' % (x, x, y1, y1 + 58 + 4 * SP, 2.5 if bi == bars else 1))
            if b < bars_per_line and bi < bars: o.append('<text x="%.1f" y="%.1f" class="mn">%d</text>' % (x + 2, y0 - 26, bi + 1))
        a0 = li * bars_per_line * meter; a1 = min(bars, (li + 1) * bars_per_line) * meter
        X = lambda b: left + (b - a0) / meter * bw + 12
        pos = a0; lasty = {}
        for n in notes + [None]:
            b0 = n['b'] if n else a1
            if b0 > pos + 1e-6 and pos < a1:
                e = min(b0, a1); p = pos
                while p < e - 1e-6:
                    bar_end = (int(p // meter) + 1) * meter; seg = min(e, bar_end) - p
                    for v, t, dot in _pieces(seg, p % meter):
                        o.append(_rest(X(p), y0, v)); p += v
            if n is None: break
            if n['b'] + n['q'] <= a0 or n['b'] >= a1: pos = max(pos, n['b'] + n['q']); continue
            s0 = max(n['b'], a0); s1 = min(n['b'] + n['q'], a1); p = s0; first = True
            for g in (n.get('grace') or [])[:2] if n['b'] >= a0 else []:
                ss, _ = _note(X(p) - 11, y0, int(g) + o8, .25, 'eighth', 0, sharps, 'G', key_acc, '#7d746c', False); o.append('<g transform="translate(0 0) scale(1)">%s</g>' % ss.replace('rx="5.2" ry="3.8"', 'rx="3.4" ry="2.6"'))
            prev = None
            while p < s1 - 1e-6:
                bar_end = (int(p // meter) + 1) * meter; seg = min(s1, bar_end) - p
                for v, t, dot in _pieces(seg, p % meter):
                    ss, y = _note(X(p), y0, n['m'] + o8, v, t, dot, sharps, 'G', key_acc, show_acc=first)
                    o.append(ss)
                    if prev: o.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f" fill="none" stroke="#1d1a17" stroke-width="1.1"/>' % (prev[0] + 6, prev[1] + 6, (prev[0] + X(p)) / 2, prev[1] + 13, X(p) - 6, y + 6))
                    if first:
                        if n.get('s'):
                            txt = n['s'] if n.get('kind') != 'efeito' else '(' + n['s'] + ')'
                            hy = '' if n.get('wf', True) or n.get('kind') == 'efeito' else '-'
                            o.append('<text x="%.1f" y="%.1f" class="ly">%s%s</text>' % (X(p), y0 + 4 * SP + 34, escape(txt), hy))
                        orn = set(n.get('orn') or [])
                        mark = ' '.join(k for k, z in (('↗', 'scoop'), ('↘', 'fall'), ('〰', 'vib')) if z in orn)
                        if mark: o.append('<text x="%.1f" y="%.1f" class="mn" text-anchor="middle" fill="#2e86de">%s</text>' % (X(p), min(y0 - 8, y - 14), mark))
                    prev = (X(p), y); first = False; p += v
            pos = max(pos, n['b'] + n['q'])
        for c in chords:
            if c['b'] + c['q'] <= a0 or c['b'] >= a1: continue
            p = max(c['b'], a0); s1 = min(c['b'] + c['q'], a1)
            if c['b'] >= a0 or p % meter == 0: o.append('<text x="%.1f" y="%.1f" class="ch">%s</text>' % (X(p) - 4, y0 - 12, escape(c['nome'])))
            while p < s1 - 1e-6:
                bar_end = (int(p // meter) + 1) * meter; seg = min(s1, bar_end) - p
                for v, t, dot in _pieces(seg, p % meter):
                    for mm in c['vozes']: o.append(_note(X(p), y1, mm, v, t, dot, sharps, 'G', key_acc, '#4a3f8f', False)[0])
                    o.append(_note(X(p), y1 + 58, c['baixo'], v, t, dot, sharps, 'F', key_acc, '#4a3f8f', False)[0]); p += v
    o.append('</svg>')
    return '\n'.join(o)
