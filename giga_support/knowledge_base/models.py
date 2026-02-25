import uuid
from enum import StrEnum

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from uuid_utils import uuid7

from constants import KNOWLEDGE_BASE_ID_PREFIX
from tasks.models import Task


def get_knowledge_base_id():
    return f"{KNOWLEDGE_BASE_ID_PREFIX}{uuid.uuid4()}"


def get_kb_document_audit_log_id():
    return uuid.UUID(bytes=uuid7().bytes)


class KBDocumentAuditEventType(StrEnum):
    EDIT = "edit"
    DELETE = "delete"
    RESTORE = "restore"


class ImmutableKBDocumentAuditLogQuerySet(models.QuerySet):
    """QuerySet that enforces immutability by blocking update and delete operations."""

    def update(self, **kwargs):
        raise ValueError("KBDocumentAuditLog records are immutable and cannot be modified")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("KBDocumentAuditLog records are immutable and cannot be modified")

    def delete(self):
        raise ValueError("KBDocumentAuditLog records are immutable and cannot be deleted")


class ImmutableKBDocumentAuditLogManager(models.Manager):
    """Manager that returns ImmutableKBDocumentAuditLogQuerySet for all queries."""

    def get_queryset(self):
        return ImmutableKBDocumentAuditLogQuerySet(self.model, using=self._db)


class KnowledgeBase(models.Model):
    id = models.CharField(
        primary_key=True, default=get_knowledge_base_id, editable=False
    )
    created_at = models.DateTimeField(auto_now_add=True)
    description = models.TextField(blank=True)
    org_id = models.CharField(max_length=100)
    name = models.CharField(max_length=255)
    updated_at = models.DateTimeField(auto_now=True)
    user_id = models.CharField(max_length=100)

    # Team scoping (nullable for backfill; migration will set non-null later)
    team = models.ForeignKey(
        "accounts.Team",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="knowledge_bases",
    )

    tasks = models.ManyToManyField(Task)

    def __str__(self):
        return self.name

    def update(self, data: dict):
        """
        Updates model fields from a dictionary if they exist in the model
        """
        # Fields we should not update
        protected_fields = {"id", "org_id", "created_at", "updated_at", "user_id"}
        # All field names from model
        field_names = {field.name for field in self.__class__._meta.fields}

        for field, value in data.items():
            # If field in model and not protected
            if field in field_names and field not in protected_fields:
                setattr(self, field, value)

        self.save()

    @property
    def is_any_task_unfinished(self) -> bool:
        return self.tasks.filter(status__in=["PROCESSING", "STARTED"]).exists()

    @property
    def unfinished_tasks(self) -> list[Task]:
        return self.tasks.filter(status__in=["PROCESSING", "STARTED"])

    @property
    def most_recent_task(self) -> Task:
        return self.tasks.order_by("-updated_at").first()

    class Meta:
        db_table = "knowledge_base"
        ordering = ["-updated_at"]


class ScrapeFrequency(models.TextChoices):
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"


class UrlConfig(models.Model):
    """Configuration for automated URL scraping into a knowledge base."""

    knowledge_base = models.ForeignKey(
        KnowledgeBase,
        on_delete=models.CASCADE,
        related_name="url_configs",
        help_text="The knowledge base this URL belongs to",
    )
    url = models.URLField(
        max_length=2048, help_text="The URL to scrape (e.g., https://example.com/docs)"
    )
    frequency = models.CharField(
        max_length=10,
        choices=ScrapeFrequency.choices,
        default=ScrapeFrequency.MONTHLY,
        help_text="How often to automatically scrape this URL (weekly = Sundays 6am UTC, monthly = 15th 8am UTC)",
    )
    sitemap_only = models.BooleanField(
        default=False,
        help_text="If True, only scrape URLs from sitemap.xml. If False, crawl links up to depth_limit",
    )
    include_subdomains = models.BooleanField(
        default=False, help_text="Whether to include subdomains when crawling"
    )
    max_urls = models.IntegerField(
        default=100,
        validators=[MinValueValidator(1)],
        help_text="Maximum number of pages to scrape (1-5000)",
    )
    depth_limit = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="How many link levels deep to crawl (1 = just the page, 2 = one click away, etc.)",
    )
    path_filters = ArrayField(
        models.CharField(max_length=200),
        default=list,
        blank=True,
        help_text="Only scrape URLs matching these path prefixes (e.g., ['/docs', '/api'])",
    )
    exclude_patterns = ArrayField(
        models.CharField(max_length=200),
        default=list,
        blank=True,
        help_text="Exclude URLs matching these glob patterns (e.g., ['*login*', '*signup*'])",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        for path in self.path_filters:
            if not path.startswith("/"):
                raise ValidationError("path_filters must start with '/'")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.url} ({self.frequency}) - {self.knowledge_base.name}"

    class Meta:
        db_table = "url_config"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["knowledge_base", "url"], name="unique_url_per_kb"
            )
        ]


class KBDocumentAuditLog(models.Model):
    """Immutable audit trail for KB document edit/delete/restore operations."""

    id = models.UUIDField(primary_key=True, default=get_kb_document_audit_log_id, editable=False)
    knowledge_base = models.ForeignKey(
        KnowledgeBase,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="document_audit_logs",
    )
    org_id = models.CharField(max_length=100)
    team = models.ForeignKey(
        "accounts.Team",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="kb_document_audit_logs",
    )
    document_id = models.CharField(max_length=255)
    event_type = models.CharField(
        max_length=20,
        choices=[(e.value, e.value) for e in KBDocumentAuditEventType],
    )
    performed_by_id = models.CharField(max_length=255)
    performed_by_name = models.CharField(max_length=255, blank=True, default="")
    before_snapshot = models.JSONField(null=True, blank=True)
    after_snapshot = models.JSONField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ImmutableKBDocumentAuditLogManager()

    class Meta:
        db_table = "kb_document_audit_log"
        indexes = [
            models.Index(
                fields=["knowledge_base", "document_id", "-created_at"],
                name="kbdocaudit_kb_doc_created_idx",
            ),
            models.Index(fields=["org_id", "-created_at"], name="kbdocaudit_org_created_idx"),
            models.Index(
                fields=["event_type", "-created_at"],
                name="kbdocaudit_event_created_idx",
            ),
        ]
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        # Allow creation (no pk yet, or pk doesn't exist in DB)
        if self.pk and KBDocumentAuditLog.objects.filter(pk=self.pk).exists():
            raise ValueError("KBDocumentAuditLog records are immutable and cannot be modified")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("KBDocumentAuditLog records are immutable and cannot be deleted")
