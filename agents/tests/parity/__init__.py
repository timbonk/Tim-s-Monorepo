"""
Parity tests for Chat/Voice/Litmus pipelines.

Test Structure (21 tests):
=========================

INDIVIDUAL PIPELINE TESTS (test_llm_request_parity.py - TestHighLevelPipelines):
    Tests each pipeline INDEPENDENTLY to verify correct LLM request format.
    NOT parity tests - these help with DEBUGGING when parity tests fail.

    Scenarios tested for EACH pipeline (Chat + Voice):
        - Basic: system + user + tools
        - Multi-turn: system + user + assistant + user
        - No tools: empty tool list
        - Tool history: tool call + tool result in conversation
        - Multiple tools: 2+ tools available

PARITY COMPARISON TESTS (test_llm_request_parity.py - TestParity):
    The ACTUAL parity tests - runs BOTH Chat and Voice with SAME inputs,
    then COMPARES what each sends to the LLM router.

        - test_basic_parity: Compares basic messages + tools
        - test_multiturn_parity: Compares multi-turn conversations
        - test_tool_history_parity: Compares tool call/result handling
        - test_no_tools_parity: Compares empty tool behavior

SPC PARITY TESTS (test_spc_parity.py - TestSPCCompositionParity):
    Tests _compose_dynamic_prompt() which has DIFFERENT implementations
    in ChatAgent vs CustomAgent. Ensures both produce equivalent output.

LITMUS IDENTITY TESTS (test_chat_litmus_parity.py - TestLitmusUsesChatAgent):
    Guards against accidental divergence - verifies Litmus imports the
    exact same ChatAgent/ChatAgentConfig/LLMClient classes as Chat.

NOTE: RAG and InactivityHandler tests were removed because both pipelines
use the SAME shared code (no separate implementations = no drift possible).
"""
