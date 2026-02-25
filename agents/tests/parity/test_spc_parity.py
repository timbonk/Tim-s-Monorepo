"""
Tests for SPC (Sectional Prompt Config) parity between Voice and Chat pipelines.

Both pipelines compose prompts the same way:
    composed = base_prompt + "\\n\\n" + scenario_prompt (for each scenario)

Both have symmetric methods:
- Chat: ChatAgent._compose_dynamic_prompt()
- Voice: CustomAgent._compose_dynamic_prompt()

All chat entry points (WebSocket, ChatSession, Litmus, Webhook, Slack)
converge to ChatAgent.run() which calls _compose_dynamic_prompt().

Note: Deduplication is handled by the classifier + run() filtering, not tested here.
"""



class TestSPCCompositionParity:
    """
    Test that both pipelines produce the same composed prompts.

    Uses mock_chat_agent and mock_voice_agent fixtures from conftest.py.
    """

    def test_chat_composition_method(self, mock_chat_agent):
        """Chat: ChatAgent._compose_dynamic_prompt() produces correct output."""
        composed = mock_chat_agent._compose_dynamic_prompt(["refund_scenario"])

        assert "You are a helpful assistant" in composed
        assert "When handling refunds, always verify the order first." in composed

    def test_voice_composition_method(self, mock_voice_agent):
        """Voice: CustomAgent._compose_dynamic_prompt() produces correct output."""
        # Inject scenario (simulates what llm_node does after classifier)
        mock_voice_agent._injected_scenarios_order.append("refund_scenario")
        mock_voice_agent._injected_scenarios_set.add("refund_scenario")

        composed = mock_voice_agent._compose_dynamic_prompt()

        assert "You are a helpful assistant" in composed
        assert "When handling refunds, always verify the order first." in composed

    def test_both_produce_equivalent_output(self, mock_chat_agent, mock_voice_agent):
        """Both pipelines produce equivalent composed prompts for same inputs."""
        scenario_ids = ["refund_scenario"]

        # Chat
        chat_composed = mock_chat_agent._compose_dynamic_prompt(scenario_ids)

        # Voice
        for sid in scenario_ids:
            mock_voice_agent._injected_scenarios_order.append(sid)
            mock_voice_agent._injected_scenarios_set.add(sid)
        voice_composed = mock_voice_agent._compose_dynamic_prompt()

        # Compare
        scenario_prompt = "When handling refunds, always verify the order first."
        assert scenario_prompt in chat_composed
        assert scenario_prompt in voice_composed
        assert "You are a helpful assistant" in chat_composed
        assert "You are a helpful assistant" in voice_composed

    def test_multiple_scenarios_same_order(self, mock_chat_agent, mock_voice_agent):
        """Multiple scenarios should be composed in same order."""
        scenario_ids = ["refund_scenario", "shipping_scenario"]

        # Chat
        chat_composed = mock_chat_agent._compose_dynamic_prompt(scenario_ids)

        # Voice
        for sid in scenario_ids:
            mock_voice_agent._injected_scenarios_order.append(sid)
            mock_voice_agent._injected_scenarios_set.add(sid)
        voice_composed = mock_voice_agent._compose_dynamic_prompt()

        # Both should have refund before shipping
        assert chat_composed.find("refunds") < chat_composed.find("shipping")
        assert voice_composed.find("refunds") < voice_composed.find("shipping")

    def test_chat_composition_is_sticky_after_first_injection(self, mock_chat_agent):
        """v1 behavior: once injected, scenario prompt remains in later turns."""
        first = mock_chat_agent._compose_dynamic_prompt(["refund_scenario"])
        second = mock_chat_agent._compose_dynamic_prompt([])

        scenario_prompt = "When handling refunds, always verify the order first."
        assert scenario_prompt in first
        assert scenario_prompt in second

    def test_voice_composition_is_sticky_after_first_injection(self, mock_voice_agent):
        """v1 behavior: voice prompt stays sticky unless explicit reconciliation removes it."""
        mock_voice_agent._injected_scenarios_order.append("refund_scenario")
        mock_voice_agent._injected_scenarios_set.add("refund_scenario")
        first = mock_voice_agent._compose_dynamic_prompt()
        second = mock_voice_agent._compose_dynamic_prompt()

        scenario_prompt = "When handling refunds, always verify the order first."
        assert scenario_prompt in first
        assert scenario_prompt in second
