# EntreOdds

**EntreOdds** é uma plataforma de conteúdo editorial e ferramentas para apostas esportivas de futebol: catálogo estatístico de times/campeonatos/partidas, comparação de odds, calculadoras de valor esperado e Kelly, um motor de previsão estatístico próprio, diário de apostas pessoal, bolões entre amigos, uma "Liga" territorial com promoção/rebaixamento geográfico, gamificação (XP, reputação, ranking), loja com moeda virtual e assinatura Premium.

Este repositório é o monorepo do projeto: backend, frontend e o serviço de coleta de dados que os alimenta.

```
9. EntreOdds/
├── backend-eo/    API em Django + Django REST Framework (SQLite)
├── frontend-eo/   Site em React + TypeScript + Vite
└── scraper/       Coleta de partidas/odds (Playwright), grava direto no backend via API
```

---

## O produto

### Editorial

Notícias, análises e prévias de jogo escritas por uma equipe editorial (ou geradas assistidas por dados), organizadas por categoria e competição, com destaque para artigos em alta na home.

### Catálogo esportivo

Competições, times, jogadores, temporadas e partidas, com estatísticas completas por jogo (posse, finalizações, xG, escanteios, faltas, cartões, passes...) e por jogador (desarmes, interceptações, grandes chances, defesas...). A partir daí:

- **Classificação** — calculada no servidor, com zonas de classificação/rebaixamento coloridas por regra de competição, desempate por confronto direto.
- **Fase de grupos + mata-mata** — classificação por grupo, melhores terceiros, e um chaveamento configurável (vencedor de partida anterior, sorteio, vaga por posição de grupo...).
- **Simulador** — preenche placares hipotéticos das partidas futuras e vê a classificação projetada em tempo real, sem round-trip ao servidor.
- **Timeline** — evolução da posição de cada time rodada a rodada, num gráfico SVG.
- **Artilheiros, estatísticas por time, "leitura automática"** de tendência de um time a partir do histórico recente.

### Odds e previsões

- Comparação de odds entre casas de apostas, com destaque para oportunidades de valor (EV positivo).
- **Motor de previsão** estatístico próprio (distribuição de Poisson sobre força ofensiva/defensiva de cada time), gerando probabilidades e odds justas para ~30 mercados por partida (1X2, Ambos Marcam, Over/Under, Escanteios, Cartões...).
- **Calculadoras**: valor esperado, fração de Kelly (várias variantes de agressividade), backtest de estratégias sobre o histórico real.
- **Diário de apostas** pessoal e um simulador de estratégias (Monte Carlo, 4 métodos de stake) rodando no cliente.

### Comunidade

- **Palpites públicos** em partidas reais, cuja resolução alimenta reputação (fórmula ponderada: ROI, odds médias, consistência, tempo de casa, desempenho recente), XP, nível e sequências de acerto.
- **Ranking** com recorte por período (semana/mês/temporada), campeonato ou país, além do geral por carreira.
- **Seguir, comentar, notificações**, feed de atividades e sugestão de "quem seguir" (por país, nível e competição em comum).
- **Bolões**: salas de apostas em fichas virtuais sobre partidas reais, com odds geradas automaticamente pelo motor de previsão, resolução de mercado em lote e premiação por posição final.
- **Liga**: pirâmide de divisões territoriais (bairro → cidade → regional → estadual → nacional) — cada usuário entra pela origem geográfica escolhida (permanente) e sobe/desce por temporada, pontuando com os próprios palpites públicos. Bots preenchem grupos com poucos participantes reais.

### Economia e assinatura

Moeda virtual ("Tackle") ganha por conquistas, palpites, bolões e recompensas de ranking/Liga, trocável numa loja de produtos digitais/de acesso. Assinatura Premium via Stripe (checkout de assinatura recorrente e de pagamento único), com webhooks para os dois fluxos.

### Painel administrativo

Além do Django Admin nativo, o site tem seu próprio painel em `/admin` (React) para o dia a dia de quem edita/opera a plataforma: conteúdo editorial, odds e oportunidades, catálogo esportivo, coleta de dados, motor de previsão, uma central de análises (BI interno com consultas, comparador, padrões, ferramentas estatísticas e backtest), loja/economia, bolões, ranking (configuração de reputação e premiação) e operação da Liga (temporadas, bots, hierarquia geográfica).

---

## Arquitetura

- **`backend-eo/`** — Django + DRF, SQLite, JWT (login por email). 13+ apps de domínio, comunicação entre eles via sinais do Django (não imports diretos) para manter cada app dono só da própria regra de negócio. Ver [`backend-eo/README.md`](backend-eo/README.md) para a arquitetura completa, o mapa de apps e a matemática por trás das calculadoras/motor de previsão.
- **`frontend-eo/`** — React + TypeScript + Vite + TanStack Query + Tailwind, consumindo a API do backend.
- **`scraper/`** — Node.js + Playwright, coleta partidas do Sofascore e odds do Oddspedia, gravando direto no backend Django pelos MESMOS endpoints REST que o admin do site usa (autenticado como usuário staff). Ver [`scraper/README.md`](scraper/README.md).

## Rodando localmente

Cada subprojeto tem seu próprio `.env.example` — copie para `.env` (ou `.env.local` no frontend) e preencha antes de rodar.

```bash
# Backend
cd backend-eo
python -m venv venv && venv\Scripts\activate   # (ou source venv/bin/activate no Linux/Mac)
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# Frontend
cd frontend-eo
npm install
npm run dev

# Scraper (opcional — só para popular dados reais automaticamente)
cd scraper
npm install
npm run collect -- "<url de uma partida no Sofascore>"
```

Detalhes de configuração, variáveis de ambiente e como cada peça se encaixa estão nos READMEs de cada pasta.
