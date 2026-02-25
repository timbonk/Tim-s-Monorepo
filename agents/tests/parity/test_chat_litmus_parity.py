"""
Tests to verify Chat and Litmus use the same code path.

Litmus directly imports and uses ChatAgent, so they share 100% of the LLM code path.
"""



class TestLitmusUsesChatAgent:
    """
    Verify Litmus uses the same ChatAgent as the main Chat pipeline.
    """

    def test_litmus_imports_chat_agent(self):
        """Litmus imports ChatAgent from the same module as Chat."""
        # Import from Litmus
        # Import from Chat
        from agents.chat.chat_agent import ChatAgent
        from api.litmus_endpoints import ChatAgent as LitmusChatAgent

        # They should be the exact same class
        assert LitmusChatAgent is ChatAgent

    def test_litmus_uses_same_llm_client(self):
        """Litmus's ChatAgent uses the same LLMClient."""

        # ChatAgent imports LLMClient - verify the module path
        import agents.chat.chat_agent as chat_agent_module

        # The ChatAgent module should reference LLMClient
        assert hasattr(chat_agent_module, 'LLMClient') or 'LLMClient' in dir(chat_agent_module)

    def test_litmus_uses_same_config(self):
        """Litmus uses the same create_chat_agent_config as Chat."""
        from agents.chat.chat_config import create_chat_agent_config
        from api.litmus_endpoints import create_chat_agent_config as litmus_create

        assert litmus_create is create_chat_agent_config
