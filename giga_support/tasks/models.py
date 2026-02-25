from django.db import models
from knowledge_base.types import TaskStatus
import uuid
from constants import TASK_ID_PREFIX

def get_task_id() -> str:
    return f"{TASK_ID_PREFIX}{uuid.uuid4()}"

class Task(models.Model):
    STATUS_CHOICES = [
        (TaskStatus.STARTED, TaskStatus.STARTED),
        (TaskStatus.PROCESSING, TaskStatus.PROCESSING),
        (TaskStatus.COMPLETED, TaskStatus.COMPLETED),
        (TaskStatus.FAILED, TaskStatus.FAILED),
    ]
    id = models.CharField(primary_key=True, default=get_task_id, editable=False)
    org_id = models.CharField(editable=False)
    user_id = models.CharField(editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=TaskStatus.STARTED)
    external_job_id = models.CharField(db_index=True, max_length = 40, blank = True, null = True)
    failure_message = models.TextField(blank = True, null = True)
    result = models.JSONField(blank = True, null = True) #optional result for the job, which can be parsed further