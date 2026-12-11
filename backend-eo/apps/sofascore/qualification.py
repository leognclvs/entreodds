"""Vagas à Libertadores/Sul-Americana 2027 do Brasileirão Série A 2026, aplicadas a CADA tabela final simulada.

Fonte oficial: Regulamento Específico da Série A 2026 (CBF), Art. 6º (§§1º a 5º), Art. 7º e Art. 8º.
  * Brasileirão: 1º ao 4º -> fase de grupos; 5º -> fase preliminar. Copa do Brasil 2026: campeão -> grupos; vice -> preliminar.
  * Título continental (Libertadores/Sul-Americana 2026) ocupa a vaga da CONMEBOL e LIBERA a nacional (§2º).
  * Clube com duas vagas nacionais fica com a mais benéfica; a outra é devolvida (§§3º e 4º).
  * Campeão da Copa já classificado por outro caminho: a vaga direta passa ao VICE e a preliminar do vice é devolvida (§5º).
  * Vaga liberada/devolvida volta à tabela e é repassada ao melhor colocado entre os não classificados (§2º). O artigo NÃO diz o tipo nem a
    ordem: adotamos a CASCATA (as vagas da tabela por posição entre os não classificados por outro caminho: grupos aos melhores, preliminar aos
    seguintes). A leitura literal (a devolvida mantém o tipo e pula o 5º) fica disponível em `redistribution='literal'`. Ver docs/DECISOES.md H27.
  * Sul-Americana: os 6 mais bem colocados, excluídos os classificados à Libertadores (Art. 7º). Descem os 4 últimos (Art. 8º).
Fora do regulamento da Série A (só imprensa; ver docs/DECISOES.md H24): o finalista da Copa REBAIXADO perde a vaga (exigência de estar na
Série A 2027); se for o campeão, a direta passa ao vice; se for o vice, a vaga volta à tabela.

Consequências (decisão do usuário, 24/11/2026): a vaga do finalista não depende da posição na tabela (sem "chance de Libertadores" para quem
não pode ter), a chance dele é 1 − P(rebaixamento) e ele não disputa a Sul-Americana. O resultado da final da Copa não altera a tabela.
"""
from __future__ import annotations

POLICY_NAME = "brasileirao_a_2026"
RULES_VERSION = "qualificacao-2027-v15-provas-condicionais-cascata"   # invalida projeções com provas antigas; distribuição preservada
GROUPS, PRE, SULA, REB = "zone-0", "zone-1", "zone-2", "zone-3"
#: Vagas nacionais à Libertadores (5 do Brasileirão + 2 da Copa do Brasil) e vagas da Sul-Americana (Art. 7º).
NATIONAL_SLOTS, SULA_SLOTS = 7, 6


