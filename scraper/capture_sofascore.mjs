/*
 * Coleta o JSON do Sofascore usando um navegador de verdade (Chromium visível), como
 * você faria no DevTools > Network: abre a página do campeonato, deixa o próprio site
 * carregar, guarda as respostas JSON que ele mesmo pede e, em seguida, busca o restante
 * (todas as rodadas, partidas, times) de dentro da página já carregada.
 *
 * O resultado é um arquivo no formato que o backend importa:
 *     python manage.py import_sofascore <arquivo>.json      (ou "Importar arquivo" em /admin/sofascore)
 *
 * USO (na pasta scraper/, depois de `npm install`):
 *     node capture_sofascore.mjs --url "https://www.sofascore.com/football/tournament/brazil/brasileirao-serie-a/325" --season 87678
 *
 * Opções:
 *     --url      página do campeonato no site do Sofascore (obrigatório)
 *     --season   ID da temporada (obrigatório; veja /unique-tournament/<torneio>/seasons)
 *     --out      arquivo de saída (padrão: sofascore-<torneio>-<temporada>.json)
 *     --no-details   não busca estatísticas/escalações/incidentes de cada partida
 *     --pause    pausa (ms) entre chamadas (padrão 400)
 *
 * O navegador abre VISÍVEL de propósito: se o site mostrar uma verificação (Cloudflare),
 * resolva ali mesmo — o script espera. O perfil fica salvo em scraper/cache/browser-profile,
 * então a verificação costuma ser pedida só na primeira vez.
 */
import { chromium } from 'playwright';
import { writeFileSync, mkdirSync } from 'node:fs';
import path from 'node:path';

function arg(nome, padrao) {
  const i = process.argv.indexOf(`--${nome}`);
  if (i === -1) return padrao;
  const v = process.argv[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
}

const url = arg('url');
const temporada = Number(arg('season'));
const pausa = Number(arg('pause', 400));
const comDetalhes = !process.argv.includes('--no-details');
const torneio = url && /\/(\d+)(?:[#?].*)?$/.exec(String(url))?.[1];

if (!url || !temporada || !torneio) {
  console.error('Uso: node capture_sofascore.mjs --url <página do campeonato terminando no ID> --season <ID da temporada>');
  process.exit(1);
}

const saida = new Map(); // caminho da API -> dados (evita duplicar)
let origemApi = null;
const dorme = (ms) => new Promise((r) => setTimeout(r, ms));

const perfil = path.resolve('cache', 'browser-profile');
mkdirSync(perfil, { recursive: true });
const contexto = await chromium.launchPersistentContext(perfil, { headless: false, viewport: { width: 1280, height: 900 } });
const pagina = contexto.pages()[0] ?? (await contexto.newPage());

// 1) O que o PRÓPRIO site pede enquanto carrega (equivale à aba Network do DevTools).
pagina.on('response', async (resp) => {
  const u = resp.url();
  const m = /^(https:\/\/[^/]+)(\/api\/v1(\/[^?#]*))/.exec(u);
  if (!m || resp.status() !== 200) return;
  try {
    const dados = await resp.json();
    origemApi ??= m[1];
    saida.set(m[3], dados);
  } catch {
    /* resposta não-JSON */
  }
});

console.log('Abrindo', url);
await pagina.goto(url, { waitUntil: 'domcontentloaded' });
console.log('Se aparecer uma verificação no navegador, resolva-a. Aguardando o site carregar os dados...');

const limite = Date.now() + 180_000;
while (!origemApi && Date.now() < limite) await dorme(1000);
if (!origemApi) {
  console.error('O site não carregou dados da API em 3 minutos — nada a salvar.');
  await contexto.close();
  process.exit(2);
}
await dorme(3000);

// 2) O resto, pedido de dentro da página já carregada (mesma sessão do navegador).
let falhasSeguidas = 0;
async function pega(caminho) {
  if (saida.has(caminho)) return saida.get(caminho);
  const r = await pagina.evaluate(async (c) => {
    try {
      const resp = await fetch(`/api/v1${c}`, { credentials: 'include' });
      return resp.ok ? { ok: true, dados: await resp.json() } : { ok: false, status: resp.status };
    } catch (e) {
      return { ok: false, status: String(e) };
    }
  }, caminho);
  await dorme(pausa);
  if (r.ok) {
    falhasSeguidas = 0;
    saida.set(caminho, r.dados);
    return r.dados;
  }
  console.warn('  falhou', caminho, r.status);
  if (++falhasSeguidas >= 6) throw new Error('Muitas falhas seguidas — parando e salvando o que já foi coletado.');
  return null;
}

try {
  const t = `/unique-tournament/${torneio}/season/${temporada}`;
  await pega(`${t}/standings/total`);
  await pega(`${t}/top-players/overall`);
  const info = await pega(`${t}/rounds`);
  const rodadas = (info?.rounds ?? []).map((r) => r.round).filter(Boolean);
  const total = rodadas.length ? Math.max(...rodadas) : (info?.currentRound?.round ?? 1);

  const eventos = [];
  for (let n = 1; n <= Math.min(total, 50); n++) {
    console.log(`rodada ${n}/${total}`);
    const d = await pega(`${t}/events/round/${n}`);
    eventos.push(...(d?.events ?? []));
  }

  if (comDetalhes) {
    const encerradas = eventos.filter((e) => e.status?.type === 'finished');
    let i = 0;
    for (const e of encerradas) {
      console.log(`partida ${++i}/${encerradas.length}`);
      for (const sufixo of ['', '/statistics', '/lineups', '/incidents']) await pega(`/event/${e.id}${sufixo}`);
    }
  }

  const times = new Set(eventos.flatMap((e) => [e.homeTeam?.id, e.awayTeam?.id]).filter(Boolean));
  for (const id of times) {
    console.log(`time ${id}`);
    for (const sufixo of ['', '/players', '/events/last/0', '/events/next/0']) await pega(`/team/${id}${sufixo}`);
  }
} catch (e) {
  console.error(e.message);
}

const arquivo = String(arg('out', `sofascore-${torneio}-${temporada}.json`));
const itens = [...saida.entries()].map(([caminho, dados]) => ({ path: caminho, data: dados }));
writeFileSync(arquivo, JSON.stringify(itens));
console.log(`Pronto: ${itens.length} respostas em ${arquivo}`);
await contexto.close();
