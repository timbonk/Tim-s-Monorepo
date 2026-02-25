"""
Populate versioning fields on existing LLMAction rows.

0. Deletes any ARCHIVED actions (unused dead-code status with no backend write path).
1. Groups existing LLMAction rows by (name, team) → creates one LLMActionTemplate per group.
2. Sets template FK on each LLMAction.
3. For LIVE actions: sets workspace, version (sequential int), published_at, content_hash.
4. For DRAFT actions: sets workspace, leaves version=NULL.
5. For templates with LIVE but no DRAFT: creates a draft from the latest LIVE version.
"""

import hashlib
import json
import re
import uuid
from collections import defaultdict

from django.db import migrations
from uuid_utils import uuid7


ACTION_ID_PREFIX = "action_"


def get_uuid7():
    """Generate a UUID7 compatible with Django's UUIDField."""
    return uuid.UUID(bytes=uuid7().bytes)


def get_or_create_default_workspace(Workspace, team):
    """Get or create a default workspace for the given team."""
    workspace, _ = Workspace.objects.get_or_create(
        team_id=team.id,
        is_default=True,
        defaults={
            'id': get_uuid7(),
            'org_id': team.org_id,
            'name': 'Production',
            'git_branch_name': 'main',
            'created_by_id': 'migration',
        },
    )
    return workspace


def compute_content_hash(action):
    """Compute content hash matching LLMAction.get_hashable_content()."""
    content = {
        'method': action.method or '',
        'url': action.url or '',
        'headers': action.headers or [],
        'input_schema': action.input_schema or {},
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, default=str).encode()
    ).hexdigest()


def _slugify(name: str) -> str:
    """Convert name to kebab-case git_name."""
    if not name:
        return ""
    slug = name.lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")


BATCH_SIZE = 500


