import asyncio
import time

from livekit.agents import JobContext

from logger import GlobalLogger


class SendDTMFManager:
    DTMF_MAPPING = {
        "0": "0",
        "1": "1",
        "2": "2",
        "3": "3",
        "4": "4",
        "5": "5",
        "6": "6",
        "7": "7",
        "8": "8",
        "9": "9",
        "10": "*",
        "11": "#"
    }

    def __init__(self, ctx: JobContext, delay_after_press_ms: int):
        self.ctx = ctx
        self.last_dtmf_press = 0  # Track the last time a DTMF was sent
        self.delay_after_press_ms = delay_after_press_ms

    async def press_dtmf(self, code: str) -> str:
        """Tool interface for sending DTMF tones to the phone

        Args:
            code (str): The DTMF code to send to the phone

            0-9 as digits
            10 represents *
            11 represents #
        """
        GlobalLogger.info(f"Inside send_dtmf method with code: {code}")

        try:
            current_time = time.time()
            code_int:int = int(code)
            mapped_code: str = self.DTMF_MAPPING[str(code)]

            # Check if enough time has passed since last press to guard against rate limiting and to simulate a human behavior
            if current_time - self.last_dtmf_press < self.delay_after_press_ms / 1000:
                await asyncio.sleep(self.delay_after_press_ms / 1000)

            self.last_dtmf_press = current_time

            # Send the DTMF tone to the phone. This simulates a human behavior
            await self.ctx.room.local_participant.publish_dtmf(
                code=code_int,
                digit=mapped_code
            )

            # Send the DTMF event to the room.
            await self.ctx.room.local_participant.publish_data(
                f"{code_int}",
                topic="dtmf_code"
            )

            # Wait for the delay to ensure the DTMF tone is sent before continuing the conversation
            await asyncio.sleep(self.delay_after_press_ms / 1000)

            return f"Successfully sent DTMF code {code}"

        except Exception as e:
            GlobalLogger.error(f"Failed to send DTMF code: {e!s}")
            return f"Failed to send DTMF code: {e!s}"
