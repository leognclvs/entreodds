import { BarChart3, Bell, Bookmark, FlaskConical, LineChart, Lock, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useStudioAccess } from "@/hooks/useStudio";
import { Alertas } from "./studio/Alertas";
import { Cenarios } from "./studio/Cenarios";
import { Comparador } from "./studio/Comparador";
import { Paineis } from "./studio/Paineis";
import { INITIAL, useNotices, useSaved, type Config } from "./studio/shared";
import { botaoPrimario } from "./studio/ui";

type Aba = "comparador" | "paineis" | "cenarios" | "alertas";

const RECURSOS: { icone: ReactNode; titulo: string; texto: string }[] = [
  { icone: <BarChart3 size={20} />, titulo: "Comparador", texto: "Times e jogadores lado a lado, com filtros de mando, período e adversário." },
  { icone: <LineChart size={20} />, titulo: "Tendências", texto: "Gráfico de média móvel para ver a forma de cada perfil jogo a jogo." },
  { icone: <FlaskConical size={20} />, titulo: "Cenários", texto: "Simule placares e veja como mudam as chances no campeonato." },
  { icone: <Bell size={20} />, titulo: "Alertas e relatórios", texto: "Avisos de escalação, resultado e métricas; exporte em CSV ou PDF." },
];

/** Tela de apresentação para quem ainda não tem o Estúdio no plano. */
function Apresentacao() {
  return (
    <section className="mx-auto max-w-3xl py-12">
      <p className="flex items-center gap-2 text-xs font-semibold tracking-widest text-stone-500 uppercase">
        <Sparkles size={14} /> EntreOdds Premium
      </p>
      <h1 className="my-4 font-serif text-4xl leading-tight font-bold">Seu estúdio de futebol</h1>
      <p className="max-w-xl text-stone-600">
        Compare times e jogadores, acompanhe tendências, salve seus estudos e simule resultados. Tudo com os mesmos dados das estatísticas do site.
      </p>
      <ul className="my-8 grid gap-4 sm:grid-cols-2">
        {RECURSOS.map((r) => (
          <li key={r.titulo} className="border border-stone-200 p-4">
            <span className="text-stone-700">{r.icone}</span>
            <p className="mt-2 font-serif text-lg font-semibold">{r.titulo}</p>
            <p className="text-sm text-stone-500">{r.texto}</p>
          </li>
        ))}
      </ul>
      <Link className={botaoPrimario} to="/premium"><Lock size={14} /> Conhecer o Premium</Link>
    </section>
  );
}

export default function Studio() {
  const access = useStudioAccess();
  const { profile } = useAuth();
  const [aba, setAba] = useState<Aba>("comparador");
  const [config, setConfig] = useState<Config>(INITIAL);
  const [names, setNames] = useState<Record<string, string>>({});
  const can = (key: string) => !!access.data?.features[key];
  const owner = profile?.user;
  const painéis = useSaved(owner, can("studio_saved"));
  const avisos = useNotices(owner, can("studio_alerts"));
  const naoLidos = avisos.data?.filter((n) => !n.read_at).length ?? 0;

  if (access.isLoading) return <LoadingState />;
  if (!can("studio_compare")) return <Apresentacao />;

  const abas: { id: Aba; nome: string; icone: ReactNode; contador?: number }[] = [
    { id: "comparador", nome: "Comparador", icone: <BarChart3 size={15} /> },
    { id: "paineis", nome: "Painéis", icone: <Bookmark size={15} />, contador: painéis.data?.length },
    { id: "cenarios", nome: "Cenários", icone: <FlaskConical size={15} /> },
    { id: "alertas", nome: "Alertas", icone: <Bell size={15} />, contador: naoLidos },
  ];

  return (
    <section className="mx-auto max-w-6xl">
      <header className="mb-6">
        <p className="text-xs font-semibold tracking-widest text-stone-500 uppercase">Premium · análise esportiva</p>
        <h1 className="mt-1 font-serif text-3xl font-bold">Estúdio de futebol</h1>
      </header>

      <nav className="mb-6 flex gap-1 overflow-x-auto border-b border-stone-300" role="tablist" aria-label="Seções do Estúdio">
        {abas.map((a) => (
          <button
            key={a.id}
            role="tab"
            aria-selected={aba === a.id}
            onClick={() => setAba(a.id)}
            className={`-mb-px inline-flex shrink-0 items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-semibold tracking-wider uppercase transition-colors ${
              aba === a.id ? "border-stone-900 text-stone-900" : "border-transparent text-stone-500 hover:text-stone-900"
            }`}
          >
            {a.icone} {a.nome}
            {!!a.contador && (
              <span className={`min-w-5 rounded-full px-1.5 py-0.5 text-center text-[10px] ${a.id === "alertas" ? "bg-red-600 text-white" : "bg-stone-200 text-stone-700"}`}>{a.contador}</span>
            )}
          </button>
        ))}
      </nav>

      {/* O comparador fica montado para não perder filtros e resultado ao trocar de aba. */}
      <div hidden={aba !== "comparador"}>
        <Comparador config={config} setConfig={setConfig} names={names} setNames={setNames} can={can} owner={owner} />
      </div>
      {aba === "paineis" && (
        <Paineis owner={owner} permitido={can("studio_saved")} abrir={(c) => { setConfig(c); setAba("comparador"); }} />
      )}
      {aba === "cenarios" && <Cenarios permitido={can("studio_scenarios")} />}
      {aba === "alertas" && (
        <Alertas config={config} names={names} owner={owner} permitido={can("studio_alerts")} irParaComparador={() => setAba("comparador")} />
      )}
    </section>
  );
}
