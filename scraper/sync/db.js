// Cliente Postgres local do scraper — substitui sync/supabaseAdmin.js do EntreOdds original.
// Mesma ideia de inicialização preguiçosa (só conecta no primeiro uso real), pelo mesmo motivo
// documentado no arquivo original: discovery/tournamentCache.js importa isso para o cache
// permanente de campeonatos, mas discovery/ é independente/extraível e continua funcionando sem
// nenhuma credencial de banco configurada quando nunca chama nada que toque o pool.
import pg from 'pg';
import 'dotenv/config';

const { Pool } = pg;

let pool = null;

function getPool() {
  if (pool) return pool;
  const connectionString = process.env.DATABASE_URL;
  if (!connectionString) {
    throw new Error(
      'DATABASE_URL é obrigatório (defina em scraper/.env). ' +
        'Ex.: postgresql://apostas_app:SUASENHA@localhost:5432/apostas_db',
    );
  }
  pool = new Pool({ connectionString });
  return pool;
}

export async function query(text, params = []) {
  return getPool().query(text, params);
}

export async function queryOne(text, params = []) {
  const { rows } = await query(text, params);
  return rows[0] ?? null;
}

export async function queryOneOrThrow(text, params = []) {
  const row = await queryOne(text, params);
  if (!row) throw new Error(`Query não retornou nenhuma linha: ${text}`);
  return row;
}

function quoteIdent(name) {
  return `"${name}"`;
}

// Monta um INSERT genérico a partir de um objeto JS { coluna: valor } — usado no lugar de
// `.insert(obj)` do supabase-js. Ignora chaves com valor `undefined` (mas mantém `null`
// explícito, que grava NULL de propósito). jsonb (ex.: stats_total) pode ir como objeto JS puro
// — o driver `pg` serializa pra JSON automaticamente.
export function buildInsert(table, obj) {
  const keys = Object.keys(obj).filter((k) => obj[k] !== undefined);
  const columns = keys.map(quoteIdent).join(', ');
  const placeholders = keys.map((_, i) => `$${i + 1}`).join(', ');
  const values = keys.map((k) => obj[k]);
  return { text: `INSERT INTO ${table} (${columns}) VALUES (${placeholders}) RETURNING *`, values };
}

// Monta um UPDATE genérico por id — usado no lugar de `.update(obj).eq('id', id)`.
export function buildUpdate(table, id, obj) {
  const keys = Object.keys(obj).filter((k) => obj[k] !== undefined);
  const setClause = keys.map((k, i) => `${quoteIdent(k)} = $${i + 1}`).join(', ');
  const values = keys.map((k) => obj[k]);
  values.push(id);
  return { text: `UPDATE ${table} SET ${setClause} WHERE id = $${values.length} RETURNING *`, values };
}

// Insert em lote — usado no lugar de `.insert([...])` (replaceMatchEvents, replacePlayerMatchStats
// etc). Assume que todas as linhas têm o mesmo conjunto de colunas (sempre o caso aqui, vêm de um
// .map() uniforme).
export async function insertMany(table, rows) {
  if (rows.length === 0) return;
  const keys = Object.keys(rows[0]);
  const columns = keys.map(quoteIdent).join(', ');
  const valuesSql = [];
  const values = [];
  let paramIndex = 1;
  for (const row of rows) {
    const placeholders = keys.map(() => `$${paramIndex++}`);
    valuesSql.push(`(${placeholders.join(', ')})`);
    for (const k of keys) values.push(row[k]);
  }
  await query(`INSERT INTO ${table} (${columns}) VALUES ${valuesSql.join(', ')}`, values);
}
