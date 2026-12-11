"""
ABERTURA DO CONJUNTO LACRADO (uma única vez). Executável com dois modos:

    python experimentos\\abrir_lacrado.py --simular              # ensaio com dados de DESENVOLVIMENTO; não lê o lacrado; não cria trava
    python experimentos\\abrir_lacrado.py --confirmar-abertura   # ABERTURA REAL: só com a flag explícita; cria a trava; irreversível

Sem nenhuma flag o script apenas mostra esta ajuda e SAI. A abertura real exige, nesta ordem:
  1. a trava (`resultados/lacrado/ABERTURA_TRAVA.json`) ainda não existir (a abertura é única);
  2. o conjunto lacrado ser exatamente o registrado (contagem e hash SHA-256 em `lacrado.py`);
  3. o git ter os registros commitados: sem alterações em arquivos rastreados de `docs/` e `backend-eo/experimentos/`, e o
     `docs/DECISOES.md` do HEAD conter "REGISTROS FINAIS ANTES DA ABERTURA DO LACRADO" (marca de tempo anterior ao resultado);
  4. existirem os hiperparâmetros do bloco final (`resultados/etapa_c/hiperparametros_O4.json`) e as regras (`regras_R1.json`).
A trava (data, hash dos ids lacrados, commit do git, hash dos arquivos de código e de regras) é criada DEPOIS de calcular os resultados e
ANTES de gravá-los ou mostrá-los, de modo que falha anterior ao cálculo não "queima" a abertura, mas nada pode ser visto sem a trava.
Saída única: relatório em `resultados/lacrado/abertura_<data>/` e impresso uma vez. Quem autoriza a abertura é o usuário (docs/DECISOES.md, H7).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avaliacao_final as af  # noqa: E402
import lacrado  # noqa: E402
import v0_offline as v0  # noqa: E402

PASTA = Path(__file__).resolve().parent
RAIZ_REPO = PASTA.parents[1]
ET = PASTA / "resultados" / "etapa_c"
SAIDA_REAL = PASTA / "resultados" / "lacrado"
SAIDA_SIM = PASTA / "resultados" / "lacrado_simulacao"
TRAVA = SAIDA_REAL / "ABERTURA_TRAVA.json"
MARCA_DECISOES = "REGISTROS FINAIS ANTES DA ABERTURA DO LACRADO"
CORTE_SIMULACAO = datetime(2026, 9, 1, tzinfo=timezone.utc)  # só para o ensaio: período de DESENVOLVIMENTO tratado como "lacrado"

ARQUIVOS_MONITORADOS = ["docs/DECISOES.md", "backend-eo/experimentos/resultados/etapa_c/regras_R1.json", "backend-eo/experimentos/resultados/etapa_c/hiperparametros_O4.json"]


def carregar_regras() -> dict:
    return json.loads((ET / "regras_R1.json").read_text(encoding="utf-8"))


def carregar_entradas(partidas: list) -> tuple[dict, dict, dict]:
    """ids dos times, xG ausente e tipos de competição (só metadados; nenhum desfecho)."""
    ids_partidas = {p.id for p in partidas}
    with (v0.PASTA_DADOS / "partidas.csv").open(encoding="utf-8", newline="") as f:
        ids_times = {r["id"]: (r["home_team_id"], r["away_team_id"]) for r in csv.DictReader(f) if r["id"] in ids_partidas}
    xg_none = pd.read_csv(v0.PASTA_DADOS / "xg_status.csv").set_index("match_id")["xg_none"].to_dict()
    xg_ok = {k: (not v) for k, v in xg_none.items() if k in ids_partidas}
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    return ids_times, xg_ok, tipos


def verificar_git(estrito: bool) -> dict:
    """Confere que os registros estão commitados. Em modo estrito levanta erro; no ensaio só informa."""
    info = {}
    try:
        info["commit"] = af.git("rev-parse", "HEAD", cwd=RAIZ_REPO)
        sujo = af.git("status", "--porcelain", "--untracked-files=no", "--", "docs", "backend-eo/experimentos", cwd=RAIZ_REPO)
        info["arquivos_rastreados_modificados"] = [l for l in sujo.splitlines() if l.strip()]
        no_head = af.git("show", "HEAD:docs/DECISOES.md", cwd=RAIZ_REPO)
        info["marca_no_head"] = MARCA_DECISOES in no_head
        info["commit_do_decisoes"] = af.git("log", "-1", "--format=%H", "--", "docs/DECISOES.md", cwd=RAIZ_REPO)
    except Exception as e:  # noqa: BLE001
        info["erro_git"] = str(e)
    ok = ("erro_git" not in info) and not info.get("arquivos_rastreados_modificados") and info.get("marca_no_head", False)
    info["ok"] = bool(ok)
    if estrito and not ok:
        raise RuntimeError(f"Registros não estão commitados; abertura recusada. Detalhe: {info}")
    return info


def _emitir(res: dict, regras: dict, titulo: str, nota: str, pasta: Path, df: pd.DataFrame) -> str:
    md, tab_abs, tab_comp = af.relatorio_md(res, regras, titulo, {"nota": nota})
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "relatorio.md").write_text(md, encoding="utf-8")
    tab_abs.to_csv(pasta / "metricas_por_tipo.csv", index=False, encoding="utf-8")
    tab_comp.to_csv(pasta / "metricas_por_competicao.csv", index=False, encoding="utf-8")
    df.to_csv(pasta / "previsoes_e_resultados.csv", index=False, encoding="utf-8")
    resumo = {t: {"n": r["n"], "veredito": r["veredito"]} for t, r in res["por_tipo"].items()}
    (pasta / "resultado.json").write_text(json.dumps({"veredito_global": res["veredito_global"], "por_tipo": resumo, "n_total": res["n_total"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    return md


def simular(regras: dict) -> int:
    """Ensaio completo com dados de DESENVOLVIMENTO (corte fictício 2026-09-01). Não lê jogos lacrados e não cria trava."""
    dev, _, _ = lacrado.carregar_dev()
    assert all(p.date < lacrado.CORTE for p in dev)
    hp = json.loads((PASTA / "resultados" / "etapa_v1" / "hiperparametros_escolhidos.json").read_text(encoding="utf-8"))["O3"]
    ids_times, xg_ok, tipos = carregar_entradas(dev)
    df = af.calcular_candidatos(dev, CORTE_SIMULACAO, hp, ids_times, xg_ok, tipos)
    assert pd.to_datetime(df.date, utc=True).max() < pd.Timestamp(lacrado.CORTE), "simulação não pode tocar o lacrado"
    res = af.avaliar_tudo(df, regras)
    gitinfo = verificar_git(estrito=False)
    md = _emitir(res, regras, "SIMULAÇÃO — NÃO É O LACRADO (dados de desenvolvimento, corte fictício 2026-09-01)", "Ensaio do script; os números NÃO valem para a decisão.", SAIDA_SIM, df)
    print(md)
    print("\n[ensaio] verificação de git (informativa no ensaio):", json.dumps(gitinfo, ensure_ascii=False))
    print(f"[ensaio] relatório em {SAIDA_SIM}. Nenhuma trava foi criada; o lacrado não foi lido.")
    return 0


def abrir(regras: dict) -> int:
    """ABERTURA REAL (irreversível). Só chega aqui com --confirmar-abertura."""
    if TRAVA.exists():
        print(f"RECUSADO: o lacrado já foi aberto ({TRAVA}). Nova abertura é proibida.")
        return 3
    lacrado.verificar_integridade()
    gitinfo = verificar_git(estrito=True)
    hp = json.loads((ET / "hiperparametros_O4.json").read_text(encoding="utf-8"))["hp"]
    assert hp == regras["hiperparametros_bloco_final"], "hiperparâmetros do bloco final diferem das regras registradas"
    todas = v0.carregar_partidas()
    ids_times, xg_ok, tipos = carregar_entradas(todas)
    df = af.calcular_candidatos(todas, lacrado.CORTE, hp, ids_times, xg_ok, tipos)
    assert len(df) == lacrado.N_LACRADO, f"esperava {lacrado.N_LACRADO} jogos lacrados com nomes válidos, achei {len(df)}"
    res = af.avaliar_tudo(df, regras)
    h, n = lacrado.hash_dos_lacrados(todas)
    arquivos = [RAIZ_REPO / a for a in ARQUIVOS_MONITORADOS] + sorted((PASTA).glob("*.py")) + [PASTA / "tipos_competicao.csv", v0.PASTA_DADOS / "partidas.csv", v0.PASTA_DADOS / "xg_status.csv"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    af.criar_trava(TRAVA, {"aberto_em_utc": af.agora_utc(), "hash_ids_lacrados": h, "n_lacrados": n, "git": gitinfo, "hash_arquivos": af.hash_arquivos(arquivos),
                           "python": sys.version, "relatorio": f"resultados/lacrado/abertura_{stamp}/relatorio.md"})
    md = _emitir(res, regras, "ABERTURA DO CONJUNTO LACRADO (única)", f"Corte {lacrado.CORTE.isoformat()}; {n} jogos; hash {h[:16]}…", SAIDA_REAL / f"abertura_{stamp}", df)
    print(md)
    print(f"\nTrava criada em {TRAVA}. Relatório em {SAIDA_REAL / ('abertura_' + stamp)}.")
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Abertura do conjunto lacrado (ver o cabeçalho do arquivo).", add_help=True)
    ap.add_argument("--simular", action="store_true", help="ensaio com dados de desenvolvimento (não lê o lacrado, não cria trava)")
    ap.add_argument("--confirmar-abertura", action="store_true", help="ABERTURA REAL e irreversível; cria a trava")
    args = ap.parse_args(argv)
    if args.simular == args.confirmar_abertura:   # nenhuma flag ou as duas
        print(__doc__)
        print("Nada foi executado. Use --simular (ensaio) ou --confirmar-abertura (real, só com autorização do usuário).")
        return 2
    regras = carregar_regras()
    return simular(regras) if args.simular else abrir(regras)


if __name__ == "__main__":
    sys.exit(main())
