# agents 

## Project Structure

- `agents/`: Core agent implementations and specialized AI assistants.
  - `agents/base/`: Base classes and common functionality for all agent types.
  - `agents/chat/`: Chat-based conversational agents and handlers.
  - `agents/reasoning/`: Advanced reasoning and decision-making agents.
  - `agents/voice/`: Voice-specific agent implementations and handlers.
  - `agents/guardrail_agent/`: Safety and content moderation agents.
  - `agents/image_agent/`, `agents/image_aggregator/`: Image processing and analysis agents.

- `api/`: HTTP API endpoints and request handlers.
  - `api/chat_endpoints.py`: REST endpoints for chat functionality.
  - `api/voice_endpoints.py`: REST endpoints for voice interactions.
  - `api/webhook_endpoints.py`: Webhook handlers for external integrations.
  - `api/auth.py`: Authentication and authorization logic.
  - `api/external/`: External service integrations and third-party API wrappers.

- `voice/`: Real-time voice processing pipeline and infrastructure.
  - `voice/pipeline/`: Core voice processing components including STT, TTS, and LLM integration.
  - `voice/handlers/`: Event handlers for voice interactions.
  - `voice/recording/`: Audio recording and storage utilities.
  - `voice/metrics/`: Voice-specific monitoring and performance metrics.

- `communication_manager/`: Multi-channel communication handling system.
  - `communication_manager/webhooks/`: Webhook-based communication handlers.
  - `communication_manager/websocket/`: Real-time WebSocket communication.
  - `communication_manager/local/`: Local development communication utilities.

- `tools/`: Tool management system for extending agent capabilities.
  - Tool registration, execution, and lifecycle management for various agent functionalities.

- `rag/`: Retrieval Augmented Generation system for knowledge-enhanced responses.
  - `rag/index/`: Document indexing and search infrastructure.
  - `rag/ingestion/`: Data ingestion pipelines for knowledge base updates.
  - `rag/retrieval/`: Query processing and document retrieval logic.

- `clients/`: Service clients and connection managers.
  - Connection pooling, service discovery, and external service communication.

- `code_executor/`: Secure code execution environment.
  - Sandboxed code execution, validation, and result handling for agent-generated code.

- `metrics/`: Monitoring, analytics, and observability infrastructure.
  - Performance tracking, usage analytics, and system health monitoring.

- `models/`: Data models, type definitions, and schema validation.
  - Pydantic models, API schemas, and data structure definitions.

- `utils/`: Shared utilities and helper functions.
  - Common functionality used across different components and services.

- `store/`: Data storage utilities and database abstractions.
  - Database connections, data persistence, and storage management utilities.

- `tests/`: Comprehensive test suites for all components.
  - Unit tests, integration tests, and test utilities for ensuring system reliability.

- `plugins/`: Plugin system for extending core functionality.
  - Modular extensions and third-party integrations.

- `scripts/`: Utility scripts for development, deployment, and maintenance.
  - Automation scripts, data migration tools, and administrative utilities.

- `litmus/`: Testing and validation framework.
  - Automated testing infrastructure and validation pipelines for agent behavior.

**Key Configuration Files:**
- `main.py`: Application entry point and service initialization.
- `requirements.txt`: Python dependencies and package specifications.
- `Dockerfile`: Container configuration for deployment.
- `constants.py`: Application-wide constants and configuration values.
- `logger.py`: Centralized logging configuration and utilities.

## System Architecture

```mermaid
flowchart TD
    %% External Interfaces
    Client[Client Applications]
    Webhooks[External Webhooks]
    Voice[Voice Clients]
    
    %% API Layer
    API["API Layer<br/>📁 api/<br/>chat_endpoints.py<br/>voice_endpoints.py<br/>webhook_endpoints.py"]
    Auth["Authentication<br/>📁 api/auth.py"]
    
    %% Communication Management
    CommMgr["Communication Manager<br/>📁 communication_manager/<br/>WebSocket & Webhook Handling"]
    
    %% Core Agent System
    AgentRouter["Agent Router<br/>📁 main.py"]
    ChatAgents["Chat Agents<br/>📁 agents/chat/<br/>📁 agents/reasoning/"]
    VoiceAgents["Voice Agents<br/>📁 agents/voice/<br/>📁 voice/entrypoint.py"]
    SpecializedAgents["Specialized Agents<br/>📁 agents/image_agent/<br/>📁 agents/guardrail_agent/"]
    
    %% Voice Processing Pipeline
    VoicePipeline["Voice Pipeline<br/>📁 voice/pipeline/<br/>STT, TTS, LLM Integration"]
    
    %% Supporting Systems
    RAG["RAG System<br/>📁 rag/<br/>Document Retrieval<br/>& Knowledge Base"]
    Tools["Tool Management<br/>📁 tools/<br/>External Integrations<br/>& Actions"]
    CodeExec["Code Executor<br/>📁 code_executor/<br/>Sandboxed Execution"]
    
    %% Data & Storage
    Storage["Data Storage<br/>📁 store/<br/>Agent State<br/>Conversation History"]
    Metrics["Metrics & Analytics<br/>📁 metrics/<br/>Performance Monitoring<br/>Usage Tracking"]
    
    %% External Services
    External["External Services<br/>📁 api/external/<br/>📁 clients/<br/>LLMs, APIs,<br/>Third-party Tools"]
    
    %% Main Flow Connections
    Client --> API
    Voice --> API
    Webhooks --> API
    
    API --> Auth
    Auth --> CommMgr
    API --> AgentRouter
    
    AgentRouter --> ChatAgents
    AgentRouter --> VoiceAgents  
    AgentRouter --> SpecializedAgents
    
    VoiceAgents --> VoicePipeline
    
    ChatAgents --> RAG
    VoiceAgents --> RAG
    SpecializedAgents --> RAG
    
    ChatAgents --> Tools
    VoiceAgents --> Tools
    SpecializedAgents --> Tools
    
    Tools --> CodeExec
    Tools --> External

    CommMgr --> Client
    CommMgr --> Webhooks
    VoicePipeline --> Voice
    
    %% Data Flow
    ChatAgents --> Storage
    VoiceAgents --> Storage
    SpecializedAgents --> Storage
    
    API --> Metrics
    ChatAgents --> Metrics
    VoiceAgents --> Metrics
    VoicePipeline --> Metrics
    
    %% Styling
    classDef apiLayer fill:#e1f5fe
    classDef agents fill:#f3e5f5
    classDef voice fill:#fff3e0
    classDef support fill:#e8f5e8
    classDef external fill:#fce4ec
    
    class API,Auth apiLayer
    class ChatAgents,VoiceAgents,SpecializedAgents,AgentRouter agents
    class VoicePipeline,Voice voice
    class RAG,Tools,CodeExec,Storage,Metrics,CommMgr support
    class Client,Webhooks,External external
```

### Architecture Overview

**Entry Points:**
- **Client Applications**: Web/mobile apps making direct API calls
- **Voice Clients**: Real-time voice interaction systems  
- **External Webhooks**: Third-party services sending events

**Data Flow:**
1. Requests enter through various channels (API, voice, webhooks)
2. Authentication and routing determine the appropriate agent
3. Agents leverage RAG, tools, and code execution as needed
4. Responses flow back through the communication manager
5. All interactions are logged for metrics and stored for state management
