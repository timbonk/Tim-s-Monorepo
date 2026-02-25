"""
Populate workspace and versioning fields on existing SharedPolicyVersion rows,
and create draft rows (version=NULL) from SharedPolicyTemplate.blocks_draft.
"""

import hashlib
import json
import uuid

from django.db import migrations
from uuid_utils import uuid7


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


def forwards(apps, schema_editor):
    SharedPolicyVersion = apps.get_model('agents', 'SharedPolicyVersion')
    SharedPolicyTemplate = apps.get_model('agents', 'SharedPolicyTemplate')
    Workspace = apps.get_model('workspace', 'Workspace')

    # 1. Backfill existing committed rows: set workspace, content_hash, published_at
    for spv in SharedPolicyVersion.objects.select_related('template__team').all():
        team = spv.template.team
        workspace = get_or_create_default_workspace(Workspace, team)

        # Compute content_hash from blocks_snapshot
        content = {'blocks_snapshot': spv.blocks_snapshot or {}}
        content_hash = hashlib.sha256(
            json.dumps(content, sort_keys=True, default=str).encode()
        ).hexdigest()

        spv.workspace = workspace
        spv.content_hash = content_hash
        spv.published_at = spv.created_at
        spv.save(update_fields=['workspace', 'content_hash', 'published_at'])

    # 2. Create draft rows from template.blocks_draft
    for tpl in SharedPolicyTemplate.objects.select_related('team').all():
        workspace = get_or_create_default_workspace(Workspace, tpl.team)

        blocks_draft = tpl.blocks_draft if tpl.blocks_draft else {}

        content = {'blocks_snapshot': blocks_draft}
        content_hash = hashlib.sha256(
            json.dumps(content, sort_keys=True, default=str).encode()
        ).hexdigest()

        SharedPolicyVersion.objects.create(
            id=get_uuid7(),
            template=tpl,
            workspace=workspace,
            version=None,  # Draft
            blocks_snapshot=blocks_draft,
            content_hash=content_hash,
        )


def backwards(apps, schema_editor):
    SharedPolicyVersion = apps.get_model('agents', 'SharedPolicyVersion')
    SharedPolicyTemplate = apps.get_model('agents', 'SharedPolicyTemplate')

    # 1. Copy draft data back to template.blocks_draft, then delete draft rows
    for draft in SharedPolicyVersion.objects.filter(version__isnull=True).select_related('template'):
        tpl = draft.template
        tpl.blocks_draft = draft.blocks_snapshot or {}
        tpl.save(update_fields=['blocks_draft'])
        draft.delete()

    # 2. Clear versioning fields on remaining committed rows
    SharedPolicyVersion.objects.all().update(
        workspace=None,
        content_hash='',
        published_at=None,
    )


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0190_sharedpolicyversion_versioning_schema'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
