import asyncio
import logging
import os
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)

async def run_in_process(process_name: str, command: str, log_file: str, ready_marker: str | None = None) -> tuple[asyncio.subprocess.Process, Callable[[], Awaitable[None]], asyncio.Event | None]:
    """Run the command in a separate process.

    If ready_marker is provided, returns an asyncio.Event that is set when
    the marker string is seen in stdout. This allows callers to wait for
    the subprocess to be ready instead of using a blind sleep.
    """
    logger.info(f"Running command: {command}")

    # Clear the log files before starting
    with open(log_file, "w") as f:
        f.write("")

    ready_event = asyncio.Event() if ready_marker else None

    # Start the process and redirect output to log file
    process = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=os.environ
    )
    logger.info(f"{process_name} process started with PID: {process.pid}")
    logger.info(f"{process_name} log file: {log_file}")

    # Write output to log file
    async def log_output():
        with open(log_file, "a") as f:
            while True:
                if process.stdout:
                    line = await process.stdout.readline()
                    if not line:
                        break
                    decoded = line.decode()
                    f.write(decoded)
                    f.flush()
                    if ready_event and ready_marker and ready_marker in decoded:
                        ready_event.set()

    async def log_stderr():
        with open(log_file, "a") as f:
            while True:
                if process.stderr:
                    line = await process.stderr.readline()
                    if not line:
                        break
                    f.write(line.decode())
                    f.flush()

    tasks_fut = asyncio.gather(log_output(), log_stderr())

    async def aclose():
        try:
            process.terminate()
            logger.info(f"Terminating process {process_name}")
            try:
                await asyncio.wait_for(process.wait(), timeout=60)
            except TimeoutError:
                logger.info(f"Process {process_name} wait timed out after 60 seconds")
                process.terminate()
                process.kill()
                try:
                    await asyncio.wait_for(process.wait(), timeout=30)
                except TimeoutError:
                    logger.info(f"Process {process_name} wait timed out again after 30 seconds")
                    process.kill()
        except Exception as e:
            logger.error(f"Error closing process {process_name}: {e}")

        try:
            tasks_fut.cancel()
            await tasks_fut
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Error canceling tasks for process {process_name}: {e}")

    return process, aclose, ready_event
