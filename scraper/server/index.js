import "dotenv/config";
import { createApp } from "./app.js";
import { configureEngine, shutdownEngine } from "./engineContext.js";
import { startLivePolling, stopLivePolling } from "./livePolling.js";
import config from "../core/config.js";
import logger from "../core/logger.js";

console.log("=== SCRAPER INICIADO ===");

const PORT = Number.parseInt(process.env.SCRAPER_PORT, 10) || 4310;

async function main() {
  // O navegador NÃO é lançado aqui — só na primeira coleta (ver engineContext.js#ensureEngine),
  // e desliga sozinho depois de um tempo ocioso. Isso mantém o custo de hospedagem próximo de
  // zero enquanto ninguém está coletando nada, mesmo com o servidor rodando 24/7.
  const resilienceEnabled = process.env.RESILIENCE_ENABLED !== "false";
  configureEngine({ resilienceEnabled });

  const app = createApp();
  const server = app.listen(PORT, () => {
    logger.success(`Servidor de coleta ouvindo em http://localhost:${PORT}`);
  });

  if (config.livePolling.enabled) startLivePolling();

  async function shutdown() {
    logger.info("Encerrando servidor de coleta...");
    stopLivePolling();
    server.close();
    await shutdownEngine();
    process.exit(0);
  }

  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
}

main().catch((err) => {
  logger.error(`Erro fatal ao iniciar o servidor de coleta: ${err.message}`);
  process.exit(1);
});
