# Pré-registro v2 da TRIAGEM de ML (H104)

Escrito em 27/11/2026, **antes de qualquer resultado de candidato existir**. Substitui, só no que está escrito aqui, o `docs/PREREGISTRO_TRIAGEM_ML.md` (v1, SHA-256 `7417c160f0ac254b2cc5493f4aa138a280fbb9af4a7ded78319c7f7bc794cbbf`, commit `c93fb79`). **Todo o resto do v1 continua valendo sem mudança** (candidatos, variáveis, walk-forward, grade, referências, métricas, D1 a D4, finalistas, sensibilidade `hp_so_passado`, os 56 jogos sem λ da v1, limitações e proibições). O v1 não foi editado.

## 0. A tentativa v1: abortada por falha técnica, sem resultados
Em 26/11/2026 a execução única do v1 conferiu os 5 hashes e parou no primeiro re-treino com `ValueError` na regressão de Poisson (`y` fora do domínio). **Nenhum arquivo de saída foi gravado e nenhum resultado de candidato foi visto** (H102). Causa: um jogo com placar do visitante igual a −1.

## 1. Única mudança de desenho
> **Jogo com placar inválido sai do treino e da avaliação, em todos os blocos e candidatos.**

- **Placar inválido** (`ml/validador_placar.py`): o placar do mandante ou do visitante é **ausente, não numérico, não inteiro, negativo ou maior que 15**. O validador olha só o valor gravado; nenhuma informação de modelo ou de resultado de candidato.
- **Onde é aplicado:** num único ponto, na carga da tabela (`filtrar_validos`), então vale para treino, escolha de hiperparâmetros, avaliação, auditoria D4 e sensibilidade.
- A **tabela de dados não muda** (mesmo hash) e `partidas.csv` não é tocado (selo).

## 2. Jogos que saem (lista completa)
| id | competição | data | jogo | placar gravado | bloco | tipo |
|---|---|---|---|---|---|---|
| `48111b11-6cad-4a7a-b8a6-474896030668` | Brasileirão Série D 2026 | 27/06/2026 17:30 UTC | Blumenau EC x São Luiz (pênaltis 1×3) | 0 × −1 | O2 | misto |

É o **único** jogo inválido nas 8.367 linhas de `partidas.csv` e nas 6.908 da tabela do ML (`ml/auditoria_validade.py`, saída `ml/saida_validade.json`).

## 3. Blocos e poder
| Bloco | Jogos v1 | Jogos v2 | Liga (decide) v1 → v2 |
|---|---|---|---|
| treino antes de O1 | 2.055 | 2.055 | 1.992 → 1.992 |
| O1 | 768 | 768 | 581 → 581 |
| O2 | 1.961 | **1.960** | 801 → 801 |
| O3 | 2.124 | 2.124 | 1.342 → 1.342 |
| **Total** | 6.908 | **6.907** | |

O jogo que sai é do tipo misto: **os 2.724 jogos de liga que decidem D1 a D3 são exatamente os mesmos**, então poder e tamanhos mínimos da H86 não mudam. O pool avaliado vai de 4.853 para 4.852 (só afeta números descritivos de "todos os tipos"). Hashes dos ids de treino, O1 e O3 são idênticos aos do v1; só o de O2 muda.

## 4. Hashes (o código recusa rodar se algum não conferir)
```
HASH_CODIGO: 3b3a1c35aa60618559d503b0fa71e690bdfa228818fafd74c6377a1b830fd0b3
HASH_TABELA: 9c345d95ec35be7c63a2e1870b79f27338cafc723b546bdf220602e6a3ae8255
HASH_LISTAS: 705d18650b1832d23e8627e0b1696f0acffe8a353716455f2fa6ba21b4c9576b
HASH_PARAMETROS: 804d2c65205d87e2047c45dff18bc61ebf2412ac4f9e333091177a67c96c5640
HASH_ADENDO: 5563814b1882e41b2c2c4fc7a92f8f6d19b9211328899a4200ed5e7e24a69e75
HASH_VALIDADOR: f0febb75886fb37aa1bb59fe71172707f12020475d62f52cf5d345288c505cc2
```
- **Mudaram:** código (`ml/passo3_triagem.py`) e lista (`ml/triagem_listas.csv`, 6.907 jogos). **Novo:** validador. **Iguais ao v1:** tabela, parâmetros e grade, adendo.
- Hashes dos ids por bloco (um por linha, ordenados): treino `1ad164a00f1d214711b8b259dd236dcb4c7c26a6350457eabc36a28a89fd92ae`; O1 `836e7eefcf32f9961cdfc9950542f17681391035bbce5d8adc24660226f45538`; O2 `bca7e5fb612e01bca74851cbea3099cceafa53b55f97c415a1b31a557b185f32`; O3 `bb91b4cc164babcc652b576314a0c49b91b83d3e2c930955417729348603d675`.

