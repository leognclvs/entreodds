# Scraper do EntreOdds

Este diretorio foi trazido para dentro do monorepo `EntreOdds` como um servico separado em Node.
Ele coleta partidas do Sofascore e odds do Oddspedia usando Playwright + CDP, reaproveitando o
fluxo de captura, discovery e parsers do projeto original.

## Estado atual da integracao

O caminho principal de coleta (fila do servidor, CLI, backfill em lote, discovery, live polling,
backfill de fotos/sofascore_id) grava direto no backend Django (`backend-eo/`) via API REST,
autenticado como um usuario staff — os MESMOS endpoints que o admin do site (`frontend-eo/`) usa:

- `sync/djangoClient.js` fala HTTP com `DJANGO_API_URL` (login em `/api/auth/token/`, token
  renovado sozinho quando expira).
- `sync/teamsPlayers.js` e `sync/matchWrites.js` chamam `/api/catalog/teams/`, `/players/`,
  `/matches/`, `/match-events/`, `/player-match-stats/`, `/competitions/`, `/seasons/`.
- `discovery/tournamentCache.js` (cache permanente de campeonatos) virou um arquivo JSON local
  (`cache/discovery/tournaments.json`) em vez de uma tabela Postgres — o Discovery Engine
  continua sem depender de nenhuma credencial de banco.
- `oddspedia/sync.js` + `server/oddspediaRoutes.js` — sincronizacao de odds do Oddspedia. Grava
  via `apps.odds` no Django (`Bookmaker`/`Market`/`MarketSelection`/`MatchMarketOdds`) e
  `Match.oddspedia_url`/`Team.oddspedia_team_id`/`oddspedia_team_name` em `apps.catalog` — mesmo
  `djangoClient.js` usado pelo Sofascore. O catalogo novo nao tem `market_key`/`selection_key`
  (slug tecnico do schema antigo) — o nome/label em si ja e o identificador, entao esse passo do
  schema antigo simplesmente nao existe mais aqui.

**Ainda nao migrado** (continua falando SQL direto com Postgres via `sync/db.js`,
`DATABASE_URL`):

- `repair_missing_stats.js`, `backfill_player_ids.js` — scripts avulsos de manutencao que fazem
  consultas SQL proprias, alem do que `sync/teamsPlayers.js`/`sync/matchWrites.js` expoem.

Se voce nao usa nenhum desses dois scripts, `DATABASE_URL`/Postgres nem precisa estar configurado
— nem para rodar o Sofascore, nem o Oddspedia.

## Rodando localmente

```bash
cd scraper
cp .env.example .env
# preencha DJANGO_API_URL / SCRAPER_DJANGO_EMAIL / SCRAPER_DJANGO_PASSWORD — credenciais de um
# usuario staff (is_staff=True) ja existente no backend Django (backend-eo/)
npm install
```

Depois disso, voce pode usar a CLI para coletar uma partida especifica, ou `npm run dev` para
subir o painel local em `server/`.

## CLI

```bash
npm run collect -- "https://www.sofascore.com/football/match/..." --competition "Premier League" --season <season_id>
```

## Backfill em lote

```bash
npm run backfill -- --competition "Brasileirao Serie A" --season "2026"
npm run backfill -- --competition "Premier League" --season "2025/2026" --status all --limit 50
```

## Observacoes

- O modulo `oddspedia/` continua dependendo de um Chrome real aberto manualmente.
- `queue/` foi mantida porque contem filas prontas que podem ser reutilizadas.
- `node_modules/`, `.env`, logs, caches e temporarios ficaram fora da copia.
