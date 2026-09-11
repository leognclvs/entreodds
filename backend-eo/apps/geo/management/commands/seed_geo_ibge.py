"""
Popula a hierarquia geográfica da Liga (Estado → Regional → Microrregião)
a partir de dados REAIS do IBGE (mesorregiões/microrregiões/municípios/
população estimada), em vez de digitar tudo manualmente.

Regras (definidas pelo usuário) e como cada uma foi traduzida:

- Cada Estado (`GeoEstado`, código = sigla oficial do IBGE, ex.: "PR") vira
  10 Regionais (`GeoRegional`). Ponto de partida: as MESORREGIÕES oficiais
  do IBGE (uma divisão territorial real). A maioria dos estados tem BEM
  menos que 10 (de 1 a 9 — só PR e SC têm exatamente 10; a maioria tem de 2
  a 8) — nesse caso a(s) maior(es) mesorregião(ões) é(são) dividida(s) ao
  meio repetidamente até completar 10. Os poucos estados com MAIS de 10
  (SP=15, MG=12) têm as menores mesorregiões fundidas até sobrar 10.
- Cada Regional vira ~10 Microrregiões (`GeoCidade`). Regra de ouro: um
  município com população estimada > 100.000 habitantes vira uma
  microrregião SOZINHO (nomeada com o nome da cidade — é ele que vai virar
  "Liga <Cidade> <classificação>" quando o admin criar a liga ali). O
  restante dos municípios de cada Regional (agrupados pelas microrregiões
  OFICIAIS do IBGE que caem dentro dela) preenche as vagas restantes até
  10, dividindo o maior grupo ao meio repetidamente quando faltar. Pode
  passar de 10 quando já existem mais de 10 cidades grandes na Regional —
  aí cada uma continua sozinha, de propósito (a regra da cidade grande tem
  prioridade sobre a meta de 10).

Nível "Domicílio" (`GeoBairro`) fica de fora DE PROPÓSITO — o usuário
disse que cria essa parte manualmente.

Uso:

    python manage.py seed_geo_ibge --uf PR
    python manage.py seed_geo_ibge --uf PR --limpar   # apaga e recria as Regionais/Microrregiões deste estado antes

Idempotente: rodar de novo sem --limpar só atualiza nome/reaproveita pelo
`codigo` (get_or_create) — não duplica nada.
"""

from collections import defaultdict

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.geo.models import GeoCidade, GeoEstado, GeoPais, GeoRegional

IBGE_BASE = "https://servicodados.ibge.gov.br/api/v1/localidades"
IBGE_POP_BASE = "https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/-1/variaveis/9324"
LIMIAR_CIDADE_GRANDE = 100_000

# Um "grupo" é sempre (nome: str, conteúdo: list) — conteúdo é OU uma lista de
# municípios folha `(nome_municipio, populacao)` OU uma lista de subgrupos
# (outro nível de grupo, recursivamente) — as funções abaixo tratam os dois
# casos genericamente (só usam `len()` e `x[0]` pra ordenar), por isso servem
# tanto pra expandir/reduzir Regionais (subgrupos = microrregiões) quanto
# Microrregiões (subgrupos = municípios).


def _populacao_total(grupo: tuple[str, list]) -> int:
    _, conteudo = grupo
    if not conteudo:
        return 0
    primeiro_item = conteudo[0]
    if isinstance(primeiro_item[1], int):
        return sum(pop for _, pop in conteudo)
    return sum(_populacao_total(sub) for sub in conteudo)


def _expandir_para_dez(grupos: list[tuple[str, list]]) -> list[tuple[str, list]]:
    """Divide repetidamente o maior grupo divisível em dois até chegar a 10 grupos (ou esgotar o que dá pra dividir)."""
    resultado = list(grupos)
    contador_partes: dict[str, int] = defaultdict(lambda: 1)
    while len(resultado) < 10:
        divisiveis = [g for g in resultado if len(g[1]) > 1]
        if not divisiveis:
            break
        maior = max(divisiveis, key=lambda g: len(g[1]))
        resultado.remove(maior)
        base_nome = maior[0].split(" (Parte")[0]
        ordenado = sorted(maior[1], key=lambda x: x[0])
        meio = len(ordenado) // 2
        parte_a, parte_b = ordenado[:meio], ordenado[meio:]
        idx = contador_partes[base_nome]
        if parte_a:
            resultado.append((f"{base_nome} (Parte {idx})", parte_a))
        if parte_b:
            resultado.append((f"{base_nome} (Parte {idx + 1})", parte_b))
        contador_partes[base_nome] = idx + 2
    return resultado


def _reduzir_para_dez(grupos: list[tuple[str, list]]) -> list[tuple[str, list]]:
    """Funde repetidamente os dois grupos menos populosos até chegar a 10 grupos."""
    resultado = list(grupos)
    while len(resultado) > 10:
        resultado.sort(key=_populacao_total)
        a, b = resultado[0], resultado[1]
        resultado = resultado[2:]
        resultado.append((f"{a[0]} / {b[0]}", a[1] + b[1]))
    return resultado


def _slug_unico(nome: str, existentes: set[str]) -> str:
    base = slugify(nome) or "regiao"
    slug = base
    i = 2
    while slug in existentes:
        slug = f"{base}-{i}"
        i += 1
    existentes.add(slug)
    return slug


