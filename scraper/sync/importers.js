// Reaproveita os parsers PUROS do EntreOdds (copiados em scraper/parsers/, ver README) em vez
// de duplicar o mapeamento Sofascore/Oddspedia → schema local. Nenhum deles importa cliente de
// banco algum — só `import type` de matchService.ts (que nem foi copiado: esbuild/tsx elimina
// esse import em tempo de compilação por ser usado só como tipo, nunca como valor) e, no caso de
// sofascorePlayerJsonImporter.ts, um import real de ./playerPositions.ts (copiado junto).
//
// Rodar via `tsx` (registrado no package.json) é o que permite importar .ts diretamente daqui.
export {
  validatePlayerJson,
  importPlayerJson,
  buildTeamRegistryEntry,
  buildPlayerEntryFromRaw,
  sofascorePlayerPhotoUrl,
  namesMatch,
  teamNamesMatch,
  resolveTeamSide,
  resolveTeamName,
  applyImportResult,
} from '../parsers/sofascorePlayerJsonImporter.ts';

export { importSofascoreJson } from '../parsers/sofascoreJsonImporter.ts';

export { parseSofascoreEvents } from '../parsers/sofascoreEventImporter.ts';

export { parseOddspediaOddsMovements } from '../parsers/oddspediaOddsImporter.ts';
