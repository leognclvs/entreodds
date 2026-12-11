# Procedimento: projeção da Série A 2026 depois da Libertadores (28/11) e da final da Copa do Brasil (06/12)

Preparado em 26/11/2026 (H58) e **testado em seco** com o estado atual. **Nada foi executado nem gravado**; o procedimento só vale quando o usuário avisar os resultados.

## O que o usuário precisa informar
1. **Libertadores 2026 (28/11):** o campeão foi um time brasileiro? Qual (nome ou id Sofascore)? Se não foi, "nenhum".
2. **Sul-Americana 2026:** idem (se já tiver acabado; se não, "nenhum").
3. **Copa do Brasil 2026 (06/12):** quem ganhou a final (Grêmio, id 5926, ou Palmeiras, id 1963)? Só para conferência: pelo regulamento (Art. 6º) o campeão vai à fase de grupos e o vice à preliminar, **sem alterar a tabela do Brasileirão**; o resultado só passa a importar se um finalista for **rebaixado** (ver "Cascata", H59).
4. Se houver **mudança no regulamento ou na lista de finalistas**, avisar.

## Passo 1 — Simulação em seco (não grava nada)
A partir de `backend-eo/`:

```
python scripts/projecao_apos_copas.py --libertadores <nome|id|nenhum> --sula <nome|id|nenhum> --copa <nome|id>
```
Mostra, para cada time, as chances de Libertadores (grupos), pré-Libertadores, Sul-Americana e rebaixamento **antes → depois**, marcando com `*` o que mudou mais de 0,5 p.p. A sessão do banco fica **somente leitura** e a configuração só existe na memória do processo (cache apagado antes de cada cálculo). Recusa-se a rodar se o banco já tiver `qualification` configurada (ela teria precedência). Leva cerca de 30 a 60 s (duas projeções de 10.000 simulações).

Teste em seco feito hoje (hipótese apenas, **não é resultado real**): com `--libertadores Flamengo --copa Palmeiras`, o 4º colocado (Fluminense) sobe de 98,4% para 100% em grupos e o Athletico de 1,6% para 87,8%; o campeão continental brasileiro libera a vaga nacional, como previsto pelo Art. 6º §2º.

## Passo 2 — Conferir
- O campeão informado é time da tabela? (o script recusa se não achar o time ou se achar mais de um).
- As colunas de Libertadores somam o esperado (7 vagas nacionais + 1 por título continental brasileiro)? (`depth_libertadores` na política).
- Comparar com a imprensa/regulamento se o resultado final mudar algo (por exemplo, finalista rebaixado).

## Passo 3 — Aplicar para valer (só depois do aviso do usuário)
A configuração entra por `Season.format_config` da Série A 2026 (admin do Django) ou pelo padrão do código (`PROFILES[(325, 87678)]['qualification']` em `apps/sofascore/season_forecast.py`). **Atenção:** a chave `qualification` do banco **substitui** a do código inteira (mescla rasa), então o JSON precisa ter todos os campos:
```
{"qualification": {"policy": "brasileirao_a_2026", "copa_finalists": ["5926", "1963"],
                   "libertadores_winner": "<id Sofascore do campeão brasileiro, ou null>",
                   "sudamericana_winner": "<id ou null>", "relegated": 4,
                   "devolve_rebaixado": false, "finalista_desloca_sula": false}}
```
Salvar a temporada dispara o sinal que invalida o cache rápido da previsão (`bump_rules_revision`); no próximo ciclo do worker o resultado guardado é recalculado (o fingerprint inclui a configuração). Se o servidor tiver mais de um processo, o cache antigo vence em até 300 s.

## Passo 4 — Registrar
Anotar em `docs/DECISOES.md` o resultado informado, a data e o antes/depois do script. Reversão: voltar `libertadores_winner`/`sudamericana_winner` para `null` (ou remover a chave `qualification` do banco para usar o padrão do código).

## Pontos em aberto (decisões já tomadas, não confirmadas pela CBF)
- Cascata das vagas devolvidas (H27/H59): interpretação **não confirmada pela CBF**.
- `devolve_rebaixado` e `finalista_desloca_sula` ficam `false` até o fim do campeonato.
