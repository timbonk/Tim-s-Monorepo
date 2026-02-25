# 🤖 REST Chat CLI Client

## Quick Start

### Using Command-Line Arguments

```bash
python scripts/chatbot_cli/chatbot_cli.py \
    --base-url http://localhost:8080/v1/chat/rest \
    --api-key YOUR_API_KEY \
    --agent-id agent_12345
```

### Using Environment Variables

```bash
export CHAT_BASE_URL=http://localhost:8080/v1/chat/rest
export CHAT_API_KEY=your_api_key_here
export CHAT_AGENT_ID=agent_12345

python scripts/chatbot_cli/chatbot_cli.py
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `CHAT_BASE_URL` | Base URL for the chat API | `http://localhost:8080/v1/chat/rest` |
| `CHAT_API_KEY` | API key for authentication | *(required)* |
| `CHAT_AGENT_ID` | Agent ID to use | *(required)* |

### Command-Line Arguments

```bash
python scripts/chatbot_cli/chatbot_cli.py --help
```

## Metrics Tracking

The CLI tracks the following metrics for each interaction:

- **Request Timestamp** - When the message was sent
- **Response Timestamp** - When the response was received
- **Latency** - Time taken for the agent to respond (in milliseconds)
- **Response Type** - MESSAGE, TRANSFER, or CLOSE
- **Message ID** - Unique identifier for the response

Use `/metrics` to view detailed performance statistics:
- Average, min, and max latency
- Response type distribution
- Total message count

## API Contract

### Endpoints Used

The CLI interacts with these REST endpoints:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/initiate-session` | POST | Start a new chat session |
| `/send-message` | POST | Send a user message |
| `/summarize/{ticket_id}` | GET | Get conversation summary |
| `/close-session` | PUT | Close the session |

## Troubleshooting

### Authentication Errors

```
Error: 401 Unauthorized
```

- Check that your API key is correct
- Ensure the API key has access to the specified agent

### Connection Errors

```
Error: Connection refused
```

- Verify the base URL is correct
- Ensure the API server is running
- Check network connectivity

### Session Errors

```
Error: Session not found
```

- The session may have expired
- Restart the CLI to create a new session

## Advanced Usage

### Custom Initialization Values

You can modify the `initiate_session()` call in the code to pass custom initialization values:

```python
client.initiate_session(initialization_values={
    "user_name": "John Doe",
    "context": "premium_support"
})
```

### Logging API Requests

Add request logging by modifying the `ChatClient` class to print or log all requests/responses.

## Contributing

This is a standalone tool! Feel free to:
- Add new features (voice support, file uploads, etc.)
- Improve the UI (more colors, animations, etc.)
- Add export capabilities (save chats to JSON, CSV, etc.)
- Integrate with other tools

## License

Part of the Trillions AI agent platform.
