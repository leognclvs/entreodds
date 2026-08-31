import config from './config.js';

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

// Assinantes opcionais (ex.: o backend web, para transmitir logs ao vivo via SSE). Puramente
// aditivo: sem nenhum assinante registrado (uso normal via CLI), o comportamento do logger é
// idêntico ao original — só imprime no console. `onLog` devolve uma função para cancelar a
// inscrição.
const sinks = new Set();

export function onLog(fn) {
  sinks.add(fn);
  return () => sinks.delete(fn);
}

function timestamp() {
  return new Date().toISOString().slice(11, 23);
}

function stringifyArg(value) {
  if (typeof value === 'string') return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function emit(level, message, ...rest) {
  if (LEVELS[level] < threshold) return;
  const color = COLORS[level] || '';
  const prefix = `${color}[${timestamp()}] [${level.toUpperCase()}]${COLORS.reset}`;
  console.log(prefix, message, ...rest);

  if (sinks.size > 0) {
    const text = [message, ...rest].map(stringifyArg).join(' ');
    const entry = { level, message: text, time: Date.now() };
    for (const sink of sinks) {
      try {
        sink(entry);
      } catch {
        // Um assinante com bug nunca deve derrubar o logger.
      }
    }
  }
}

const logger = {
  debug: (msg, ...rest) => emit('debug', msg, ...rest),
  info: (msg, ...rest) => emit('info', msg, ...rest),
  success: (msg, ...rest) => emit('success', msg, ...rest),
  warn: (msg, ...rest) => emit('warn', msg, ...rest),
  error: (msg, ...rest) => emit('error', msg, ...rest),
};

export default logger;
