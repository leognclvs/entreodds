/**
 * Logger próprio do Resilience Engine — deliberadamente separado do logger do coletor
 * principal para que este módulo continue funcionando isoladamente em qualquer projeto.
 */

const LEVELS = { debug: 10, info: 20, warn: 30, error: 40, silent: 100 };
const COLORS = {
  debug: '\x1b[90m',
  info: '\x1b[36m',
  warn: '\x1b[33m',
  error: '\x1b[31m',
  reset: '\x1b[0m',
};

function timestamp() {
  return new Date().toISOString().slice(11, 23);
}

/**
 * @param {string} [level] - Nível mínimo a ser exibido ('debug'|'info'|'warn'|'error'|'silent').
 * @param {string} [prefix] - Prefixo exibido em cada linha de log.
 * @returns {{debug: Function, info: Function, warn: Function, error: Function}}
 */
export function createLogger(level = 'info', prefix = 'Resilience') {
  const threshold = LEVELS[level] ?? LEVELS.info;

  function emit(lvl, message, ...rest) {
    if (LEVELS[lvl] < threshold) return;
    const color = COLORS[lvl] || '';
    console.log(`${color}[${timestamp()}] [${prefix}] [${lvl.toUpperCase()}]${COLORS.reset}`, message, ...rest);
  }

  return {
    debug: (msg, ...rest) => emit('debug', msg, ...rest),
    info: (msg, ...rest) => emit('info', msg, ...rest),
    warn: (msg, ...rest) => emit('warn', msg, ...rest),
    error: (msg, ...rest) => emit('error', msg, ...rest),
  };
}

export default createLogger;