class Command(BaseCommand):
    help = "Semeia Estado → Regional → Microrregião a partir de dados reais do IBGE (mesorregiões/microrregiões/municípios/população)."

    def add_arguments(self, parser):
        parser.add_argument("--uf", required=True, help="Sigla do estado, ex.: PR")
        parser.add_argument("--limpar", action="store_true", help="Apaga as Regionais/Microrregiões existentes deste estado antes de recriar.")

    def handle(self, *args, **options):
        uf = options["uf"].upper()
        limpar = options["limpar"]

        self.stdout.write(f"Buscando dados do IBGE para {uf}...")
        municipios = requests.get(f"{IBGE_BASE}/estados/{uf}/municipios", timeout=30).json()
        if not municipios:
            raise CommandError(f"UF '{uf}' não encontrada na API do IBGE.")
        uf_info = municipios[0]["microrregiao"]["mesorregiao"]["UF"]
        nome_estado = uf_info["nome"]

        pop_resp = requests.get(IBGE_POP_BASE, params={"localidades": f"N6[N3[{uf_info['id']}]]"}, timeout=30).json()
        pop_por_id: dict[str, int] = {}
        for serie in pop_resp[0]["resultados"][0]["series"]:
            ibge_id = serie["localidade"]["id"]
            valor = list(serie["serie"].values())[0]
            pop_por_id[ibge_id] = int(valor)

        # município → (mesorregião, microrregião real, nome, pop)
        by_meso: dict[str, dict[str, list[tuple[str, int]]]] = defaultdict(lambda: defaultdict(list))
        for m in municipios:
            meso = m["microrregiao"]["mesorregiao"]["nome"]
            micro = m["microrregiao"]["nome"]
            pop = pop_por_id.get(str(m["id"]), 0)
            by_meso[meso][micro].append((m["nome"], pop))

        # Passo 1: dentro de cada mesorregião, extrai cidades grandes e monta
        # os grupos-base de microrregião (ainda sem expandir/reduzir a 10).
        unidades_por_meso: dict[str, list[tuple[str, list]]] = {}
        for meso, micros in by_meso.items():
            cidades_grandes: list[tuple[str, list]] = []
            grupos: list[tuple[str, list]] = []
            for micro_nome, lista_municipios in micros.items():
                restantes = []
                for nome_mun, pop in lista_municipios:
                    if pop > LIMIAR_CIDADE_GRANDE:
                        cidades_grandes.append((nome_mun, [(nome_mun, pop)]))
                    else:
                        restantes.append((nome_mun, pop))
                if restantes:
                    grupos.append((micro_nome, restantes))

            nomes_cidades = {n for n, _ in cidades_grandes}
            grupos = [(f"Região de {nome}" if nome in nomes_cidades else nome, ml) for nome, ml in grupos]
            unidades_por_meso[meso] = cidades_grandes + grupos

        # Passo 2: decide as Regionais finais (~10) a partir das mesorregiões,
        # dividindo (poucas mesorregiões) ou fundindo (muitas) conforme o caso.
        grupos_regionais: list[tuple[str, list]] = list(unidades_por_meso.items())
        if len(grupos_regionais) < 10:
            grupos_regionais = _expandir_para_dez(grupos_regionais)
        elif len(grupos_regionais) > 10:
            grupos_regionais = _reduzir_para_dez(grupos_regionais)

        # Passo 3: dentro de cada Regional final, expande as microrregiões a
        # ~10 (só expande — juntar microrregiões de estados por lei já reais
        # não faz sentido reduzir, então não há passo de redução aqui).
        estrutura: dict[str, list[tuple[str, list]]] = {}
        for nome_regional, unidades in grupos_regionais:
            if len(unidades) < 10:
                unidades = _expandir_para_dez(unidades)
            estrutura[nome_regional] = unidades

        if options["verbosity"] >= 1:
            total_micro = sum(len(g) for g in estrutura.values())
            self.stdout.write(f"{nome_estado} ({uf}): {len(estrutura)} regionais, {total_micro} microrregiões calculadas. Gravando...")

        with transaction.atomic():
            pais, _ = GeoPais.objects.get_or_create(codigo="BR", defaults={"nome": "Brasil"})
            estado, _ = GeoEstado.objects.update_or_create(pais=pais, codigo=uf, defaults={"nome": nome_estado})

            if limpar:
                GeoRegional.objects.filter(estado=estado).delete()

            codigos_regional: set[str] = set()
            for nome_regional, unidades in estrutura.items():
                codigo_regional = _slug_unico(nome_regional, codigos_regional)
                regional, _ = GeoRegional.objects.update_or_create(
                    estado=estado, codigo=codigo_regional, defaults={"nome": nome_regional},
                )

                codigos_micro: set[str] = set()
                for nome_micro, municipios_micro in unidades:
                    codigo_micro = _slug_unico(nome_micro, codigos_micro)
                    GeoCidade.objects.update_or_create(
                        regional=regional, codigo=codigo_micro, defaults={"nome": nome_micro},
                    )

        self.stdout.write(self.style.SUCCESS(
            f"OK — {nome_estado} ({uf}): {GeoRegional.objects.filter(estado=estado).count()} regionais, "
            f"{GeoCidade.objects.filter(regional__estado=estado).count()} microrregiões."
        ))
