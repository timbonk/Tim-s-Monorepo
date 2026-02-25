from __future__ import annotations

import asyncio

import pytest
import pytest_asyncio

from tests.translation.e2e.utils.translation_e2e_test_helper import (
    ConnectedSession,
    TranslationE2ETestHelper,
)

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


GA_PAIR_CASES = [
    {
        "id": "en-es",
        "language_a": "en",
        "language_b": "es",
        "turns": [
            {
                "source_side": "a",
                "text": "The meeting is on Tuesday afternoon in Madrid.",
                "entities": ["Tuesday", "afternoon", "Madrid"],
            },
            {
                "source_side": "b",
                "text": "La reunion es el martes por la tarde en Madrid.",
                "entities": ["martes", "tarde", "Madrid"],
            },
        ],
    },
    {
        "id": "en-fr",
        "language_a": "en",
        "language_b": "fr",
        "turns": [
            {
                "source_side": "a",
                "text": "The train arrives in Paris on Monday morning.",
                "entities": ["Paris", "Monday morning"],
            },
            {
                "source_side": "b",
                "text": "Le train arrive a Paris lundi matin.",
                "entities": ["Paris", "lundi matin"],
            },
        ],
    },
    {
        "id": "en-de",
        "language_a": "en",
        "language_b": "de",
        "turns": [
            {
                "source_side": "a",
                "text": "David has a meeting in Berlin on Friday evening.",
                "entities": ["David", "Berlin"],
            },
            {
                "source_side": "b",
                "text": "David hat am Freitagabend ein Treffen in Berlin.",
                "entities": ["David", "Berlin"],
            },
        ],
    },
]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def translation_helper() -> TranslationE2ETestHelper:
    helper = TranslationE2ETestHelper()
    await helper.setup()
    try:
        yield helper
    finally:
        await helper.teardown()


@pytest.mark.parametrize("case", GA_PAIR_CASES, ids=[case["id"] for case in GA_PAIR_CASES])
async def test_translation_accuracy_ga_pairs(
    translation_helper: TranslationE2ETestHelper,
    case: dict,
):
    """Verify translation accuracy for each supported language pair (en-es, en-fr, en-de).

    For each pair, sends text from both sides (a→b and b→a) through the full
    TTS → translation → ingress pipeline and uses an LLM judge to confirm
    semantic meaning is preserved and required entities survive
    the round-trip.
    """
    session = await translation_helper.create_connected_session(
        language_a=case["language_a"],
        language_b=case["language_b"],
    )

    try:
        for turn in case["turns"]:
            result = await translation_helper.run_turn(
                session=session,
                source_side=turn["source_side"],
                source_text=turn["text"],
                required_entities=turn["entities"],
            )

            assert result.translated_text.strip(), "Expected translated text to be captured"
            assert result.ingress_audio_bytes > 0, "Expected translated audio on ingress"
            assert result.judge_result.matches, (
                f"Judge mismatch for {case['id']} {turn['source_side']} side. "
                f"Source={turn['text']} | Translated={result.translated_text} | Reason={result.judge_result.reason}"
            )
    finally:
        await translation_helper.close_connected_session(session)


async def test_translation_multi_turn_conversation_flow(translation_helper: TranslationE2ETestHelper):
    """Verify a multi-turn conversation works correctly across a single session.

    Alternates 4 turns between side A (English) and side B (Spanish), checking
    that each turn produces translated text and valid translated audio.
    """
    session = await translation_helper.create_connected_session(language_a="en", language_b="es")

    turns = [
        ("a", "I need to change my meeting from Tuesday to Wednesday.", ["Tuesday", "Wednesday"]),
        ("b", "Perfecto, cambiemos la reunión para el miércoles.", ["miércoles"]),
        ("a", "Also update it to room 402 and invite Sara.", ["402", "Sara"]),
        ("b", "Listo, sala 402 y Sara están en la invitación.", ["402", "Sara"]),
    ]

    try:
        for source_side, text, entities in turns:
            result = await translation_helper.run_turn(
                session=session,
                source_side=source_side,
                source_text=text,
                required_entities=entities,
            )
            assert result.ingress_audio_bytes > 0
            assert result.translated_text.strip()
    finally:
        await translation_helper.close_connected_session(session)


