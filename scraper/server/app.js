import express from 'express';
import config from '../core/config.js';
import { engineStatus } from './engineContext.js';
import { runDiscovery, runDiscoveryBatch } from './discoveryService.js';
import { enqueue, enqueueBatch, getRun, listRuns, activeCount, queueStatus, cancelJob } from './jobQueue.js';
import { getTeams, getPlayers, getCompetitions, getSeasons } from '../sync/teamsPlayers.js';
import { backfillPlayerPhotos } from '../sync/playerPhotos.js';
import { backfillSofascoreIds } from '../sync/playerSofascoreIds.js';
import { sseHandler } from './sse.js';
import { requireApiKey } from './auth.js';
import { registerOddspediaRoutes } from './oddspediaRoutes.js';
import * as metrics from './metrics.js';
import logger from '../core/logger.js';

const wrap = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next);

export function createApp() {
  const app = express();
  app.use(express.json({ limit: '5mb' }));

  // Em produção, defina SCRAPER_ALLOWED_ORIGIN com a origem exata do site (ex.:
  // https://entreodds.com.br) — o padrão '*' é conveniente só para desenvolvimento local.
  app.use((req, res, next) => {
    res.setHeader('Access-Control-Allow-Origin', config.server.allowedOrigin);
    res.setHeader('Access-Control-Allow-Methods', 'GET,POST,OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type,Authorization');
    // Necessário pra o Admin (servido em HTTPS, ex.: entreodds.com) conseguir chamar este
    // servidor quando ele roda em endereço privado/loopback (ex.: http://localhost:4310) — o
    // Chrome bloqueia isso por padrão (Private Network Access) a menos que o preflight devolva
    // esse cabeçalho explicitamente. Sem ele, a seção Oddspedia do admin sempre mostrava "Chrome
    // desconectado" mesmo com o servidor local e o Chrome de verdade os dois no ar.
    if (req.headers['access-control-request-private-network']) {
      res.setHeader('Access-Control-Allow-Private-Network', 'true');
    }
    if (req.method === 'OPTIONS') return res.sendStatus(204);
    next();
  });

  // Sem autenticação de propósito — usado pelo host (Railway/Render/Docker) para checar se o
  // processo está de pé, antes de rotear tráfego para ele.
  app.get('/health', (req, res) => res.json({ ok: true }));

  // Chave de API obrigatória quando SCRAPER_API_KEY está definida (ver server/auth.js) —
  // essencial assim que este servidor deixa de rodar só em localhost.
  app.use('/api', requireApiKey);

  // ── Status e métricas ─────────────────────────────────────────────────────────
  app.get(
    '/api/status',
    wrap(async (req, res) => {
      res.json({ engine: engineStatus(), activeRuns: activeCount(), queue: queueStatus() });
    }),
  );

  app.get(
    '/metrics',
    wrap(async (req, res) => {
      res.json(metrics.snapshot());
    }),
  );

  // ── Descoberta (campeonato + temporada -> lista de partidas) ──────────────────
  app.post(
    '/api/discover',
    wrap(async (req, res) => {
      const { tournament, season } = req.body ?? {};
      if (!tournament || !season) {
        return res.status(400).json({ error: 'Informe campeonato e temporada.' });
      }
      const result = await runDiscovery(tournament, season);
      res.json(result);
    }),
  );

  // Várias competições+temporadas de uma vez (ex.: todas as divisões/anos que você acompanha),
  // revisadas e selecionadas juntas numa lista combinada só.
  app.post(
    '/api/discover/batch',
    wrap(async (req, res) => {
      const { pairs } = req.body ?? {};
      if (!Array.isArray(pairs) || pairs.length === 0) {
        return res.status(400).json({ error: 'Informe ao menos um par campeonato+temporada.' });
      }
      const invalid = pairs.some((p) => !p?.tournament || !p?.season);
      if (invalid) {
        return res.status(400).json({ error: 'Cada item precisa de "tournament" e "season".' });
      }
      const result = await runDiscoveryBatch(pairs);
      res.json(result);
    }),
  );

  // ── Cadastro (para preencher os seletores de campeonato/temporada no formulário) ──
  app.get(
    '/api/registry',
    wrap(async (req, res) => {
      const [teams, players, competitions, seasons] = await Promise.all([
        getTeams(),
        getPlayers(),
        getCompetitions(),
        getSeasons(),
      ]);
      res.json({ teams, players, competitions, seasons });
    }),
  );

  // ── Fotos de jogador (baixa via navegador real + re-hospeda no Supabase Storage — a URL da
  // API da Sofascore é bloqueada em hotlink direto, ver sync/playerPhotos.js) ─────────────────
  // Pode levar minutos com muitos jogadores pendentes (um por um, com um intervalo entre cada
  // download pra não martelar o site) — ENFILEIRA e responde na hora (202), mesmo padrão de
  // /api/collect/batch, pra não estourar o timeout do gateway HTTP do Railway numa requisição
  // síncrona longa. O admin acompanha via GET /api/photos/backfill/status.
  let photoBackfillState = { running: false, result: null, error: null, startedAt: null, finishedAt: null };

  app.post(
    '/api/photos/backfill',
    wrap(async (req, res) => {
      if (photoBackfillState.running) {
        return res.status(409).json({ error: 'Já existe um backfill de fotos em andamento.', state: photoBackfillState });
      }
      photoBackfillState = { running: true, result: null, error: null, startedAt: new Date().toISOString(), finishedAt: null };
      // Primeiro fecha o máximo possível da lacuna de sofascore_id via elenco por time (rápido,
      // 1 requisição por time) — sem isso a maioria dos pendentes fica de fora do backfill de
      // fotos abaixo, que só consegue baixar quem já tem sofascore_id (ver playerPhotos.js).
      backfillSofascoreIds()
        .then((idsResult) => backfillPlayerPhotos().then((photosResult) => ({ idsResult, photosResult })))
        .then(({ idsResult, photosResult }) => {
          photoBackfillState = {
            ...photoBackfillState,
            running: false,
            result: { ...photosResult, sofascoreIdsLinked: idsResult.playersMatched, sofascoreIdsUnmatched: idsResult.playersUnmatched },
            finishedAt: new Date().toISOString(),
          };
        })
        .catch((err) => {
          photoBackfillState = { ...photoBackfillState, running: false, error: err.message, finishedAt: new Date().toISOString() };
        });
      res.status(202).json({ started: true });
    }),
  );

  app.get(
    '/api/photos/backfill/status',
    wrap(async (req, res) => {
      res.json(photoBackfillState);
    }),
  );

  // ── Coleta (agora só ENFILEIRA — o worker pool da fila processa continuamente até
  // esvaziar; ver server/jobQueue.js) ────────────────────────────────────────────
  app.post(
    '/api/collect',
    wrap(async (req, res) => {
      const { url, competitionName, seasonId, matchday, groupName, matchId, skipIfFinished } = req.body ?? {};
      if (!url || !competitionName) {
        return res.status(400).json({ error: 'Informe a URL da partida e o campeonato de destino.' });
      }
      // Coleta avulsa colada manualmente = ação explícita do admin agora — prioridade máxima,
      // fura a fila de qualquer lote de descoberta em andamento.
      const job = enqueue(
        url,
        { competitionName, seasonId, matchday, groupName, matchId, skipIfFinished },
        { urgent: true },
      );
      res.status(202).json(job);
    }),
  );

  app.post(
    '/api/collect/batch',
    wrap(async (req, res) => {
      const { matches, urls, competitionName, seasonId, matchday, groupName, skipIfFinished } = req.body ?? {};
      const items = Array.isArray(matches)
        ? matches
        : Array.isArray(urls)
          ? urls.map((url) => ({ url }))
          : null;
      if (!items || items.length === 0 || !competitionName) {
        return res.status(400).json({ error: 'Informe as partidas e o campeonato de destino.' });
      }
      try {
        const { batchId, jobs } = enqueueBatch(
          items.map((m) => ({ url: m.url, kickoff: m.kickoff, statusType: m.status?.type ?? m.statusType, eventId: m.eventId })),
          { competitionName, seasonId, matchday, groupName, skipIfFinished },
        );
        res.status(202).json({ batchId, runs: jobs });
      } catch (err) {
        res.status(429).json({ error: err.message });
      }
    }),
  );

  app.get(
    '/api/runs',
    wrap(async (req, res) => {
      res.json(listRuns({ batchId: req.query.batchId }));
    }),
  );

  app.get(
    '/api/runs/:id',
    wrap(async (req, res) => {
      const run = getRun(req.params.id);
      if (!run) return res.status(404).json({ error: 'Coleta não encontrada.' });
      res.json(run);
    }),
  );

  // Cancela um job em qualquer estado não-terminal (waiting ou running/syncing) — ver
  // server/jobQueue.js#cancelJob para o que acontece em cada caso.
  app.post(
    '/api/runs/:id/cancel',
    wrap(async (req, res) => {
      const ok = cancelJob(req.params.id);
      if (!ok) return res.status(404).json({ error: 'Coleta não encontrada ou já finalizada.' });
      res.json(getRun(req.params.id));
    }),
  );

  // ── Odds do Oddspedia (admin-controlada, exige Chrome real conectado via CDP) ────────────
  registerOddspediaRoutes(app);

  // ── Progresso em tempo real ────────────────────────────────────────────────
  app.get('/api/stream', sseHandler);

  // eslint-disable-next-line no-unused-vars
  app.use((err, req, res, next) => {
    logger.error(`Erro na API: ${err.message}`);
    res.status(err.status || 500).json({ error: err.message || 'Erro interno.' });
  });

  return app;
}
