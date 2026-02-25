from django.db import models

from agents.types import (
    SystemPromptStatus,
    ContradictionStatus,
    AgentPolicyType,
    PolicyDiff,
    MarkdownImportItem,
)
from agents.defaults import get_default_contradictions
from .helpers import (
    get_default_scenarios,
    get_default_supporting_docs,
    get_default_rules,
    get_default_brand,
    get_default_overrides,
)


class AgentPolicy(models.Model):
    SYSTEM_PROMPT_STATUS_CHOICES = [
        (SystemPromptStatus.PROCESSING, SystemPromptStatus.PROCESSING),
        (SystemPromptStatus.COMPLETED, SystemPromptStatus.COMPLETED),
        (SystemPromptStatus.COMPLETED_SEEN, SystemPromptStatus.COMPLETED_SEEN),
        (SystemPromptStatus.ERROR, SystemPromptStatus.ERROR),
        (SystemPromptStatus.NONE, SystemPromptStatus.NONE),
    ]

    CONTRADICTION_STATUS_CHOICES = [
        (ContradictionStatus.PROCESSING, ContradictionStatus.PROCESSING),
        (ContradictionStatus.COMPLETED, ContradictionStatus.COMPLETED),
        (ContradictionStatus.ERROR, ContradictionStatus.ERROR),
        (ContradictionStatus.NONE, ContradictionStatus.NONE),
    ]

    id = models.CharField(primary_key=True, editable=False)  # agent id

    # Store the policy components as JSON fields
    has_policy_changes = models.BooleanField(default=False)
    system_prompt_status = models.CharField(
        default=SystemPromptStatus.NONE,
        max_length=50,
        choices=SYSTEM_PROMPT_STATUS_CHOICES,
    )
    contradiction_status = models.CharField(
        default=ContradictionStatus.NONE,
        max_length=50,
        choices=CONTRADICTION_STATUS_CHOICES,
    )
    scenarios = models.JSONField(default=get_default_scenarios)
    supporting_docs = models.JSONField(default=get_default_supporting_docs)
    rules = models.JSONField(default=get_default_rules)
    brand = models.JSONField(default=get_default_brand)
    overrides = models.JSONField(default=get_default_overrides)
    staged_policy = models.JSONField(default=dict, blank=True)

    # contradictions in the current version of the policy after generating the system prompt
    contradictions = models.JSONField(default=get_default_contradictions)

    # List of dictionaries containing block_id and diff_id pairs
    diffs = models.JSONField(default=list, blank=True)

    # List of new imports to each of the files
    new_imports = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Policy {self.id}"

    def to_pydantic(self):
        return AgentPolicyType(
            id=self.id,
            has_policy_changes=self.has_policy_changes,
            scenarios=[scenario for scenario in self.scenarios],
            supporting_docs=[document for document in self.supporting_docs],
            rules=self.rules,
            brand=self.brand,
            overrides=self.overrides,
            diffs=[PolicyDiff.model_validate(diff) for diff in self.diffs]
            if self.diffs
            else [],
            new_imports=[
                MarkdownImportItem.model_validate(import_item)
                for import_item in self.new_imports
            ]
            if self.new_imports
            else [],
        )

