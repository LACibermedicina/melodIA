"""Linha de comando: audio2score gravacao.m4a -o saida/ [opções]"""
import argparse, json, os, sys
from . import transcribe, __version__, asr, render


def main(argv=None):
    ap = argparse.ArgumentParser(prog='audio2score', description='Transcreve áudio (voz cantada ou instrumento solo) para partitura: MusicXML, MIDI, JSON e SVG.')
    ap.add_argument('audio', help='arquivo de áudio (WAV direto; MP3/M4A/OGG/OPUS/FLAC/WEBM/MP4 com ffmpeg)')
    ap.add_argument('-o', '--saida', default='.', help='pasta de saída (padrão: atual)')
    ap.add_argument('-n', '--nome', help='nome base dos arquivos (padrão: nome do áudio)')
    ap.add_argument('-t', '--titulo', help='título da partitura')
    ap.add_argument('--letra', help='letra (texto) para encaixar nas sílabas cantadas; use @arquivo.txt para ler de arquivo')
    ap.add_argument('--reconhecer-letra', action='store_true', help='reconhece a letra com faster-whisper (pip install faster-whisper)')
    ap.add_argument('--modelo', default='base', help='modelo do Whisper: tiny, base, small, medium, large-v3 (padrão base)')
    ap.add_argument('--idioma', default='pt', help='idioma da letra (padrão pt)')
    ap.add_argument('--motor', default='auto', choices=['auto', 'harvest', 'yin'], help='motor de altura (auto: Harvest se pyworld estiver instalado)')
    ap.add_argument('--bpm', type=float, help='força o andamento')
    ap.add_argument('--compasso', default='4/4', help='fórmula de compasso, ex.: 3/4, 6/8 (padrão 4/4)')
    ap.add_argument('--grade', type=float, default=.25, help='menor figura em tempos: .25 semicolcheia (padrão), .5 colcheia')
    ap.add_argument('--acorde-a-cada', type=int, default=2, help='tempos por acorde (2 = meio compasso, 4 = compasso)')
    ap.add_argument('--harmonia', default='auto', choices=['auto', 'melodia', 'audio', 'nenhuma'], help='de onde tirar os acordes')
    ap.add_argument('--detalhe', default='simples', choices=['simples', 'completo'], help='simples (leitura) ou completo (todas as inflexões)')
    ap.add_argument('--vocalises', action='store_true', help='escreve sons sem letra como sílabas neutras (hm, ô, tá)')
    ap.add_argument('--formatos', default='musicxml,midi,json,svg', help='lista: musicxml,midi,json,svg')
    ap.add_argument('--json-stdout', action='store_true', help='imprime o JSON na saída padrão (para integração por pipe)')
    ap.add_argument('-q', '--quieto', action='store_true')
    ap.add_argument('-V', '--version', action='version', version='audio2score ' + __version__)
    a = ap.parse_args(argv)
    letra = a.letra
    if letra and letra.startswith('@'): letra = open(letra[1:], encoding='utf-8').read()
    num, den = (int(v) for v in a.compasso.split('/'))
    prog = None if a.quieto or a.json_stdout else (lambda f, m: print('  %3d%%  %s' % (f * 100, m), file=sys.stderr))
    r = transcribe(a.audio, lyrics=letra, asr=a.reconhecer_letra, asr_model=a.modelo, language=a.idioma, engine=a.motor, bpm=a.bpm,
                   meter=(num, den), grid=a.grade, chord_beats=a.acorde_a_cada, harmony_mode=None if a.harmonia == 'nenhuma' else a.harmonia,
                   title=a.titulo, vocables=a.vocalises, detail=a.detalhe, progress=prog)
    if a.json_stdout:
        print(json.dumps(r.json(), ensure_ascii=False)); return 0
    os.makedirs(a.saida, exist_ok=True)
    base = a.nome or os.path.splitext(os.path.basename(a.audio))[0]
    fm = {f.strip() for f in a.formatos.split(',')}; out = []
    if 'musicxml' in fm: p = os.path.join(a.saida, base + '.musicxml'); open(p, 'w', encoding='utf-8').write(r.musicxml()); out.append(p)
    if 'midi' in fm: p = os.path.join(a.saida, base + '.mid'); open(p, 'wb').write(r.midi()); out.append(p)
    if 'json' in fm: p = os.path.join(a.saida, base + '.json'); open(p, 'w', encoding='utf-8').write(json.dumps(r.json(), ensure_ascii=False, indent=1)); out.append(p)
    if 'svg' in fm: p = os.path.join(a.saida, base + '.svg'); open(p, 'w', encoding='utf-8').write(render.svg(r.d)); out.append(p)
    d = r.d
    if not a.quieto:
        print('%s · %s · %d bpm · %d compassos · %d notas · %d acordes · motor %s%s' % (base, d['tom']['nome_pt'], d['andamento'], d['compassos'], len(d['notas']), len(d['acordes']),
              d['motor_altura'], (' · letra: ' + d['reconhecimento_letra']) if d['reconhecimento_letra'] else ''))
        if d['erro_reconhecimento']: print('aviso: reconhecimento de letra falhou: ' + d['erro_reconhecimento'], file=sys.stderr)
        for p in out: print('  → ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
