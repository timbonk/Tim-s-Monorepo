from django.db import migrations

# Language code to name mapping
CODE_TO_NAME = {
    'es': 'spanish', 'en': 'english', 'fr': 'french', 'pt': 'portuguese',
    'de': 'german', 'it': 'italian', 'zh': 'chinese', 'ja': 'japanese',
    'ko': 'korean', 'ar': 'arabic', 'ru': 'russian', 'nl': 'dutch',
    'hi': 'hindi', 'pl': 'polish',
}

SPECIAL_CASES = {'multi', 'unknown'}


def get_language_name_from_code(language_value: str) -> str:
    """Convert language code/name to standardized lowercase name."""
    if not language_value or not language_value.strip():
        return language_value

    value_lower = language_value.lower().strip()

    if value_lower in SPECIAL_CASES:
        return value_lower  # Return lowercase version

    # If already a language name, return lowercase
    if value_lower in CODE_TO_NAME.values():
        return value_lower

    # Normalize underscores to dashes
    if '_' in value_lower:
        value_lower = value_lower.replace('_', '-')

    # Extract prefix from codes like "es-419", "en-US", "es-", "es"
    prefix = value_lower.split('-')[0] if '-' in value_lower else value_lower

    if prefix in CODE_TO_NAME:
        return CODE_TO_NAME[prefix]  # Return lowercase name

    # Unknown value - return lowercase to normalize all values
    return value_lower


def migrate_preferred_language_to_language(apps, schema_editor):
    ChartFilter = apps.get_model('analytics', 'ChartFilter')
    old_filters = ChartFilter.objects.filter(field='preferred_language')
    
    for chart_filter in old_filters:
        new_values = []
        for v in (chart_filter.values or []):
            converted = get_language_name_from_code(v)
            if converted and converted.strip():
                new_values.append(converted)
        
        chart_filter.field = 'language'
        chart_filter.values = new_values
        chart_filter.save()


def reverse_migration(apps, schema_editor):
    ChartFilter = apps.get_model('analytics', 'ChartFilter')
    language_filters = ChartFilter.objects.filter(field='language')
    
    name_to_code = {name: code + '-' for name, code in CODE_TO_NAME.items()}
    
    for chart_filter in language_filters:
        new_values = [
            name_to_code.get(v.lower(), v)
            for v in (chart_filter.values or [])
        ]
        chart_filter.field = 'preferred_language'
        chart_filter.values = new_values
        chart_filter.save()


class Migration(migrations.Migration):
    dependencies = [
        ('analytics', '0065_upgrade_qa_hallucination_chart'),
    ]

    operations = [
        migrations.RunPython(
            migrate_preferred_language_to_language,
            reverse_migration,
        ),
    ]
