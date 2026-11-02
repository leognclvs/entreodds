/*
 * Exporta os dados de UMA liga/temporada do Sofascore pelo seu navegador e
 * baixa um arquivo .json que o EntreOdds importa (`manage.py import_sofascore`
 * ou o botão "Importar arquivo" em /admin/sofascore).
 *
 * COMO USAR
 *  1. No navegador, abra qualquer endereço da API, por exemplo:
 *       https://api.sofascore.com/api/v1/unique-tournament/325/seasons
 *     (o JSON aparece na tela — é isso que faz as chamadas abaixo serem do mesmo
 *     site e passarem sem bloqueio de CORS).
 *  2. Abra o console (F12 -> Console), cole TODO este arquivo e edite as duas
 *     linhas de configuração abaixo (TORNEIO e TEMPORADA) antes de apertar Enter.
 *  3. Espere terminar (o console mostra o progresso). O download começa sozinho.
 *
 * Faz poucas dezenas de chamadas, com pausa entre elas. Se o Sofascore
 * responder com erro/bloqueio, o script para e baixa o que já conseguiu.
 */
(async () => {
  const TORNEIO = 325;      // ID do torneio (ex.: 325 = Brasileirão Série A)
  const TEMPORADA = 87678;  // ID da temporada (veja /unique-tournament/<torneio>/seasons)
  const COM_DETALHES_DAS_PARTIDAS = true; // estatísticas/escalações/incidentes das partidas encerradas
  const PAUSA_MS = 350;

  const base = "/api/v1";
  const saida = [];
  const dorme = (ms) => new Promise((r) => setTimeout(r, ms));
  let falhas = 0;

  async function pega(path) {
    try {
      const r = await fetch(base + path, { credentials: "omit" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const data = await r.json();
      saida.push({ path, data });
      falhas = 0;
      return data;
    } catch (e) {
      console.warn("falhou", path, e.message);
      if (++falhas >= 6) throw new Error("Muitas falhas seguidas — parando.");
      return null;
    } finally {
      await dorme(PAUSA_MS);
    }
  }

  try {
    const t = `/unique-tournament/${TORNEIO}/season/${TEMPORADA}`;
    await pega(`${t}/standings/total`);
    await pega(`${t}/top-players/overall`);
    const info = await pega(`${t}/rounds`);
    const rodadas = (info?.rounds || []).map((r) => r.round).filter(Boolean);
    const total = rodadas.length ? Math.max(...rodadas) : (info?.currentRound?.round || 1);

    const eventos = [];
    for (let n = 1; n <= Math.min(total, 50); n++) {
      console.log(`rodada ${n}/${total}`);
      const d = await pega(`${t}/events/round/${n}`);
      eventos.push(...(d?.events || []));
    }

    const times = new Set();
    eventos.forEach((e) => { times.add(e.homeTeam?.id); times.add(e.awayTeam?.id); });

    if (COM_DETALHES_DAS_PARTIDAS) {
      const encerradas = eventos.filter((e) => e.status?.type === "finished");
      let i = 0;
      for (const e of encerradas) {
        console.log(`partida ${++i}/${encerradas.length}`);
        await pega(`/event/${e.id}`);
        await pega(`/event/${e.id}/statistics`);
        await pega(`/event/${e.id}/lineups`);
        await pega(`/event/${e.id}/incidents`);
      }
    }

    for (const id of [...times].filter(Boolean)) {
      console.log(`time ${id}`);
      await pega(`/team/${id}`);
      await pega(`/team/${id}/players`);
      await pega(`/team/${id}/events/last/0`);
      await pega(`/team/${id}/events/next/0`);
    }
  } catch (e) {
    console.error(e.message);
  }

  const blob = new Blob([JSON.stringify(saida)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `sofascore-${TORNEIO}-${TEMPORADA}.json`;
  a.click();
  console.log(`Pronto: ${saida.length} respostas no arquivo ${a.download}`);
})();
