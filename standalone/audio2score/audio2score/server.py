"""Serviço HTTP (só biblioteca padrão) para integrar com outros sistemas.

    python -m audio2score.server --porta 8090          (ou: audio2score-server)

POST /v1/transcrever   corpo = bytes do áudio (qualquer formato aceito)  ou  JSON {"audio_base64": "...", ...opções}
  parâmetros (query string ou campos do JSON):
    formato=json (padrão) | musicxml | midi | svg | zip (todos)
    letra=texto · reconhecer_letra=1 · modelo=base · idioma=pt · motor=auto|harvest|yin · bpm=90 · compasso=3/4
    grade=0.25 · acorde_a_cada=2 · harmonia=auto|melodia|audio|nenhuma · detalhe=simples|completo · titulo=...
GET  /v1/saude         estado, versão, motores disponíveis
GET  /                página de demonstração (enviar/gravar áudio, ver e ouvir a partitura, baixar os arquivos)
  json com incluir=svg,musicxml,midi devolve também a partitura em SVG, o MusicXML e o MIDI (base64) na mesma resposta
Variáveis: A2S_TOKEN (exige "Authorization: Bearer <token>"), A2S_MAX_MB (padrão 60), A2S_CORS (origem permitida, ex.: *),
           A2S_SIMULTANEOS (padrão 1), A2S_MODELS (pasta dos modelos do Whisper).
"""
import argparse, base64, io, json, os, threading, time, traceback, urllib.parse, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import transcribe, __version__, asr, render
from .pitch import _pyworld

TOKEN = os.environ.get('A2S_TOKEN', '')
MAX = int(float(os.environ.get('A2S_MAX_MB', '60')) * 1048576)
CORS = os.environ.get('A2S_CORS', '')
SEM = threading.BoundedSemaphore(int(os.environ.get('A2S_SIMULTANEOS', '1')))
MIME = {'json': 'application/json; charset=utf-8', 'musicxml': 'application/vnd.recordare.musicxml+xml; charset=utf-8',
        'midi': 'audio/midi', 'svg': 'image/svg+xml; charset=utf-8', 'zip': 'application/zip'}


def _opts(q):
    g = lambda k, d=None: (q.get(k) if not isinstance(q.get(k), list) else q.get(k)[0]) if q.get(k) not in (None, '') else d
    comp = str(g('compasso', '4/4')).split('/')
    h = g('harmonia', 'auto')
    return dict(lyrics=g('letra'), asr=str(g('reconhecer_letra', '0')).lower() in ('1', 'true', 'sim'), asr_model=g('modelo', 'base'),
                language=g('idioma', 'pt'), engine=g('motor', 'auto'), bpm=float(g('bpm')) if g('bpm') else None,
                meter=(int(comp[0]), int(comp[1])), grid=float(g('grade', .25)), chord_beats=int(g('acorde_a_cada', 2)),
                harmony_mode=None if h == 'nenhuma' else h, title=g('titulo'), detail=g('detalhe', 'simples'),
                vocables=str(g('vocalises', '0')).lower() in ('1', 'true', 'sim'))