class QualificationPolicy:
    """Resolve, para uma ordem final (lista de índices, do 1º ao último), quem fica em Libertadores (grupos), pré e Sul-Americana."""
    # REB entra aqui para que Libertadores = 1 − rebaixamento valha EXATAMENTE (mesmo desempate sorteado nas duas colunas).
    ids = (GROUPS, PRE, SULA, REB)

    def __init__(self, team_ids, finalists, *, relegated=4, libertadores_winner=None, sudamericana_winner=None, redistribution="cascata", devolve_rebaixado=False, finalista_desloca_sula=False):
        ids = [str(t) for t in team_ids]
        if len(set(ids)) != len(ids) or len(set(map(str, finalists))) != 2:
            raise ValueError('Participantes e finalistas devem ter identificadores distintos.')
        missing = [str(t) for t in list(finalists) + [x for x in (libertadores_winner, sudamericana_winner) if x] if str(t) not in ids]
        if missing or len(finalists) != 2:
            raise ValueError(f"Configuração de vagas inconsistente: times ausentes da tabela {missing} / finalistas {len(finalists)}")
        self.index = {t: i for i, t in enumerate(ids)}
        self.n = len(ids)
        self.finalists = [self.index[str(t)] for t in finalists]
        self.relegated = relegated
        if redistribution not in ("cascata", "literal"):
            raise ValueError("redistribution deve ser 'cascata' ou 'literal'")
        self.redistribution = redistribution
        # False (padrão): a vaga de um finalista da Copa que cair NÃO volta à tabela (o cenário ainda não existe; o usuário decidiu em 25/11/2026
        # tratar só as vagas dos 5º e 6º). Quando o rebaixamento do finalista se confirmar, ligar na configuração do perfil.
        self.devolve_rebaixado = devolve_rebaixado
        # False (padrão): o finalista da Copa fora do G4 (Grêmio) NÃO desloca a Sul-Americana: ela é do 7º ao 12º, contando a posição dele como a de
        # qualquer clube. Ele só entra na conta (tira uma vaga da faixa e a Sul-Americana desce ao 13º) se terminar na faixa SEM cair; decisão do
        # usuário em 25/11/2026: ligar quando isso se confirmar no fim do campeonato.
        self.finalista_desloca_sula = finalista_desloca_sula
        self.continental = {self.index[str(t)] for t in (libertadores_winner, sudamericana_winner) if t}

    @property
    def depth_libertadores(self):
        """Pior posição que ainda pode receber vaga à Libertadores neste cenário: os 7 clubes das vagas nacionais mais os campeões
        continentais (que ocupam a CONMEBOL e liberam a nacional) são os únicos classificados; cada vaga vai ao melhor colocado restante."""
        return NATIONAL_SLOTS + len(self.continental)

    @property
    def depth_grupos(self):
        """Pior posição que ainda pode receber vaga DIRETA (fase de grupos) neste cenário: os 4 primeiros, mais 1 devolvida pela Copa do Brasil e
        mais 1 por título continental (que libera a vaga nacional). Verificado por amostragem das tabelas em tests_qualification."""
        return 5 + len(self.continental)

    @property
    def guaranteed_depth(self):
        """Posições da tabela que recebem vaga à Libertadores (grupos ou preliminar) em QUALQUER cenário desta árvore. Na cascata, a tabela
        distribui no mínimo 4 de grupos + 1 preliminar + 1 preliminar devolvida pela Copa = 6 vagas, por posição; quem está certo entre os 6
        primeiros nunca disputa a Sul-Americana. Na leitura literal o 5º pode ser pulado, então só se garante o G4."""
        return 4 + 2 if self.redistribution == "cascata" else 4

    @property
    def depth_sula(self):
        return self.depth_libertadores + SULA_SLOTS

    @property
    def depth_sula_atual(self):
        """Árvore atual (sem continental, sem devolução, sem deslocamento): vagas por tabela nos 6 primeiros e Sul-Americana do 7º ao 12º."""
        return 6 + SULA_SLOTS

    def __call__(self, order):
        down = set(order[len(order) - self.relegated:])
        copa = self._copa(order, down if self.devolve_rebaixado else set())     # [("D", clube|None), ("P", clube|None)]
        if self.redistribution == "literal":
            return self._literal(order, down, copa)
        return self._cascata(order, down, copa)

    def areas(self, order, confirmados=()):
        """Faixas da TABELA (para colorir a classificação): quem tem vaga por posição, mais os campeões continentais. A vaga que um
        finalista da Copa tem pela Copa (fora da faixa) não colore a posição dele. A devolução da vaga de um finalista rebaixado só
        muda as faixas quando a queda está em `confirmados`; estar no Z4 antes do fim não basta. Só a cascata; na leitura literal,
        vale o resultado completo."""
        if self.redistribution != "cascata":
            return self(order)
        down = set(order[len(order) - self.relegated:])
        certos = down & set(confirmados) if self.devolve_rebaixado else set()
        return self._cascata(order, down, self._copa(order, certos), so_faixas=True)

    def _copa(self, order, down):
        """Vagas da Copa do Brasil depois da elegibilidade (Série A 2027) e do §5º do Art. 6º. Campeão e vice são intercambiáveis: o
        resultado da final não altera a tabela."""
        k, v = self.finalists
        if k in down and v in down:
            return [["D", None], ["P", None]]
        if k in down:
            return [["D", v], ["P", None]]            # campeão rebaixado: a direta passa ao vice; a preliminar volta à tabela
        if v in down:
            return [["D", k], ["P", None]]            # vice rebaixado: a vaga volta à tabela
        # §5º: campeão já classificado por outro caminho direto (4 primeiros da liga ou título continental): a direta vai ao vice
        for campeao, vice in ((k, v), (v, k)):
            if campeao in self.continental or campeao in order[:4]:
                return [["D", vice], ["P", None]]
        return [["D", k], ["P", v]]

    def _cascata(self, order, down, copa, so_faixas=False):
        """REGRA EM CASCATA (interpretação adotada em 24/11/2026; ver H27): quando uma vaga volta à tabela, os clubes sobem de degrau — as vagas
        da tabela (4 de grupos + 1 preliminar, mais as devolvidas pela Copa) são distribuídas por POSIÇÃO entre os clubes que não estão
        classificados por outro caminho: as de grupos aos melhores colocados, as preliminares aos seguintes."""
        retorno = [tipo for tipo, clube in copa if clube is None]
        copa_clubes = {clube: tipo for tipo, clube in copa if clube is not None}
        for clube in [c for c in copa_clubes if c in self.continental]:           # título continental ocupa a CONMEBOL; a da Copa volta
            retorno.append(copa_clubes.pop(clube))
        fora = set(self.continental) | set(copa_clubes)                          # clubes com vaga por outro caminho (fora da distribuição)
        elegiveis_ordem = [c for c in order if c not in down]

        def distribuir(fora_, retorno_):
            n_grupos, n_pre = 4 + retorno_.count("D"), 1 + retorno_.count("P")
            livres = [c for c in elegiveis_ordem if c not in fora_]
            return {**{c: "D" for c in livres[:n_grupos]}, **{c: "P" for c in livres[n_grupos:n_grupos + n_pre]}}
        valor = {"D": 2, "P": 1, None: 0}
        for _ in range(3):                                                       # clube com vaga da Copa que a tabela dá igual ou melhor: usa a da tabela (§§3º e 4º)
            mudou = False
            for clube, tipo in list(copa_clubes.items()):
                na_tabela = distribuir(fora - {clube}, retorno + [tipo]).get(clube)
                if valor[na_tabela] >= valor[tipo]:
                    fora.discard(clube)
                    retorno.append(copa_clubes.pop(clube))
                    mudou = True
            if not mudou:
                break
        tabela = distribuir(fora, retorno)
        grupos = {c for c, t in tabela.items() if t == "D"} | set(self.continental) | {c for c, t in copa_clubes.items() if t == "D"}
        pre = {c for c, t in tabela.items() if t == "P"} | {c for c, t in copa_clubes.items() if t == "P"}
        so_tabela = set(tabela) | set(self.continental)                           # quem tem vaga POR POSIÇÃO (ou título continental)
        if so_faixas:
            grupos = {c for c, t in tabela.items() if t == "D"} | set(self.continental)
            pre = {c for c, t in tabela.items() if t == "P"}
        return self._saida(order, down, grupos | pre | set(self.continental), grupos, pre,
                           para_sula=None if self.finalista_desloca_sula else so_tabela)

    def _literal(self, order, down, copa):
        """Leitura LITERAL do Art. 6º §2º (referência/comparação): a vaga devolvida mantém o tipo e vai ao mais bem colocado NÃO classificado
        (o 5º, já classificado à preliminar, é pulado — causa a inversão que levou à troca pela cascata)."""
        slots = [["D", order[k]] for k in range(4)] + [["P", order[4]]] + copa
        devolvidas = [tipo for tipo, clube in slots if clube is None]
        mantida = {}
        for tipo, clube in sorted((s for s in slots if s[1] is not None), key=lambda s: s[0] != "D"):
            if clube in self.continental or clube in mantida:
                devolvidas.append(tipo)
            else:
                mantida[clube] = tipo
        classificados = set(mantida) | set(self.continental)
        for tipo in sorted(devolvidas, key=lambda t: t != "D"):
            for clube in order:
                if clube not in classificados and clube not in down:
                    mantida[clube] = tipo
                    classificados.add(clube)
                    break
        return self._saida(order, down, classificados, {c for c, t in mantida.items() if t == "D"} | set(self.continental),
                           {c for c, t in mantida.items() if t == "P"})

    def _saida(self, order, down, classificados, grupos, pre, para_sula=None):
        base = classificados if para_sula is None else para_sula
        sula = [c for c in order if c not in base][:SULA_SLOTS]                  # Art. 7º
        return {GROUPS: set(grupos) - set(down), PRE: set(pre) - set(down), SULA: set(sula), REB: set(down)}


