from django.db import migrations

FEATURES = ['studio_compare', 'studio_filters', 'studio_scenarios', 'studio_saved',
            'studio_reports', 'studio_charts', 'studio_alerts', 'premium_editorial']


def seed(apps, schema_editor):
    Plan = apps.get_model('billing', 'Plan')
    Feature = apps.get_model('billing', 'PlanFeature')
    plan = Plan.objects.filter(slug='premium').first()
    if plan:
        for key in FEATURES:
            Feature.objects.get_or_create(plan=plan, feature_key=key, defaults={'enabled': True})


class Migration(migrations.Migration):
    dependencies = [('billing', '0002_seed_plans')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
