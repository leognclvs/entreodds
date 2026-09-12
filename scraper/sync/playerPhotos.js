// Baixa a foto de jogador da Sofascore via NAVEGAÇÃO REAL de navegador (não fetch/HTTP manual —
// a URL direta, https://api.sofascore.com/api/v1/player/{id}/image, é bloqueada para requisições
// que não vêm de um navegador de verdade navegando o próprio site) e envia os bytes direto pro
// Django (Player.photo é um ImageField de verdade — upload multipart, não uma URL de texto), que
// passa a servir o arquivo em MEDIA_ROOT/players/ (ver backend-eo/config/urls.py).
//
// Sessão de navegador PRÓPRIA (não reaproveita discovery/browserSession.js#DiscoverySession):
// aquela sessão bloqueia deliberadamente requisições do tipo `image`/`media`/`font` (otimização
// de velocidade da busca de campeonatos) — o oposto do que se quer aqui.
import { chromium } from 'playwright';
import discoveryConfig from '../discovery/config.js';
import { sleep } from '../discovery/utils.js';
import { sofascorePlayerPhotoUrl } from './importers.js';
import { getPlayers } from './teamsPlayers.js';
import { patchMultipart } from './djangoClient.js';
import logger from '../core/logger.js';

// Um jogador só precisa de foto se já tiver sofascore_id (é o que localiza a imagem na Sofascore)
// e ainda não tiver uma foto salva no Django.
function needsPhoto(player) {
  return Boolean(player.sofascore_id) && !player.photo;
}

async function openPhotoSession() {
  const browser = await chromium.launch({
    headless: discoveryConfig.browser.headless,
    args: ['--disable-blink-features=AutomationControlled', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({
    userAgent: discoveryConfig.browser.userAgent,
    locale: 'en-US',
    timezoneId: 'America/Sao_Paulo',
    extraHTTPHeaders: { 'Accept-Language': 'en-US,en;q=0.9' },
  });
  const page = await context.newPage();
  return { browser, page };
}

function extFor(contentType) {
  if (contentType.includes('webp')) return 'webp';
  if (contentType.includes('png')) return 'png';
  return 'jpg';
}

async function downloadPhotoBytes(page, sofascoreId) {
  const url = sofascorePlayerPhotoUrl(sofascoreId);
  const response = await page.goto(url, { timeout: 15000 });
  if (!response) throw new Error('Sem resposta ao navegar até a URL da foto.');
  // A Sofascore devolve 404 pra jogadores sem foto cadastrada — situação normal, não um erro.
  if (response.status() === 404) return null;
  if (!response.ok()) throw new Error(`HTTP ${response.status()} ao baixar a foto (sofascore_id=${sofascoreId}).`);
  const buffer = await response.body();
  const contentType = response.headers()['content-type'] ?? 'image/png';
  return { buffer, contentType };
}

// Baixa a foto de UM jogador e já sobe pro Django, usando uma sessão de navegador já aberta (ver
// backfillPlayerPhotos). Devolve `false` quando a Sofascore genuinamente não tem foto pra esse
// jogador (404) — não é uma falha; `true` quando a foto foi enviada com sucesso.
export async function fetchAndUploadPlayerPhoto(page, playerId, sofascoreId) {
  const downloaded = await downloadPhotoBytes(page, sofascoreId);
  if (!downloaded) return false;

  const formData = new FormData();
  const filename = `${sofascoreId}.${extFor(downloaded.contentType)}`;
  formData.append('photo', new Blob([downloaded.buffer], { type: downloaded.contentType }), filename);
  await patchMultipart(`/catalog/players/${playerId}/`, formData);
  return true;
}

// Processa todos os jogadores com sofascore_id que ainda não têm foto no Django — abre UMA sessão
// de navegador para o lote inteiro, com um intervalo entre cada download pra não martelar o site.
export async function backfillPlayerPhotos({ limit = 1000 } = {}) {
  const allPlayers = await getPlayers();
  const missingPhoto = allPlayers.filter((p) => !p.photo);
  // Sem sofascore_id não tem como nem tentar — contados à parte (ver playerSofascoreIds.js,
  // chamado antes disso na rota) pra não parecer que o backfill "não faz nada".
  const noSofascoreId = missingPhoto.filter((p) => !p.sofascore_id).length;
  const pending = missingPhoto.filter(needsPhoto).slice(0, limit);

  const result = { processed: 0, updated: 0, skipped: 0, noSofascoreId, errors: [] };
  if (pending.length === 0) return result;

  logger.info(`[PHOTOS] Iniciando backfill de fotos: ${pending.length} jogador(es) pendente(s).`);
  const { browser, page } = await openPhotoSession();
  try {
    for (const player of pending) {
      result.processed += 1;
      try {
        // eslint-disable-next-line no-await-in-loop
        const uploaded = await fetchAndUploadPlayerPhoto(page, player.id, player.sofascore_id);
        if (uploaded) result.updated += 1;
        else result.skipped += 1;
      } catch (err) {
        result.errors.push(`${player.name}: ${err.message}`);
        logger.warn(`[PHOTOS] Falha ao baixar foto de ${player.name} (sofascore_id=${player.sofascore_id}): ${err.message}`);
      }
      // eslint-disable-next-line no-await-in-loop
      await sleep(400 + Math.floor(Math.random() * 400)); // ritmo comedido — não martelar o site
    }
  } finally {
    await browser.close();
  }

  logger.info(
    `[PHOTOS] Backfill concluído: ${result.updated} atualizada(s), ${result.skipped} sem foto na Sofascore, ` +
      `${result.errors.length} erro(s), de ${result.processed} processado(s) (${result.noSofascoreId} sem sofascore_id, fora do lote).`,
  );
  return result;
}
