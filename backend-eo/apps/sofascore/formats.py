"""Competition formats inferred from collected tables and elimination trees."""
from . import transform
from .models import ApiCache


def observed_format(tournament, season):
    keys = [f'standings:{tournament}:{season}', f'cuptrees:{tournament}:{season}']
    sources = dict(ApiCache.objects.filter(cache_key__in=keys).values_list('cache_key', 'payload'))
    tables = sources.get(keys[0]) or []
    has_table = any(table.get('rows') for table in tables)
    bracket = transform.bracket(sources.get(keys[1]) or [])
    main_tree = bracket and any(tree.get('kind') != 'playoffs' and any(r['blocks'] for r in tree['rounds']) for tree in bracket.get('trees', []))
    if main_tree:
        return 'misto' if has_table else 'copa'
    return 'liga' if has_table else None
