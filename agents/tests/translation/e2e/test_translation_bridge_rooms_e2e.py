from __future__ import annotations

import pytest
import pytest_asyncio

from tests.translation.e2e.utils.translation_bridge_room_test_helper import (
    BridgeConnection,
    TranslationBridgeRoomE2ETestHelper,
)

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def bridge_helper() -> TranslationBridgeRoomE2ETestHelper:
    helper = TranslationBridgeRoomE2ETestHelper()
    await helper.setup()
    try:
        yield helper
    finally:
        await helper.teardown()


async def test_translation_bridge_room_bidirectional_audio_and_accuracy(
    bridge_helper: TranslationBridgeRoomE2ETestHelper,
):
    """Verify bidirectional audio translation through LiveKit bridge rooms.

    Sends a turn from side A (en→es) and then from side B (es→en), checking
    that translated text and translated audio bytes are received on the
    opposite side in both directions.
    """
    connection: BridgeConnection = await bridge_helper.create_bridge_connection(language_a="en", language_b="es")
    try:
        forward = await bridge_helper.run_turn(
            connection=connection,
            source_side="a",
            source_text="Please confirm order ZX-314 with amount 249 dollars for Monday.",
            required_entities=["ZX-314", "249", "Monday"],
        )
        assert forward.translated_audio_bytes > 0
        assert forward.translated_text.strip()

        reverse = await bridge_helper.run_turn(
            connection=connection,
            source_side="b",
            source_text="Perfecto, el pedido ZX-314 queda confirmado por 249 dolares para el lunes.",
            required_entities=["ZX-314", "249", "lunes"],
        )
        assert reverse.translated_audio_bytes > 0
        assert reverse.translated_text.strip()
    finally:
        await bridge_helper.close_bridge_connection(connection)


async def test_translation_bridge_room_side_reconnect_recovers_streaming(
    bridge_helper: TranslationBridgeRoomE2ETestHelper,
):
    """Verify bridge room audio streaming recovers after a side reconnection.

    Runs one successful turn through the en→de bridge, disconnects and
    reconnects side B, then runs another turn and confirms translated audio
    is still delivered.
    """
    connection: BridgeConnection = await bridge_helper.create_bridge_connection(language_a="en", language_b="de")
    try:
        initial = await bridge_helper.run_turn(
            connection=connection,
            source_side="a",
            source_text="Track shipment AB-77 with 24 units for Tuesday delivery.",
            required_entities=["AB-77", "24", "Tuesday"],
        )
        assert initial.translated_audio_bytes > 0
        assert initial.translated_text.strip()

        await bridge_helper.reconnect_side(connection=connection, side="b")

        after_reconnect = await bridge_helper.run_turn(
            connection=connection,
            source_side="a",
            source_text="After reconnect, keep shipment AB-77 and quantity 24 unchanged.",
            required_entities=["AB-77", "24"],
        )
        assert after_reconnect.translated_audio_bytes > 0
        assert after_reconnect.translated_text.strip()
    finally:
        await bridge_helper.close_bridge_connection(connection)