def from_config(team_ids, q):
    """Monta a política a partir da chave `qualification` da configuração da temporada."""
    return QualificationPolicy(team_ids, q.get("copa_finalists") or [], relegated=q.get("relegated", 4),
                               libertadores_winner=q.get("libertadores_winner"), sudamericana_winner=q.get("sudamericana_winner"),
                               devolve_rebaixado=q.get("devolve_rebaixado", False), finalista_desloca_sula=q.get("finalista_desloca_sula", False))


def area_positions(policy, encerrada=False):
    """{coluna: posições (1 = líder)} das faixas de Libertadores, pré, Sul-Americana e rebaixamento, para uma tabela já ordenada.
    Com a temporada `encerrada`, quem está no Z4 está confirmado como rebaixado."""
    ordem = list(range(policy.n))
    return {column: sorted(i + 1 for i in teams) for column, teams in policy.areas(ordem, ordem if encerrada else ()).items()}


#: Faixas (grupos, preliminar, Sul-Americana) com um finalista campeão continental, conforme o OUTRO finalista fique na Série A ou
#: caia com devolução da vaga. Em aberto, só se afirma o que vale nos dois casos: certo = interseção; impossível = fora da união.
_CAMPEAO = {"aux-cg": range(1, 6), "aux-cg6": range(1, 7), "aux-cp": range(6, 8), "aux-cp2": range(7, 9), "aux-cp-certo": range(7, 8),
            "aux-cp-uniao": range(6, 9), "aux-cs": range(8, 14), "aux-cs2": range(9, 15), "aux-cs-certo": range(9, 14), "aux-c7": range(1, 8)}
