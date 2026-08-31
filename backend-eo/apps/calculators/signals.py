"""
Sinais (`Signal`) disparados por este app quando um palpite público é criado
ou resolvido.

Um `Signal` do Django é um mecanismo de "publicar/assinar" (pub/sub) DENTRO
do próprio processo Python: este app dispara (`send()`) um evento sem saber
(nem precisar saber) quem está ouvindo; outros apps podem se inscrever
(`@receiver`) para reagir a esse evento sem que `calculators` precise
importar nada deles.

Por que isso importa aqui: no projeto original, resolver um palpite público
disparava, tudo dentro da mesma função SQL `resolve_public_prediction`,
efeitos em pelo menos três domínios diferentes: dar XP ao usuário
(`apps.social`), recalcular as estatísticas de reputação (`apps.social`) e
registrar pontos na Liga geográfica (`apps.liga`). Se fizéssemos
`calculators/services.py` importar `apps.social` e `apps.liga` diretamente,
criaríamos um ciclo de dependência estranho (um app "de ferramenta pessoal"
precisando conhecer gamificação e ligas territoriais) e um acoplamento que
dificulta testar/reaproveitar `calculators` sozinho. Com sinais, a
dependência flui na direção natural: `social` e `liga` (conceitos "de cima")
é que sabem da existência de `calculators` (conceito "de baixo"), nunca o
contrário.
"""

from django.dispatch import Signal

#: Disparado depois que um `PublicPrediction` é criado com sucesso.
#: `sender`: a classe `PublicPrediction`. kwargs enviados: `prediction`
#: (a instância recém-criada).
public_prediction_placed = Signal()

#: Disparado depois que um `PublicPrediction` é resolvido (ganhou/perdeu/
#: anulada). kwargs enviados: `prediction` (a instância já atualizada,
#: com `status`/`profit_units`/`resolved_at` preenchidos).
public_prediction_resolved = Signal()
