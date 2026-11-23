# audio2score — áudio para partitura

O audio2score é o módulo de transcrição do **MelodIA Orquestra**, separado do app para ser usado em outros sistemas. Ele recebe uma gravação (voz cantada, assobio ou instrumento solo) e devolve:

- **Melodia**: notas com início, duração, altura e compasso, quantizadas numa grade (semicolcheia por padrão).
- **Letra alinhada**: cada sílaba na nota em que é cantada, com melismas e efeitos vocais (sons sem palavra) marcados. A letra pode ser informada, vir com o tempo de cada palavra ou ser reconhecida pelo Whisper.
- **Ornamentos**: deslize de entrada (*scoop*), queda (*fall*), vibrato e notas de graça (apojaturas com menos de 80 ms). Eles ficam presos à nota principal em vez de virar notas novas.
- **Ritmo**: andamento, fase do pulso, compassos e fórmula de compasso.
- **Harmonia**: tom (perfis de Krumhansl-Kessler) e acordes por meio compasso ou compasso inteiro. Os acordes saem da melodia combinada com o cromagrama do áudio, escolhidos por Viterbi com progressões funcionais (ii–V–I, dominantes secundárias que resolvem…). Cada acorde vem com as vozes para piano (baixo + acorde em posição fechada, com condução de vozes).

**Formatos de saída**

| Formato | Conteúdo |
| --- | --- |
| **MusicXML 4.0** | Parte 1: melodia com letra, cifras, ornamentos e notas de graça. Parte 2: piano com acordes (clave de sol) e baixo (clave de fá). Abre no MuseScore, Finale, Sibelius, Dorico, flat.io, Noteflight e music21. |
| **MIDI** (SMF tipo 1) | Faixas de tempo, melodia (com a letra em eventos de letra) e harmonia (com os nomes dos acordes). |
| **JSON** | Todos os dados, para o seu sistema usar direto. |
| **SVG** | Pré-visualização da partitura, sem programas externos. |

Só depende de **numpy** e **scipy**. O resto é opcional:

| Opcional | Para quê |
| --- | --- |
| `pyworld` | Altura com o Harvest (WORLD), mais estável em voz cantada. Sem ele, entra o YIN próprio do pacote, que concorda com o Harvest em 91% dos quadros (diferença menor que 1 semitom) e roda cerca de 20× mais rápido. |
| `faster-whisper` | Reconhece a letra com o tempo de cada palavra (`--reconhecer-letra`). |
| `ffmpeg` (programa) | Lê MP3, M4A/AAC (áudio do WhatsApp), OGG/OPUS, FLAC, WEBM e MP4. WAV é lido sem ele. |

## Exemplo funcional (demonstração no navegador)

```bash
cd audio2score
python exemplos/rodar_demo.py          # só precisa de numpy e scipy; abre http://localhost:8090
```

Na página você:
- solta um áudio (MP3, M4A do WhatsApp, WAV…), grava pelo microfone ou usa o **exemplo sintético**;
- informa a letra e as opções, se quiser, e clica em **Transcrever**;
- vê a partitura (melodia com letra, ornamentos, cifras e pauta de piano), os acordes com a função e a tabela de notas;
- **ouve a transcrição** sintetizada (melodia e acordes, com volume para cada um) e compara com o original;
- baixa **MusicXML, MIDI, JSON e SVG**;
- copia o comando `curl` e o código Python da mesma transcrição, na aba **Como chamar pela API**.

O navegador converte o áudio para WAV de 16 kHz antes de enviar, então o servidor não precisa do ffmpeg para a demonstração. A página também é servida por `audio2score-server` na rota `/`; para desativá-la, use `A2S_DEMO=0`.

## Instalação

```bash
pip install ./audio2score                    # básico (numpy + scipy)
pip install "./audio2score[qualidade]"       # + pyworld (Harvest)
pip install "./audio2score[completo]"        # + pyworld + faster-whisper (letra)
```

Requisitos: Python 3.9 ou mais novo. Para áudios que não são WAV, também o `ffmpeg` (`apt install ffmpeg`).

## 1. Linha de comando

```bash
audio2score gravacao.m4a -o saida/ -t "Minha música"
# → saida/gravacao.musicxml  gravacao.mid  gravacao.json  gravacao.svg

audio2score gravacao.m4a --letra "Canta a vida com alegria" -o saida/     # letra informada
audio2score gravacao.m4a --letra @letra.txt -o saida/                      # letra de um arquivo
audio2score gravacao.m4a --reconhecer-letra --modelo small -o saida/       # Whisper
audio2score valsa.wav --compasso 3/4 --acorde-a-cada 3 --bpm 120 -o saida/
audio2score gravacao.wav --json-stdout | jq '.acordes[].nome'              # integração por pipe
```

