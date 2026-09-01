// Pure parser for SofaScore match incidents → MatchEvent objects.
// No async calls, no side effects. Accepts any JSON that contains an "incidents" array.

import type { MatchEvent } from './matchService';

// ─── Raw SofaScore types ──────────────────────────────────────────────────────

interface SofaPerson { name?: string; [k: string]: unknown }

interface SofaIncident {
  incidentType?: string;
  incidentClass?: string;
  time?: number;
  addedTime?: number;
  isHome?: boolean;
  goalType?: string;
  player?: SofaPerson;
  playerIn?: SofaPerson;
  playerOut?: SofaPerson;
  assist1?: SofaPerson;
  homeScore?: number;
  awayScore?: number;
  reason?: string;
  injury?: boolean;
  [k: string]: unknown;
}

// ─── Public types ─────────────────────────────────────────────────────────────

export type ImportedEvent = Omit<MatchEvent, 'id' | 'match_id'>;

export interface EventImportCounts {
  goals: number;
  ownGoals: number;
  penalties: number;
  cards: number;
  substitutions: number;
  ignored: number;
  total: number;
}

export interface EventImportResult {
  events: ImportedEvent[];
  counts: EventImportCounts;
}

// ─── Root detection ───────────────────────────────────────────────────────────

function extractIncidents(json: unknown): SofaIncident[] {
  if (Array.isArray(json)) return json as SofaIncident[];
  const obj = json as Record<string, unknown>;
  if (Array.isArray(obj.incidents)) return obj.incidents as SofaIncident[];
  // Try any array-valued field whose first item has incidentType
  for (const val of Object.values(obj)) {
    if (
      Array.isArray(val) &&
      val.length > 0 &&
      typeof (val[0] as SofaIncident).incidentType === 'string'
    ) {
      return val as SofaIncident[];
    }
  }
  throw new Error(
    'Nenhum array de incidentes encontrado. O JSON deve conter um campo "incidents".',
  );
}

// ─── Main parser ──────────────────────────────────────────────────────────────

export function parseSofascoreEvents(input: string | object): EventImportResult {
  const json: unknown = typeof input === 'string' ? JSON.parse(input) : input;
  const raw = extractIncidents(json);

  const events: ImportedEvent[] = [];
  const counts: EventImportCounts = {
    goals: 0, ownGoals: 0, penalties: 0,
    cards: 0, substitutions: 0, ignored: 0, total: 0,
  };

  for (const inc of raw) {
    const iType = inc.incidentType;

    // Structural / non-event incident types → always skip
    if (
      !iType ||
      iType === 'period' ||
      iType === 'injuryTime' ||
      iType === 'inGamePenalty'   // penalty-shootout overhead; the goal itself is a separate incident
    ) {
      counts.ignored++;
      continue;
    }

    const team: 'home' | 'away' = inc.isHome !== false ? 'home' : 'away';
    // `Math.max(0, ...)`: a Sofascore ocasionalmente manda `time` negativo em
    // incidentes ligados a período pré-jogo/checagem de VAR antes do apito
    // inicial — não existe "minuto negativo" de partida de verdade, e
    // `MatchEvent.minute` é `PositiveSmallIntegerField` no Django: sem o
    // clamp, esse UM evento com valor negativo rejeitava (400) a gravação
    // de TODOS os eventos da partida (gravados em lote, `Promise.all` — ver
    // `sync/matchWrites.js#replaceMatchEvents`), não só o evento inválido.
    const minute = Math.max(0, inc.time ?? 0);
    const addedTime = inc.addedTime;

    // ── Goals ──────────────────────────────────────────────────────────────────
    if (iType === 'goal') {
      const goalType = inc.goalType ?? '';
      let type: MatchEvent['type'];
      if (goalType === 'ownGoal')   { type = 'own_goal';  counts.ownGoals++; }
      else if (goalType === 'penalty') { type = 'penalty'; counts.penalties++; }
      else                           { type = 'goal';     counts.goals++; }

      const descParts: string[] = [];
      if (addedTime) descParts.push(`+${addedTime}'`);
      if (inc.homeScore != null && inc.awayScore != null)
        descParts.push(`${inc.homeScore}–${inc.awayScore}`);

      events.push({
        type,
        minute,
        team,
        player_name: inc.player?.name ?? '',
        assist_player_name: inc.assist1?.name ?? '',
        description: descParts.join(' ') || '',
      });
      counts.total++;
      continue;
    }

    // ── Cards ──────────────────────────────────────────────────────────────────
    if (iType === 'card') {
      const cls = inc.incidentClass ?? '';
      let type: MatchEvent['type'];
      if (cls === 'yellow')                             type = 'yellow_card';
      else if (cls === 'red')                           type = 'red_card';
      else if (cls === 'yellowRed' || cls === 'secondYellow') type = 'red_card';
      else { counts.ignored++; continue; }

      const descParts: string[] = [];
      if (addedTime) descParts.push(`+${addedTime}'`);
      if (cls === 'yellowRed' || cls === 'secondYellow') descParts.push('Segundo Amarelo');
      if (inc.reason) descParts.push(inc.reason);

      events.push({
        type,
        minute,
        team,
        player_name: inc.player?.name ?? '',
        assist_player_name: '',
        description: descParts.join(' · ') || '',
      });
      counts.cards++;
      counts.total++;
      continue;
    }

    // ── Substitutions ──────────────────────────────────────────────────────────
    if (iType === 'substitution') {
      const descParts: string[] = [];
      if (addedTime) descParts.push(`+${addedTime}'`);
      if (inc.playerOut?.name) descParts.push(`Saiu: ${inc.playerOut.name}`);
      if (inc.injury)          descParts.push('Lesão');

      events.push({
        type: 'substitution',
        minute,
        team,
        player_name: inc.playerIn?.name ?? '',
        assist_player_name: inc.playerOut?.name ?? '',
        description: descParts.join(' · ') || '',
      });
      counts.substitutions++;
      counts.total++;
      continue;
    }

    // Everything else (varDecision, passing network, animations…)
    counts.ignored++;
  }

  // Chronological order
  events.sort((a, b) => a.minute - b.minute);

  return { events, counts };
}