def forwards(apps, schema_editor):
    LLMAction = apps.get_model('actions', 'LLMAction')
    LLMActionTemplate = apps.get_model('actions', 'LLMActionTemplate')
    Workspace = apps.get_model('workspace', 'Workspace')

    # Lock the table to prevent concurrent INSERTs/UPDATEs/DELETEs while we
    # read-all → create templates → bulk-update.  Without this, a parallel
    # write could create a row that misses the template assignment and crash
    # the next migration (0021) which makes template NOT NULL.
    # SHARE blocks concurrent data modifications but allows reads.
    table_name = schema_editor.quote_name(LLMAction._meta.db_table)
    schema_editor.execute(f"LOCK TABLE {table_name} IN SHARE MODE")

    # Delete archived actions — ARCHIVED is dead code (no write path exists)
    # and unprocessed rows would crash 0021 when template/workspace become non-nullable.
    archived_qs = LLMAction.objects.filter(status='ARCHIVED')
    archived_count = archived_qs.count()
    if archived_count:
        print(f"  [WARN] Deleting {archived_count} archived action(s)")
        archived_qs.delete()

    # Group actions by (name, team_id)
    groups = defaultdict(list)
    for action in LLMAction.objects.select_related('team').all():
        key = (action.name, action.team_id)
        groups[key].append(action)

    actions_to_update = []
    drafts_to_create = []
    # Track used git_names per team to handle collisions
    used_git_names_by_team = defaultdict(set)

    for (name, team_id), actions in groups.items():
        if team_id is None:
            # Teamless rows cannot be assigned a template or workspace.
            # Delete them so the next migration can safely make those
            # fields non-nullable.
            ids = [a.id for a in actions]
            print(f"  [WARN] Deleting {len(ids)} teamless action(s) named '{name}': {ids}")
            LLMAction.objects.filter(id__in=ids).delete()
            continue

        # Pick the first action to extract template-level fields
        first = actions[0]

        # Derive git_name from name with collision handling
        used = used_git_names_by_team[team_id]
        base = _slugify(name) or "action"
        git_name = base
        suffix = 2
        while git_name in used:
            git_name = f"{base}-{suffix}"
            suffix += 1
        used.add(git_name)

        # Create the template
        template = LLMActionTemplate.objects.create(
            id=get_uuid7(),
            org_id=first.org_id,
            team_id=team_id,
            name=name,
            git_name=git_name,
            description=first.description or '',
            user_id=first.user_id or '',
        )

        # Get default workspace for the team
        workspace = None
        if first.team:
            workspace = get_or_create_default_workspace(Workspace, first.team)

        # Separate LIVE and DRAFT actions
        live_actions = [a for a in actions if a.status == 'LIVE']
        draft_actions = [a for a in actions if a.status == 'DRAFT']

        # Process LIVE actions: assign sequential version numbers
        # Order by created_at to assign versions chronologically
        live_actions.sort(key=lambda a: a.created_at)
        for idx, action in enumerate(live_actions, start=1):
            action.template = template
            action.workspace = workspace
            action.version = idx
            action.content_hash = compute_content_hash(action)
            action.published_at = action.updated_at
            actions_to_update.append(action)

        # Process DRAFT actions: only one draft per template is allowed.
        # Keep the most recently updated draft; delete extras.
        if draft_actions:
            draft_actions.sort(key=lambda a: a.updated_at, reverse=True)
            keeper = draft_actions[0]
            keeper.template = template
            keeper.workspace = workspace
            keeper.version = None
            keeper.content_hash = compute_content_hash(keeper)
            actions_to_update.append(keeper)

            if len(draft_actions) > 1:
                extra_ids = [a.id for a in draft_actions[1:]]
                print(f"  [WARN] Deleting {len(extra_ids)} extra draft(s) for '{name}': {extra_ids}")
                LLMAction.objects.filter(id__in=extra_ids).delete()

        # If we have LIVE versions but no DRAFT, create a draft from the latest LIVE
        has_draft = len(draft_actions) > 0
        if live_actions and not has_draft:
            latest_live = live_actions[-1]  # last in sorted order = latest
            drafts_to_create.append(LLMAction(
                id=f"{ACTION_ID_PREFIX}{uuid.uuid4()}",
                template=template,
                workspace=workspace,
                version=None,  # Draft
                content_hash=compute_content_hash(latest_live),
                # Content fields from latest live
                method=latest_live.method,
                url=latest_live.url,
                headers=latest_live.headers,
                input_schema=latest_live.input_schema,
                tested_fields=latest_live.tested_fields,
                tested=latest_live.tested,
                # Deprecated fields
                name=name,
                description=latest_live.description,
                org_id=latest_live.org_id,
                user_id=latest_live.user_id,
                status='DRAFT',
                team=latest_live.team,
            ))

    # Flush all updates and creates in batches
    if actions_to_update:
        LLMAction.objects.bulk_update(
            actions_to_update,
            ['template', 'workspace', 'version', 'content_hash', 'published_at'],
            batch_size=BATCH_SIZE,
        )
    if drafts_to_create:
        LLMAction.objects.bulk_create(drafts_to_create, batch_size=BATCH_SIZE)


def backwards(apps, schema_editor):
    LLMAction = apps.get_model('actions', 'LLMAction')
    LLMActionTemplate = apps.get_model('actions', 'LLMActionTemplate')

    # 1. Delete auto-created draft rows (forwards creates a draft from the
    #    latest live version when a template has no original draft).
    #    These are drafts on templates that also have committed versions.
    #    Without this, duplicate (name, team) pairs cause 0019's rollback
    #    to fail when re-adding the unique_action_name_per_team constraint.
    templates_with_committed = (
        LLMAction.objects.filter(version__isnull=False)
        .values_list('template_id', flat=True)
        .distinct()
    )
    LLMAction.objects.filter(
        template_id__in=templates_with_committed,
        version__isnull=True,
    ).delete()

    # 2. Keep only the latest committed version per template, delete the rest.
    #    Otherwise multiple versions collapse to the same (name, team) and
    #    violate unique_action_name_per_team when 0019 rolls back.
    latest_ids = set(
        LLMAction.objects
        .filter(template_id__in=templates_with_committed)
        .order_by('template_id', '-version')
        .distinct('template_id')
        .values_list('id', flat=True)
    )
    if latest_ids:
        LLMAction.objects.filter(
            template_id__in=templates_with_committed,
        ).exclude(
            id__in=latest_ids,
        ).delete()

    # 3. Clear versioning fields on remaining rows
    LLMAction.objects.all().update(
        template=None,
        workspace=None,
        version=None,
        content_hash='',
        published_at=None,
    )

    # 4. Delete all templates
    LLMActionTemplate.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ('actions', '0019_llmaction_versioning_schema'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]