import config from './config.js';

// Logger próprio do Discovery Engine — deliberadamente não reaproveita `core/logger.js` do
// coletor, para que este módulo permaneça extraível/reutilizável de forma independente
// (ver "Arquitetura" no README.md).
const LEVELS = { debug: 10, info: 20, success: 20, warn: 30, error: 40, silent: 100 };
const COLORS = {
  debug: '\x1b[90m',
  info: '\x1b[36m',
  success: '\x1b[32m',
  warn: '\x1b[33m',
  error: '\x1b[31m',
  reset: '\x1b[0m',
};

const threshold = LEVELS[config.logLevel] ?? LEVELS.info;

function timestamp() {
  return new Date().toISOString().slice(11, 23);
}

function emit(level, message, ...rest) {
  if (LEVELS[level] < threshold) return;
  const color = COLORS[level] || '';
  const prefix = `${color}[${timestamp()}] [DISCOVERY] [${level.toUpperCase()}]${COLORS.reset}`;
  console.log(prefix, message, ...rest);
}

const logger = {
  debug: (msg, ...rest) => emit('debug', msg, ...rest),
  info: (msg, ...rest) => emit('info', msg, ...rest),
  success: (msg, ...rest) => emit('success', msg, ...rest),
  warn: (msg, ...rest) => emit('warn', msg, ...rest),
  error: (msg, ...rest) => emit('error', msg, ...rest),
};

export default logger;
