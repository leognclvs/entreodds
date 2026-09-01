import { checkStatus, withPage } from '../oddspedia/cdpSession.js';
import { enqueueDiscoverJob, enqueueCollectJob, listImportJobs, getImportJob, cancelImportJob } from '../oddspedia/importJob.js';
import { listEntreOddsTeamsForCompetition, linkTeamToOddspedia, listMatchesForRound } from '../oddspedia/sync.js';
import { discoverLeagueAndSeasonIds, buildLeagueStandingsUrl, flattenStandingsTeams, fetchJsonFromPage } from '../oddspedia/client.js';
import { get, patch, listAll } from '../sync/djangoClient.js';

const wrap = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next);

// Coleta de odds do Oddspedia (scraper/oddspedia/) — sempre controlada manualmente, nunca
// automática; exige um Chrome real conectado via CDP (ver GET /status). Montado sob o mesmo
// requireApiKey de /api/* em app.js. Persistência via API REST do Django (djangoClient/sync.js),
// não mais SQL cru contra o Postgres antigo — ver docstring de oddspedia/sync.js.
export function registerOddspediaRoutes(app) {
  app.get(
    '/api/oddspedia/status',
    wrap(async (req, res) => {
      const status = await checkStatus();
      res.json(status);
    }),
  );

  app.get(
    '/api/oddspedia/competitions',
    wrap(async (req, res) => {
      const competitions = await listAll('/catalog/competitions/');
      res.json(
        [...competitions]
          .sort((a, b) => a.name.localeCompare(b.name))
          .map((c) => ({ id: c.id, name: c.name, country: c.country, oddspedia_url: c.oddspedia_url })),
      );
    }),
  );

  // Partidas já cadastradas de uma rodada específica desse campeonato — não toca o Chrome/
  // Oddspedia nenhum, é só consulta ao backend. Base do fluxo "coleta manual por rodada".
  app.get(
    '/api/oddspedia/competitions/:id/matches',
    wrap(async (req, res) => {
      const matchdayNum = Number(req.query.matchday);
      const { dateFrom, dateTo } = req.query;
      const hasMatchday = Number.isFinite(matchdayNum) && req.query.matchday !== undefined;
      const hasDateRange = typeof dateFrom === 'string' && typeof dateTo === 'string' && dateFrom && dateTo;
      if (!hasMatchday && !hasDateRange) {
        return res.status(400).json({ error: 'Informe ?matchday=N ou ?dateFrom=...&dateTo=....' });
      }
      const comp = await get(`/catalog/competitions/${req.params.id}/`);
      const matches = await listMatchesForRound(comp.name, hasMatchday ? { matchday: matchdayNum } : { dateFrom, dateTo });
      res.json(matches);
    }),
  );

  app.post(
    '/api/oddspedia/competitions/:id/url',
    wrap(async (req, res) => {
      const { url } = req.body ?? {};
      if (typeof url !== 'string') return res.status(400).json({ error: 'Informe a URL do campeonato no Oddspedia.' });
      await patch(`/catalog/competitions/${req.params.id}/`, { oddspedia_url: url.trim() || null });
      res.json({ ok: true });
    }),
  );

  // Times já cadastrados nesse campeonato (por nome, ver sync.js#listEntreOddsTeamsForCompetition)
  // + times do Oddspedia (via getLeagueStandings) — pra vincular manualmente cada um. Nomes
  // divergem legitimamente entre as duas fontes (ex.: "Athletico" vs "Athletico-PR"), e o
  // casamento nunca deve ser por aproximação automática.
  app.get(
    '/api/oddspedia/competitions/:id/teams',
    wrap(async (req, res) => {
      const comp = await get(`/catalog/competitions/${req.params.id}/`);
      if (!comp.oddspedia_url) {
        return res.status(400).json({ error: 'Salve a URL do campeonato no Oddspedia antes de vincular times.' });
      }

      const entreOddsTeams = await listEntreOddsTeamsForCompetition(comp.name);

      let leagueId = comp.oddspedia_league_id;
      let seasonId = comp.oddspedia_season_id;
      let oddspediaTeams = [];
      await withPage(async (page) => {
        if (!leagueId || !seasonId) {
          const idsPromise = discoverLeagueAndSeasonIds(page);
          await page.goto(comp.oddspedia_url, { waitUntil: 'domcontentloaded', timeout: 30000 });
          const ids = await idsPromise;
          if (ids) {
            leagueId = ids.leagueId;
            seasonId = ids.seasonId;
            await patch(`/catalog/competitions/${comp.id}/`, { oddspedia_league_id: leagueId, oddspedia_season_id: seasonId });
          }
        } else {
          await page.goto(comp.oddspedia_url, { waitUntil: 'domcontentloaded', timeout: 30000 });
        }
        if (leagueId && seasonId) {
          const body = await fetchJsonFromPage(page, buildLeagueStandingsUrl(leagueId, seasonId));
          oddspediaTeams = body ? flattenStandingsTeams(body) : [];
        }
      });

      if (oddspediaTeams.length === 0) {
        return res.status(502).json({ error: 'Não consegui buscar os times do Oddspedia pra esse campeonato (leagueId/season não descobertos).' });
      }
      res.json({ entreOddsTeams, oddspediaTeams });
    }),
  );

  app.post(
    '/api/oddspedia/teams/:teamId/link',
    wrap(async (req, res) => {
      const { oddspediaTeamId, oddspediaTeamName } = req.body ?? {};
      if (oddspediaTeamId == null || !oddspediaTeamName) {
        return res.status(400).json({ error: 'Informe oddspediaTeamId e oddspediaTeamName.' });
      }
      await linkTeamToOddspedia(req.params.teamId, oddspediaTeamId, oddspediaTeamName);
      res.json({ ok: true });
    }),
  );

  app.post(
    '/api/oddspedia/discover',
    wrap(async (req, res) => {
      const { competitionId, competitionName, competitionUrl, roundLabel } = req.body ?? {};
      if (!competitionId || !competitionUrl) {
        return res.status(400).json({ error: 'Informe competitionId e competitionUrl.' });
      }
      const job = enqueueDiscoverJob({ competitionId, competitionName, competitionUrl, roundLabel });
      res.status(202).json(job);
    }),
  );

  app.post(
    '/api/oddspedia/collect',
    wrap(async (req, res) => {
      const { pairs } = req.body ?? {};
      if (!Array.isArray(pairs) || pairs.length === 0) {
        return res.status(400).json({ error: 'Informe ao menos um par {matchId, oddspediaUrl}.' });
      }
      const invalid = pairs.some((p) => !p?.matchId || !p?.oddspediaUrl);
      if (invalid) return res.status(400).json({ error: 'Cada item precisa de "matchId" e "oddspediaUrl".' });
      const job = enqueueCollectJob({ pairs });
      res.status(202).json(job);
    }),
  );

  app.get(
    '/api/oddspedia/imports',
    wrap(async (req, res) => {
      res.json(listImportJobs());
    }),
  );

  app.get(
    '/api/oddspedia/imports/:id',
    wrap(async (req, res) => {
      const job = getImportJob(req.params.id);
      if (!job) return res.status(404).json({ error: 'Job não encontrado.' });
      res.json(job);
    }),
  );

  app.post(
    '/api/oddspedia/imports/:id/cancel',
    wrap(async (req, res) => {
      const job = cancelImportJob(req.params.id);
      if (!job) return res.status(404).json({ error: 'Job não encontrado.' });
      res.json(job);
    }),
  );
}
