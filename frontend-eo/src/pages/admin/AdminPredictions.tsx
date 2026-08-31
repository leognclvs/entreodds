import { useEffect, useState } from "react";

import { LoadingState } from "@/components/ui/LoadingState";
import { useModelVersions, usePredictionSettings, useUpdatePredictionSettings } from "@/hooks/useAdminPredictions";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { HomeAdvantageMode, PredictionSettingsFormInput } from "@/types/predictions";

type CampoDePeso =
  | "weight_xg" | "weight_goals" | "weight_recent_form" | "weight_home_advantage"
  | "weight_possession" | "weight_shots" | "weight_defense" | "weight_head_to_head";

/** Os 6 pesos "de ataque" são normalizados ENTRE SI (a soma deles vira 100% da força ofensiva — ver `engine.normalize_weights`); Defesa e Confronto Direto são dials independentes, cada um na sua própria escala 0-100. */
const PESOS_ATAQUE: { campo: CampoDePeso; label: string }[] = [
  { campo: "weight_xg", label: "xG (ponderado por decaimento)" },
  { campo: "weight_goals", label: "Gols por jogo" },
  { campo: "weight_recent_form", label: "Forma recente (V/E/D)" },
  { campo: "weight_home_advantage", label: "Mando de campo" },
  { campo: "weight_possession", label: "Posse de bola" },
  { campo: "weight_shots", label: "Finalizações" },
];

const PESOS_INDEPENDENTES: { campo: CampoDePeso; label: string }[] = [
  { campo: "weight_defense", label: "Força defensiva" },
  { campo: "weight_head_to_head", label: "Confronto direto (H2H)" },
];

function ControleDePeso({
  label, valor, onChange,
}: {
  label: string;
  valor: number;
  onChange: (v: number) => void;
}) {
  return (
    <div>
      <div className="mb-1 flex items-center justify-between">
        <label className="text-xs font-semibold text-stone-700">{label}</label>
        <span className="font-mono text-xs font-bold text-stone-900">{valor}</span>
      </div>
      <input type="range" min={0} max={100} value={valor} onChange={(e) => onChange(Number(e.target.value))} className="w-full accent-stone-900" />
    </div>
  );
}

