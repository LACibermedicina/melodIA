#!/usr/bin/env bash
# Exemplos de chamada ao serviço HTTP (python -m audio2score.server --porta 8090)
URL=${URL:-http://127.0.0.1:8090}
AUD=${1:-gravacao.m4a}

curl -s "$URL/v1/saude"; echo

# JSON com notas, acordes, tom e andamento
curl -s -X POST --data-binary @"$AUD" "$URL/v1/transcrever" -o transcricao.json

# MusicXML (abre no MuseScore), com a letra informada
curl -s -X POST --data-binary @"$AUD" "$URL/v1/transcrever?formato=musicxml&titulo=Minha%20m%C3%BAsica&letra=$(python3 -c 'import urllib.parse,sys;print(urllib.parse.quote("Canta a vida com alegria"))')" -o partitura.musicxml

# Tudo num zip (MusicXML + MIDI + JSON + SVG), compasso 3/4, um acorde por compasso
curl -s -X POST --data-binary @"$AUD" "$URL/v1/transcrever?formato=zip&compasso=3/4&acorde_a_cada=3" -o transcricao.zip

# Com token (se o servidor foi iniciado com A2S_TOKEN)
# curl -s -H "Authorization: Bearer $A2S_TOKEN" -X POST --data-binary @"$AUD" "$URL/v1/transcrever?formato=midi" -o melodia.mid
