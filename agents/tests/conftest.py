"""
Shared pytest fixtures for agents test suite.

Uses polyfactory for generating Pydantic model instances.
See: https://polyfactory.litestar.dev/

This module provides reusable fixtures for:
- VoiceAgentConfig (and related configs)
- ElasticClient mocks
- LiveKit JobContext mocks
- GigaSupportClient mocks
- Auth response mocks
- Sample data factories
"""

import asyncio
from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from blockbuster import BlockBuster, blockbuster_ctx
from polyfactory import Use
from polyfactory.factories.pydantic_factory import ModelFactory
from shared.enums import Models
from shared.schemas.model_config import ModelConfig

from agents.base.types import (
    AgentType,
    BackgroundSound,
    BackgroundSoundConfig,
    CloseConfig,
    CSATConfig,
    CustomTransferCode,
    DTMFConfig,
    DWRConfig,
    DWRSmsConfig,
    Gender,
    HumanTransferConfig,
    Identity,
    IdentityConfig,
    InactivityConfig,
    RepeatSessionConfig,
    RoutingStrategy,
    TransferReason,
    VoiceProvider,
    VoiceSettings,
    WelcomeMessage,
    WelcomeMessageConfig,
)
from voice.metrics.types import CallStatus
from voice.pipeline.voice_config import (
    Language,
    TranscriptionConfig,
    TranscriptionService,
    VoiceAgentConfig,
)
from voice.recording.config import RecordingConfig

# =============================================================================
# Polyfactory Model Factories
# =============================================================================

class RecordingConfigFactory(ModelFactory[RecordingConfig]):
    """Factory for RecordingConfig."""
    __random_seed__ = 42

    record_audio = True
    save_chat_history = True
    redact_pii = False


class WelcomeMessageConfigFactory(ModelFactory[WelcomeMessageConfig]):
    """Factory for WelcomeMessageConfig."""
    __random_seed__ = 42

    welcome_messages = Use(lambda: [WelcomeMessage(text="Hello, how can I help you?")])


class TransferReasonFactory(ModelFactory[TransferReason]):
    """Factory for TransferReason."""
    __random_seed__ = 42

    name = "default_reason"
    description = "Default transfer reason"
    phone_number = "+14155551234"
    ivr_input = ""


class CustomTransferCodeFactory(ModelFactory[CustomTransferCode]):
    """Factory for CustomTransferCode."""
    __random_seed__ = 42

    enabled = False
    code = ""


class HumanTransferConfigFactory(ModelFactory[HumanTransferConfig]):
    """Factory for HumanTransferConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = False
    instructions = ""
    transfer_reasons = Use(list)
    enable_ivr_input = False
    transfer_summary_instructions = ""
    custom_transfer_code = Use(CustomTransferCodeFactory.build)


class CloseConfigFactory(ModelFactory[CloseConfig]):
    """Factory for CloseConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = True
    instructions = "End the conversation politely."


class DTMFConfigFactory(ModelFactory[DTMFConfig]):
    """Factory for DTMFConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = False


class BackgroundSoundConfigFactory(ModelFactory[BackgroundSoundConfig]):
    """Factory for BackgroundSoundConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    sound = BackgroundSound.NONE


class InactivityConfigFactory(ModelFactory[InactivityConfig]):
    """Factory for InactivityConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = False  # Set to False so we don't need steps
    steps = Use(list)
    close_at_end = False
    min_timeout = 15  # Must be > 0 and <= max_timeout
    max_timeout = 120  # Must be > 0 and >= min_timeout


class TranscriptionConfigFactory(ModelFactory[TranscriptionConfig]):
    """Factory for TranscriptionConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    service = TranscriptionService.DEEPGRAM


class RepeatSessionConfigFactory(ModelFactory[RepeatSessionConfig]):
    """Factory for RepeatSessionConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True


class VoiceSettingsFactory(ModelFactory[VoiceSettings]):
    """Factory for VoiceSettings with constrained voice_speed."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    voice_id = "test_voice_id"
    voice_provider = VoiceProvider.ELEVENLABS
    voice_speed = 1.0  # Must be between 0.0 and 2.0


