"""Monitor AO VIVO da coleta (SOMENTE LEITURA): mostra, com atualização a cada segundo, o que a coleta em andamento está pedindo e gravando.

Não faz nenhum pedido à fonte, não grava em lugar nenhum e não altera arquivo da coleta. Lê apenas os registros que a própria coleta já escreve:
`coleta/logs/*.jsonl` (cada pedido), `coleta/diarios/*.jsonl` (cada gravação), `coleta/lotes/*.progresso.txt` (andamento por liga) e a trava
`coleta/.coleta.lock`. Só para mostrar o nome dos times no jogo em leitura, faz consultas de LEITURA ao banco (sessão somente leitura).
Só biblioteca padrão. Escuta apenas em 127.0.0.1.

Uso:  python scripts\\monitor_coleta.py [--porta 8765]   e abrir  http://127.0.0.1:8765
"""
import argparse
import json
import os
import queue
import re
import sys
import threading
import time
from collections import Counter, deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BACK = Path(__file__).resolve().parent.parent
COLETA = BACK / "coleta"
RECURSOS = {"statistics": "estatísticas", "lineups": "escalações", "incidents": "lances", "shotmap": "finalizações",
            "average-positions": "posições médias", "graph/momentum": "momentum"}


class Cauda:
    """Lê só o que foi acrescentado a um arquivo desde a última leitura."""

    def __init__(self):
        self.path, self.pos, self.resto = None, 0, b""

    def novas(self, path):
        trocou = path != self.path
        if trocou:
            self.path, self.pos, self.resto = path, 0, b""
        try:
            with open(path, "rb") as f:
                f.seek(self.pos)
                dados = f.read()
                self.pos = f.tell()
        except OSError:
            return trocou, []
        partes = (self.resto + dados).split(b"\n")
        self.resto = partes.pop()
        return trocou, [p for p in partes if p.strip()]


def mais_recente(pasta, padrao, excluir=()):
    arqs = [p for p in pasta.glob(padrao) if not p.name.startswith(excluir)] if pasta.exists() else []
    return max(arqs, key=lambda p: p.stat().st_mtime) if arqs else None


def epoch(t):
    try:
        return datetime.fromisoformat(t).timestamp()
    except (TypeError, ValueError):
        return None


class Estado:
    def __init__(self):
        self.lock = threading.Lock()
        self.cauda_log, self.cauda_dia = Cauda(), Cauda()
        self.zerar_log()
        self.zerar_dia()
        self.nomes, self.fila = {}, queue.Queue()

    def zerar_log(self):
        self.pedidos, self.recentes, self.tempos, self.resultados = 0, deque(maxlen=30), deque(), Counter()
        self.primeiro, self.ultimo = None, None

    def zerar_dia(self):
        self.linhas, self.por_tabela, self.ultimas, self.inicio_dia, self.ultima_grav = 0, Counter(), deque(maxlen=14), None, None

    def atualizar(self):
        log = mais_recente(COLETA / "logs", "*.jsonl", ("_",))
        with self.lock:
            if log:
                trocou, linhas = self.cauda_log.novas(log)
                if trocou:
                    self.zerar_log()
                for b in linhas:
                    try:
                        d = json.loads(b)
                    except ValueError:
                        continue
                    t = epoch(d.get("t"))
                    self.pedidos += 1
                    self.resultados[str(d.get("resultado"))] += 1
                    self.recentes.append((d.get("t"), d.get("path"), d.get("resultado")))
                    if t:
                        self.tempos.append(t)
                        self.primeiro = self.primeiro or t
                        self.ultimo = t
                    m = re.match(r"/event/(\d+)", str(d.get("path")))
                    if m and m.group(1) not in self.nomes:
                        self.nomes[m.group(1)] = None
                        self.fila.put(m.group(1))
                corte = time.time() - 300
                while self.tempos and self.tempos[0] < corte:
                    self.tempos.popleft()
            dia = (COLETA / "diarios" / log.name) if log else mais_recente(COLETA / "diarios", "*.jsonl")
            if dia and dia.exists():
                trocou, linhas = self.cauda_dia.novas(dia)
                if trocou:
                    self.zerar_dia()
                for b in linhas:
                    try:
                        d = json.loads(b)
                    except ValueError:
                        continue
                    self.linhas += 1
                    self.inicio_dia = self.inicio_dia or epoch(d.get("t"))
                    self.ultima_grav = epoch(d.get("t")) or self.ultima_grav
                    if d.get("tabela"):
                        self.por_tabela[f"{d.get('op')} {d.get('tabela')}"] += 1
                        self.ultimas.append({"t": d.get("t"), "op": d.get("op"), "tabela": d.get("tabela"), "pk": str(d.get("pk"))[:40]})

    def descrever(self, path):
        path = str(path)
        if path.endswith("/standings/total"):
            return "Classificação"
        if path.endswith("/rounds"):
            return "Lista de rodadas"
        m = re.search(r"/events/round/(\d+)", path)
        if m:
            return f"Calendário: rodada {m.group(1)}"
        m = re.match(r"/event/(\d+)(?:/(.+))?$", path)
        if m:
            nome = self.nomes.get(m.group(1)) or f"jogo {m.group(1)}"
            return f"{nome}: " + (RECURSOS.get(m.group(2), m.group(2)) if m.group(2) else "ficha")
        return path

    def snapshot(self):
        self.atualizar()
        agora = time.time()
        prog = mais_recente(COLETA / "lotes", "*.progresso.txt")
        texto = []
        if prog:
            try:
                texto = prog.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                pass
        esperado = {}
        for linha in reversed(texto):
            m = re.search(r"pedidos (\d+)[–-](\d+), teto (\d+)", linha)
            if m:
                esperado = {"min": int(m.group(1)), "max": int(m.group(2)), "teto": int(m.group(3))}
                break
            m = re.search(r"teto (\d+) pedidos", linha)
            if m:
                esperado = {"teto": int(m.group(1))}
                break
        trava = COLETA / ".coleta.lock"
        trava_txt = trava.read_text(encoding="utf-8", errors="replace").strip() if trava.exists() else None
        fim = next((l for l in reversed(texto) if l.startswith(("FIM", "INTERROMPIDO"))), None)
        with self.lock:
            ultimo = self.ultimo
            idade = (agora - ultimo) if ultimo else None
            bloqueio = any("bloq" in k.lower() or "403" in k or "429" in k for k in self.resultados)
            if trava_txt is None:
                status = "finalizada" if fim else "sem coleta rodando"
            elif bloqueio and idade is not None and idade < 600:
                status = "bloqueada"
            elif idade is not None and idade > 420:
                status = "parada"
            else:
                status = "ativa"
            return {
                "agora": agora, "status": status, "fim": fim, "trava": trava_txt, "arquivo": self.cauda_log.path.name if self.cauda_log.path else None,
                "pedidos": self.pedidos, "esperado": esperado, "resultados": dict(self.resultados),
                "taxa_60s": sum(1 for t in self.tempos if t > agora - 60) / 60, "taxa_5min": len(self.tempos) / 300,
                "ultimo_epoch": ultimo, "inicio_epoch": self.primeiro,
                "recentes": [{"t": t, "desc": self.descrever(p), "path": p, "res": r} for t, p, r in list(self.recentes)[::-1]],
                "gravacoes": self.linhas, "ultima_grav_epoch": self.ultima_grav, "por_tabela": self.por_tabela.most_common(12),
                "ultimas_gravacoes": list(self.ultimas)[::-1],
                "diario_mb": round(self.cauda_dia.pos / 1e6, 2), "progresso": texto[-8:],
            }


