# Regras dos campeonatos portugueses nas temporadas 2023/24, 2024/25 e 2025/26

Conferidas em 04/11/2026 nas páginas de cada temporada da Wikipédia (en): `<temporada>_Primeira_Liga`, `_Liga_Portugal_2`,
`_Taça_de_Portugal`. **Não confirmado em documento oficial** (Regulamento de Competições da Liga Portugal / FPF): os desempates e o
formato exato dos playoffs; as descrições abaixo vêm das páginas das temporadas, que em alguns pontos são vagas (marcado com "?").

## Primeira Liga (18 clubes, 34 rodadas) — Sofascore 238
| Temporada | Champions League | Europa League | Conference League |
|---|---|---|---|
| 2023/24 | só 2 vagas (Portugal em 7º no ranking UEFA): campeão direto, vice na 3ª pré-eliminatória | campeão da Taça na fase de liga; 3º na 2ª pré-eliminatória | 4º (2ª pré-eliminatória) |
| 2024/25 | campeão direto (Sporting), vice na 3ª pré-eliminatória | 3º na fase de liga (a vaga do campeão da Taça, que já era campeão, passou ao 3º); 4º na 2ª pré-eliminatória | 5º (2ª pré-eliminatória) |
| 2025/26 | Porto (1º) e Sporting (2º) | Benfica (3º, 2ª pré-eliminatória) | Braga (4º, 2ª pré-eliminatória) |

- Rebaixamento: 17º e 18º descem direto (em 2024/25 o Boavista, 18º, foi rebaixado administrativamente à AF Porto, e o Farense, 17º,
  desceu). O **16º joga playoff de permanência contra o 3º da Liga Portugal 2**, em duas mãos, decidido pelo agregado.
- **Desempate (muda entre temporadas!)**: 2023/24: pontos, pontos no confronto direto, saldo no confronto direto, **gols fora no
  confronto direto**, saldo geral, vitórias, gols marcados, playoff. 2024/25 e 2025/26: pontos, pontos no confronto direto, saldo no
  confronto direto, saldo geral, vitórias, gols marcados, playoff (o gol fora no confronto direto saiu).

## Liga Portugal 2 (18 clubes, 34 rodadas) — Sofascore 239
- Promoção: os 2 primeiros sobem direto; há playoff de promoção (a página de 2023/24 diz que o 3º, AVS, e o 4º, Marítimo, o disputaram e o
  AVS subiu? — conferir no chaveamento do Sofascore; em 2024/25 e 2025/26 o 3º se qualifica para os playoffs com a Primeira Liga).
- Rebaixamento: 17º e 18º direto para a Liga 3; o 16º joga playoff contra o 3º da Liga 3 (ida e volta, agregado). Em 2024/25 o 17º
  (Oliveirense) permaneceu porque o Boavista não se inscreveu.
- **Equipes B** (Benfica B, Porto B, Sporting B em 2025/26) jogam, mas **não podem subir**.
- Desempate: igual ao da Primeira Liga em cada temporada (2023/24 com gol fora no confronto direto; depois sem).
- Punição de 1 ponto ao Länk Vilaverdense em 2023/24 (irregularidade financeira): já vem refletida na tabela do Sofascore.

## Taça de Portugal — Sofascore 336
- Participantes: 146 (2023/24), 147 (2024/25), 149 (2025/26) equipes dos 4 primeiros escalões (sem equipes B) e das distritais.
  Liga 3 e inferiores entram na 1ª ronda; Liga Portugal 2 na 2ª ronda; **Primeira Liga na 3ª ronda**.
- **Jogo único** da 1ª ronda aos quartos de final; **meias-finais em duas mãos** (agregado) nas três edições; **final em jogo único** no
  Estádio Nacional (Oeiras). Em jogos empatados: prolongamento e pênaltis (regra não descrita nas páginas).
- 2025/26: na 2ª ronda as equipes da Liga Portugal 2 jogam sempre fora; na 3ª ronda as da Primeira Liga também.
- Vaga europeia: o campeão vai à fase de liga da Europa League (ou à posição seguinte da liga se já estiver classificado).
- Observação: para 2026/27 já registramos meias-finais em jogo único (diferente destas três edições).

## O que isso exige do site
- A tabela de desempate **muda entre 2023/24 e 2024/25** (gol fora no confronto direto): quando houver recálculo de tabela (probabilidade
  original, ao vivo), usar o critério da temporada (`PROFILES[...]['seasons']`).
- Zonas europeias e playoffs vêm do Sofascore por temporada; conferir após a coleta o nome dos playoffs (permanência/promoção) e a
  semifinal da Taça em duas mãos.