class CSATConfigFactory(ModelFactory[CSATConfig]):
    """Factory for CSATConfig with valid scale ordering."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = False
    scale_min = 1  # Must be <= scale_max
    scale_max = 5
    feedback_enabled = False
    feedback_threshold = 3


class DWRSmsConfigFactory(ModelFactory[DWRSmsConfig]):
    """Factory for DWRSmsConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = False
    phone_number = None
    reply_window_hours = 24
    template = ""
    traffic_percentage = 0.0


class DWRConfigFactory(ModelFactory[DWRConfig]):
    """Factory for DWRConfig."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    enabled = False
    traffic_percentage = 0.0
    sms = Use(DWRSmsConfigFactory.build)
    csat = Use(CSATConfigFactory.build)


class IdentityFactory(ModelFactory[Identity]):
    """Factory for Identity."""
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    agent_name = "Test Agent Identity"
    voice_settings = Use(VoiceSettingsFactory.build)
    gender = Gender.FEMALE
    timezone = "America/Los_Angeles"


class IdentityConfigFactory(ModelFactory[IdentityConfig]):
    """Factory for IdentityConfig.

    Uses RANDOM strategy by default since it's the only strategy with validators.
    Ensures probabilities sum to 1.0.
    """
    __random_seed__ = 42
    __set_as_default_factory_for_type__ = True

    strategy = RoutingStrategy.RANDOM
    # Single identity with 100% probability (simplest valid config)
    identities = Use(lambda: [IdentityFactory.build()])
    probabilities = Use(lambda: {0: 1.0})


class VoiceAgentConfigFactory(ModelFactory[VoiceAgentConfig]):
    """Factory for VoiceAgentConfig.

    Usage:
        # Basic usage
        config = VoiceAgentConfigFactory.build()

        # With overrides
        config = VoiceAgentConfigFactory.build(org_id="custom_org", language=Language.ES)

        # Build multiple
        configs = VoiceAgentConfigFactory.batch(5)
    """
    __random_seed__ = 42

    # BaseAgentConfig fields
    name = "Test Agent"
    system_prompt = "You are a helpful test agent for unit tests."
    description = "A test agent"
    id = "agent_test_123"
    version = 1.0
    llm_model = Use(lambda: ModelConfig(model=Models.GPT_4O, reasoning_effort=None))
    agent_type = AgentType.VOICE
    org_id = "org_test_123"
    agent_template_id = "template_test_456"
    preprocessing_code = None
    postprocessing_code = None
    variable_store_schema = None
    initialization_schema = None
    initialization_code = None
    is_public = False
    experiment_id = None

    # Use sub-factories for nested models
    recording_config = Use(RecordingConfigFactory.build)
    welcome_message_config = Use(WelcomeMessageConfigFactory.build)
    repeat_session_config = Use(RepeatSessionConfigFactory.build)
    human_transfer_config = Use(HumanTransferConfigFactory.build)
    close_ticket_config = Use(CloseConfigFactory.build)
    dtmf_config = Use(DTMFConfigFactory.build)
    background_sound_config = Use(BackgroundSoundConfigFactory.build)
    inactivity_config = Use(InactivityConfigFactory.build)
    transcription_config = Use(TranscriptionConfigFactory.build)

    # VoiceAgentConfig specific fields
    language = Language.EN_US
    voice_provider = VoiceProvider.ELEVENLABS
    voice_id = "test_voice_id_xlZUmEAVvodwMwBwnSV6"

    # Ignore complex fields that aren't needed for most tests
    actions = Use(list)
    client_side_tools = Use(list)
    executable_code_blocks = Use(list)
    custom_fields = Use(list)
    prev_transfers = Use(list)
    transferable_to_agents = Use(list)
    all_possible_transferable_agents = Use(list)
    boosted_words = Use(list)


# =============================================================================
# Blocking Call Detection
# =============================================================================

@pytest.fixture(autouse=True)
def detect_blocking_calls() -> Iterator[BlockBuster]:
    """Detect blocking I/O calls inside the async event loop.

    Uses blockbuster to monkey-patch common blocking functions (socket, time.sleep,
    file I/O, etc.) and raise BlockingError if they're called from an async context.
    This prevents sync calls from silently blocking the event loop in production.
    """
    with blockbuster_ctx() as bb:
        bb.functions["os.stat"].deactivate()
        bb.functions["os.access"].deactivate()
        bb.functions["os.read"].deactivate()
        yield bb


# =============================================================================
# Pytest Fixtures - Voice Agent Config
# =============================================================================

@pytest.fixture
def mock_voice_config() -> VoiceAgentConfig:
    """Complete VoiceAgentConfig instance for testing.

    Uses polyfactory to generate a valid config with sensible defaults.
    """
    return VoiceAgentConfigFactory.build()


@pytest.fixture
def mock_voice_config_factory():
    """Factory fixture for creating VoiceAgentConfig with custom overrides.

    Usage:
        def test_something(mock_voice_config_factory):
            config = mock_voice_config_factory(org_id="custom_org", language=Language.ES)
    """
    return VoiceAgentConfigFactory.build


# =============================================================================
# Pytest Fixtures - Elasticsearch
# =============================================================================

@pytest.fixture
def mock_elastic_client():
    """Mock ElasticClient with common async methods.

    Pre-configured methods:
    - create_doc: Returns concrete index name
    - update_doc: Returns None
    - get_doc: Returns sample doc
    - get_doc_index: Returns concrete index name
    - doc_exists: Returns True
    - search_docs_by_field: Returns list of docs
    """
    mock = MagicMock()
    mock.create_doc = AsyncMock(return_value="calls_org_test_123_2024_01")
    mock.update_doc = AsyncMock(return_value=None)
    mock.get_doc = AsyncMock(return_value={
        "call_id": "test-call-123",
        "created_at": 1234567890000,
        "status": CallStatus.STARTED.value,
        "from_number": "+15551234567",
        "to_number": "+15559876543",
        "is_outbound": True,
        "call_medium": "phone",
        "agent_id": "agent_test_123",
        "messages": [],
    })
    mock.get_doc_index = AsyncMock(return_value="calls_org_test_123_2024_01")
    mock.doc_exists = AsyncMock(return_value=True)
    mock.search_docs_by_field = AsyncMock(return_value=[])
    return mock


@pytest.fixture
def mock_elastic_client_doc_not_found(mock_elastic_client):
    """ElasticClient mock where doc doesn't exist."""
    mock_elastic_client.get_doc_index.side_effect = ValueError("Document not found")
    mock_elastic_client.doc_exists.return_value = False
    mock_elastic_client.get_doc.side_effect = Exception("Document not found")
    return mock_elastic_client


