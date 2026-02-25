"""Unit tests for conversation_utils.py"""

from shared.schemas import DocumentPreview, OpenAIMessage

from common.conversation_utils import get_all_source_ids_for_message


class TestGetAllSourceIdsForMessage:
    """Test suite for get_all_source_ids_for_message function"""

    def test_current_message_sources_only(self):
        """Test collecting sources from only the current message"""
        messages = [
            OpenAIMessage(role="user", content="Hello"),
            OpenAIMessage(
                role="assistant",
                content="Hi there",
                sources=[
                    DocumentPreview(id="doc1", title="Doc 1", source="file1.pdf"),
                    DocumentPreview(id="doc2", title="Doc 2", source="file2.pdf"),
                ]
            ),
        ]

        result = get_all_source_ids_for_message(messages, message_index=1, rag_context_window=0)

        assert result == {"doc1", "doc2"}

    def test_historical_sources_within_window(self):
        """Test collecting sources from current + historical messages"""
        messages = [
            OpenAIMessage(role="user", content="Question 1"),
            OpenAIMessage(
                role="assistant",
                content="Answer 1",
                sources=[
                    DocumentPreview(id="doc1", title="Doc 1", source="file1.pdf"),
                ]
            ),
            OpenAIMessage(role="user", content="Question 2"),
            OpenAIMessage(
                role="assistant",
                content="Answer 2",
                sources=[
                    DocumentPreview(id="doc2", title="Doc 2", source="file2.pdf"),
                    DocumentPreview(id="doc3", title="Doc 3", source="file3.pdf"),
                ]
            ),
        ]

        result = get_all_source_ids_for_message(messages, message_index=3, rag_context_window=5)

        # Should include current (doc2, doc3) + historical (doc1)
        assert result == {"doc1", "doc2", "doc3"}

    def test_window_size_limit(self):
        """Test that only messages within the window are included"""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="Doc 1", source="f1.pdf")]
            ),
            OpenAIMessage(role="user", content="Q2"),
            OpenAIMessage(
                role="assistant",
                content="A2",
                sources=[DocumentPreview(id="doc2", title="Doc 2", source="f2.pdf")]
            ),
            OpenAIMessage(role="user", content="Q3"),
            OpenAIMessage(
                role="assistant",
                content="A3",
                sources=[DocumentPreview(id="doc3", title="Doc 3", source="f3.pdf")]
            ),
        ]

        # Window of 1 should only include current + 1 previous assistant message
        result = get_all_source_ids_for_message(messages, message_index=5, rag_context_window=1)

        # Should include current (doc3) + 1 previous (doc2), but NOT doc1
        assert result == {"doc2", "doc3"}

    def test_skips_user_messages(self):
        """Test that user messages are ignored when collecting sources"""
        messages = [
            OpenAIMessage(role="user", content="Question 1"),
            OpenAIMessage(
                role="assistant",
                content="Answer 1",
                sources=[DocumentPreview(id="doc1", title="Doc 1", source="f1.pdf")]
            ),
            OpenAIMessage(
                role="user",
                content="Question 2",
                sources=[DocumentPreview(id="should_skip", title="User doc", source="user.pdf")]
            ),
            OpenAIMessage(
                role="assistant",
                content="Answer 2",
                sources=[DocumentPreview(id="doc2", title="Doc 2", source="f2.pdf")]
            ),
        ]

        result = get_all_source_ids_for_message(messages, message_index=3, rag_context_window=5)

        # Should NOT include "should_skip" from user message
        assert result == {"doc1", "doc2"}

    def test_empty_sources(self):
        """Test handling messages with no sources"""
        messages = [
            OpenAIMessage(role="user", content="Question"),
            OpenAIMessage(role="assistant", content="Answer with no sources", sources=[]),
        ]

        result = get_all_source_ids_for_message(messages, message_index=1, rag_context_window=0)

        assert result == set()

    def test_invalid_message_index(self):
        """Test handling invalid message indices"""
        messages = [
            OpenAIMessage(role="user", content="Question"),
            OpenAIMessage(role="assistant", content="Answer"),
        ]

        # Negative index
        result = get_all_source_ids_for_message(messages, message_index=-1, rag_context_window=0)
        assert result == set()

        # Index out of bounds
        result = get_all_source_ids_for_message(messages, message_index=10, rag_context_window=0)
        assert result == set()

    def test_window_zero_only_current_message(self):
        """Test that window size of 0 only includes current message sources"""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="Doc 1", source="f1.pdf")]
            ),
            OpenAIMessage(role="user", content="Q2"),
            OpenAIMessage(
                role="assistant",
                content="A2",
                sources=[DocumentPreview(id="doc2", title="Doc 2", source="f2.pdf")]
            ),
        ]

        result = get_all_source_ids_for_message(messages, message_index=3, rag_context_window=0)

        # Should only include current message (doc2)
        assert result == {"doc2"}

    def test_only_assistant_messages_counted_in_window(self):
        """Test that window counts assistant messages, not all messages"""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="Doc 1", source="f1.pdf")]
            ),
            OpenAIMessage(role="user", content="Q2"),
            OpenAIMessage(role="user", content="Q2 continued"),  # Multiple user messages
            OpenAIMessage(role="user", content="Q2 more context"),
            OpenAIMessage(
                role="assistant",
                content="A2",
                sources=[DocumentPreview(id="doc2", title="Doc 2", source="f2.pdf")]
            ),
            OpenAIMessage(role="user", content="Q3"),
            OpenAIMessage(
                role="assistant",
                content="A3",
                sources=[DocumentPreview(id="doc3", title="Doc 3", source="f3.pdf")]
            ),
        ]

        # Window of 1 should include current + 1 previous ASSISTANT message
        result = get_all_source_ids_for_message(messages, message_index=7, rag_context_window=1)

        # Should include doc3 (current) and doc2 (1 previous assistant), but NOT doc1
        assert result == {"doc2", "doc3"}
