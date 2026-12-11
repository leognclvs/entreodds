r"""
Etapa (d) — tamanho dos efeitos estimados (descritivo) e tabelas de cobertura por competição-temporada.
Uso: python experimentos\efeitos_d.py   (somente leitura; grava resultados/etapa_d/efeitos.md e cobertura_<mercado>.csv)
Ajuste ÚNICO com todos os jogos elegíveis, usando os hiperparâmetros escolhidos no último bloco (O4) pela seleção aninhada.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados_d as dd  # noqa: E402
import modelo_d as md  # noqa: E402

SAIDA = Path(__file__).resolve().parent / "resultados" / "etapa_d"


def main() -> None:
    jogos, _ = dd.ler_jogos()
    linhas = ["# Etapa (d) — tamanho dos efeitos estimados (descritivo; DESENVOLVIMENTO, sem confirmação)\n",
              "Ajuste único com todos os jogos elegíveis e os hiperparâmetros do último bloco (O4). exp(efeito) = multiplicador da contagem esperada.\n"]
    for mercado in ("escanteios", "cartoes"):
        cob = dd.cobertura_por_competicao_temporada(jogos, mercado)
        with (SAIDA / f"cobertura_{mercado}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(cob[0].keys()))
            w.writeheader()
            w.writerows(cob)
        el, _ = dd.jogos_elegiveis(jogos, mercado)
        A = md.montar(el, mercado, dd.tipos_competicao())
        hps = json.loads((SAIDA / f"hiperparametros_{mercado}.json").read_text(encoding="utf-8"))["L3_time_rival_arbitro"][-1]["hp"]
        hp = md.HPD(meia_vida=hps["meia_vida"], lam_time=hps["lam_time"], lam_arb=hps["lam_arb"], lam_comp=hps["lam_comp"])
        x, p, ikt, ikm = md.ajustar(A, md.VARIANTES["L3_time_rival_arbitro"], hp, len(A.day), A.day[-1] + 1)
        n_ref = np.bincount(A.ref, minlength=A.n_ref + 1)[:A.n_ref]
        linhas.append(f"## {mercado} (hiperparâmetros {hps})\n")
        for nome, v, filtro in (("tendência própria do time (a)", p["a"], None), ("tendência do rival (d)", p["d"], None),
                                ("árbitro (r), só com ≥ 10 jogos", p["r"], n_ref >= 10)):
            vv = v[filtro] if filtro is not None else v
            q = np.exp(np.quantile(vv, [0.05, 0.5, 0.95]))
            linhas.append(f"- **{nome}**: desvio-padrão do log = {vv.std():.3f}; multiplicador P5 = {q[0]:.3f}, mediana = {q[1]:.3f}, P95 = {q[2]:.3f} (n = {len(vv)})")
        linhas.append(f"- **mando (média das competições)**: exp(h0) = {np.exp(p['h0'][0]):.3f}; 1/k total = {ikt:.3f}; 1/k por time = {ikm:.3f}\n")
    (SAIDA / "efeitos.md").write_text("\n".join(linhas), encoding="utf-8")
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