| Opção | Padrão | Descrição |
| --- | --- | --- |
| `--letra` | — | Letra para encaixar nas sílabas cantadas (`@arquivo.txt` para ler de arquivo). |
| `--reconhecer-letra`, `--modelo`, `--idioma` | não, `base`, `pt` | Reconhecimento da letra com faster-whisper. |
| `--motor` | `auto` | `harvest` (pyworld), `yin` ou `auto` (Harvest se estiver instalado). |
| `--bpm` | estimado | Força o andamento. |
| `--compasso` | `4/4` | Fórmula de compasso. |
| `--grade` | `.25` | Menor figura, em tempos: `.25` = semicolcheia, `.5` = colcheia. |
| `--acorde-a-cada` | `2` | Tempos por acorde. |
| `--harmonia` | `auto` | `auto` (melodia + áudio), `melodia`, `audio` ou `nenhuma`. |
| `--detalhe` | `simples` | `simples`: as inflexões curtas da mesma sílaba viram parte da nota principal, para ler. `completo`: cada patamar de altura vira nota, para análise. |
| `--vocalises` | não | Escreve os sons sem letra como sílabas neutras (hm, ô, tá). |
| `--formatos` | todos | `musicxml,midi,json,svg`. |

## 2. Biblioteca Python

```python
from audio2score import transcribe

r = transcribe('gravacao.m4a', lyrics='Canta a vida com alegria', title='Minha música')
r['tom']['nome_pt'], r['andamento'], r['compassos']      # 'Lá maior', 82.0, 34
for n in r['notas'][:5]: print(n['compasso'], n['tempo'], n['nota'], n['silaba'], n['ornamentos'])
for c in r['acordes'][:4]: print(c['compasso'], c['nome'], c['funcao'], c['notas'])

xml = r.musicxml()          # texto MusicXML
mid = r.midi()              # bytes MIDI
dados = r.json()            # dicionário (o mesmo JSON do serviço)
r.save('saida/')            # grava .musicxml, .mid e .json

from audio2score import render
open('previa.svg', 'w').write(render.svg(r.d))
```

`transcribe(src, ...)` aceita:
- um caminho, `bytes` ou um array numpy (com `sr=`);
- os mesmos parâmetros da linha de comando: `lyrics`, `words`, `asr`, `asr_model`, `language`, `engine`, `bpm`, `meter=(3, 4)`, `grid`, `chord_beats`, `harmony_mode`, `detail`, `vocables`, `title`;
- `progress=lambda fracao, msg: ...`, para mostrar o andamento.

Se o seu sistema já tem um reconhecedor de fala, passe as palavras com tempo: `words=[{'w': 'Canta', 'start': 0.52, 'end': 1.10}, ...]`.

## 3. Serviço HTTP

```bash
audio2score-server --host 0.0.0.0 --porta 8090         # ou: python -m audio2score.server
A2S_TOKEN=segredo A2S_CORS='*' audio2score-server       # exige "Authorization: Bearer segredo"; libera navegador
```

| Rota | Descrição |
| --- | --- |
| `GET /` | Página de demonstração (desative com `A2S_DEMO=0`). |
| `GET /v1/saude` | `{"ok":true,"versao":"1.0.0","motor_altura":"harvest","reconhecimento_letra":true}` |
| `POST /v1/transcrever` | Corpo = bytes do áudio (qualquer formato), ou JSON `{"audio_base64": "...", ...opções}`. |

Parâmetros de `POST /v1/transcrever`, na query string ou no JSON:
- `formato`: `json` (padrão), `musicxml`, `midi`, `svg` ou `zip` (os quatro juntos);
- `incluir=svg,musicxml,midi` (com `formato=json`): devolve também a partitura em SVG, o MusicXML e o MIDI em base64, numa chamada só;
- `letra`, `reconhecer_letra=1`, `modelo`, `idioma`;
- `motor`, `bpm`, `compasso=3/4`, `grade`, `acorde_a_cada`, `harmonia`, `detalhe`, `vocalises=1`, `titulo`.

Respostas de erro: `400` (pedido inválido), `401` (token), `413` (áudio grande demais), `422` (áudio sem melodia clara), `500` (falha interna) e `503` (servidor ocupado). O corpo é sempre `{"erro": "..."}`.

Variáveis de ambiente:

| Variável | Padrão | Uso |
| --- | --- | --- |
| `A2S_TOKEN` | — | Token exigido no cabeçalho `Authorization: Bearer`. |
| `A2S_CORS` | — | Origem liberada para chamadas do navegador (ex.: `*`). |
| `A2S_MAX_MB` | 60 | Tamanho máximo do áudio. |
| `A2S_SIMULTANEOS` | 1 | Transcrições ao mesmo tempo. |
| `A2S_MODELS` | — | Pasta dos modelos do Whisper. |
| `A2S_HOST`, `A2S_PORT` | — | Endereço e porta. |
| `A2S_FFMPEG` | — | Caminho do ffmpeg. |

Exemplos prontos em `exemplos/`: `rodar_demo.py` (demonstração), `curl.sh`, `cliente.py` (biblioteca e HTTP) e `cliente.mjs` (Node 18+ e navegador).

