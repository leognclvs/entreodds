import { useEffect } from "react";
import { useSearchParams } from "react-router-dom";

import { ScaledStage } from "@/components/broadcast/BroadcastStage";
import { useBroadcastOutput } from "@/hooks/useBroadcast";

/** Janela de saída da transmissão (sem cabeçalho nem menu). `?fundo=transparente` para sobrepor ao vídeo no OBS. */
export default function BroadcastOutput() {
  const [params] = useSearchParams();
  const transparent = params.get("fundo") === "transparente";
  const { data } = useBroadcastOutput();

  useEffect(() => {
    const elements = [document.documentElement, document.body];
    const before = elements.map((element) => element.style.background);
    elements.forEach((element) => { element.style.background = transparent ? "transparent" : "#020617"; });
    document.title = "Saída da transmissão";
    return () => elements.forEach((element, index) => { element.style.background = before[index]; });
  }, [transparent]);

  return (
    <div className="h-screen w-screen cursor-none overflow-hidden" onDoubleClick={() => void document.documentElement.requestFullscreen?.()}>
      <ScaledStage data={data} transparent={transparent} />
    </div>
  );
}
