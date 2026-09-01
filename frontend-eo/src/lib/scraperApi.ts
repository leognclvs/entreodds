/**
 * Cliente HTTP para o servidor do scraper. Pode usar a URL/chave vindas do
 * build (`VITE_*`) ou um override salvo no navegador pelo admin.
 */
import axios from "axios";

export const SCRAPER_URL_STORAGE_KEY = "entreodds_scraper_url";
export const SCRAPER_API_KEY_STORAGE_KEY = "entreodds_scraper_api_key";
export const DEFAULT_SCRAPER_URL = import.meta.env.VITE_SCRAPER_URL ?? "http://localhost:4310";

export function getScraperUrl() {
  if (typeof window === "undefined") return DEFAULT_SCRAPER_URL;
  return window.localStorage.getItem(SCRAPER_URL_STORAGE_KEY)?.trim() || DEFAULT_SCRAPER_URL;
}

export function getScraperApiKey() {
  if (typeof window === "undefined") return import.meta.env.VITE_SCRAPER_API_KEY ?? "";
  return window.localStorage.getItem(SCRAPER_API_KEY_STORAGE_KEY)?.trim() || import.meta.env.VITE_SCRAPER_API_KEY || "";
}

export const scraperApi = axios.create();

scraperApi.interceptors.request.use((config) => {
  const apiKey = getScraperApiKey();
  config.baseURL = `${getScraperUrl().replace(/\/+$/, "")}/api`;
  config.headers = config.headers ?? {};
  if (apiKey) config.headers.Authorization = `Bearer ${apiKey}`;
  else delete config.headers.Authorization;
  return config;
});
