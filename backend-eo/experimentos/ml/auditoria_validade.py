"""Auditoria de validade dos dados do ML (SOMENTE LEITURA; H104). Não olha resultado de modelo e não altera nenhum dado.

Roda a partir de backend-eo/experimentos:  python ml/auditoria_validade.py
Lê dados/partidas.csv, dados/gols_por_tempo.csv, tipos_competicao.csv e ml/dados_ml/variaveis_finais.csv. Escreve ml/saida_validade.json."""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EXP = AQUI.parent
sys.path.insert(0, str(AQUI))
from validador_placar import motivo_jogo, motivo_valor  # noqa: E402

DATA_EXTRACAO = datetime(2026, 11, 25, tzinfo=timezone.utc)      # partidas.csv extraído em 24/11/2026


def ler(caminho):
    with Path(caminho).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def resumo(r, **extra):
    return {"id": r.get("id") or r.get("match_id"), "competicao": r.get("competition_name"), "temporada": r.get("season_name"), "data": r.get("date"),
            "jogo": f"{r.get('home_team_name', '')} x {r.get('away_team_name', '')}", "placar": f"{r.get('home_score')} x {r.get('away_score')}",
            "penaltis": f"{r.get('home_penalties', '')} x {r.get('away_penalties', '')}", **extra}


