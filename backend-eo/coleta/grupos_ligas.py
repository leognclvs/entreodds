"""Passo 1 (SOMENTE LEITURA): ligas ativas por grupo, com pendências e cobertura de estatísticas (xG, escanteios, cartões).
Lê o retrato do banco e os arquivos locais de experimentos (sem alterá-los). Uso: python coleta\\grupos_ligas.py"""
import csv
import glob
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ret = json.load(open(sorted(glob.glob(str(RAIZ / "coleta/retratos/retrato_antes_coleta_*.json")))[-1], encoding="utf-8"))
dados = RAIZ / "experimentos/dados"
rows = list(csv.DictReader(open(dados / "partidas.csv", encoding="utf-8", newline="")))


def nz(r, a, b):
    try:
        return float(r[a] or 0) != 0 or float(r[b] or 0) != 0
    except ValueError:
        return False


cob = {}
for r in rows:
    k = (r["competition_name"].strip(), r["season_name"].strip())
    d = cob.setdefault(k, [0, 0, 0, 0])
    d[0] += 1
    d[1] += nz(r, "home_xg", "away_xg")
    d[2] += nz(r, "home_corners", "away_corners")
    d[3] += nz(r, "home_yellow_cards", "away_yellow_cards")

GRUPOS = {
    "1. Brasil nacionais": ["Brasileirão Série A", "Brasileirão Série B", "Brasileirão Série C", "Brasileirão Série D"],
    "2. Estaduais e outras do Brasil": ["Paulistão Série A1", "Paulistão Série A2", "Campeonato Paranaense", "Paranaense 2ª Divisão"],
    "3. Europa principais (1ª divisão)": ["Premier League", "Bundesliga", "LaLiga", "Serie A", "Ligue 1", "Primeira Liga"],
    "4. Europa 2ªs/3ªs divisões": ["EFL Championship", "EFL League One", "EFL League Two", "2. Bundesliga", "3. Liga", "LaLiga 2", "Serie B", "Ligue 2", "Segunda Liga"],
    "5. Copas nacionais e supercopas": ["FA Cup", "EFL Cup", "DFB Pokal", "Copa del Rey", "Coppa Italia", "Coupe de France", "Taça de Portugal", "Copa do Brasil", "Supercopa do Brasil", "Franz Beckenbauer Supercup"],
    "6. Competições continentais": ["Champions League", "Europa League", "Conference League", "Libertadores", "Sudamericana", "CONMEBOL Recopa"],
}
correntes = [l for l in ret["ligas"] if l["ativa"] and l["temporada"] in ("2026", "26/27")]
usados = set()
saida = []
for g, nomes in GRUPOS.items():
    saida.append(f"\n### {g}")
    saida.append("| Liga | Temp. | Encerradas | Pendentes (data passada) | Futuras agendadas | Última encerrada | xG | Escanteios | Cartões |")
    saida.append("|---|---|---|---|---|---|---|---|---|")
    for l in correntes:
        if l["liga"].strip() in nomes:
            usados.add(l["slug"])
            n, xg, es, ca = cob.get((l["liga"].strip(), l["temporada"]), [0, 0, 0, 0])
            pc = lambda v: f"{100 * v / n:.0f}%" if n else "—"
            saida.append(f"| {l['liga']} | {l['temporada']} | {l['finalizadas']} | {l['agendadas_com_data_passada']} | {l['agendadas_futuras']} | {(l['ultima_finalizada'] or '—')[:10]} | {pc(xg)} | {pc(es)} | {pc(ca)} |")
outros = [l for l in correntes if l["slug"] not in usados]
saida.append("\n### Fora dos grupos acima (verificar)")
for l in outros:
    saida.append(f"- {l['liga']} {l['temporada']}: encerradas {l['finalizadas']}, pendentes {l['agendadas_com_data_passada']}, futuras {l['agendadas_futuras']}")
saida.append(f"\nTotal correntes ativas: {len(correntes)}; pendentes: {sum(l['agendadas_com_data_passada'] for l in correntes)}; futuras: {sum(l['agendadas_futuras'] for l in correntes)}")
print("\n".join(saida))