## 5. Mudanças no código, completas (v1 → v2)
Filtro de placar inválido na carga; registro dos excluídos na saída; modo `--checar-entradas`; verificação do pré-registro aponta para este documento, inclui o hash do validador e **recusa se `ml/saida_triagem.json` já existir** (execução única); o gerador sintético ganhou um placar −1 de propósito para exercitar o filtro; textos. **Nenhuma linha de treino, escolha de hiperparâmetros, avaliação, critérios, auditoria D4, finalistas ou sensibilidade mudou.**

## 6. Conferências antes de assinar (nenhum candidato treinado com dado real)
- `--checar-entradas` (aprovado, 6.907 linhas): 0 gols negativos ou acima de 15, 0 infinitos nas variáveis, 0 λ não positivos, 0 probabilidades da Elo fora de (0, 1), 0 entradas obrigatórias ausentes no pool, nenhuma coluna toda ausente, nenhuma data ausente.
- `--sintetico`: pipeline completo em 157 s, filtro removeu o placar inválido plantado, D4 passou. Números sem significado.
- `--paridade-referencias`: idêntica à do v1 (os jogos de liga não mudaram).

## 7. Achados da auditoria que NÃO entram na regra (declarados antes de rodar)
- **O jogo excluído ainda influencia a tabela.** Ela não muda por decisão: ele entrou, como 0 × −1, no cálculo da Elo, do Poisson-liga e da v1 de jogos posteriores (na Elo, vitória do Blumenau; pelos eventos da fonte o correto é empate 1 × 1); há 2.171 linhas da tabela depois dele e **quantas foram afetadas não foi medido**, e a forma de 5 jogos de 4 jogos posteriores do São Luiz (misto, O3, **fora da decisão**) inclui um gol negativo. Efeito esperado: desprezível (um jogo entre milhares, de competição que não decide); não foi medido.
- **Placar diferente dos eventos de gol:** além do jogo excluído, 7 jogos têm eventos de gol que não somam o placar (3. Liga: Aue x Sandhausen 23/08/2023 e Rostock x Waldhof 14/09/2024; Série D 2026: Brasiliense x Primavera 05/04, Blumenau x Azuriz 18/04, Trem x Oratório 17/05, Uberlândia x Portuguesa 18/07; Taça de Portugal 26/27: Oliveira Hospital x Sourense 30/08). Nos 7, o bloco de placar da fonte é coerente consigo mesmo; o desencontro está nos eventos (incompletos ou contraditórios; em Trem x Oratório os lados dos eventos parecem trocados). **Não são inválidos pela regra e ficam como estão.**
- **Duplicata provável** AE Prat x CF Sant Rafel (Copa del Rey, 11/10/2026, duas linhas): data depois do corte de 05/10, **não está na tabela do ML**.
- Sem outros problemas: nenhum id repetido, nenhum status não encerrado, nenhuma data ilegível, futura ou fora da temporada, nenhum mando invertido em 36 h; a tabela do ML é igual a `partidas.csv` em placar, data e times. 386 jogos de `partidas.csv` sem id de time não estão na tabela.

## 8. Execução
Depois do commit deste documento e do código: `ml_experimentos\Scripts\python.exe ml/passo3_triagem.py --executar`, **uma vez**. Falha técnica só permite repetir com causa documentada e hashes iguais. **Se surgir outro erro de dados: parar, relatar e não corrigir; o usuário decide.** Nenhum ajuste depois de ver qualquer resultado. A triagem só descarta; nada vai ao site.