### Docker

```bash
docker build -t audio2score .                          # com pyworld e ffmpeg
docker build --build-arg LETRA=1 -t audio2score .      # + faster-whisper com o modelo "base" já baixado
docker run -p 8090:8090 -e A2S_TOKEN=segredo audio2score
```

## JSON de saída (resumo)

```jsonc
{
  "versao": "1.0.0", "titulo": "Minha música", "duracao_s": 99.2, "motor_altura": "harvest",
  "andamento": 82.0, "compasso": [4, 4], "compassos": 34, "inicio_compasso_1_s": 0.29,
  "tom": {"nome": "A", "nome_pt": "Lá maior", "modo": "maior", "fifths": 3, "confianca": 0.81},
  "extensao": ["D#3", "F#4"], "letra": "…", "palavras": [{"w": "Canta", "start": 0.5, "end": 1.1}],
  "notas": [{
    "compasso": 1, "tempo": 2.5, "duracao": 0.5,          // em tempos, a partir do início do compasso 1
    "inicio_s": 2.12, "dur_s": 0.37,                      // no tempo quantizado
    "audio_inicio_s": 2.09, "audio_dur_s": 0.41,          // como foi cantado
    "midi": 61, "nota": "C#4", "altura_fina": 61.18,
    "silaba": "can", "tipo": "silaba",                    // silaba | melisma | efeito
    "palavra_inicio": true, "palavra_fim": false,
    "ornamentos": ["scoop", "vib"], "notas_de_graca": [59], "silaba_cantada": 3
  }],
  "acordes": [{"compasso": 1, "tempo": 0, "duracao": 2, "nome": "Bm", "funcao": "ii", "fundamental": "B",
               "qualidade": "m", "notas": ["B3", "D4", "F#4"], "baixo": "B2", "midi": [47, 59, 62, 66]}],
  "estatisticas": {"silaba": 120, "melisma": 60, "efeito": 54, "ornamentos": 127, "silabas_cantadas": 208},
  "detalhe": "simples", "tempo_processamento_s": 1.1
}
```

## Como funciona

1. **Áudio**: o sinal vira mono 16 kHz com volume normalizado. WAV de 8, 16, 24, 32 bits ou ponto flutuante é lido direto; os outros formatos passam pelo ffmpeg.
2. **Altura**: medida a cada 10 ms pelo Harvest ou pelo YIN. A altura é corrigida de oitava contra a mediana móvel de cerca de 1,2 s, e a respiração e o ruído são descartados pela energia.
3. **Sílabas cantadas**: trechos com voz são separados por silêncio, por consoantes surdas ou por vales de energia de 4,5 dB ou mais.
4. **Notas**: são os patamares de altura dentro de cada sílaba. Uma mudança de patamar exige pelo menos 60 ms estáveis. Os deslizes, quedas e vibrato viram ornamentos, e notas com menos de 80 ms viram notas de graça.
5. **Letra**: cada palavra com tempo cobre as sílabas cantadas do seu intervalo. Uma nota extra dentro da mesma sílaba é melisma, e um som fora das palavras é efeito vocal. Uma letra sem tempo é distribuída pelos inícios de sílaba cantada. A separação silábica do português respeita os dígrafos (nh, lh, ch), o qu/gu e os hiatos (a-le-gri-a, sa-ú-de).
6. **Ritmo**: o andamento (60–160 bpm) e a fase são os que melhor encaixam os inícios numa grade de colcheias. A quantização preserva as sílabas: notas curtas sem sílaba se fundem à anterior.
7. **Harmonia**: o tom vem dos perfis de Krumhansl-Kessler aplicados à melodia e ao cromagrama. Os candidatos são acordes diatônicos, V7, dominantes secundárias e empréstimos (estes dois últimos com custo extra). Cada trecho é pontuado pelas notas que caem nele (peso maior no tempo forte), e o Viterbi escolhe a sequência com bônus para quedas de quinta e permanência, e penalidade para dominantes que não resolvem.
8. **Saída**: as figuras são divididas com ligaduras nas barras de compasso. A grafia (sustenidos ou bemóis) segue a armadura, e vozes graves usam clave de sol oitavada.

## Testes

```bash
python -m unittest discover -s testes -v
```

Os 10 testes (incluindo a página de demonstração) usam uma voz sintética com melodia, ritmo e letra conhecidos e conferem: notas, andamento, tom, acordes, letra digitada, palavras com tempo, efeitos vocais, MusicXML válido (duração exata de cada compasso), MIDI, SVG, entrada em 44,1 kHz estéreo e o serviço HTTP.

**Limites:**
- A transcrição é **monofônica**: ela segue a voz ou o instrumento principal. Num áudio com acompanhamento, o acompanhamento entra só na harmonia, pelo cromagrama.
- Ruído forte, reverberação longa ou várias vozes ao mesmo tempo pioram a altura.
- Revise a partitura num editor (MuseScore, por exemplo) antes de publicar.
