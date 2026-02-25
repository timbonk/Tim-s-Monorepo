import django.db.models.deletion
import knowledge_base.models
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0021_remove_unused_project_and_api_key_models"),
        ("knowledge_base", "0009_remove_knowledgebase_is_generated"),
    ]

    operations = [
        migrations.CreateModel(
            name="KBDocumentAuditLog",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=knowledge_base.models.get_kb_document_audit_log_id,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("org_id", models.CharField(max_length=100)),
                ("document_id", models.CharField(max_length=255)),
                (
                    "event_type",
                    models.CharField(
                        choices=[
                            ("edit", "edit"),
                            ("delete", "delete"),
                            ("restore", "restore"),
                        ],
                        max_length=20,
                    ),
                ),
                ("performed_by_id", models.CharField(max_length=255)),
                (
                    "performed_by_name",
                    models.CharField(blank=True, default="", max_length=255),
                ),
                ("before_snapshot", models.JSONField(blank=True, null=True)),
                ("after_snapshot", models.JSONField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "knowledge_base",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="document_audit_logs",
                        to="knowledge_base.knowledgebase",
                    ),
                ),
                (
                    "team",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="kb_document_audit_logs",
                        to="accounts.team",
                    ),
                ),
            ],
            options={
                "db_table": "kb_document_audit_log",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(
                        fields=["knowledge_base", "document_id", "-created_at"],
                        name="kbdocaudit_kb_doc_created_idx",
                    ),
                    models.Index(
                        fields=["org_id", "-created_at"],
                        name="kbdocaudit_org_created_idx",
                    ),
                    models.Index(
                        fields=["event_type", "-created_at"],
                        name="kbdocaudit_event_created_idx",
                    ),
                ],
            },
        ),
        migrations.RunSQL(
            sql="""
                CREATE OR REPLACE FUNCTION kb_document_audit_log_immutable()
                RETURNS TRIGGER AS $$
                BEGIN
                    RAISE EXCEPTION 'KBDocumentAuditLog records are immutable and cannot be modified or deleted';
                END;
                $$ LANGUAGE plpgsql;

                CREATE TRIGGER kbdocaudit_no_update
                    BEFORE UPDATE ON kb_document_audit_log
                    FOR EACH ROW
                    EXECUTE FUNCTION kb_document_audit_log_immutable();

                CREATE TRIGGER kbdocaudit_no_delete
                    BEFORE DELETE ON kb_document_audit_log
                    FOR EACH ROW
                    EXECUTE FUNCTION kb_document_audit_log_immutable();
            """,
            reverse_sql="""
                DROP TRIGGER IF EXISTS kbdocaudit_no_update ON kb_document_audit_log;
                DROP TRIGGER IF EXISTS kbdocaudit_no_delete ON kb_document_audit_log;
                DROP FUNCTION IF EXISTS kb_document_audit_log_immutable();
            """,
        ),
    ]
