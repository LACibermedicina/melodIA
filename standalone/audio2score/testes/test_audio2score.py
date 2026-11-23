"""Testes do audio2score: python -m unittest discover -s testes   (ou pytest testes)

Gera uma "voz cantada" sintética (harmônicos, vibrato, consoantes entre sílabas) com melodia e ritmo conhecidos
e confere: notas, ritmo, tom, acordes, letra encaixada, MusicXML válido (durações por compasso), MIDI legível e HTTP."""
import io, json, os, struct, sys, threading, unittest, urllib.request, wave, xml.etree.ElementTree as ET
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import audio2score as A  # noqa: E402

FS = 16000
BPM = 96
# Dó maior: "Can-ta a vi-da com a-le-gri-a" (sílaba, MIDI, tempos)
MEL = [('can', 64, 1), ('ta', 65, 1), ('a', 67, 1), ('vi', 67, 1), ('da', 69, 2), ('com', 67, 1), ('a', 65, 1),
       ('le', 64, 1), ('gri', 62, 1), ('a', 60, 2), ('ô', 64, .5), ('ô', 67, .5), ('ô', 72, 3)]
LETRA = 'Canta a vida com alegria'


def voz(mel=MEL, bpm=BPM, fs=FS, lead=.5):
    spb = 60 / bpm; out = [np.zeros(int(lead * fs))]; ph = 0.0
    for _, m, b in mel:
        n = int(b * spb * fs); gap = int(.045 * fs)   # consoante: pequeno silêncio no início da sílaba
        t = np.arange(n - gap) / fs; f = 440 * 2 ** ((m - 69) / 12) * (1 + .006 * np.sin(2 * np.pi * 5.5 * t))
        p = ph + 2 * np.pi * np.cumsum(f) / fs; ph = p[-1]
        x = sum(a * np.sin(k * p) for k, a in ((1, 1), (2, .5), (3, .3), (4, .15)))
        env = np.minimum(1, np.minimum(t / .03, (t[-1] - t + 1e-3) / .04))
        out += [np.zeros(gap), .25 * x * env]
    out.append(np.zeros(int(.6 * fs)))
    x = np.concatenate(out); return x + np.random.default_rng(1).normal(0, .002, len(x))


def wav_bytes(x, fs=FS):
    b = io.BytesIO()
    with wave.open(b, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fs); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
    return b.getvalue()


