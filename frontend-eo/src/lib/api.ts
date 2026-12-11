/**
 * Cliente HTTP central — toda chamada à API do backend Django passa por
 * esta instância do Axios, em vez de cada componente montar sua própria
 * URL/headers na mão. Vantagens de centralizar assim:
 *
 * 1. A URL base do backend fica num único lugar (`VITE_API_BASE_URL`, lida
 *    do `.env.local` — ver `.env.example`), então trocar de backend local
 *    para produção é mudar uma variável de ambiente, não caçar strings
 *    espalhadas pelo código.
 * 2. O token JWT (quando o usuário está logado) é anexado automaticamente
 *    em toda requisição pelo interceptor abaixo — nenhum componente
 *    precisa lembrar de fazer isso manualmente.
 * 3. Uma resposta 401 (token expirado) é tratada num único lugar: tenta
 *    renovar com o refresh token: se conseguir, repete a requisição
 *    original; se não conseguir, desloga o usuário. Sem isso, cada tela
 *    teria que reimplementar essa lógica.
 */

import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

// No desenvolvimento local, o Vite encaminha /api ao Django por HTTP.
// Isso evita redirecionamentos HTTPS antigos guardados para a porta 8000.
// Um backend remoto configurado continua sendo acessado diretamente.
const USE_LOCAL_API_PROXY = import.meta.env.DEV && /^http:\/\/(?:127\.0\.0\.1|localhost):8000\/?$/.test(API_BASE_URL);
const API_REQUEST_BASE_URL = USE_LOCAL_API_PROXY ? "" : API_BASE_URL;

const ACCESS_TOKEN_KEY = "eo_access_token";
const REFRESH_TOKEN_KEY = "eo_refresh_token";

export const tokenStorage = {
  getAccess: () => localStorage.getItem(ACCESS_TOKEN_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_TOKEN_KEY),
  set: (access: string, refresh: string) => {
    localStorage.setItem(ACCESS_TOKEN_KEY, access);
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
  },
  setAccess: (access: string) => localStorage.setItem(ACCESS_TOKEN_KEY, access),
  clear: () => {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  },
};

export const api = axios.create({
  baseURL: `${API_REQUEST_BASE_URL}/api`,
});

// Anexa "Authorization: Bearer <token>" em toda requisição, se o usuário
// estiver logado. Requisições públicas (a grande maioria do site — home,
// notícias, análises) simplesmente ignoram esse header no backend, então
// não tem problema em sempre tentar enviá-lo.
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  // A paginação do Django devolve `next` absoluto. Mantenha essas chamadas
  // no mesmo proxy, inclusive quando o backend alterna localhost/127.0.0.1.
  if (USE_LOCAL_API_PROXY && config.url && /^https?:\/\//.test(config.url)) {
    const url = new URL(config.url);
    if (url.protocol === "http:" && ["127.0.0.1", "localhost"].includes(url.hostname) && url.port === "8000" && url.pathname.startsWith("/api/")) {
      config.url = `${url.pathname.slice(4)}${url.search}`;
    }
  }
  const token = tokenStorage.getAccess();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Fila de requisições que falharam por token expirado enquanto uma
// renovação já estava em andamento — evita disparar VÁRIAS chamadas de
// refresh em paralelo quando várias requisições tomam 401 ao mesmo tempo
// (ex.: a Home dispara 3 chamadas simultâneas logo no carregamento).
let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh = tokenStorage.getRefresh();
  if (!refresh) return null;

  if (!refreshPromise) {
    refreshPromise = axios
      .post(`${API_REQUEST_BASE_URL}/api/auth/token/refresh/`, { refresh })
      .then((res) => {
        // `SIMPLE_JWT.ROTATE_REFRESH_TOKENS=True` (backend) + `BLACKLIST_AFTER_ROTATION=True`:
        // toda renovação invalida o refresh token antigo e devolve um NOVO
        // junto do access token — se não salvarmos esse novo refresh aqui,
        // a PRÓXIMA renovação tenta usar o token já invalidado e falha,
        // deslogando o usuário (mesmo com o refresh token original ainda
        // dentro do prazo de 7 dias). Sem isso, o usuário ficava deslogado
        // sempre que voltava ao site depois de mais de ~30min (tempo do
        // access token) mas menos de 7 dias.
        if (res.data.refresh) tokenStorage.set(res.data.access, res.data.refresh);
        else tokenStorage.setAccess(res.data.access);
        return res.data.access as string;
      })
      .catch(() => {
        tokenStorage.clear();
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;

    if (error.response?.status === 401 && original && !original._retry) {
      original._retry = true;
      const newAccess = await refreshAccessToken();
      if (newAccess) {
        original.headers.Authorization = `Bearer ${newAccess}`;
        return api(original);
      }
    }

    return Promise.reject(error);
  },
);
