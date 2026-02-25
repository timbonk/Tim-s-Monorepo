"""SharedCodeVersion versioning: data migration + SharedCodeTemplate git_name backfill.

Splits rows by status:
- Published/archived rows get sequential integer versions (1, 2, 3, ...)
- Draft rows get version=NULL (one per template+workspace; extras deleted)
- If no draft exists, one is created from the latest published version
  or as an empty draft (for templates with no versions at all)

Backfills git_name on SharedCodeTemplate from name (in the same pass).
"""

import re
from decimal import Decimal
from django.db import migrations
import hashlib
import json


DEFAULT_INPUT_SCHEMA = {"type": "object", "properties": {}}


def normalize_input_schema(schema):
    """Ensure input_schema is a valid JSON Schema object, never {} or None."""
    if not schema or schema == {}:
        return DEFAULT_INPUT_SCHEMA
    return schema


def compute_content_hash(code, input_schema):
    """Compute SHA-256 hash of shared code content."""
    content = {
        'code': code,
        'input_schema': input_schema,
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, default=str).encode()
    ).hexdigest()


def _slugify(name: str) -> str:
    """Convert a name to lowercase kebab-case."""
    if not name:
        return ""
    slug = name.lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")


def forward_migration(apps, schema_editor):
    SharedCodeVersion = apps.get_model('agents', 'SharedCodeVersion')
    SharedCodeTemplate = apps.get_model('agents', 'SharedCodeTemplate')
    Workspace = apps.get_model('workspace', 'Workspace')

    workspace_cache = {}

    def get_or_create_default_workspace(team):
        if team.id not in workspace_cache:
            workspace = Workspace.objects.filter(team=team, is_default=True).first()
            if not workspace:
                workspace = Workspace.objects.create(
                    team=team,
                    org_id=team.org_id,
                    name='Production',
                    git_branch_name='main',
                    is_default=True,
                    created_by_id='migration',
                )
            workspace_cache[team.id] = workspace
        return workspace_cache[team.id]

    # Prevent concurrent writes while we renumber versions and deduplicate drafts
    table_name = schema_editor.quote_name(SharedCodeVersion._meta.db_table)
    schema_editor.execute(f"LOCK TABLE {table_name} IN SHARE MODE")

    BATCH_SIZE = 500

    templates = SharedCodeTemplate.objects.select_related('team').all().order_by('team_id', 'created_at', 'id')

    to_update = []
    to_create = []
    to_delete_ids = []
    templates_to_backfill = []  # (pk, git_name) pairs

    update_fields = ['workspace', 'input_schema', 'content_hash', 'published_at', 'version', 'updated_at']

    # Track used git_names per team for uniqueness during backfill
    git_names_by_team = {}

    for template in templates:
        team = template.team
        if not team:
            continue

        workspace = get_or_create_default_workspace(team)

        # Backfill git_name if missing
        if team.id not in git_names_by_team:
            git_names_by_team[team.id] = set()
        used = git_names_by_team[team.id]

        if getattr(template, 'git_name', None):
            used.add(template.git_name)
        else:
            base = _slugify(template.name) or 'shared-code'
            git_name = base
            suffix = 2
            while git_name in used:
                git_name = f"{base}-{suffix}"
                suffix += 1
            used.add(git_name)
            templates_to_backfill.append((template.pk, git_name))

        # Split by status: published/archived rows get integer versions,
        # draft rows get version=NULL
        published = list(
            SharedCodeVersion.objects.filter(template=template)
            .exclude(status='draft')
            .order_by('version', 'created_at')
        )

        drafts = list(
            SharedCodeVersion.objects.filter(template=template, status='draft')
            .order_by('-version', '-created_at')
        )

        # 1. Renumber published/archived rows: 1, 2, 3, ...
        for idx, version_obj in enumerate(published, start=1):
            version_obj.workspace = workspace
            version_obj.input_schema = normalize_input_schema(version_obj.input_schema)
            version_obj.content_hash = compute_content_hash(
                version_obj.code, version_obj.input_schema
            )
            version_obj.published_at = version_obj.created_at
            version_obj.version = idx
            to_update.append(version_obj)

        # 2. Convert legacy draft rows → version=NULL
        #    Keep only the latest draft; delete extras
        if drafts:
            latest_draft = drafts[0]
            latest_draft.version = None
            latest_draft.workspace = workspace
            latest_draft.input_schema = normalize_input_schema(latest_draft.input_schema)
            latest_draft.content_hash = compute_content_hash(
                latest_draft.code, latest_draft.input_schema
            )
            latest_draft.published_at = None
            to_update.append(latest_draft)
            # Collect extra draft rows for deletion
            to_delete_ids.extend(d.id for d in drafts[1:])
        else:
            # 3. No legacy draft — create one so every template has a draft row.
            #    Copy from latest published version if available, otherwise empty.
            latest = published[-1] if published else None
            to_create.append(SharedCodeVersion(
                template=template,
                workspace=workspace,
                version=None,
                status='draft',
                code=latest.code if latest else '',
                input_schema=normalize_input_schema(latest.input_schema if latest else None),
                commit_message='',
                content_hash=compute_content_hash(
                    latest.code if latest else '',
                    normalize_input_schema(latest.input_schema if latest else None),
                ),
                created_by_id=latest.created_by_id if latest else template.created_by_id,
                created_by_name=latest.created_by_name if latest else template.created_by_name,
            ))

    # Flush all changes in batches
    if to_update:
        SharedCodeVersion.objects.bulk_update(to_update, update_fields, batch_size=BATCH_SIZE)
    if to_create:
        SharedCodeVersion.objects.bulk_create(to_create, batch_size=BATCH_SIZE)
    if to_delete_ids:
        SharedCodeVersion.objects.filter(id__in=to_delete_ids).delete()

    # Backfill git_names on templates that were missing them
    if templates_to_backfill:
        from django.db.models import Case, When, Value, CharField
        SharedCodeTemplate.objects.filter(
            pk__in=[pk for pk, _ in templates_to_backfill]
        ).update(
            git_name=Case(
                *[When(pk=pk, then=Value(git_name)) for pk, git_name in templates_to_backfill],
                output_field=CharField(),
            )
        )


