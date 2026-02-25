"""Django models package for the `agents` app.

This package splits the legacy monolithic models.py into cohesive modules.
All public symbols are re-exported here to preserve the import surface:

    from agents.models import Agent, AgentTemplate, ...

Migrations that referenced callables like `agents.models.get_agent_id` continue
to work because those names are re-exported at this package level.
"""

# Re-export enums and types that were previously imported at module scope in models.py
from agents.types import (
    ResponseLength,
    RAGConfig,
    AgentType,
    BeginConversationType,
    VoiceLLMOptions,
    VoiceProvider,
    Language,
    PhoneNumberProvider,
    AgentPolicyType,
    SystemPromptStatus,
    TranscriptionConfig,
    TranscriptionService,
    ExperimentStatus,
    UserLogs,
    TestResultStatus,
    TestSuiteRunStatus,
    PolicyDiff,
    MarkdownImportItem,
    AgentApproval,
    AgentApprovals,
    ApprovalStatus,
    ChangeLogEventType,
    ContradictionStatus,
)

# Models
from .agent import Agent, AgentInitializationManager
from .policy import AgentPolicy
from .actions import AgentAction
from .templates import AgentTemplate, AgentTemplateChangeLog
from .voice import VoiceConfig, MobileNumbers
from .chat import ChatConfig
from .testing import TestCase, TestCaseAssignment, TestCaseTemplate, TestSuiteRun, TestResult
from .experiments import Experiment, ExperimentGroup
from .relationships import AgentTransferableToRelationship
from .shared_code import (
    SharedCodeTemplate,
    SharedCodeVersion,
    SharedCodeVersionManager,
    SharedCodeKind,
    PublishStatus,
    AgentSharedCodeAttachment,
)
from .shared_policies import (
    SharedPolicyTemplate,
    SharedPolicyVersion,
    AgentSharedPolicyAttachment,
)
from .build_logs import SystemPromptBuildLog

# Helper callables used in migrations (keep dotted-path compatibility)
from .helpers import (
    get_default_mobile_number_id,
    get_agent_id,
    get_test_suite_run_id,
    get_change_log_id,
    get_agent_template_id,
    get_agent_transferable_to_relationship_id,
    get_experiment_id,
    get_utc_now,
    get_default_scenarios,
    get_default_supporting_docs,
    get_default_rules,
    get_default_brand,
    get_default_overrides,
    default_transcription_config,
    get_system_prompt_build_log_id,
    # Deprecated - kept for migration compatibility
    get_default_general_information,
    get_default_general,
    get_default_messaging,
)

# Re-export a few defaults that older migrations referenced via agents.models
from agents.defaults import get_default_rag_config

__all__ = [
    # Enums/Types
    'ResponseLength', 'RAGConfig', 'AgentType', 'BeginConversationType',
    'VoiceLLMOptions', 'VoiceProvider', 'Language', 'PhoneNumberProvider',
    'AgentPolicyType', 'SystemPromptStatus', 'TranscriptionConfig', 'TranscriptionService',
    'ExperimentStatus', 'UserLogs', 'TestResultStatus', 'TestSuiteRunStatus', 'PolicyDiff',
    'MarkdownImportItem', 'AgentApproval', 'AgentApprovals', 'ApprovalStatus',
    'ChangeLogEventType', 'ContradictionStatus',
    # Models
    'Agent', 'AgentInitializationManager', 'AgentPolicy', 'AgentAction', 'AgentTemplate',
    'AgentTemplateChangeLog', 'VoiceConfig', 'MobileNumbers', 'ChatConfig', 'TestCase',
    'TestCaseAssignment', 'TestCaseTemplate', 'TestSuiteRun', 'TestResult', 'Experiment', 'ExperimentGroup',
    'AgentTransferableToRelationship',
    'SharedCodeTemplate', 'SharedCodeVersion', 'SharedCodeVersionManager',
    'SharedCodeKind', 'PublishStatus', 'AgentSharedCodeAttachment',
    'SharedPolicyTemplate', 'SharedPolicyVersion', 'AgentSharedPolicyAttachment',
    'SystemPromptBuildLog',
    # Helpers
    'get_default_mobile_number_id', 'get_agent_id', 'get_test_suite_run_id', 'get_change_log_id',
    'get_agent_template_id', 'get_agent_transferable_to_relationship_id', 'get_experiment_id',
    'get_utc_now', 'get_default_scenarios', 'get_default_supporting_docs', 'get_default_rules',
    'get_default_brand', 'get_default_overrides', 'default_transcription_config',
    # Deprecated helpers - kept for migration compatibility
    'get_default_general_information', 'get_default_general', 'get_default_messaging',
    # Default re-exports for migration compatibility
    'get_default_rag_config', 'get_system_prompt_build_log_id',
]
