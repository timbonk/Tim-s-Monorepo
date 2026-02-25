import random

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from agents.types import ExperimentStatus
from .helpers import get_experiment_id


class Experiment(models.Model):
    """Represents an A/B testing experiment for agents."""

    STATUS_CHOICES = [
        (ExperimentStatus.NOT_STARTED, ExperimentStatus.NOT_STARTED),
        (ExperimentStatus.RUNNING, ExperimentStatus.RUNNING),
        (ExperimentStatus.INACTIVE, ExperimentStatus.INACTIVE),
    ]

    id = models.CharField(primary_key=True, default=get_experiment_id, editable=False)

    # If agent template is deleted, delete the experiment
    # Access all experiments for a template via agent_template.experiments.all()
    agent_template = models.ForeignKey(
        'AgentTemplate', on_delete=models.CASCADE, related_name='experiments'
    )
    description = models.TextField(blank=True, default='')
    # Access experiments where agent is the control via agent.experiment_control.all()
    # If agent is deleted, delete the experiment
    control = models.ForeignKey(
        'Agent', on_delete=models.CASCADE, related_name='experiment_control', null=True
    )

    name = models.CharField(max_length=255)
    org_id = models.CharField(max_length=255)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default=ExperimentStatus.NOT_STARTED)
    # Access all experiments an agent is part of via agent.experiments.all()
    variants = models.ManyToManyField('Agent', through='ExperimentGroup', related_name='experiments')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def select_agent(self) -> 'Agent':
        """Select an agent based on the traffic percentages of the experiment groups."""
        if self.status != ExperimentStatus.RUNNING:
            raise ValueError('Experiment is not running')

        # Get all experiment groups with their traffic percentages
        groups: list[ExperimentGroup] = self.experiment_groups.all()
        weighted_choices: list[tuple['Agent', float]] = [
            (group.agent, group.traffic_percentage) for group in groups
        ]

        # Check if we have empty choices
        if not weighted_choices:
            raise ValueError('No experiment groups available')

        # Select an agent using weighted random choice
        agents, weights = zip(*weighted_choices)
        total_weight = sum(weights)

        # Normalize weights to ensure proper probability distribution incase of floating point precision issues.
        normalized_weights = [weight / total_weight for weight in weights]

        return random.choices(agents, weights=normalized_weights, k=1)[0]


class ExperimentGroup(models.Model):
    # If agent is deleted, delete the experiment group
    # Access all experiment groups an agent belongs to via agent.experiment_variants.all()
    agent = models.ForeignKey(
        'Agent', on_delete=models.CASCADE, related_name='experiment_variants'
    )
    # Access all experiment groups in an experiment via experiment.experiment_groups.all()
    experiment = models.ForeignKey(
        Experiment, on_delete=models.CASCADE, related_name='experiment_groups'
    )
    name = models.CharField(max_length=255, blank=True)
    traffic_percentage = models.FloatField(
        default=0.0, validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )

    class Meta:
        unique_together = ('experiment', 'agent')

    def clean(self):
        # Validate that traffic percentages don't exceed 100%
        if self.traffic_percentage < 0 or self.traffic_percentage > 100:
            raise ValidationError('Traffic percentage must be between 0 and 100')

    def __str__(self):
        return f"{self.name or self.agent.id} - {self.traffic_percentage}%"