# =============================================================================
# Pytest Fixtures - LiveKit
# =============================================================================

@pytest.fixture
def mock_job_context():
    """Mock LiveKit JobContext."""
    from livekit.agents import JobContext

    ctx = MagicMock(spec=JobContext)
    ctx.room = MagicMock()
    ctx.room.name = "test-call-123"
    ctx.room.sid = "room_sid_abc123"
    return ctx


@pytest.fixture
def mock_job_context_factory():
    """Factory to create JobContext with custom room name.

    Usage:
        def test_something(mock_job_context_factory):
            ctx = mock_job_context_factory(room_name="outbound-1234567890")
    """
    from livekit.agents import JobContext

    def _factory(room_name: str = "test-call-123") -> MagicMock:
        ctx = MagicMock(spec=JobContext)
        ctx.room = MagicMock()
        ctx.room.name = room_name
        ctx.room.sid = f"room_sid_{room_name}"
        return ctx
    return _factory


@pytest.fixture
def mock_livekit_api():
    """Mock LiveKit API for agent dispatch."""
    with patch('livekit.api.LiveKitAPI') as mock:
        livekit_instance = MagicMock()
        livekit_instance.agent_dispatch.create_dispatch = AsyncMock()
        mock.return_value = livekit_instance
        yield livekit_instance


# =============================================================================
# Pytest Fixtures - Auth
# =============================================================================

@pytest.fixture
def mock_auth_response():
    """Mock successful auth response."""
    response = MagicMock()
    response.authenticated = True
    response.org_id = "org_test_123"
    response.error_message = None
    return response