#: situação do outro finalista -> (grupos certo, grupos impossível, preliminar certa, preliminar impossível, Sul-Americana certa)
_ARVORES = {"fica": ("aux-cg", "aux-cg", "aux-cp", "aux-cp", "aux-cs"), "cai": ("aux-cg6", "aux-cg6", "aux-cp2", "aux-cp2", "aux-cs2"),
            "aberto": ("aux-cg", "aux-cg6", "aux-cp-certo", "aux-cp-uniao", "aux-cs-certo")}


def _faixa(chave):
    p = list(_CAMPEAO[chave])
    return f"o {p[0]}º" if len(p) == 1 else f"entre o {p[0]}º e o {p[-1]}º"


def champion_proof_columns(policy):
    """Colunas auxiliares das provas quando UM finalista da Copa é o campeão continental; [] em qualquer outro cenário."""
    if (policy.redistribution != "cascata" or policy.finalista_desloca_sula or len(policy.continental) != 1
            or not policy.continental <= set(policy.finalists)):
        return []
    return [dict(id=key, positions=list(positions)) for key, positions in _CAMPEAO.items()]


def _champion_tree(proofs, policy):
    """Chaves das provas aplicáveis, ou None. Exige o campeão certo entre os 5 primeiros e o outro finalista certo fora dos 7 primeiros."""
    if not champion_proof_columns(policy):
        return None
    champion = next(iter(policy.continental))
    other = next(f for f in policy.finalists if f != champion)
    if (proofs[champion].get("aux-cg") or {}).get("value") != 1 or (proofs[other].get("aux-c7") or {}).get("value") != 0:
        return None
    queda = (proofs[other].get("aux-reb") or {}).get("value")
    if not policy.devolve_rebaixado or queda == 0:
        return _ARVORES["fica"]
    return _ARVORES["cai" if queda == 1 else "aberto"]


