import { BarChart3 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { api } from "@/lib/api";
import { useStudioOptions, type Choice } from "@/hooks/useStudio";
import {
  INITIAL, METRICAS_RANKING_JOGADOR, METRICAS_RANKING_TIME, formatarDataAte, formatarNumero, useRunner,
  type Config, type RankingResult,
} from "./shared";
import { DestaquesCompeticao } from "./Destaques";
import { Aviso, Campo, ComoLer, Grupo, Segmentado, Seletor, Vazio, botao, botaoPrimario, controle } from "./ui";

type Tipo = "teams" | "players";
type Modo = "average" | "total" | "per90";

const POSICOES: Choice[] = [{ id: "G", name: "Goleiro" }, { id: "D", name: "Defensor" }, { id: "M", name: "Meio-campo" }, { id: "F", name: "Atacante" }];

interface Props {
  permitido: boolean;
  /** Abre o Comparador com os perfis escolhidos e o MESMO recorte do ranking. */
  abrir: (config: Config, nomes: Record<string, string>) => void;
}

export function Rankings({ permitido, abrir }: Props) {
  const { busy, error, run } = useRunner();
  const [tipo, setTipo] = useState<Tipo>("teams");
  const [metrica, setMetrica] = useState("goals_for");
  const [modo, setModo] = useState<Modo>("average");
  const [ordem, setOrdem] = useState<"desc" | "asc">("desc");
  const [top, setTop] = useState<"5" | "10" | "20" | "50">("10");
  const [competicao, setCompeticao] = useState("");
  const [temporada, setTemporada] = useState("");
  const [mando, setMando] = useState<"all" | "home" | "away">("all");
  const [amostra, setAmostra] = useState<"all" | "recent">("all");
  const [ultimos, setUltimos] = useState(10);
  const [posicao, setPosicao] = useState("");
  const [minJogos, setMinJogos] = useState("");
  const [minMinutos, setMinMinutos] = useState("");
  const [resultado, setResultado] = useState<RankingResult | null>(null);
  const [selecionados, setSelecionados] = useState<Set<string>>(new Set());

  const opcoes = useStudioOptions("competitions", "", "", "", { season: temporada || undefined });
  const jogadores = tipo === "players";
  const metricas = jogadores ? METRICAS_RANKING_JOGADOR : METRICAS_RANKING_TIME;
  const nomeCampeonato = opcoes.data?.competitions.find((c) => c.id === competicao)?.name ?? "";
  const invalidar = () => { setResultado(null); setSelecionados(new Set()); };
  const mudar = <T,>(set: (v: T) => void) => (v: T) => { set(v); invalidar(); };

  const trocarTipo = (novo: Tipo) => {
    setTipo(novo);
    setMetrica(novo === "players" ? "rating" : "goals_for");
    if (novo === "teams") { setModo((m) => (m === "per90" ? "average" : m)); setPosicao(""); }
    invalidar();
  };

  const gerar = () =>
    run(async () => {
      const corpo = {
        kind: tipo, metric: metrica, mode: modo, order: ordem, top: Number(top), competition: competicao, season: temporada || null, venue: mando,
        last_matches: amostra === "all" ? null : ultimos,
        ...(jogadores && posicao ? { position: posicao } : {}),
        ...(minJogos ? { min_games: Number(minJogos) } : {}),
        ...(jogadores && minMinutos ? { min_minutes_total: Number(minMinutos) } : {}),
      };
      setResultado((await api.post<RankingResult>("/studio/ranking/", corpo)).data);
      setSelecionados(new Set());
    });

  const alternar = (id: string) =>
    setSelecionados((atual) => { const novo = new Set(atual); if (novo.has(id)) novo.delete(id); else novo.add(id); return novo; });

  const abrirComparador = () => {
    if (!resultado) return;
    const alvo = selecionados.size ? resultado.items.filter((i) => selecionados.has(i.id)) : resultado.items.slice(0, 4);
    const label = [temporada || "Todas as temporadas", nomeCampeonato].filter(Boolean).join(" · ");
    const escopo = { competition: competicao, season: temporada || null, competition_type: null, label };
    abrir(
      {
        ...INITIAL, kind: tipo, entities: alvo.map((i) => i.id), entity_scopes: Object.fromEntries(alvo.map((i) => [i.id, escopo])),
        competition: competicao, season: temporada || undefined, venue: mando, last_matches: amostra === "all" ? null : ultimos, metric: metrica,
        position: jogadores && posicao ? posicao : undefined,
      },
      Object.fromEntries(alvo.map((i) => [i.id, i.name])),
    );
  };

  const rotuloMetrica = metricas.find((m) => m.id === metrica)?.name ?? metrica;
  const piso = resultado?.minimums;
  const unidadePct = metrica === "ballPossession";
  const unidadeValor = resultado ? (resultado.mode === "average" ? "Média por jogo" : resultado.mode === "total" ? "Total no recorte" : "Por 90 minutos") : "";

  const th = "border-b border-stone-900 px-2 py-1.5 text-[13px] font-semibold text-stone-600";
  const td = "h-8 border-b border-stone-200 px-2 whitespace-nowrap tabular-nums";
  const contexto = resultado
    ? [nomeCampeonato, temporada || "todas as temporadas", unidadeValor.toLowerCase(), resultado.direction === "lower" ? "menor = melhor" : ""].filter(Boolean).join(" · ")
    : "";

  return (
    <div className="grid gap-6 lg:grid-cols-[232px_1fr]">
      <aside className="space-y-1.5 border-stone-200 lg:self-start lg:border-r lg:pr-4">
        <Segmentado rotulo="Ranking de" value={tipo} opcoes={[{ id: "teams", nome: "Times" }, { id: "players", nome: "Jogadores" }]} onChange={trocarTipo} />

        <Grupo titulo="Recorte" aberto>
          <Seletor rotulo="Campeonato" value={competicao} vazio="Escolha…" choices={opcoes.data?.competitions ?? []} onChange={mudar(setCompeticao)} />
          <Seletor rotulo="Temporada" value={temporada} vazio="Todas" choices={opcoes.data?.seasons ?? []} onChange={mudar(setTemporada)} />
          <Segmentado rotulo="Mando" value={mando} opcoes={[{ id: "all", nome: "Todos" }, { id: "home", nome: "Casa" }, { id: "away", nome: "Fora" }]} onChange={mudar(setMando)} />
          <Segmentado rotulo="Amostra" value={amostra} opcoes={[{ id: "all", nome: "Temporada" }, { id: "recent", nome: "Últimos" }]} onChange={mudar(setAmostra)} />
          {amostra === "recent" && (
            <Campo rotulo="Últimos jogos de cada perfil">
              <input className={controle} type="number" min="1" max="100" value={ultimos} onChange={(e) => { setUltimos(+e.target.value); invalidar(); }} />
            </Campo>
          )}
        </Grupo>

        <Grupo titulo="Ranking" aberto>
          <Seletor rotulo="Métrica" value={metrica} vazio="Escolha…" choices={metricas} onChange={(v) => { setMetrica(v || metrica); invalidar(); }} />
          <Segmentado
            rotulo="Valor"
            value={modo}
            opcoes={[{ id: "average", nome: "Média" }, { id: "total", nome: "Total" }, ...(jogadores ? [{ id: "per90" as Modo, nome: "Por 90" }] : [])]}
            onChange={mudar(setModo)}
          />
          <div className="grid grid-cols-2 gap-2">
            <Segmentado rotulo="Ordem" value={ordem} opcoes={[{ id: "desc", nome: "Maior" }, { id: "asc", nome: "Menor" }]} onChange={mudar(setOrdem)} />
            <Campo rotulo="Top">
              <select className={controle} value={top} onChange={(e) => { setTop(e.target.value as typeof top); invalidar(); }}>
                {(["5", "10", "20", "50"] as const).map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </Campo>
          </div>
          {jogadores && <Seletor rotulo="Posição" value={posicao} vazio="Todas" choices={POSICOES} onChange={mudar(setPosicao)} />}
        </Grupo>

        <Grupo titulo="Mínimos de amostra">
          <Campo rotulo="Mínimo de jogos (piso 5)">
            <input className={controle} type="number" min="5" max="100" placeholder="5" value={minJogos} onChange={(e) => { setMinJogos(e.target.value); invalidar(); }} />
          </Campo>
          {jogadores && (
            <Campo rotulo={`Mínimo de minutos (piso ${modo === "per90" ? 450 : 300})`}>
              <input className={controle} type="number" min="1" max="5000" placeholder={modo === "per90" ? "450" : "300"} value={minMinutos} onChange={(e) => { setMinMinutos(e.target.value); invalidar(); }} />
            </Campo>
          )}
          <p className="text-[13px] text-stone-600">O piso não pode ser reduzido: com menos jogos, a média é instável.</p>
        </Grupo>

        <div className="pt-2">
          <button className={botaoPrimario} disabled={busy || !permitido || !competicao} onClick={gerar}>
            <BarChart3 size={13} /> {busy ? "Calculando…" : "Gerar ranking"}
          </button>
          {!permitido && <p className="mt-1 text-[13px] text-stone-600">Os rankings não estão disponíveis no seu plano.</p>}
        </div>
      </aside>

      <div className="min-w-0 space-y-4">
        {error && <Aviso tipo="erro">{error}</Aviso>}
        {!resultado ? (
          <Vazio titulo="Monte um ranking">
            Escolha o campeonato (e a temporada), a métrica e o tipo de valor. O ranking usa só os jogos já coletados e respeita os mesmos filtros do Comparador.
          </Vazio>
        ) : (
          <div data-bloco="ranking">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h2 className="text-base font-semibold">{resultado.order === "desc" ? "Maiores" : "Menores"}: {rotuloMetrica}</h2>
              <span className="text-[13px] text-stone-600" title="O Studio só enxerga o que já foi coletado; jogos posteriores a esta data ainda não estão no banco.">
                {contexto} · dados até {formatarDataAte(resultado.data_until)}
              </span>
              <span className="flex-1" />
              {resultado.items.length > 0 && <button className={botao} onClick={abrirComparador} title="Sem marcação, abre os 4 primeiros, com o mesmo recorte (campeonato, temporada, mando e amostra).">Comparar os marcados</button>}
            </div>
            <ComoLer>
              {resultado.excluded > 0 && (
                <p>
                  {resultado.excluded} de {resultado.considered} ficaram de fora: {resultado.excluded_missing} {resultado.absent_rule === "zero" ? "sem estatísticas" : "sem a métrica"} e {resultado.excluded_sample} abaixo do mínimo de {piso?.games} jogos {resultado.absent_rule === "zero" ? "com estatísticas" : "com a métrica"}{piso?.minutes ? ` e ${piso.minutes} min` : ""}.
                </p>
              )}
              {resultado.items.length > Number(resultado.top) && <p>Empates na última posição também aparecem.</p>}
              {resultado.items.some((i) => i.small_sample) && <p>“Amostra pequena”: menos de 10 jogos com a métrica; a média é instável.</p>}
              {resultado.notes.map((n) => <p key={n}>{n}</p>)}
            </ComoLer>

            {resultado.items.length === 0 ? (
              <Vazio titulo="Nenhum perfil atinge a amostra mínima">
                {piso && `Mínimo: ${piso.games} jogos com a métrica${piso.minutes ? ` e ${piso.minutes} minutos` : ""}. `}
                Tente outra métrica, a temporada inteira ou menos filtros.
              </Vazio>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr>
                      <th className={`${th} w-8`} aria-label="Selecionar para comparar" />
                      <th className={`${th} text-left`}>Pos.</th>
                      <th className={`${th} text-left`}>{jogadores ? "Jogador" : "Time"}</th>
                      {jogadores && <th className={`${th} text-left`}>Time</th>}
                      <th className={`${th} text-right`}>{unidadeValor}{unidadePct ? " (%)" : ""}</th>
                      <th className={`${th} text-right`}>Base</th>
                      {jogadores && <th className={`${th} text-right`}>Minutos</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {resultado.items.map((i) => (
                      <tr key={i.id}>
                        <td className={td}>
                          <input type="checkbox" aria-label={`Comparar ${i.name}`} checked={selecionados.has(i.id)} onChange={() => alternar(i.id)} />
                        </td>
                        <td className={`${td} text-stone-600`}>{i.rank}º</td>
                        <td className={`${td} font-semibold`}>
                          <Link className="hover:underline" to={`/${jogadores ? "jogadores" : "times"}/${i.id}`}>{i.name}</Link>
                          {i.small_sample && <span className="ml-2 text-[13px] font-normal text-amber-800" title="Menos de 10 jogos com esta métrica: a média é instável.">(amostra pequena)</span>}
                        </td>
                        {jogadores && <td className={`${td} text-stone-600`}>{i.team}</td>}
                        <td className={`${td} text-right font-semibold`}>{formatarNumero(i.value, 2)}</td>
                        <td className={`${td} text-right text-stone-600`} title={resultado.absent_rule === "zero" ? `${i.samples} de ${i.games} jogos do recorte têm estatísticas coletadas (contagem ausente = 0)` : `${i.samples} de ${i.games} jogos do recorte têm esta métrica`}>
                          {i.samples}{i.samples !== i.games ? ` de ${i.games}` : ""} jogos
                        </td>
                        {jogadores && <td className={`${td} text-right text-stone-600`}>{i.minutes}</td>}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="mt-1 text-[13px] text-stone-600">
              {resultado.ranked} {jogadores ? "jogadores" : "times"} no ranking{resultado.excluded > 0 ? ` · ${resultado.excluded} ficaram de fora` : ""} · {selecionados.size ? `${selecionados.size} marcados` : "sem marcação, “Comparar” abre os 4 primeiros"}.
            </p>
          </div>
        )}
        <DestaquesCompeticao key={`${competicao}|${temporada}|${amostra === "all" ? "" : ultimos}`} competicao={competicao} temporada={temporada} ultimos={amostra === "all" ? null : ultimos} permitido={permitido} />
      </div>
    </div>
  );
}