@pytest.fixture
def mock_auth_response_unauthorized():
    """Mock failed auth response."""
    response = MagicMock()
    response.authenticated = False
    response.org_id = None
    response.error_message = "Invalid API key"
    return response


@pytest.fixture
def mock_validate_authorization(mock_auth_response):
    """Patch validate_authorization to return success."""
    with patch('api.auth.validate_authorization') as mock:
        future = asyncio.Future()
        future.set_result(mock_auth_response)
        mock.return_value = future
        yield mock


# =============================================================================
# Pytest Fixtures - GigaSupport Client
# =============================================================================

@pytest.fixture
def mock_agent_details() -> dict[str, Any]:
    """Sample agent details returned by GigaSupportClient."""
    return {
        "id": "agent_test_123",
        "name": "Test Agent",
        "template_id": "template_test_456",
        "org_id": "org_test_123",
        "initialization_schema": None,
        "voice_config": {
            "id": "voice_config_123",
            "voice_id": "test_voice_id",
            "voice_provider": "elevenlabs",
        },
    }


@pytest.fixture
def mock_giga_support_client(mock_agent_details):
    """Mock GigaSupportClient.get_agent_details."""
    with patch('clients.giga_support_client.GigaSupportClient.get_agent_details') as mock:
        future = asyncio.Future()
        future.set_result(mock_agent_details)
        mock.return_value = future
        yield mock


# =============================================================================
# Pytest Fixtures - Redis
# =============================================================================

@pytest.fixture
def mock_redis_client():
    """Mock RedisClient for testing."""
    with patch('clients.redis_client.RedisClient') as mock_class:
        mock_instance = MagicMock()
        mock_instance.set_idempotency_key = AsyncMock(return_value=True)
        mock_instance.store_call_initialization_values = AsyncMock()
        mock_instance.get_call_initialization_values = AsyncMock(return_value=None)
        mock_class.return_value = mock_instance
        yield mock_instance


# =============================================================================
# Pytest Fixtures - S3
# =============================================================================

@pytest.fixture
def mock_s3_client():
    """Mock S3Client for testing."""
    with patch('utils.s3_utils.S3Client') as mock_class:
        mock_instance = MagicMock()
        mock_instance.get_presigned_url = MagicMock(return_value="https://s3.example.com/recording.mp3")
        mock_instance.upload_file = AsyncMock(return_value="s3://bucket/key")
        mock_instance.head_object = MagicMock(return_value={"ContentLength": 1024})
        mock_class.return_value = mock_instance
        yield mock_instance


# =============================================================================
# Pytest Fixtures - CallMetricsManager
# =============================================================================

@pytest.fixture
def clear_call_indices():
    """Clear CallMetricsManager._call_indices before and after test."""
    from voice.metrics.call_metrics_manager import CallMetricsManager
    CallMetricsManager._call_indices.clear()
    yield
    CallMetricsManager._call_indices.clear()


@pytest.fixture
def mock_call_metrics_elastic(mock_elastic_client):
    """Patch CallMetricsManager's elastic_client."""
    from voice.metrics.call_metrics_manager import CallMetricsManager
    with patch.object(CallMetricsManager, 'elastic_client', mock_elastic_client):
        yield mock_elastic_client


# =============================================================================
# Pytest Fixtures - FastAPI Test Client
# =============================================================================

@pytest.fixture
def test_client():
    """FastAPI TestClient for integration tests.

    Note: Import here to avoid circular imports at module load time.
    """
    from fastapi.testclient import TestClient

    from main import app
    return TestClient(app)


# =============================================================================
# Pytest Fixtures - Async Event Loop
# =============================================================================

@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# =============================================================================
# Pytest Fixtures - Sample Data
# =============================================================================

