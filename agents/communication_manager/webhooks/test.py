import os
import pathlib
import sys

# Add the project root to the Python path
project_root = pathlib.Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import asyncio  # noqa: E402

from communication_manager.webhooks.redis_client import WebhookRedisClient  # noqa: E402
from communication_manager.webhooks.worker import WebhookWorker  # noqa: E402

if os.environ.get("ENV") == "prod":
    DEFAULT_CLIENT_ID = "c76962a7-0ccb-4921-921d-47308d379166"  # Postman Prod
else:
    DEFAULT_CLIENT_ID = "1c996ee8-581c-4b20-acf7-d4204dffa2f0"  # GigaML dev


redis_client = WebhookRedisClient()


# Send message every 10 seconds
async def send_message_every_10_seconds():
    await redis_client.add_dummy_session(DEFAULT_CLIENT_ID, "dummy_ticket_12345")
    await asyncio.sleep(10)
    await redis_client.add_dummy_message(
        "dummy_ticket_12345", "How do i create an API", org_id=DEFAULT_CLIENT_ID
    )
    await asyncio.sleep(10)
    await redis_client.add_dummy_message(
        "dummy_ticket_12345", "Are you sure?", org_id=DEFAULT_CLIENT_ID
    )
    await asyncio.sleep(10)
    await redis_client.add_dummy_message("dummy_ticket_12345", "kool", org_id=DEFAULT_CLIENT_ID)
    await asyncio.sleep(15)
    await redis_client.close_session(org_id=DEFAULT_CLIENT_ID, ticket_id="dummy_ticket_12345")

    await asyncio.sleep(1000)


async def main():
    worker = WebhookWorker()
    task1 = asyncio.create_task(send_message_every_10_seconds())
    task2 = asyncio.create_task(worker.run())

    # Wait for any task to complete or fail
    _, pending = await asyncio.wait([task1, task2], return_when=asyncio.FIRST_COMPLETED)

    # Cancel remaining tasks
    for task in pending:
        task.cancel()


asyncio.run(main())
