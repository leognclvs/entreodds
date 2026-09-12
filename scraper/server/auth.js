// Autenticação simples por chave compartilhada (SCRAPER_API_KEY). Suficiente aqui: este
// servidor tem um único operador (o admin do site) e nenhum conceito de múltiplos usuários —
// não há sessões, papéis ou senhas para gerenciar, só "quem tem a chave pode acionar coletas
// que escrevem no Supabase com a service role key".
//
// Aceita a chave em dois lugares:
//   - Header `Authorization: Bearer <chave>` — usado pelas chamadas fetch normais.
//   - Query string `?key=<chave>` — usado só pelo EventSource (SSE), que não permite enviar
//     headers customizados no navegador.
//
// Se SCRAPER_API_KEY não estiver definida, a checagem é pulada (modo aberto) — conveniente
// para desenvolvimento local, mas NUNCA deve ficar assim em um servidor exposto à internet.
import { timingSafeEqual as nodeTimingSafeEqual } from 'node:crypto';
import config from '../core/config.js';

function timingSafeEqual(a, b) {
  const bufA = Buffer.from(String(a));
  const bufB = Buffer.from(String(b));
  if (bufA.length !== bufB.length) return false;
  return nodeTimingSafeEqual(bufA, bufB);
}

export function requireApiKey(req, res, next) {
  const expected = config.server.apiKey;
  if (!expected) return next();

  const header = req.headers.authorization;
  const headerKey = header?.startsWith('Bearer ') ? header.slice(7) : null;
  const queryKey = typeof req.query.key === 'string' ? req.query.key : null;
  const provided = headerKey || queryKey;

  if (!provided || !timingSafeEqual(provided, expected)) {
    return res.status(401).json({ error: 'Não autorizado. Informe a chave de API do scraper.' });
  }
  next();
}
