from django.db import models
from .types import QAPriority, QAStatus
from services.types import TicketMedium

class QATicket(models.Model):
    """
    QA Ticket model for manual review of tickets
    """
    id = models.CharField(primary_key=True, max_length=255)
    agent_template_id = models.CharField(max_length=255)
    agent_id = models.CharField(max_length=255)
    ticket_id = models.CharField(max_length=255)
    ticket_medium = models.CharField(max_length=20, choices=[(choice.value, choice.value) for choice in TicketMedium])
    org_id = models.CharField(max_length=255)

    # Flagged by information
    flagged_by_id = models.CharField(max_length=255, null=True, blank=True)

    # Reviewer information
    reviewer_id = models.CharField(max_length=255, null=True, blank=True)
    reviewer_name = models.CharField(max_length=255, null=True, blank=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Review content
    call_notes = models.TextField(blank=True, default="")
    priority = models.CharField(max_length=50, choices=[(choice.value, choice.value) for choice in QAPriority], default=QAPriority.PENDING.value)
    status = models.CharField(max_length=50, choices=[(choice.value, choice.value) for choice in QAStatus], default=QAStatus.BACKLOG.value)
    review_comments = models.TextField(blank=True, default="")
    is_giga_only = models.BooleanField(default=False, help_text="Whether this QA ticket is for Giga-only review")
    
    class Meta:
        db_table = 'qa_ticket'
    
    def __str__(self):
        return f"QA Ticket {self.id} - {self.ticket_id}" 