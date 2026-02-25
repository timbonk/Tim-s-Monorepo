"""
Publish all draft test cases that have no committed version.

After the versioning migration, all existing test cases became drafts.
This migration publishes them as version 1 so they're immediately usable.

Publishing creates a NEW committed version (copy) while keeping the draft.
"""

from django.db import migrations
from django.utils import timezone
import uuid
from uuid_utils import uuid7


def get_uuid7():
    """Generate a UUID7 compatible with Django's UUIDField."""
    return uuid.UUID(bytes=uuid7().bytes)


def publish_orphan_drafts(apps, schema_editor):
    """
    Find all drafts (version=NULL) that have no committed version
    for the same template+workspace, and create version 1 as a copy.

    The draft remains for future editing.
    """
    TestCase = apps.get_model('agents', 'TestCase')

    # Get all drafts
    drafts = TestCase.objects.filter(version__isnull=True)

    for draft in drafts:
        # Check if a committed version exists for this template+workspace
        has_committed = TestCase.objects.filter(
            test_case_template_id=draft.test_case_template_id,
            workspace_id=draft.workspace_id,
            version__isnull=False,
        ).exists()

        if not has_committed:
            # Create version 1 as a copy of the draft
            TestCase.objects.create(
                id=get_uuid7(),
                test_case_template_id=draft.test_case_template_id,
                workspace_id=draft.workspace_id,
                version=1,
                published_at=timezone.now(),
                content_hash=draft.content_hash,
                description=draft.description,
                user_scenario_guide=draft.user_scenario_guide,
                sample_conversation=draft.sample_conversation,
                max_steps=draft.max_steps,
                simulations_per_run=draft.simulations_per_run,
                when_to_fail=draft.when_to_fail,
                tags=draft.tags,
                metadata=draft.metadata,
            )


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0188_alter_testcase_content_hash_and_more'),
    ]

    operations = [
        migrations.RunPython(publish_orphan_drafts, migrations.RunPython.noop),
    ]
