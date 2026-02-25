from typing import Optional, Dict, Any, List
from django.db import transaction
from .models import Agent, AgentTemplate, ExperimentStatus, ExperimentGroup
from .serializers import ExperimentSerializer
from agents.models import Experiment
from agents.utils import update_user_tracking
from datetime import datetime
from logger import Backend
from agents.types.base_types import ChangeLogEventType
from agents.services import AgentService


class ExperimentService:
    @staticmethod
    def _get_agent(agent_id: str, agent_template_id: str) -> Agent:
        """Resolve an agent by id and template.

        Raises a clear ValueError if the agent doesn't exist or doesn't belong to
        the template.
        """
        try:
            return Agent.objects.get(id=agent_id, agent_template_id=agent_template_id)
        except Agent.DoesNotExist:
            raise ValueError("Selected agent does not exist or does not belong to this template")
    
    @staticmethod
    def get_experiments(org_id: str, agent_template_id: str) -> List[Dict[str, Any]]:
        """
        Retrieve experiments for a given agent template.
        Returns both active and inactive experiments in separate arrays.
        
        Args:
            org_id: Organization ID
            agent_template_id: Agent template ID
            
        Returns:
            Dictionary containing available agents, active experiments, and inactive experiments
        """
        # Get all agents for the template; exclude canonical draft (0.0)
        all_agents = (
            Agent.objects.filter(
                agent_template_id=agent_template_id,
                agent_template__org_id=org_id,
            )
            .exclude(version__isnull=True)
            .order_by('-version')
        )
        
        # Get all experiments
        experiments = Experiment.objects.filter(
            agent_template_id=agent_template_id,
            agent_template__org_id=org_id
        ).order_by('-updated_at')

        # Format experiments with control agent and variants
        active_experiments = []
        inactive_experiments = []
        
        for experiment in experiments:
            experiment_data = ExperimentSerializer(experiment).data
            
            if experiment.status == 'running':
                active_experiments.append(experiment_data)
            else:
                inactive_experiments.append(experiment_data)
        
        return {
            'all_agents': [{'id': agent.id, 'version': agent.version} for agent in all_agents if all_agents],
            'active_experiments': active_experiments,
            'inactive_experiments': inactive_experiments
        }

    @staticmethod
    @transaction.atomic
    def create_or_update_experiment(
        org_id: str,
        user_id: str,
        agent_template_id: str,
        name: str,
        full_name: str,
        status: ExperimentStatus,
        control_agent: Dict[str, Any],
        variants: List[Dict[str, Any]],
        description: Optional[str] = None,
        experiment_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a new experiment or update an existing one.
        
        Args:
            org_id: Organization ID
            agent_template_id: Agent template ID
            name: Experiment name
            control_agent: Object containing agent_id and percentage for the control agent
            variants: List of variant objects containing agent_id and percentage
            description: Optional experiment description
            experiment_id: Optional experiment ID for updates
            full_name: full name of the user who updated the experiment
            
        Returns:
            Serialized experiment data with control agent and variants
        """
        # Get the agent template
        agent_template = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
        
        # Validate that experiments can be set to running if approval is required
        if status == ExperimentStatus.RUNNING:
            agent_approval_config = agent_template.agent_approval_config or {}
            
            requires_approval = False
            if isinstance(agent_approval_config, dict):
                # Ccheck if any threshold > 0
                if 'departments' not in agent_approval_config:
                    # This is the correct structure - simple dict
                    for department, threshold in agent_approval_config.items():
                        if threshold and int(threshold) > 0:
                            requires_approval = True
                            break
            
            if requires_approval:
                raise ValueError("Cannot set experiment to running when agent approval is required. Please ensure all agents in the experiment are approved before starting.")
        
        # Get the control agent
        control_agent_obj = ExperimentService._get_agent(
            control_agent['agent_id'], agent_template_id
        )
        
        if experiment_id:
            # Update existing experiment
            experiment = Experiment.objects.get(id=experiment_id, agent_template_id=agent_template_id)
            
            # Update allowed fields
            experiment.status = status
            experiment.name = name
            if description is not None:
                experiment.description = description
            experiment.save()
            
            # Update control group
            control_group = ExperimentGroup.objects.filter(experiment=experiment, agent=control_agent_obj).first()
            if control_group:
                control_group.traffic_percentage = control_agent['percentage']
                control_group.save()
            
            # Update variants if provided
            if variants is not None:
                # Delete existing variant groups
                ExperimentGroup.objects.filter(experiment=experiment).exclude(agent=control_agent_obj).delete()
                
                # Create new variant groups
                for variant in variants:
                    variant_agent = ExperimentService._get_agent(
                        variant['agent_id'], agent_template_id
                    )
                    ExperimentGroup.objects.create(
                        experiment=experiment,
                        agent=variant_agent,
                        traffic_percentage=variant['percentage']
                    )

            # If status is being set to RUNNING, update user logs for all agents
            if status == ExperimentStatus.RUNNING:
                # Update control agent user logs
                control_agent_obj.user_logs = update_user_tracking(
                    control_agent_obj.user_logs,
                    user_id,
                    full_name,
                    is_publish=True
                )
                control_agent_obj.save()

                # Update variant agents user logs
                for variant in variants:
                    variant_agent = ExperimentService._get_agent(
                        variant['agent_id'], agent_template_id
                    )
                    variant_agent.user_logs = update_user_tracking(
                        variant_agent.user_logs,
                        user_id,
                        full_name,
                        is_publish=True
                    )
                    variant_agent.save()

            elif status == ExperimentStatus.INACTIVE:
                # Update the live agent's user logs
                live_agent = agent_template.live_version
                if live_agent:
                    live_agent.user_logs = update_user_tracking(
                        live_agent.user_logs,
                        user_id,
                        full_name,
                        is_publish=True
                    )
                    live_agent.save()

            # === New logging ===
            try:
                status_string = "started"
                if experiment.status == ExperimentStatus.RUNNING:
                    Backend.info(f"Experiment {experiment.id} is now RUNNING")
                    status_string = "started"
                elif experiment.status == ExperimentStatus.INACTIVE:
                    Backend.info(f"Experiment {experiment.id} has been PAUSED (INACTIVE)")
                    status_string = "paused"
                else:
                    Backend.info(f"Experiment {experiment.id} status changed to {experiment.status}")

                if experiment.status in [ExperimentStatus.RUNNING, ExperimentStatus.INACTIVE]:
                    # Write changelog entry on status change only when paused / started
                    AgentService._log_change(
                        template=agent_template,
                        user_id=user_id,
                        user_name=full_name,
                        event_type=ChangeLogEventType.EXPERIMENT_EVENT,
                        title=f"Experiment '{experiment.name}' {status_string}",
                        body=experiment.description or "",
                        metadata={
                            "experiment_id": experiment.id,
                            "status": experiment.status,
                        },
                    )
            except Exception as log_exc:
                # Ensure experiment updates are not blocked by logging failures
                Backend.warning(f"Failed to write experiment log/changelog: {log_exc}")

        else:
            # Create new experiment
            experiment = Experiment.objects.create(
                agent_template=agent_template,
                name=name,
                description=description or "",
                status=ExperimentStatus.NOT_STARTED,
                control=control_agent_obj
            )
            
            # Create control group
            ExperimentGroup.objects.create(
                experiment=experiment,
                agent=control_agent_obj,
                traffic_percentage=control_agent['percentage']
            )
            
            # Create variant groups
            for variant in variants:
                variant_agent = ExperimentService._get_agent(
                    variant['agent_id'], agent_template_id
                )
                ExperimentGroup.objects.create(
                    experiment=experiment,
                    agent=variant_agent,
                    traffic_percentage=variant['percentage']
                )

            # === New logging for creation ===
            try:
                Backend.info(f"Experiment {experiment.id} created with status {status}")
                traffic_split = "Traffic split: \n"
                traffic_split += f"Control: \n{control_agent_obj.version}: {control_agent['percentage']}%\nVariants: \n"
                for variant in variants:
                    try:
                        variant_agent_obj = ExperimentService._get_agent(
                            variant['agent_id'], agent_template_id
                        )
                        traffic_split += f"{variant_agent_obj.version}: {variant['percentage']}%\n"
                    except Exception:
                        # Logging should not block creation; skip if resolution fails
                        continue
                AgentService._log_change(
                    template=agent_template,
                    user_id=user_id,
                    user_name=full_name,
                    event_type=ChangeLogEventType.EXPERIMENT_EVENT,
                    title=f"Experiment '{experiment.name}' created",
                    body=f"{traffic_split}",
                    metadata={
                        "experiment_id": experiment.id,
                    },
                )
            except Exception as log_exc:
                Backend.warning(f"Failed to write experiment creation log/changelog: {log_exc}")

            # If creating with RUNNING status, update user logs for all agents
            if status == ExperimentStatus.RUNNING:
                # Update control agent user logs
                control_agent_obj.user_logs = update_user_tracking(
                    control_agent_obj.user_logs,
                    user_id,
                    full_name,
                    is_publish=True
                )
                control_agent_obj.save()

                # Update variant agents user logs
                for variant in variants:
                    variant_agent = ExperimentService._get_agent(
                        variant['agent_id'], agent_template_id
                    )
                    variant_agent.user_logs = update_user_tracking(
                        variant_agent.user_logs,
                        user_id,
                        full_name,
                        is_publish=True
                    )
                    variant_agent.save()
                        
        # Return serialized experiment data
        return ExperimentSerializer(experiment).data

    @staticmethod
    @transaction.atomic
    def delete_experiment(org_id: str, experiment_id: str) -> None:
        """
        Delete an experiment and its associated groups.
        
        Args:
            org_id: Organization ID
            experiment_id: Experiment ID to delete
        """
        experiment = Experiment.objects.get(id=experiment_id, agent_template__org_id=org_id)
         
        # Prevent deletion of running experiments
        if experiment.status == ExperimentStatus.RUNNING:
            raise ValueError("Cannot delete a running experiment")
            
        # Delete the experiment and its groups (cascade)
        experiment.delete()