@pytest.fixture
def sample_call_doc_factory():
    """Factory to create sample ES call documents.

    Usage:
        def test_something(sample_call_doc_factory):
            doc = sample_call_doc_factory(call_id="custom-123", status="completed")
    """
    def _factory(**overrides) -> dict[str, Any]:
        base = {
            "call_id": "test-call-123",
            "created_at": 1234567890000,
            "finished_at": None,
            "from_number": "+15551234567",
            "to_number": "+15559876543",
            "call_medium": "phone",
            "status": CallStatus.STARTED.value,
            "agent_id": "agent_test_123",
            "agent_name": "Test Agent",
            "agent_version": 1.0,
            "agent_template_id": "template_test_456",
            "agent_config": {"model": "gpt-4o"},
            "initialization_values": {},
            "sentiment_score": 0.0,
            "messages": [],
            "recording_url": "",
            "experiment_id": None,
            "is_outbound": False,
            "external_conversation_id": None,
            "language": "en-US",
            "environment": "development",
            "parent_call_id": None,
        }
        return {**base, **overrides}
    return _factory


@pytest.fixture
def sample_outbound_call_request() -> dict[str, Any]:
    """Sample request body for /voice/make-call endpoint."""
    return {
        "agent_id": "agent_test_123",
        "to_number": "+15551234567",
        "from_number": "+15559876543",
        "initialization_values": {"customer_id": "cust_789"},
        "parent_call_id": None,
    }


# =============================================================================
# Pytest Fixtures - VoicePipeline
# =============================================================================

@pytest.fixture
def mock_participant():
    """Mock LiveKit participant."""
    from livekit import rtc

    participant = MagicMock(spec=rtc.Participant)
    participant.identity = "user-test-123"
    participant.track_publications = {}
    return participant


@pytest.fixture
def mock_bootstrap_tool_logs():
    """Sample bootstrap tool logs (e.g., call-start SMS)."""
    from agents.base.types import LogLine, ToolLogs

    return [
        ToolLogs(
            name="send_sms",
            duration_ms=150,
            logs=[LogLine(level="INFO", msg="Call start SMS sent")],
            timestamp=1234567890,
            success=True,
            output="Successfully sent SMS",
            tool_type="system",
        )
    ]


@pytest.fixture
def mock_voice_pipeline(mock_job_context, mock_voice_config):
    """Mock VoicePipeline with all dependencies mocked.

    Returns a MagicMock that behaves like VoicePipeline with:
    - All necessary attributes set up
    - Methods mocked with AsyncMock/MagicMock
    - Real initialize_context() and run() logic from VoicePipeline
    """
    from voice.pipeline.voice_agent import VoicePipeline

    # Create a MagicMock but preserve the actual methods we want to test
    pipeline = MagicMock(spec=VoicePipeline)

    # Set attributes
    pipeline.ctx = mock_job_context
    pipeline.config = mock_voice_config
    pipeline.current_participant = None
    pipeline._context_initialized = False
    pipeline._bootstrap_tool_logs = []
    pipeline.tool_ctx = MagicMock()
    pipeline.tool_ctx._tool_logs = []

    # Mock methods we don't want to run
    pipeline._update_active_config_context = AsyncMock()
    pipeline._set_up_background_sound = AsyncMock()
    pipeline._set_up_recording = AsyncMock()
    pipeline._setup_event_handlers = MagicMock()
    pipeline._setup_tts = AsyncMock()
    pipeline._setup_stt = AsyncMock()
    pipeline._setup_llm = AsyncMock()
    pipeline._run_conversation = AsyncMock()
    pipeline.get_starting_message = AsyncMock(return_value=None)

    # Mock _emit_data_to_client with guard for no participant
    def _emit_data_to_client(data, topic):
        # Skip if no participant yet (e.g., during pre-initialization for outbound calls)
        if not pipeline.current_participant:
            return
        # Otherwise would emit to LiveKit

    pipeline._emit_data_to_client = MagicMock(side_effect=_emit_data_to_client)

    # Bind the real initialize_context method
    async def initialize_context():
        """Pre-initialize agent context. Safe to call multiple times."""
        if pipeline._context_initialized:
            return
        await pipeline._update_active_config_context()
        pipeline._context_initialized = True

    pipeline.initialize_context = initialize_context

    # Bind a simplified run method for testing
    async def run():
        """Simplified run() for testing initialization logic."""
        import json

        # Initialize the variable store (skip if pre-initialized for outbound calls)
        if not pipeline._context_initialized:
            await pipeline._update_active_config_context()
            pipeline._context_initialized = True

        # Emit bootstrap tool logs to client after participant is available
        if pipeline._bootstrap_tool_logs:
            for _log in pipeline._bootstrap_tool_logs:
                pipeline._emit_data_to_client(data=json.dumps(_log.model_dump(mode="json")), topic="tool_logs")
            pipeline._bootstrap_tool_logs = []

        # Mock setup methods
        await pipeline._setup_tts()
        await pipeline._setup_stt()
        await pipeline._setup_llm()
        await pipeline._run_conversation()

    pipeline.run = run

    return pipeline