def policy_certainties(rows, proofs, policy):
    """Comprovações de 0%/100% das colunas de vagas, derivadas dos limites matemáticos de posição (`proofs` das colunas auxiliares
    `aux-top4`, `aux-gar`, `aux-lib`, `aux-sula` e `aux-reb`, calculadas por `mathematical_certainties`). Só afirma o que vale em QUALQUER
    cenário da árvore de vagas."""
    # If every final position is proved, apply the configured allocation
    # directly. A generic assertion about cup finalists must not contradict it.
    bounds = [next((proof for proof in team.values() if 'best_position' in proof), None) for team in proofs]
    if all(bound and isinstance(bound['best_position'], int) and bound['best_position'] == bound['worst_position'] for bound in bounds):
        positions = [bound['best_position'] for bound in bounds]
        if sorted(positions) == list(range(1, policy.n+1)):
            allocation = policy(sorted(range(policy.n), key=lambda i: positions[i]))
            return [{column: dict(value=int(i in allocation[column]), best_position=positions[i], worst_position=positions[i],
                                  reason='A posição final de todos os clubes está comprovada; a vaga segue a política de classificação configurada.')
                     for column in (GROUPS, PRE, SULA)} for i in range(policy.n)]
    out = []
    finalists = set(policy.finalists)

    def _sim(i, chave, valor):
        return (proofs[i].get(chave) or {}).get("value") == valor
    # Árvore ATUAL (sem campeão continental e sem devolução de vaga por rebaixamento de finalista): se cada finalista da Copa está provado nos 4
    # primeiros ou provado fora dos 6 primeiros, a tabela distribui só as vagas dos 5º e 6º (preliminares) além do G4, e as provas ficam exatas.
    atual = (not policy.continental and not policy.devolve_rebaixado
             and all(_sim(f, "aux-top4", 1) or _sim(f, "aux-gar", 0) for f in finalists))
    campeao = _champion_tree(proofs, policy)
    for i in range(len(rows)):
        p = proofs[i]
        pos = next((x for x in p.values() if "best_position" in x), None)
        limites = f" A posição final só pode ficar entre {pos['best_position']}º e {pos['worst_position']}º." if pos else ""

        def prova(valor, motivo):
            return dict(value=valor, best_position=pos["best_position"] if pos else None,
                        worst_position=pos["worst_position"] if pos else None, reason=motivo + limites)

        def sure(chave, valor):
            return (p.get(chave) or {}).get("value") == valor
        t = {}
        if i in finalists:
            direct = i in policy.continental or bool(policy.continental & finalists) or any(_sim(f, 'aux-top4', 1) for f in finalists)
            if sure("aux-reb", 0) and direct:
                t[GROUPS] = prova(1, "Não pode mais ser rebaixado e é finalista da Copa do Brasil: vaga direta garantida.")
            elif sure("aux-reb", 1):
                t[GROUPS] = prova(0, "Rebaixamento definido: perde a vaga da Copa do Brasil (exige Série A 2027).")
            if direct or sure('aux-reb', 1):
                t[PRE] = prova(0, "A configuração das vagas da Copa e da tabela exclui a preliminar para este finalista.")
            if (policy.finalista_desloca_sula and sure('aux-reb', 0)) or i in policy.continental or sure('aux-gar', 1) or sure('aux-sula', 0):
                t[SULA] = prova(0, "Pelas posições possíveis e pela configuração de vagas, este finalista não disputa a Sul-Americana.")
        else:
            if campeao:
                grupos, sem_grupos, pre, sem_pre, sula = campeao
                if sure(grupos, 1):
                    t[GROUPS] = prova(1, f"Termina sempre {_faixa(grupos)}: com o campeão da Libertadores no topo, essa faixa vai à fase de grupos.")
                    t[PRE] = prova(0, "Nessa faixa a vaga é direta.")
                    t[SULA] = prova(0, "Classificado à Libertadores, fica fora da Sul-Americana.")
                elif sure(sem_grupos, 0):
                    t[GROUPS] = prova(0, f"Não pode terminar {_faixa(sem_grupos)}, a faixa da fase de grupos pela tabela.")
                if sure(pre, 1):
                    t.setdefault(PRE, prova(1, f"Termina sempre {_faixa(pre)}: preliminar da Libertadores."))
                    t.setdefault(SULA, prova(0, "Classificado à Libertadores, fica fora da Sul-Americana."))
                elif sure(sem_pre, 0):
                    t.setdefault(PRE, prova(0, f"Não pode terminar {_faixa(sem_pre)}, a faixa da preliminar."))
                if sure(sula, 1):
                    t.setdefault(SULA, prova(1, f"Termina sempre {_faixa(sula)}: vaga na Sul-Americana."))
            if sure("aux-top4", 1):
                t.setdefault(GROUPS, prova(1, "Garantido entre os 4 primeiros: fase de grupos da Libertadores 2027."))
                t.setdefault(PRE, prova(0, "Entre os 4 primeiros a vaga é direta."))
                t.setdefault(SULA, prova(0, "Classificado à Libertadores, fica fora da Sul-Americana."))
            if sure("aux-gar", 1):
                t.setdefault(SULA, prova(0, f"Garantido entre os {policy.guaranteed_depth} primeiros: sempre classificado à Libertadores (grupos ou preliminar) "
                                            "em todos os cenários; fora da Sul-Americana."))
            if atual and sure("aux-top4", 0):
                t.setdefault(GROUPS, prova(0, "Fora dos 4 primeiros: com as vagas atuais, só o G4 vai à fase de grupos (5º e 6º disputam a preliminar)."))
            if atual and sure("aux-gar", 0):
                t.setdefault(GROUPS, prova(0, "Não pode terminar entre os 6 primeiros: as vagas à Libertadores pela tabela são os 4 diretos e as preliminares do 5º e do 6º."))
                t.setdefault(PRE, prova(0, "Não pode terminar entre os 6 primeiros: as vagas à Libertadores pela tabela são os 4 diretos e as preliminares do 5º e do 6º."))
            if sure("aux-grp", 0) and i not in policy.continental:
                t.setdefault(GROUPS, prova(0, f"Não pode terminar entre os {policy.depth_grupos} primeiros: a fase de grupos só chega até aí neste cenário "
                                              "(as demais vagas da tabela são preliminares)."))
            if sure("aux-lib", 0) and i not in policy.continental:
                motivo = f"Não pode terminar entre os {policy.depth_libertadores} primeiros, limite das vagas à Libertadores neste cenário."
                t.setdefault(GROUPS, prova(0, motivo))
                t.setdefault(PRE, prova(0, motivo))
            if atual and not policy.finalista_desloca_sula and sure("aux-s12", 0):
                t.setdefault(SULA, prova(0, f"Não pode terminar entre os {policy.depth_sula_atual} primeiros: a Sul-Americana é do 7º ao 12º."))
            if sure("aux-sula", 0):
                t.setdefault(SULA, prova(0, f"Não pode terminar entre os {policy.depth_sula} primeiros, limite das 6 vagas da Sul-Americana neste cenário."))
        out.append(t)
    return out
