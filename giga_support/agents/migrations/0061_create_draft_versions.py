from django.db import migrations, transaction
import logging

logger = logging.getLogger(__name__)

def create_draft_versions(apps, schema_editor):
    """
    Create draft versions (0.0) for each agent template by copying from the latest version.
    """
    # Get the historical models
    AgentTemplate = apps.get_model('agents', 'AgentTemplate')
    Agent = apps.get_model('agents', 'Agent')
    AgentAction = apps.get_model('agents', 'AgentAction')
    AgentPolicy = apps.get_model('agents', 'AgentPolicy')
    VoiceConfig = apps.get_model('agents', 'VoiceConfig')
    AgentTransferableToRelationship = apps.get_model('agents', 'AgentTransferableToRelationship')

    #CONTEXT: you cant directly use python functions within migrations, so we need to rewrite it
    
    # Loop through each template
    for template in AgentTemplate.objects.all():
        try:
            with transaction.atomic():
                # Check if a draft version already exists
                draft_exists = Agent.objects.filter(agent_template=template, version=0.0).exists()
                
                if draft_exists:
                    logger.info(f"Draft version already exists for template {template.id} ({template.name}), skipping")
                    continue
                
                # Find the latest version
                latest_agent = Agent.objects.filter(agent_template=template).order_by('-version').first()
                
                if not latest_agent:
                    logger.warning(f"No versions found for template {template.id} ({template.name}), skipping")
                    continue
                
                logger.info(f"Creating draft version for template {template.id} ({template.name}) based on version {latest_agent.version}")
                
                # Create new agent with copied data but as a draft version (0.0)
                new_agent = Agent.objects.create(
                    agent_template=latest_agent.agent_template,
                    version=0.0,  # This is the draft version
                    system_prompt=latest_agent.system_prompt,
                    human_transfer_config=latest_agent.human_transfer_config,
                    output_schema=latest_agent.output_schema,
                    llm_reasoning_schema=latest_agent.llm_reasoning_schema,
                    initialization_code=latest_agent.initialization_code,
                    preprocessing_code=latest_agent.preprocessing_code,
                    postprocessing_code=latest_agent.postprocessing_code,
                    rag_config=latest_agent.rag_config,
                    variable_store_schema=latest_agent.variable_store_schema,
                    initialization_schema=latest_agent.initialization_schema,
                    response_length=latest_agent.response_length,
                    welcome_messages=latest_agent.welcome_messages,
                    guardrails=latest_agent.guardrails,
                    metadata=latest_agent.metadata,
                    mermaid_diagram=latest_agent.mermaid_diagram,
                    identity_config=latest_agent.identity_config,
                    llm_model=latest_agent.llm_model,
                    min_delay_after_user=latest_agent.min_delay_after_user,
                    min_delay_after_agent=latest_agent.min_delay_after_agent,
                    inactivity_config=latest_agent.inactivity_config,
                    initial_speaker=latest_agent.initial_speaker,
                    executable_code_blocks=latest_agent.executable_code_blocks,
                    is_public=latest_agent.is_public,
                    close_ticket_config=latest_agent.close_ticket_config,
                    generated_system_prompt=latest_agent.generated_system_prompt,
                    custom_fields=latest_agent.custom_fields
                )

                # Copy the policy data if it exists
                try:
                    policy = AgentPolicy.objects.get(id=latest_agent.id)
                    # Create a new policy for the draft agent
                    new_policy = AgentPolicy.objects.create(
                        id=new_agent.id,
                        system_prompt_status=policy.system_prompt_status,
                        scenarios=policy.scenarios,
                        rules=policy.rules,
                        transfers=policy.transfers,
                        messaging=policy.messaging
                    )
                    # We can't directly set OneToOneField in migrations since we're using historical models
                    # Instead, we'll update the agent's policy_id field
                    new_agent.policies_id = new_policy.id
                    new_agent.save(update_fields=['policies_id'])
                except (AgentPolicy.DoesNotExist, Exception) as e:
                    logger.warning(f"Could not copy policy for agent {latest_agent.id}: {str(e)}")

                # Copy voice config if it exists
                try:
                    voice_config = VoiceConfig.objects.filter(agent_id=latest_agent.id).first()
                    if voice_config:
                        # Create a new voice config for the draft agent
                        new_voice_config = VoiceConfig.objects.create(
                            agent=new_agent,
                            language=voice_config.language,
                            min_silence_duration=voice_config.min_silence_duration,
                            min_speech_duration_seconds=voice_config.min_speech_duration_seconds,
                            sensitivity_threshold=voice_config.sensitivity_threshold,
                            should_transfer_using_sip_refer=voice_config.should_transfer_using_sip_refer,
                            allow_keypad_input_tool=voice_config.allow_keypad_input_tool,
                            allow_send_sms_tool=voice_config.allow_send_sms_tool,
                            warm_transfer_config=voice_config.warm_transfer_config,
                            dtmf_config=voice_config.dtmf_config,
                            background_sound_config=voice_config.background_sound_config,
                            transcription_config=voice_config.transcription_config
                        )
                        new_agent.voice_config_id = new_voice_config.id
                        new_agent.save(update_fields=['voice_config_id'])
                except Exception as e:
                    logger.warning(f"Could not copy voice config for agent {latest_agent.id}: {str(e)}")

                # Copy actions
                try:
                    for agent_action in AgentAction.objects.filter(agent_id=latest_agent.id):
                        AgentAction.objects.create(
                            agent=new_agent,
                            action=agent_action.action,
                            is_available_to_llm=agent_action.is_available_to_llm
                        )
                except Exception as e:
                    logger.warning(f"Could not copy actions for agent {latest_agent.id}: {str(e)}")
                
                # Copy transferable to agents
                try:
                    for transferable_to in AgentTransferableToRelationship.objects.filter(from_agent_id=latest_agent.id):
                        AgentTransferableToRelationship.objects.create(
                            from_agent=new_agent,
                            to_agent=transferable_to.to_agent,
                            transfer_instructions=transferable_to.transfer_instructions
                        )
                except Exception as e:
                    logger.warning(f"Could not copy transferable relationships for agent {latest_agent.id}: {str(e)}")

                # Copy reasoning actions - this is a ManyToMany relationship
                try:
                    # Get the through model
                    through_model = apps.get_model('agents', 'agent_reasoning_actions')
                    # Find all reasoning action relationships
                    reasoning_rels = through_model.objects.filter(from_agent_id=latest_agent.id)
                    
                    # Create new relationships for the draft version
                    for rel in reasoning_rels:
                        through_model.objects.create(
                            from_agent_id=new_agent.id,
                            to_agent_id=rel.to_agent_id
                        )
                except Exception as e:
                    logger.warning(f"Could not copy reasoning actions for agent {latest_agent.id}: {str(e)}")
                
                logger.info(f"Successfully created draft version for template {template.id}")
        except Exception as e:
            # Log the error but continue with other templates
            logger.error(f"Error creating draft version for template {template.id}: {str(e)}")
            continue

class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0060_agenttemplate_boosted_words'),  # This is now the latest migration
    ]

    operations = [
        migrations.RunPython(create_draft_versions, reverse_code=migrations.RunPython.noop),
    ] 