@pytest.fixture
def mock_voice_pipeline_factory(mock_job_context_factory, mock_voice_config_factory):
    """Factory to create VoicePipeline with custom config/ctx.

    Usage:
        def test_something(mock_voice_pipeline_factory):
            pipeline = mock_voice_pipeline_factory(
                room_name="outbound-123",
                bootstrap_tool_logs=[...]
            )
    """
    def _factory(room_name: str = "test-call-123", bootstrap_tool_logs=None, **config_overrides):
        from voice.pipeline.voice_agent import VoicePipeline

        ctx = mock_job_context_factory(room_name=room_name)
        config = mock_voice_config_factory(**config_overrides) if config_overrides else mock_voice_config_factory()

        # Create a MagicMock but preserve the actual methods we want to test
        pipeline = MagicMock(spec=VoicePipeline)

        # Set attributes
        pipeline.ctx = ctx
        pipeline.config = config
        pipeline.current_participant = None
        pipeline._context_initialized = False
        pipeline._bootstrap_tool_logs = bootstrap_tool_logs or []
        pipeline.tool_ctx = MagicMock()
        pipeline.tool_ctx._tool_logs = []

        # Mock methods we don't want to run
        pipeline._update_active_config_context = AsyncMock()
        pipeline._set_up_background_sound = AsyncMock()
        pipeline._set_up_recording = AsyncMock()
        pipeline._setup_event_handlers = MagicMock()
        pipeline._setup_tts = AsyncMock()
        pipeline._setup_stt = AsyncMock()
        pipeline._setup_llm = AsyncMock()
        pipeline._run_conversation = AsyncMock()
        pipeline.get_starting_message = AsyncMock(return_value=None)

        # Mock _emit_data_to_client with guard for no participant
        def _emit_data_to_client(data, topic):
            # Skip if no participant yet (e.g., during pre-initialization for outbound calls)
            if not pipeline.current_participant:
                return
            # Otherwise would emit to LiveKit

        pipeline._emit_data_to_client = MagicMock(side_effect=_emit_data_to_client)

        # Bind the real initialize_context method
        async def initialize_context():
            """Pre-initialize agent context. Safe to call multiple times."""
            if pipeline._context_initialized:
                return
            await pipeline._update_active_config_context()
            pipeline._context_initialized = True

        pipeline.initialize_context = initialize_context

        # Bind a simplified run method for testing
        async def run():
            """Simplified run() for testing initialization logic."""
            import json

            # Initialize the variable store (skip if pre-initialized for outbound calls)
            if not pipeline._context_initialized:
                await pipeline._update_active_config_context()
                pipeline._context_initialized = True

            # Emit bootstrap tool logs to client after participant is available
            if pipeline._bootstrap_tool_logs:
                for _log in pipeline._bootstrap_tool_logs:
                    pipeline._emit_data_to_client(data=json.dumps(_log.model_dump(mode="json")), topic="tool_logs")
                pipeline._bootstrap_tool_logs = []

            # Mock setup methods
            await pipeline._setup_tts()
            await pipeline._setup_stt()
            await pipeline._setup_llm()
            await pipeline._run_conversation()

        pipeline.run = run

        return pipeline

    return _factory


# =============================================================================
# Pytest Fixtures - LLM Response Mock
# =============================================================================

@pytest.fixture
def mock_llm_response():
    """Standard mock LLM response for testing."""
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message = MagicMock()
    response.choices[0].message.content = '{"result": "test", "confidence": 0.95}'
    response.choices[0].message.tool_calls = None
    return response