ESTADO = Estado()


def resolver_nomes():
    """Consulta (SOMENTE LEITURA) os times de cada jogo que a coleta está lendo."""
    try:
        sys.path.insert(0, str(BACK))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        from django.db import connection
        from apps.catalog.models import Match
        with connection.cursor() as cur:
            cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    except Exception as exc:  # sem nomes, o monitor continua funcionando
        print("nomes dos times indisponíveis:", exc, flush=True)
        return
    while True:
        eid = ESTADO.fila.get()
        try:
            linha = Match.objects.filter(sofascore_id=eid).values_list("home_team_name", "away_team_name").first()
            if linha is None and eid.isdigit():
                linha = Match.objects.filter(sofascore_id=int(eid)).values_list("home_team_name", "away_team_name").first()
        except Exception:
            linha = None
            try:
                connection.close()
            except Exception:
                pass
        ESTADO.nomes[eid] = f"{linha[0]} x {linha[1]}" if linha else f"jogo {eid} (ainda não está no banco)"


PAGINA = r"""<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><title>Coleta ao vivo</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#0d1117;color:#e6edf3;font:14px/1.45 system-ui,Segoe UI,sans-serif}
header{display:flex;gap:16px;align-items:center;padding:14px 20px;border-bottom:1px solid #30363d;flex-wrap:wrap}
h1{font-size:18px;margin:0}#badge{padding:3px 12px;border-radius:99px;font-weight:600;background:#30363d}
.ativa{background:#238636!important}.parada,.bloqueada{background:#da3633!important}.finalizada{background:#1f6feb!important}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px;padding:16px 20px}
.card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:14px}.card h2{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#8b949e;margin:0 0 10px}
.big{font-size:32px;font-weight:700;font-variant-numeric:tabular-nums}.sub{color:#8b949e;font-size:12px}
.bar{height:8px;background:#30363d;border-radius:4px;overflow:hidden;margin:8px 0}.bar i{display:block;height:100%;background:#2f81f7;width:0}
table{width:100%;border-collapse:collapse;font-size:12.5px}td{padding:3px 6px;border-top:1px solid #21262d;vertical-align:top}td.t{color:#8b949e;white-space:nowrap;font-variant-numeric:tabular-nums}
.wide{grid-column:1/-1}.novo{animation:f 1.2s}@keyframes f{from{background:#1f6feb55}to{background:transparent}}
.mono{font-family:Consolas,monospace;font-size:12px;color:#8b949e;white-space:pre-wrap;word-break:break-all}.bad{color:#f85149}
</style></head><body>
<header><h1>Coleta ao vivo</h1><span id="badge">...</span><span id="arq" class="sub"></span><span id="fim" class="sub"></span></header>
<main>
<div class="card"><h2>Pedidos à fonte</h2><div class="big" id="ped">0</div><div class="bar"><i id="barra"></i></div><div class="sub" id="esp"></div></div>
<div class="card"><h2>Ritmo</h2><div class="big" id="taxa">0</div><div class="sub" id="taxa2"></div><div class="sub" id="dec"></div></div>
<div class="card"><h2>Último pedido</h2><div class="big" id="idade">-</div><div id="ult" class="sub"></div><div id="res" class="sub"></div></div>
<div class="card"><h2>Gravações no banco (diário)</h2><div class="big" id="grav">0</div><div class="sub" id="gidade"></div><div class="sub" id="mb"></div><table id="tab"></table></div>
<div class="card wide"><h2>Pedidos mais recentes</h2><table id="rec"></table></div>
<div class="card wide"><h2>Últimas gravações</h2><table id="ug"></table></div>
<div class="card wide"><h2>Andamento (arquivo de progresso)</h2><div class="mono" id="prog"></div></div>
</main><script>
let snap=null,vistos=new Set();
const $=i=>document.getElementById(i),hora=t=>t?new Date(t).toLocaleTimeString('pt-BR'):'-',dur=s=>{s=Math.max(0,Math.round(s));const h=Math.floor(s/3600),m=Math.floor(s%3600/60);return (h?h+'h ':'')+(m||h?m+'min ':'')+(s%60)+'s'};
function linhas(el,rows){el.replaceChildren();for(const r of rows){const tr=document.createElement('tr');if(r.novo)tr.className='novo';for(const [txt,cls] of r.c){const td=document.createElement('td');td.textContent=txt;if(cls)td.className=cls;tr.appendChild(td)}el.appendChild(tr)}}
function desenhar(){if(!snap)return;const s=snap;const b=$('badge');b.textContent=s.status.toUpperCase();b.className=s.status.split(' ')[0];
$('arq').textContent=s.arquivo||'';$('fim').textContent=s.fim||'';
$('ped').textContent=s.pedidos;const e=s.esperado||{},alvo=e.max||e.teto;$('esp').textContent=e.min?`previsto: de ${e.min} a ${e.max} pedidos (teto ${e.teto})`:(e.teto?`teto: ${e.teto} pedidos`:'');
$('barra').style.width=alvo?Math.min(100,100*s.pedidos/alvo)+'%':'0';
$('taxa').textContent=(s.taxa_60s).toFixed(2)+' pedidos/s';$('taxa2').textContent='média dos últimos 5 min: '+s.taxa_5min.toFixed(2)+' pedidos/s';
const ini=s.inicio_epoch;$('dec').textContent=ini?'rodando há '+dur((s.ultimo_epoch||s.agora)-ini):'';
const agora=Date.now()/1000+(s.agora-Date.now()/1000)*0;const idade=s.ultimo_epoch?(Date.now()/1000-s.ultimo_epoch):null;
$('idade').textContent=idade===null?'-':'há '+dur(idade);$('idade').className='big'+(idade>420&&s.status!='finalizada'?' bad':'');
const r0=s.recentes[0];$('ult').textContent=r0?r0.desc:'';$('res').textContent=Object.entries(s.resultados).map(([k,v])=>k+': '+v).join('   ');
$('grav').textContent=s.gravacoes;const gi=s.ultima_grav_epoch?Date.now()/1000-s.ultima_grav_epoch:null;$('gidade').textContent=gi===null?'':'última gravação há '+dur(gi)+(idade!==null&&gi<idade?' (depois do último pedido: gravando o resultado dele)':'');$('mb').textContent='diário: '+s.diario_mb+' MB';
linhas($('tab'),s.por_tabela.map(([k,v])=>({c:[[k],[v,'t']]})));
linhas($('rec'),s.recentes.map(r=>{const n=!vistos.has(r.t+r.path);vistos.add(r.t+r.path);return{novo:n&&vistos.size>40,c:[[hora(r.t),'t'],[r.desc],[r.res,r.res=='ok'?'t':'bad'],[r.path,'t']]}}));
linhas($('ug'),s.ultimas_gravacoes.map(g=>({c:[[hora(g.t),'t'],[g.op],[g.tabela],[g.pk,'t']]})));
$('prog').textContent=s.progresso.join('\n')}
async function ciclo(){try{const r=await fetch('/dados',{cache:'no-store'});snap=await r.json();desenhar()}catch(e){$('badge').textContent='SEM CONEXÃO COM O MONITOR';$('badge').className='parada'}setTimeout(ciclo,1000)}
setInterval(desenhar,250);ciclo();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] == "/dados":
            corpo, tipo = json.dumps(ESTADO.snapshot(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
        elif self.path.split("?")[0] in ("/", "/index.html"):
            corpo, tipo = PAGINA.encode("utf-8"), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8765)
    a = ap.parse_args()
    threading.Thread(target=resolver_nomes, daemon=True).start()
    print(f"Monitor da coleta (somente leitura): http://127.0.0.1:{a.porta}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.porta), Handler).serve_forever()