class H(BaseHTTPRequestHandler):
    server_version = 'audio2score/' + __version__

    def log_message(self, f, *a): print('%s %s' % (self.address_string(), f % a), flush=True)

    def _send(self, code, body, ctype='application/json; charset=utf-8', fname=None):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode('utf-8')
        elif isinstance(body, str): body = body.encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
        if fname: self.send_header('Content-Disposition', 'attachment; filename="%s"' % fname)
        if CORS: self.send_header('Access-Control-Allow-Origin', CORS); self.send_header('Access-Control-Allow-Headers', 'Authorization, Content-Type'); self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.end_headers(); self.wfile.write(body)

    def _auth(self):
        if not TOKEN: return True
        if self.headers.get('Authorization', '') == 'Bearer ' + TOKEN: return True
        self._send(401, {'erro': 'token inválido ou ausente'}); return False

    def do_OPTIONS(self): self._send(204, b'')

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path in ('/', '/demo', '/index.html'):
            if os.environ.get('A2S_DEMO', '1') == '0': return self._send(404, {'erro': 'demonstração desativada'})
            html = open(os.path.join(os.path.dirname(__file__), 'demo.html'), encoding='utf-8').read()
            return self._send(200, html, 'text/html; charset=utf-8')
        if u.path in ('/v1/saude', '/health'):
            return self._send(200, {'ok': True, 'versao': __version__, 'motor_altura': 'harvest' if _pyworld() else 'yin', 'reconhecimento_letra': asr.available(), 'token': bool(TOKEN)})
        self._send(404, {'erro': 'não encontrado'})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path not in ('/v1/transcrever', '/v1/transcribe'): return self._send(404, {'erro': 'não encontrado'})
        if not self._auth(): return
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0: return self._send(400, {'erro': 'envie o áudio no corpo da requisição'})
        if n > MAX: return self._send(413, {'erro': 'áudio maior que %d MB' % (MAX // 1048576)})
        body = self.rfile.read(n); q = urllib.parse.parse_qs(u.query)
        if (self.headers.get('Content-Type') or '').startswith('application/json'):
            try: j = json.loads(body)
            except Exception: return self._send(400, {'erro': 'JSON inválido'})
            if not j.get('audio_base64'): return self._send(400, {'erro': 'campo audio_base64 ausente'})
            body = base64.b64decode(j.pop('audio_base64')); q.update({k: [str(v)] for k, v in j.items()})
        fmt = (q.get('formato') or ['json'])[0]
        if fmt not in MIME: return self._send(400, {'erro': 'formato deve ser json, musicxml, midi, svg ou zip'})
        try: opts = _opts(q)
        except Exception as e: return self._send(400, {'erro': 'parâmetro inválido: %s' % e})
        if not SEM.acquire(timeout=600): return self._send(503, {'erro': 'servidor ocupado, tente novamente'})
        try:
            t0 = time.time(); r = transcribe(body, **opts)
        except ValueError as e: return self._send(422, {'erro': str(e)})
        except Exception as e:
            traceback.print_exc(); return self._send(500, {'erro': 'falha na transcrição: %s' % str(e)[:300]})
        finally: SEM.release()
        base = (opts.get('title') or 'transcricao').replace('"', '')[:60]
        if fmt == 'json':
            d = r.json(); inc = set(((q.get('incluir') or [''])[0]).split(','))
            if 'svg' in inc: d['svg'] = render.svg(r.d)
            if 'musicxml' in inc: d['musicxml'] = r.musicxml()
            if 'midi' in inc: d['midi_base64'] = base64.b64encode(r.midi()).decode()
            return self._send(200, d)
        if fmt == 'musicxml': return self._send(200, r.musicxml(), MIME[fmt], base + '.musicxml')
        if fmt == 'midi': return self._send(200, r.midi(), MIME[fmt], base + '.mid')
        if fmt == 'svg': return self._send(200, render.svg(r.d), MIME[fmt])
        z = io.BytesIO()
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(base + '.musicxml', r.musicxml()); zf.writestr(base + '.mid', r.midi())
            zf.writestr(base + '.json', json.dumps(r.json(), ensure_ascii=False, indent=1)); zf.writestr(base + '.svg', render.svg(r.d))
        self._send(200, z.getvalue(), MIME['zip'], base + '.zip')


def main(argv=None):
    ap = argparse.ArgumentParser(prog='audio2score-server')
    ap.add_argument('--host', default=os.environ.get('A2S_HOST', '127.0.0.1')); ap.add_argument('--porta', type=int, default=int(os.environ.get('A2S_PORT', '8090')))
    a = ap.parse_args(argv)
    print('audio2score %s em http://%s:%d  (motor %s, letra %s, token %s)' % (__version__, a.host, a.porta, 'harvest' if _pyworld() else 'yin',
          'sim' if asr.available() else 'não', 'sim' if TOKEN else 'não'), flush=True)
    def _idle():  # libera o Whisper da memória depois de 10 min sem uso
        while True:
            time.sleep(60)
            try: asr.whisper_idle(600)
            except Exception: pass
    threading.Thread(target=_idle, daemon=True).start()
    ThreadingHTTPServer((a.host, a.porta), H).serve_forever()


if __name__ == '__main__':
    main()
