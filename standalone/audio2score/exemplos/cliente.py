"""Dois jeitos de integrar em Python: como biblioteca (no mesmo processo) ou chamando o serviço HTTP."""
import json, sys, urllib.request

AUDIO = sys.argv[1] if len(sys.argv) > 1 else 'gravacao.m4a'

# 1) Biblioteca
from audio2score import transcribe
r = transcribe(AUDIO, lyrics=None, harmony_mode='auto', detail='simples')
print(r['tom']['nome_pt'], r['andamento'], 'bpm', len(r['notas']), 'notas')
for c in r['acordes'][:8]: print('compasso', c['compasso'], 'tempo', c['tempo'], c['nome'], c['notas'])
open('partitura.musicxml', 'w', encoding='utf-8').write(r.musicxml(title='Minha música'))
open('melodia.mid', 'wb').write(r.midi())

# 2) Serviço HTTP
req = urllib.request.Request('http://127.0.0.1:8090/v1/transcrever?formato=json', data=open(AUDIO, 'rb').read(), method='POST')
# req.add_header('Authorization', 'Bearer SEU_TOKEN')
dados = json.load(urllib.request.urlopen(req, timeout=900))
print(dados['tom']['nome'], [n['nota'] for n in dados['notas'][:12]])
