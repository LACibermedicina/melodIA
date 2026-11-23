// Node 18+ ou navegador: envia o áudio e recebe JSON ou MusicXML.
// node exemplos/cliente.mjs gravacao.m4a
import { readFile, writeFile } from 'node:fs/promises';

const URL_BASE = process.env.URL || 'http://127.0.0.1:8090';
const audio = await readFile(process.argv[2] || 'gravacao.m4a');
const headers = { 'Content-Type': 'application/octet-stream' };
if (process.env.A2S_TOKEN) headers.Authorization = 'Bearer ' + process.env.A2S_TOKEN;

const r = await fetch(`${URL_BASE}/v1/transcrever?formato=json&detalhe=simples`, { method: 'POST', headers, body: audio });
if (!r.ok) throw new Error((await r.json()).erro);
const t = await r.json();
console.log(t.tom.nome_pt, t.andamento, 'bpm', t.compassos, 'compassos');
console.log(t.acordes.slice(0, 8).map((c) => `${c.compasso}:${c.nome}`).join('  '));

const x = await fetch(`${URL_BASE}/v1/transcrever?formato=musicxml`, { method: 'POST', headers, body: audio });
await writeFile('partitura.musicxml', await x.text());

// No navegador (com A2S_CORS=* no servidor):
//   const f = document.querySelector('input[type=file]').files[0];
//   const res = await fetch('https://seu-servidor/v1/transcrever?formato=svg', { method: 'POST', body: f });
//   document.body.insertAdjacentHTML('beforeend', await res.text());