class TestA2S(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = voz(); cls.wav = wav_bytes(cls.x)
        cls.r = A.transcribe(cls.wav, lyrics=LETRA, engine='yin', title='Teste', detail='completo')

    def test_notas(self):
        got = [n['midi'] for n in self.r['notas']]
        want = [m for _, m, _ in MEL]
        # a sequência de alturas (sem repetições coladas) deve coincidir
        dedup = lambda L: [v for i, v in enumerate(L) if i == 0 or v != L[i - 1]]
        self.assertEqual(dedup(got), dedup(want), got)

    def test_ritmo_tom(self):
        self.assertLess(abs(self.r['andamento'] - BPM), 3, self.r['andamento'])
        self.assertEqual(self.r['tom']['nome'], 'C')
        durs = [n['duracao'] for n in self.r['notas']]
        self.assertAlmostEqual(sum(durs), sum(b for _, _, b in MEL), delta=1.0)

    def test_letra(self):
        sil = [n['silaba'] for n in self.r['notas'] if n['tipo'] == 'silaba']
        self.assertEqual(' '.join(sil), 'can ta a vi da com a le gri a')

    def test_palavras_com_tempo(self):
        # palavras com início/fim (formato do Whisper ou de outro reconhecedor) encaixam sílaba a sílaba
        spb = 60 / BPM; t = .5; pal = []; idx = 0
        for w, n in (('Canta', 2), ('a', 1), ('vida', 2), ('com', 1), ('alegria', 4)):
            d = sum(b for _, _, b in MEL[idx:idx + n]) * spb; pal.append({'w': w, 'start': round(t, 3), 'end': round(t + d - .05, 3)}); t += d; idx += n
        r = A.transcribe(self.wav, words=pal, engine='yin', detail='completo')
        sil = [n['silaba'] for n in r['notas'] if n['tipo'] == 'silaba']
        self.assertEqual(' '.join(sil), 'can ta a vi da com a le gri a')
        self.assertEqual([n['tipo'] for n in r['notas']][-3:], ['efeito'] * 3)   # "ô ô ô" sem letra = efeito vocal

    def test_acordes(self):
        nomes = [c['nome'] for c in self.r['acordes']]
        self.assertTrue(nomes, 'sem acordes')
        self.assertIn(nomes[-1], ('C', 'G', 'G7'))  # termina na tônica ou dominante
        self.assertTrue(set(nomes) <= {'C', 'Dm', 'Em', 'F', 'G', 'G7', 'Am', 'B°', 'D7', 'E7', 'A7', 'C7', 'Fm', 'Bb'}, nomes)

    def test_musicxml(self):
        root = ET.fromstring(self.r.musicxml().split('\n', 2)[2])
        for part in root.findall('part'):
            div = int(part.find('measure/attributes/divisions').text); beats = int(part.find('measure/attributes/time/beats').text)
            for m in part.findall('measure'):
                tot = {}
                for e in m.findall('note'):
                    if e.find('grace') is not None or e.find('chord') is not None: continue
                    st = e.findtext('staff', '1'); tot[st] = tot.get(st, 0) + int(e.find('duration').text)
                for st, v in tot.items(): self.assertEqual(v, beats * div, 'compasso %s pauta %s' % (m.get('number'), st))
        self.assertEqual(len(root.findall('.//lyric')), 10)
        self.assertTrue(root.findall('.//harmony'))

    def test_midi(self):
        b = self.r.midi(); self.assertEqual(b[:4], b'MThd')
        fmt, nt, ppq = struct.unpack('>HHH', b[8:14]); self.assertEqual((fmt, nt), (1, 3))

    def test_formatos_entrada(self):
        # WAV 44,1 kHz estéreo e array numpy dão o mesmo resultado
        from audio2score.audio import resample
        x44 = resample(self.x, FS, 44100); st = np.stack([x44, x44], 1)
        r2 = A.transcribe(st, sr=44100, engine='yin', detail='completo')
        self.assertEqual([n['midi'] for n in r2['notas']][:6], [n['midi'] for n in self.r['notas']][:6])

    def test_svg_e_json(self):
        s = A.render.svg(self.r.d); self.assertTrue(s.startswith('<svg') and s.rstrip().endswith('</svg>'))
        json.dumps(self.r.json())

    def test_http(self):
        from audio2score import server
        srv = server.ThreadingHTTPServer(('127.0.0.1', 0), server.H); port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            s = json.load(urllib.request.urlopen('http://127.0.0.1:%d/v1/saude' % port)); self.assertTrue(s['ok'])
            html = urllib.request.urlopen('http://127.0.0.1:%d/' % port).read().decode('utf-8'); self.assertIn('audio2score', html)
            req = urllib.request.Request('http://127.0.0.1:%d/v1/transcrever?formato=json&incluir=svg,musicxml,midi&motor=yin' % port, data=self.wav, method='POST')
            d = json.load(urllib.request.urlopen(req, timeout=120)); self.assertTrue(d['svg'].startswith('<svg') and d['musicxml'].startswith('<?xml') and d['midi_base64'])
            req = urllib.request.Request('http://127.0.0.1:%d/v1/transcrever?formato=json&motor=yin' % port, data=self.wav, method='POST')
            d = json.load(urllib.request.urlopen(req, timeout=120)); self.assertEqual(d['tom']['nome'], 'C')
            req = urllib.request.Request('http://127.0.0.1:%d/v1/transcrever?formato=zip&motor=yin' % port, data=self.wav, method='POST')
            z = urllib.request.urlopen(req, timeout=120).read(); self.assertEqual(z[:2], b'PK')
        finally:
            srv.shutdown()


if __name__ == '__main__':
    unittest.main(verbosity=2)