async def test_translation_session_lifecycle_cleanup(translation_helper: TranslationE2ETestHelper):
    """Verify that a session can be created, used, and fully cleaned up.

    Runs one translation turn, then explicitly closes all four WebSocket
    connections (egress/ingress for both sides), deletes the session via the
    API, and confirms a subsequent status check returns 404.
    """
    session = await translation_helper.create_connected_session(language_a="en", language_b="fr")

    try:
        turn_result = await translation_helper.run_turn(
            session=session,
            source_side="a",
            source_text="Please confirm booking BK-11 for Friday.",
            required_entities=["BK-11", "Friday"],
        )
        assert turn_result.translated_text.strip()

        await session.egress_a.close()
        await session.ingress_a.close()
        await session.egress_b.close()
        await session.ingress_b.close()

        deleted = await translation_helper.delete_session(session.session_id)
        assert deleted

        status_code, _ = await translation_helper.get_session_status(session.session_id)
        assert status_code == 404
    finally:
        await translation_helper.close_connected_session(session)


async def test_translation_backpressure_queue_behavior(translation_helper: TranslationE2ETestHelper):
    """Verify the pipeline handles a saturated translation queue gracefully.

    Fills the a→b queue to its max capacity, confirms the queue is full, then
    sends a new translation turn and checks that it still produces correct
    output (translation works even under backpressure). After draining the
    queue, runs another turn and verifies full audio delivery resumes.
    """
    session = await translation_helper.create_connected_session(language_a="en", language_b="es")

    try:
        await session.ingress_b.close()
        await asyncio.sleep(0.2)

        fill_result = await translation_helper.fill_target_queue(
            session_id=session.session_id,
            source_side="a",
            count=2000,
        )
        assert fill_result["size"] >= fill_result["maxsize"] - 1

        queue_sizes = await translation_helper.get_queue_sizes(session.session_id)
        assert (
            queue_sizes["queue_a_to_b"]["size"] >= queue_sizes["queue_a_to_b"]["maxsize"] - 1
        )

        overloaded_turn = await translation_helper.run_turn(
            session=session,
            source_side="a",
            source_text="Please transfer ticket T-553 to manager Alex today.",
            required_entities=["T-553", "Alex"],
            collect_ingress_audio=False,
        )
        assert overloaded_turn.translated_text.strip()

        await translation_helper.drain_queue(session_id=session.session_id, side="a_to_b")
        await translation_helper.reconnect_ingress(session=session, side="b")

        recovered_turn = await translation_helper.run_turn(
            session=session,
            source_side="a",
            source_text="Queue recovered, confirm ticket T-553 is assigned.",
            required_entities=["T-553"],
        )
        assert recovered_turn.ingress_audio_bytes > 0
        assert recovered_turn.translated_text.strip()
    finally:
        await translation_helper.close_connected_session(session)


async def test_translation_reconnection_mid_session(translation_helper: TranslationE2ETestHelper):
    """Verify translation survives an ingress WebSocket reconnection mid-session.

    Runs one successful turn, disconnects and reconnects the side-B ingress
    WebSocket, then runs a second turn and checks that translated audio is
    still delivered.
    """
    session: ConnectedSession = await translation_helper.create_connected_session(
        language_a="en",
        language_b="de",
    )

    try:
        initial_turn = await translation_helper.run_turn(
            session=session,
            source_side="a",
            source_text="Confirm customer ID C-902 with amount 84 euros.",
            required_entities=["C-902", "84"],
        )
        assert initial_turn.ingress_audio_bytes > 0
        assert initial_turn.translated_text.strip()

        await translation_helper.reconnect_ingress(session=session, side="b")

        reconnect_turn = await translation_helper.run_turn(
            session=session,
            source_side="a",
            source_text="After reconnect, keep customer ID C-902 unchanged.",
            required_entities=["C-902"],
        )
        assert reconnect_turn.ingress_audio_bytes > 0
        assert reconnect_turn.translated_text.strip()
    finally:
        await translation_helper.close_connected_session(session)