def janela_temporada(nome):
    """Janela larga esperada para a temporada: 'AA/AA' = 01/06 do 1º ano a 31/08 do 2º; 'AAAA' = o ano civil (com 15 dias de folga)."""
    try:
        if "/" in nome:
            a, b = (2000 + int(x) for x in nome.split("/"))
            return datetime(a, 6, 1, tzinfo=timezone.utc), datetime(b, 8, 31, 23, 59, tzinfo=timezone.utc)
        a = int(nome)
        return datetime(a - 1, 12, 17, tzinfo=timezone.utc), datetime(a + 1, 1, 15, tzinfo=timezone.utc)
    except ValueError:
        return None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = ler(EXP / "dados" / "partidas.csv")
    t = ler(AQUI / "dados_ml" / "variaveis_finais.csv")
    tipos = {r["competition"]: r["tipo"] for r in ler(EXP / "tipos_competicao.csv")}
    por_id = {r["id"]: r for r in p}
    ids_tabela = {r["match_id"] for r in t}
    out = {"arquivos": {"partidas.csv": hashlib.sha256((EXP / "dados" / "partidas.csv").read_bytes()).hexdigest(),
                        "variaveis_finais.csv": hashlib.sha256((AQUI / "dados_ml" / "variaveis_finais.csv").read_bytes()).hexdigest()},
           "linhas": {"partidas": len(p), "tabela_ml": len(t)}}

    # 1) placar inválido (validador do pré-registro v2)
    out["placar_invalido_partidas"] = [resumo(r, motivo=m, na_tabela_ml=r["id"] in ids_tabela) for r in p if (m := motivo_jogo(r["home_score"], r["away_score"]))]
    out["placar_invalido_tabela_ml"] = [{"id": r["match_id"], "data": r["date"], "tipo": r["tipo"], "bloco": r["bloco"], "placar": f"{r['home_score']} x {r['away_score']}", "motivo": m}
                                        for r in t if (m := motivo_jogo(r["home_score"], r["away_score"]))]
    out["placar_maximo_partidas"] = max(max(float(r["home_score"] or 0), float(r["away_score"] or 0)) for r in p)
    out["penaltis_campo_invalido"] = [resumo(r) for r in p if any(r[c] not in ("", None) and motivo_valor(r[c]) not in (None, "acima_de_15") for c in ("home_penalties", "away_penalties"))]
    out["penaltis_so_um_lado"] = [resumo(r) for r in p if (r["home_penalties"] == "") != (r["away_penalties"] == "")]

    # 2) duplicatas
    out["id_duplicado_partidas"] = [i for i, n in Counter(r["id"] for r in p).items() if n > 1]
    out["id_duplicado_tabela_ml"] = [i for i, n in Counter(r["match_id"] for r in t).items() if n > 1]
    out["sofascore_id_duplicado"] = [i for i, n in Counter(r["sofascore_id"] for r in p if r["sofascore_id"]).items() if n > 1]
    datas, datas_ruins = {}, []
    for r in p:
        try:
            datas[r["id"]] = datetime.fromisoformat(r["date"])
        except ValueError:
            datas_ruins.append(resumo(r))
    pares = defaultdict(list)
    for r in p:
        if r["home_team_id"] and r["away_team_id"] and r["id"] in datas:
            pares[frozenset((r["home_team_id"], r["away_team_id"]))].append(r)
    dup, inv = [], []
    for jogos in pares.values():
        jogos.sort(key=lambda r: datas[r["id"]])
        for a, b in zip(jogos, jogos[1:]):
            if datas[b["id"]] - datas[a["id"]] <= timedelta(hours=36):
                (dup if a["home_team_id"] == b["home_team_id"] else inv).append([resumo(a), resumo(b)])
    out["mesmo_confronto_mesmo_mando_em_36h (duplicata provável)"] = dup
    out["mesmo_confronto_mando_trocado_em_36h (mando invertido provável)"] = inv
    out["mesmo_time_nos_dois_lados"] = [resumo(r) for r in p if r["home_team_id"] and r["home_team_id"] == r["away_team_id"]]
    out["sem_id_de_time"] = {"jogos": sum(1 for r in p if not r["home_team_id"] or not r["away_team_id"]),
                             "na_tabela_ml": sum(1 for r in p if r["id"] in ids_tabela and (not r["home_team_id"] or not r["away_team_id"]))}
    agenda = defaultdict(list)
    for r in p:
        for c in ("home_team_id", "away_team_id"):
            if r[c] and r["id"] in datas:
                agenda[r[c]].append(r)
    apertado = {}
    for jogos in agenda.values():
        jogos.sort(key=lambda r: datas[r["id"]])
        for a, b in zip(jogos, jogos[1:]):
            if datas[b["id"]] - datas[a["id"]] < timedelta(hours=40):
                apertado[(a["id"], b["id"])] = [resumo(a), resumo(b)]
    out["mesmo_time_dois_jogos_em_menos_de_40h"] = list(apertado.values())
    repetidos = Counter((r["competition_name"], r["season_name"], r["home_team_name"], r["away_team_name"]) for r in p if tipos.get(r["competition_name"]) == "liga")
    por_comp = Counter()
    for (comp, temp, _, _), n in repetidos.items():
        if n > 1:
            por_comp[f"{comp} {temp}"] += 1
    out["liga_mesmo_mando_repetido_na_temporada (pares; pode ser formato legítimo)"] = dict(por_comp)

    # 3) datas e status
    out["data_ilegivel"] = datas_ruins
    out["data_posterior_a_extracao"] = [resumo(r) for r in p if r["id"] in datas and datas[r["id"]] >= DATA_EXTRACAO]
    fora = []
    for r in p:
        j = janela_temporada(r["season_name"])
        if r["id"] in datas and (j is None or not j[0] <= datas[r["id"]] <= j[1]):
            fora.append(resumo(r))
    out["data_fora_da_janela_da_temporada"] = fora
    out["status_nas_partidas"] = dict(Counter(r["status"] for r in p))
    out["status_nao_encerrado"] = [resumo(r, status=r["status"]) for r in p if r["status"] != "finished"]

    # 4) tabela do ML contra partidas.csv
    dif = []
    for r in t:
        o = por_id.get(r["match_id"])
        if o is None:
            dif.append({"id": r["match_id"], "motivo": "não está em partidas.csv"})
        elif (float(o["home_score"]), float(o["away_score"]), o["date"], o["home_team_id"], o["away_team_id"]) != (float(r["home_score"]), float(r["away_score"]), r["date"], r["home_team_id"], r["away_team_id"]):
            dif.append({"id": r["match_id"], "motivo": "placar, data ou times diferentes"})
    out["tabela_ml_difere_de_partidas"] = dif

    # 5) placar contra os eventos de gol (só jogos com eventos; é indício, não prova: eventos podem estar incompletos)
    ev = defaultdict(dict)
    for r in ler(EXP / "dados" / "gols_por_tempo.csv"):
        ev[r["match_id"]][r["side"]] = int(r["h1_pro"]) + int(r["h2_pro"])
    com, div = 0, []
    for r in p:
        e = ev.get(r["id"])
        if not e or sum(e.values()) == 0:
            continue
        com += 1
        c, f = e.get("home", 0), e.get("away", 0)
        if (float(r["home_score"]), float(r["away_score"])) != (c, f):
            div.append(resumo(r, gols_nos_eventos=f"{c} x {f}", na_tabela_ml=r["id"] in ids_tabela, tem_penaltis=r["home_penalties"] != ""))
    out["placar_contra_eventos"] = {"jogos_com_eventos_de_gol": com, "divergentes": len(div), "divergentes_com_penaltis": sum(d["tem_penaltis"] for d in div), "lista": div}

    # 6) disputas de pênaltis
    pen = [r for r in p if r["home_penalties"] != "" or r["away_penalties"] != ""]
    out["jogos_com_penaltis"] = {"total": len(pen), "empate_no_placar_gravado": sum(r["home_score"] == r["away_score"] for r in pen),
                                 "placar_gravado_sem_empate": [resumo(r, na_tabela_ml=r["id"] in ids_tabela, gols_nos_eventos=(f"{ev[r['id']].get('home', 0)} x {ev[r['id']].get('away', 0)}" if r["id"] in ev else "sem eventos")) for r in pen if r["home_score"] != r["away_score"]]}
    (AQUI / "saida_validade.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in out.items():
        if isinstance(v, list):
            print(k, "->", len(v))
        elif k == "placar_contra_eventos":
            print(k, "->", {a: b for a, b in v.items() if a != "lista"})
        elif k == "jogos_com_penaltis":
            print(k, "->", v["total"], "empate", v["empate_no_placar_gravado"], "sem empate", len(v["placar_gravado_sem_empate"]))
        else:
            print(k, "->", v)


if __name__ == "__main__":
    main()
