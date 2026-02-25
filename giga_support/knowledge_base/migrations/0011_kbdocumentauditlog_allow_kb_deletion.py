import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("knowledge_base", "0010_kbdocumentauditlog"),
    ]

    operations = [
        migrations.AlterField(
            model_name="kbdocumentauditlog",
            name="knowledge_base",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="document_audit_logs",
                to="knowledge_base.knowledgebase",
            ),
        ),
        migrations.AlterField(
            model_name="kbdocumentauditlog",
            name="team",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="kb_document_audit_logs",
                to="accounts.team",
            ),
        ),
        migrations.RunSQL(
            sql="""
                CREATE OR REPLACE FUNCTION kb_document_audit_log_immutable()
                RETURNS TRIGGER AS $$
                BEGIN
                    -- Allow only system FK nulling when a KnowledgeBase is deleted.
                    IF TG_OP = 'UPDATE' THEN
                        IF OLD.knowledge_base_id IS NOT NULL
                           AND NEW.knowledge_base_id IS NULL
                           AND OLD.id = NEW.id
                           AND OLD.org_id = NEW.org_id
                           AND OLD.team_id IS NOT DISTINCT FROM NEW.team_id
                           AND OLD.document_id = NEW.document_id
                           AND OLD.event_type = NEW.event_type
                           AND OLD.performed_by_id = NEW.performed_by_id
                           AND OLD.performed_by_name = NEW.performed_by_name
                           AND OLD.before_snapshot IS NOT DISTINCT FROM NEW.before_snapshot
                           AND OLD.after_snapshot IS NOT DISTINCT FROM NEW.after_snapshot
                           AND OLD.metadata IS NOT DISTINCT FROM NEW.metadata
                           AND OLD.created_at IS NOT DISTINCT FROM NEW.created_at
                        THEN
                            RETURN NEW;
                        END IF;

                        IF OLD.team_id IS NOT NULL
                           AND NEW.team_id IS NULL
                           AND OLD.id = NEW.id
                           AND OLD.org_id = NEW.org_id
                           AND OLD.knowledge_base_id IS NOT DISTINCT FROM NEW.knowledge_base_id
                           AND OLD.document_id = NEW.document_id
                           AND OLD.event_type = NEW.event_type
                           AND OLD.performed_by_id = NEW.performed_by_id
                           AND OLD.performed_by_name = NEW.performed_by_name
                           AND OLD.before_snapshot IS NOT DISTINCT FROM NEW.before_snapshot
                           AND OLD.after_snapshot IS NOT DISTINCT FROM NEW.after_snapshot
                           AND OLD.metadata IS NOT DISTINCT FROM NEW.metadata
                           AND OLD.created_at IS NOT DISTINCT FROM NEW.created_at
                        THEN
                            RETURN NEW;
                        END IF;
                    END IF;

                    RAISE EXCEPTION 'KBDocumentAuditLog records are immutable and cannot be modified or deleted';
                END;
                $$ LANGUAGE plpgsql;
            """,
            reverse_sql="""
                CREATE OR REPLACE FUNCTION kb_document_audit_log_immutable()
                RETURNS TRIGGER AS $$
                BEGIN
                    RAISE EXCEPTION 'KBDocumentAuditLog records are immutable and cannot be modified or deleted';
                END;
                $$ LANGUAGE plpgsql;
            """,
        ),
    ]
