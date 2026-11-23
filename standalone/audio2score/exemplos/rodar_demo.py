"""Exemplo funcional: sobe o serviço com a página de demonstração e abre o navegador.

    python exemplos/rodar_demo.py            (não precisa instalar o pacote; só numpy e scipy)
    python exemplos/rodar_demo.py --porta 9000 --sem-navegador
"""
import argparse, os, sys, threading, time, webbrowser

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from audio2score import server  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--porta', type=int, default=8090)
ap.add_argument('--host', default='127.0.0.1')
ap.add_argument('--sem-navegador', action='store_true')
a = ap.parse_args()
url = 'http://%s:%d/' % ('localhost' if a.host in ('127.0.0.1', '0.0.0.0') else a.host, a.porta)
if not a.sem_navegador:
    threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True).start()
print('Demonstração em ' + url + '  (Ctrl+C para encerrar)')
try:
    server.main(['--host', a.host, '--porta', str(a.porta)])
except KeyboardInterrupt:
    print('\nencerrado')