/** "Motor de Previsão": os pesos/parâmetros que `apps.predictions.engine` usa para calcular força de time e gols esperados — cada PATCH cria uma nova versão imutável (`ModelVersion`), listada abaixo como histórico. */
export default function AdminPredictions() {
  const { data: settings, isLoading } = usePredictionSettings();
  const { data: versoes } = useModelVersions();
  const atualizar = useUpdatePredictionSettings();

  const [form, setForm] = useState<PredictionSettingsFormInput | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState(false);

  useEffect(() => {
    if (!settings) return;
    setForm({
      weight_xg: settings.weight_xg,
      weight_goals: settings.weight_goals,
      weight_recent_form: settings.weight_recent_form,
      weight_home_advantage: settings.weight_home_advantage,
      weight_head_to_head: settings.weight_head_to_head,
      weight_defense: settings.weight_defense,
      weight_possession: settings.weight_possession,
      weight_shots: settings.weight_shots,
      matches_count: settings.matches_count,
      decay_factor: Number(settings.decay_factor),
      home_advantage_factor: Number(settings.home_advantage_factor),
      home_advantage_mode: settings.home_advantage_mode,
      label: "",
    });
  }, [settings]);

  function atualizarCampo<K extends keyof PredictionSettingsFormInput>(campo: K, valor: PredictionSettingsFormInput[K]) {
    setForm((f) => (f ? { ...f, [campo]: valor } : f));
    setSucesso(false);
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    setErro(null);
    setSucesso(false);
    try {
      await atualizar.mutateAsync(form);
      setSucesso(true);
      atualizarCampo("label", "");
    } catch {
      setErro("Não foi possível salvar a configuração.");
    }
  }

  if (isLoading || !form) return <LoadingState />;

  const somaAtaque =
    form.weight_xg + form.weight_goals + form.weight_recent_form + form.weight_home_advantage + form.weight_possession + form.weight_shots;

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Motor de Previsão</h2>
        <p className="text-sm text-stone-500">Pesos e parâmetros usados para calcular força de time e gols esperados (λ).</p>
      </div>

      <form onSubmit={aoSubmeter} className="space-y-6">
        <div className="border border-stone-200 p-4">
          <div className="mb-3 flex items-center justify-between">
            <p className="text-[11px] font-bold tracking-wide text-stone-500 uppercase">Pesos de Ataque (normalizados entre si)</p>
            <span className="text-[10px] text-stone-400">soma atual: {somaAtaque}</span>
          </div>
          <div className="space-y-4">
            {PESOS_ATAQUE.map((p) => (
              <ControleDePeso
                key={p.campo}
                label={p.label}
                valor={form[p.campo]}
                onChange={(v) => atualizarCampo(p.campo, v)}
              />
            ))}
          </div>
        </div>

        <div className="border border-stone-200 p-4">
          <p className="mb-3 text-[11px] font-bold tracking-wide text-stone-500 uppercase">Pesos Independentes</p>
          <div className="space-y-4">
            {PESOS_INDEPENDENTES.map((p) => (
              <ControleDePeso
                key={p.campo}
                label={p.label}
                valor={form[p.campo]}
                onChange={(v) => atualizarCampo(p.campo, v)}
              />
            ))}
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Partidas recentes consideradas</label>
            <input
              type="number"
              min={1}
              className={classeInput}
              value={form.matches_count}
              onChange={(e) => atualizarCampo("matches_count", Number(e.target.value))}
            />
          </div>
          <div>
            <label className={classeLabel}>Modo de vantagem de mando</label>
            <select
              className={classeInput}
              value={form.home_advantage_mode}
              onChange={(e) => atualizarCampo("home_advantage_mode", e.target.value as HomeAdvantageMode)}
            >
              <option value="global">Global (um fator para todas as competições)</option>
              <option value="per_competition">Por competição</option>
            </select>
          </div>
          <div>
            <label className={classeLabel}>Fator de decaimento temporal (0–1)</label>
            <input
              type="number"
              step="0.01"
              min={0}
              max={1}
              className={classeInput}
              value={form.decay_factor}
              onChange={(e) => atualizarCampo("decay_factor", Number(e.target.value))}
            />
          </div>
          <div>
            <label className={classeLabel}>Multiplicador de vantagem de mando</label>
            <input
              type="number"
              step="0.01"
              min={1}
              className={classeInput}
              value={form.home_advantage_factor}
              onChange={(e) => atualizarCampo("home_advantage_factor", Number(e.target.value))}
            />
          </div>
        </div>

        <div>
          <label className={classeLabel}>Rótulo desta versão (opcional, aparece no histórico abaixo)</label>
          <input
            placeholder='Ex.: "aumentei peso do xG após revisão de fevereiro"'
            className={classeInput}
            value={form.label}
            onChange={(e) => atualizarCampo("label", e.target.value)}
          />
        </div>

        {erro && <p className="border border-red-300 bg-red-50 p-3 text-xs text-red-700">{erro}</p>}
        {sucesso && <p className="border border-emerald-300 bg-emerald-50 p-3 text-xs text-emerald-700">Configuração salva — uma nova versão foi registrada no histórico.</p>}

        <div className="border-t border-stone-200 pt-5">
          <button
            type="submit"
            disabled={atualizar.isPending}
            className="bg-stone-900 px-5 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {atualizar.isPending ? "Salvando..." : "Salvar configuração"}
          </button>
        </div>
      </form>

      <div className="mt-10">
        <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">Histórico de Versões</h3>
        {!versoes || versoes.length === 0 ? (
          <p className="text-sm text-stone-400">Nenhuma versão registrada ainda.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                  <th className="w-16 py-2 text-left">Versão</th>
                  <th className="py-2 text-left">Rótulo</th>
                  <th className="py-2 text-left">Criada em</th>
                </tr>
              </thead>
              <tbody>
                {versoes.map((v) => (
                  <tr key={v.id} className="border-b border-stone-100">
                    <td className="py-2 font-mono text-stone-900">v{v.version}</td>
                    <td className="py-2 text-stone-600">{v.label || "—"}</td>
                    <td className="py-2 text-stone-400">{new Date(v.created_at).toLocaleString("pt-BR")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
