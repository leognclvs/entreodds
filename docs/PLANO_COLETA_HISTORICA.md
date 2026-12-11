# Plano de coleta histórica

Escrito em 30/11/2026. Modo: **completo** (ficha, estatísticas, lances, escalações, finalizações, posições médias e momentum: 7 pedidos por jogo).

## Situação das fases

| Fase | Conteúdo | Jogos (aprox.) | Pedidos (aprox.) | Tempo (estimativa) | Situação |
|---|---|---|---|---|---|
| 1 | Brasileirão A–D, 2022–2025 (15 temporadas) | 5.560 | 39 mil | 1,5 a 2 dias | **Autorizada**: começa quando a coleta das temporadas atuais terminar |
| 2 | Copas, estaduais e continentais do Brasil e da América do Sul, 2022–2025 | 3.250 (só o que já está no site) | 23 mil | 1 a 1,5 dia | Planejada. **Não iniciar sem ordem do usuário** |
| 3 | Europa, 22/23 a 25/26 | 30 mil | 210 mil | 9 a 11 dias | Planejada. **Não iniciar sem ordem do usuário** |

Cada fase (2 e 3) precisa de autorização própria. O fim de uma fase não dispara a seguinte.

**Como as estimativas foram feitas:** os tempos usam o ritmo medido na Série A 2025 (cerca de 31 s por jogo) e não incluem bloqueios da fonte (90 min ou mais cada). As contagens de jogos são aproximadas, a partir do formato das competições e das temporadas já no banco; o número exato só aparece ao baixar o calendário.

## Fase 1: Brasileirão 2022–2025

- Séries B, C e D de 2025; Séries A, B, C e D de 2024, 2023 e 2022. A Série A 2025 já está completa.
- Ordem: do ano mais recente para o mais antigo, da Série A para a D.
- Na Série D 2026, a maioria dos jogos não tem finalizações, escalações, posições nem momentum. Se 2022–2025 for parecido, a Série D termina antes do estimado.

## Fase 2: Brasil e América do Sul, 2022–2025

### 2a. Competições que já estão no site (hoje só com 2026)

| Competição | Jogos por temporada (aprox.) | Está na lista de ligas aprovadas? |
|---|---|---|
| Copa do Brasil | 120 | Sim |
| Libertadores | 155 | Sim |
| Sul-Americana | 155 | Sim |
| Recopa Sul-Americana | 2 | Sim |
| Supercopa do Brasil | 1 | Sim |
| Paulistão Série A1 | 105 | **Não** |
| Paulistão Série A2 | 140 | **Não** |
| Campeonato Paranaense | 75 | **Não** |
| Paranaense 2ª Divisão | 60 | **Não** |

Ordem sugerida: Copa do Brasil, Libertadores, Sul-Americana, Recopa e Supercopa; depois os estaduais. De 2025 para 2022.

### 2b. Competições que não estão no site (escolher antes)

Não entram na estimativa. Para cada uma é preciso localizar o identificador na fonte e cadastrar a competição.

- **Demais estaduais:** Carioca, Mineiro, Gaúcho, Baiano, Pernambucano, Cearense, Goiano, Catarinense, Paraense e outros.
- **Regionais:** Copa do Nordeste, Copa Verde.
- **América do Sul:** ligas e copas de Argentina, Uruguai, Chile, Colômbia, Equador, Paraguai, Peru, Bolívia e Venezuela.

## Fase 3: Europa, 22/23 a 25/26

27 competições do site, 4 temporadas cada (108), das quais 10 já estão completas no banco. **Faltam 98.**

| País ou entidade | Competições |
|---|---|
| UEFA | Champions League, Europa League, Conference League |
| Inglaterra | Premier League, Championship, League One, League Two, FA Cup, EFL Cup |
| Espanha | LaLiga, LaLiga 2, Copa del Rey |
| Itália | Serie A, Serie B, Coppa Italia |
| Alemanha | Bundesliga, 2. Bundesliga, 3. Liga, DFB Pokal, Supercopa, Regionalliga Nord |
| França | Ligue 1, Ligue 2, Coupe de France |
| Portugal | Primeira Liga, Segunda Liga, Taça de Portugal |

**Já no banco, não recoletar:** Bundesliga, 2. Bundesliga e 3. Liga de 23/24, 24/25 e 25/26; DFB Pokal 25/26. Na DFB Pokal 24/25 faltam os detalhes de 40 dos 63 jogos.

**Regionalliga Nord** não está na lista de ligas aprovadas (confirmar se entra).

Ordem sugerida: de 25/26 para 22/23; em cada temporada, primeiro as copas da UEFA e as primeiras divisões, depois as divisões inferiores e por último as copas nacionais.

## Espaço

| Depois da fase | Banco (hoje 1,41 GB) | Registros locais da coleta, acumulado novo |
|---|---|---|
| 1 | ~2,2 GB | ~1,2 GB |
| 2 (só 2a) | ~2,7 GB | ~1,9 GB |
| 3 | ~7,1 GB | ~8,5 GB |

- **Banco:** conferir o limite e o custo do plano da Neon antes da fase 3.
- **Disco:** há 137 GB livres. Os registros (`backend-eo/coleta/diarios`) ficam fora do Git, mas dentro da pasta do OneDrive, e serão sincronizados.

## Antes de iniciar as fases 2 e 3

Nada disto foi feito. Tudo depende da autorização da fase.

1. Localizar na fonte o identificador de cada temporada (poucos pedidos por competição).
2. Cadastrar as temporadas no banco, com a sincronização automática desligada.
3. Incluir as novas temporadas em `backend-eo/coleta/ligas_aprovadas.json` (arquivo da coleta: alterar só com autorização).
4. Preparar o script da fila, com teto de pedidos por competição e a retomada automática da H125.
5. Ensaiar sem gravar e coletar uma temporada de teste, incluindo uma copa com mata-mata, antes da fila inteira.
6. Manter a coleta ao vivo desligada enquanto a fila roda.
