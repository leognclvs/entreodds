// Cliente REST do backend Django — substitui o antigo sync/db.js (Postgres cru) como camada de
// persistência principal do scraper. Autentica como um usuário staff (mesmo mecanismo que o
// admin do site usa, ver frontend-eo/src/lib/api.ts) e fala com os MESMOS endpoints REST que o
// frontend consome (backend-eo/apps/catalog/{views,serializers}.py) — nenhum endpoint novo foi
// criado no backend só para o scraper.
//
// sync/db.js continua existindo (não é removido) porque oddspedia/ e alguns scripts de
// manutenção avulsos ainda fazem SQL direto contra o Postgres antigo — ver scraper/README.md.
import 'dotenv/config';

const DJANGO_API_URL = (process.env.DJANGO_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
const EMAIL = process.env.SCRAPER_DJANGO_EMAIL;
const PASSWORD = process.env.SCRAPER_DJANGO_PASSWORD;

let accessToken = null;
let refreshToken = null;
let loginPromise = null;

function requireCredentials() {
  if (!EMAIL || !PASSWORD) {
    throw new Error(
      'SCRAPER_DJANGO_EMAIL/SCRAPER_DJANGO_PASSWORD são obrigatórios (defina em scraper/.env) — ' +
        'credenciais de um usuário staff do backend Django, usadas pelo scraper para gravar via API REST.',
    );
  }
}

async function login() {
  requireCredentials();
  const res = await fetch(`${DJANGO_API_URL}/api/auth/token/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMAIL, password: PASSWORD }),
  });
  if (!res.ok) {
    throw new Error(`Login no Django (${EMAIL}) falhou (${res.status}): ${await res.text()}`);
  }
  const data = await res.json();
  accessToken = data.access;
  refreshToken = data.refresh;
}

async function ensureAuth() {
  if (accessToken) return;
  if (!loginPromise) {
    loginPromise = login().finally(() => {
      loginPromise = null;
    });
  }
  await loginPromise;
}

async function refreshAccess() {
  if (!refreshToken) return false;
  const res = await fetch(`${DJANGO_API_URL}/api/auth/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: refreshToken }),
  });
  if (!res.ok) return false;
  const data = await res.json();
  accessToken = data.access;
  return true;
}

function buildUrl(path, params) {
  const url = new URL(`${DJANGO_API_URL}/api${path}`);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value === undefined || value === null) continue;
      url.searchParams.set(key, value);
    }
  }
  return url;
}

// Núcleo de toda chamada — login preguiçoso (só na primeira requisição real) e um retry único em
// 401 (tenta renovar com o refresh token; se não der, faz login de novo do zero), mesmo espírito
// do interceptor em frontend-eo/src/lib/api.ts.
async function request(method, urlOrPath, { params, body } = {}) {
  await ensureAuth();

  const url = urlOrPath instanceof URL ? urlOrPath : buildUrl(urlOrPath, params);
  const doFetch = () =>
    fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

  let res = await doFetch();
  if (res.status === 401) {
    const refreshed = await refreshAccess();
    if (!refreshed) {
      accessToken = null;
      await ensureAuth();
    }
    res = await doFetch();
  }

  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`Django API ${method} ${url.pathname}${url.search} falhou (${res.status}): ${text}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const get = (path, params) => request('GET', path, { params });
export const post = (path, body) => request('POST', path, { body });
export const patch = (path, body) => request('PATCH', path, { body });
export const del = (path) => request('DELETE', path);

// Upload de arquivo (ex.: Player.photo — ImageField, não aceita string por JSON comum) — sem
// `Content-Type` manual de propósito: o `fetch` nativo define o boundary do multipart sozinho a
// partir do FormData, e sobrescrever isso quebraria o parsing no lado do Django.
export async function patchMultipart(path, formData) {
  await ensureAuth();
  const url = buildUrl(path);
  const doFetch = () => fetch(url, { method: 'PATCH', headers: { Authorization: `Bearer ${accessToken}` }, body: formData });

  let res = await doFetch();
  if (res.status === 401) {
    const refreshed = await refreshAccess();
    if (!refreshed) {
      accessToken = null;
      await ensureAuth();
    }
    res = await doFetch();
  }
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`Django API PATCH ${url.pathname} (multipart) falhou (${res.status}): ${text}`);
  }
  return res.json();
}

// Segue `next` da paginação padrão do DRF (PageNumberPagination, PAGE_SIZE=25 — ver
// backend-eo/config/settings.py) até esgotar, devolvendo a lista completa — usado nos lugares que
// antes faziam `SELECT * FROM x` sem WHERE (times, jogadores, competições, temporadas).
export async function listAll(path, params) {
  let url = buildUrl(path, params);
  const results = [];
  while (url) {
    const page = await request('GET', url);
    results.push(...(page.results ?? []));
    url = page.next ? new URL(page.next) : null;
  }
  return results;
}
