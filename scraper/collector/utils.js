export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// Transforma um caminho de URL em um nome de arquivo seguro, usado para endpoints
// desconhecidos capturados automaticamente (matches/{id}/misc/*.json).
export function sanitizeFilename(value) {
  const cleaned = String(value)
    .replace(/^\/+/, '')
    .replace(/\/+/g, '_')
    .replace(/[^a-zA-Z0-9_-]+/g, '_')
    .slice(0, 150);
  return cleaned || 'unknown';
}

// Gera um slug (kebab-case, ascii) a partir de um texto — usado para nomear a subpasta de
// temporada em matches/{temporada}/ (ver saver.js#seasonFolderFor).
export function slugify(value) {
  const cleaned = String(value ?? '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '') // remove acentos (marcas diacríticas combinantes)
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s-]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
  return cleaned || 'unknown';
}