def reverse_migration(apps, schema_editor):
    """Reverse data changes.

    When this runs, 0203's AlterField has already reversed,
    so the version column is back to DecimalField — safe to write floats.
    """
    SharedCodeVersion = apps.get_model('agents', 'SharedCodeVersion')

    BATCH_SIZE = 500

    # Keep exactly one draft per template with version=0.0, delete extras
    seen_templates = set()
    drafts_to_update = []
    drafts_to_delete_ids = []
    for draft in SharedCodeVersion.objects.filter(version__isnull=True).order_by('-updated_at'):
        if draft.template_id in seen_templates:
            drafts_to_delete_ids.append(draft.id)
        else:
            seen_templates.add(draft.template_id)
            draft.version = Decimal('0.0')
            draft.workspace = None
            draft.content_hash = ''
            draft.published_at = None
            drafts_to_update.append(draft)

    if drafts_to_update:
        SharedCodeVersion.objects.bulk_update(
            drafts_to_update,
            ['version', 'workspace', 'content_hash', 'published_at', 'updated_at'],
            batch_size=BATCH_SIZE,
        )
    if drafts_to_delete_ids:
        SharedCodeVersion.objects.filter(id__in=drafts_to_delete_ids).delete()

    # Convert integer versions back to decimals: 1→0.1, 2→0.2, ...
    # Clear workspace, content_hash, published_at
    published_to_update = []
    for version_obj in SharedCodeVersion.objects.exclude(status='draft'):
        old_decimal = round(float(version_obj.version) * 0.1, 1) if version_obj.version else 0.1
        version_obj.workspace = None
        version_obj.content_hash = ''
        version_obj.published_at = None
        version_obj.version = old_decimal
        published_to_update.append(version_obj)

    if published_to_update:
        SharedCodeVersion.objects.bulk_update(
            published_to_update,
            ['workspace', 'content_hash', 'published_at', 'version', 'updated_at'],
            batch_size=BATCH_SIZE,
        )


class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0202_sharedcodeversion_versioning_schema'),
    ]

    operations = [
        migrations.RunPython(forward_migration, reverse_migration),
    ]
