#!/usr/bin/env python3
"""
Standalone Chatbot CLI Client for REST Chat API

This is a self-contained client that can be moved anywhere.
Only dependencies: requests, rich (for fancy terminal UI)

Usage:
    python chatbot_cli.py --base-url http://localhost:8080/v1/chat/rest \
                          --api-key YOUR_API_KEY \
                          --agent-id YOUR_AGENT_ID

Environment variables:
    CHAT_BASE_URL - Base URL for the chat API
    CHAT_API_KEY - API key for authentication
    CHAT_AGENT_ID - Agent ID to use
"""

import argparse
import contextlib
import os
import sys
import time
import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

import requests
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

# ============================================================================
# Client-side Types (standalone, no internal dependencies)
# ============================================================================


class ResponseType(StrEnum):
    """Response type from the chat API"""

    MESSAGE = "message"
    TRANSFER = "transfer"
    CLOSE = "close"


class MessageContent:
    """Represents a message content block"""

    def __init__(self, type: str, text: str):
        self.type = type
        self.text = text

    def to_dict(self) -> dict[str, str]:
        return {"type": self.type, "text": self.text}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> "MessageContent":
        return cls(type=data.get("type", "text"), text=data.get("text", ""))


class Message:
    """Represents a chat message"""

    def __init__(
        self,
        message_id: str,
        role: str,
        content: list[MessageContent],
        timestamp: float | None = None,
    ):
        self.message_id = message_id
        self.role = role
        self.content = content
        self.timestamp = timestamp or time.time()

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "role": self.role,
            "content": [c.to_dict() for c in self.content],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":
        content = [MessageContent.from_dict(c) for c in data.get("content", [])]
        return cls(
            message_id=data.get("message_id", str(uuid.uuid4())),
            role=data.get("role", "assistant"),
            content=content,
        )

    def get_text(self) -> str:
        """Extract all text from content blocks"""
        return " ".join(c.text for c in self.content if c.type == "text")


class ChatMetrics:
    """Track metrics for a chat interaction"""

    def __init__(self):
        self.request_timestamp: float | None = None
        self.response_timestamp: float | None = None
        self.latency_ms: float | None = None
        self.response_type: ResponseType | None = None
        self.message_id: str | None = None

    def start_request(self):
        """Mark the start of a request"""
        self.request_timestamp = time.time()

    def end_request(self, response_type: ResponseType, message_id: str):
        """Mark the end of a request and calculate latency"""
        self.response_timestamp = time.time()
        if self.request_timestamp:
            self.latency_ms = (self.response_timestamp - self.request_timestamp) * 1000
        self.response_type = response_type
        self.message_id = message_id


# ============================================================================
# REST API Client
# ============================================================================


class ChatClient:
    """Client for interacting with the REST Chat API"""

    def __init__(self, base_url: str, api_key: str, agent_id: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.agent_id = agent_id
        self.ticket_id: str | None = None
        self.session_active = False

        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def initiate_session(self, initialization_values: dict[str, Any] | None = None) -> str:
        """Initiate a new chat session and return the welcome message"""
        self.ticket_id = f"cli_{uuid.uuid4().hex[:8]}"

        payload = {
            "ticket_id": self.ticket_id,
            "agent_id": self.agent_id,
            "chat_history": [],
            "initialization_values": initialization_values or {},
            "send_welcome_message": True,
        }

        response = requests.post(
            f"{self.base_url}/initiate-session",
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()

        result = response.json()
        self.session_active = True
        return result.get("message", "Session initiated successfully")

    def send_message(self, text: str, metrics: ChatMetrics | None = None) -> dict[str, Any]:
        """Send a message and get the response"""
        if not self.session_active or not self.ticket_id:
            raise RuntimeError("Session not initiated. Call initiate_session() first.")

        message = Message(
            message_id=str(uuid.uuid4()),
            role="user",
            content=[MessageContent(type="text", text=text)],
        )

        payload = {
            "ticket_id": self.ticket_id,
            "message": message.to_dict(),
        }

        if metrics:
            metrics.start_request()

        response = requests.post(
            f"{self.base_url}/send-message",
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()

        result = response.json()

        if metrics:
            response_type = ResponseType(result.get("response_type", "message"))
            message_id = result.get("message", {}).get("message_id", "unknown")
            metrics.end_request(response_type, message_id)

        return result

    def get_summary(self) -> str:
        """Get a summary of the conversation"""
        if not self.ticket_id:
            raise RuntimeError("No active session to summarize")

        response = requests.get(
            f"{self.base_url}/summarize/{self.ticket_id}",
            headers=self.headers,
        )
        response.raise_for_status()

        result = response.json()
        return result.get("summary", "No summary available")

    def close_session(self, reason: str = "user_ended", status: str = "resolved") -> bool:
        """Close the chat session"""
        if not self.ticket_id:
            return False

        payload = {
            "ticket_id": self.ticket_id,
            "reason": reason,
            "status": status,
        }

        response = requests.put(
            f"{self.base_url}/close-session",
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()

        result = response.json()
        self.session_active = False
        return result.get("success", False)


# ============================================================================
# CLI Interface
# ============================================================================


class ChatbotCLI:
    """Interactive chatbot CLI with rich formatting"""

    def __init__(self, client: ChatClient):
        self.client = client
        self.console = Console()
        self.metrics_history: list[ChatMetrics] = []
        self.message_count = 0

    def print_banner(self):
        """Print welcome banner"""
        banner = Text()
        banner.append(
            "╔═══════════════════════════════════════════════════════╗\n", style="bold cyan"
        )
        banner.append("║           ", style="bold cyan")
        banner.append("🤖 REST Chat CLI Client 🤖", style="bold white")
        banner.append("            ║\n", style="bold cyan")
        banner.append(
            "╚═══════════════════════════════════════════════════════╝", style="bold cyan"
        )
        self.console.print(banner)
        self.console.print()

    def print_help(self):
        """Print help message with available commands"""
        help_table = Table(title="Available Commands", box=box.ROUNDED, show_header=True)
        help_table.add_column("Command", style="cyan", no_wrap=True)
        help_table.add_column("Description", style="white")

        help_table.add_row("/help", "Show this help message")
        help_table.add_row("/metrics", "Show performance metrics")
        help_table.add_row("/clear", "Clear the terminal screen")
        help_table.add_row("/quit or /exit", "End session and exit")
        help_table.add_row("<any text>", "Send a message to the agent")

        self.console.print(help_table)
        self.console.print()

    def print_message(
        self,
        message: Message,
        response_type: ResponseType | None = None,
        latency_ms: float | None = None,
    ):
        """Print a formatted message"""
        timestamp = datetime.fromtimestamp(message.timestamp).strftime("%H:%M:%S")

        # Choose style based on role and response type
        if message.role == "user":
            title = f"👤 You ({timestamp})"
            border_style = "blue"
        else:
            if response_type == ResponseType.TRANSFER:
                title = f"🔄 Agent ({timestamp}) - TRANSFER REQUEST"
                border_style = "yellow"
            elif response_type == ResponseType.CLOSE:
                title = f"🛑 Agent ({timestamp}) - SESSION CLOSING"
                border_style = "red"
            else:
                title = f"🤖 Agent ({timestamp})"
                border_style = "green"

        # Add latency info if available
        if latency_ms is not None:
            title += f" [{latency_ms:.0f}ms]"

        text = message.get_text()
        panel = Panel(text, title=title, border_style=border_style, box=box.ROUNDED)
        self.console.print(panel)
        self.console.print()

    def print_metrics_summary(self):
        """Print performance metrics summary"""
        if not self.metrics_history:
            self.console.print("[yellow]No metrics available yet[/yellow]")
            return

        metrics_table = Table(title="Performance Metrics", box=box.ROUNDED, show_header=True)
        metrics_table.add_column("#", style="cyan", no_wrap=True)
        metrics_table.add_column("Response Type", style="magenta")
        metrics_table.add_column("Latency (ms)", style="green", justify="right")
        metrics_table.add_column("Message ID", style="dim")

        for i, m in enumerate(self.metrics_history, 1):
            latency = f"{m.latency_ms:.0f}" if m.latency_ms else "N/A"
            response_type = m.response_type.value if m.response_type else "N/A"
            message_id = m.message_id[:12] + "..." if m.message_id else "N/A"
            metrics_table.add_row(str(i), response_type, latency, message_id)

        # Add summary stats
        latencies = [m.latency_ms for m in self.metrics_history if m.latency_ms]
        if latencies:
            avg_latency = sum(latencies) / len(latencies)
            min_latency = min(latencies)
            max_latency = max(latencies)

            self.console.print(metrics_table)
            self.console.print()

            stats = Table(box=box.SIMPLE, show_header=False)
            stats.add_column("Metric", style="cyan")
            stats.add_column("Value", style="white", justify="right")
            stats.add_row("Average Latency", f"{avg_latency:.0f} ms")
            stats.add_row("Min Latency", f"{min_latency:.0f} ms")
            stats.add_row("Max Latency", f"{max_latency:.0f} ms")
            stats.add_row("Total Messages", str(len(self.metrics_history)))

            self.console.print(stats)
        else:
            self.console.print(metrics_table)

        self.console.print()

    def fetch_and_display_summary(self, wait_seconds: int = 10):
        """Fetch and display conversation summary after waiting for generation

        Args:
            wait_seconds: Number of seconds to wait before fetching (default: 10)
        """
        try:
            # Wait for summary generation with countdown
            self.console.print(
                f"[dim]Waiting {wait_seconds} seconds for summary generation...[/dim]"
            )
            for remaining in range(wait_seconds, 0, -1):
                with self.console.status(
                    f"[bold cyan]Generating summary... ({remaining}s remaining)", spinner="dots"
                ):
                    time.sleep(1)

            # Fetch the summary
            with self.console.status(
                "[bold green]Fetching conversation summary...", spinner="dots"
            ):
                summary = self.client.get_summary()
            self.console.print(
                Panel(
                    summary, title="📊 Conversation Summary", border_style="cyan", box=box.ROUNDED
                )
            )
            self.console.print()
        except requests.HTTPError as e:
            error_detail = "Summary not available yet"
            with contextlib.suppress(Exception):
                error_detail = e.response.json().get("detail", str(e))
            self.console.print(f"[yellow]Note: {error_detail}[/yellow]")
            self.console.print()

    def handle_special_command(self, command: str) -> bool:
        """Handle special commands. Returns True if should continue, False if should exit"""
        command = command.lower().strip()

        if command in ["/quit", "/exit"]:
            return False

        elif command == "/help":
            self.print_help()

        elif command == "/metrics":
            self.print_metrics_summary()

        elif command == "/clear":
            self.console.clear()
            self.print_banner()

        else:
            self.console.print(f"[yellow]Unknown command: {command}[/yellow]")
            self.console.print("[dim]Type /help for available commands[/dim]")
            self.console.print()

        return True

    def run(self):
        """Run the interactive chat loop"""
        try:
            self.print_banner()

            # Initiate session
            with self.console.status("[bold green]Initializing session...", spinner="dots"):
                welcome_message = self.client.initiate_session()

            # Show welcome message
            welcome_msg = Message(
                message_id="welcome",
                role="assistant",
                content=[MessageContent(type="text", text=welcome_message)],
            )
            self.print_message(welcome_msg)

            self.console.print("[dim]Type /help for available commands, /quit to exit[/dim]")
            self.console.print()

            # Main chat loop
            while True:
                try:
                    # Get user input
                    user_input = Prompt.ask("[bold blue]You[/bold blue]")

                    if not user_input.strip():
                        continue

                    # Handle special commands
                    if user_input.startswith("/"):
                        should_continue = self.handle_special_command(user_input)
                        if not should_continue:
                            break
                        continue

                    # Show user message
                    user_msg = Message(
                        message_id=str(uuid.uuid4()),
                        role="user",
                        content=[MessageContent(type="text", text=user_input)],
                    )
                    self.print_message(user_msg)

                    # Send message and track metrics
                    metrics = ChatMetrics()

                    with self.console.status("[bold green]Agent is typing...", spinner="dots"):
                        response = self.client.send_message(user_input, metrics)

                    # Parse response
                    response_type = ResponseType(response.get("response_type", "message"))
                    assistant_msg = Message.from_dict(response.get("message", {}))

                    # Show assistant message
                    self.print_message(assistant_msg, response_type, metrics.latency_ms)

                    # Track metrics
                    self.metrics_history.append(metrics)
                    self.message_count += 1

                    # Handle special response types
                    if response_type == ResponseType.TRANSFER:
                        self.console.print(
                            "[yellow]⚠️  The agent has requested a transfer to a human.[/yellow]"
                        )
                        self.console.print()

                        continue_chat = Prompt.ask(
                            "Do you want to continue chatting?", choices=["y", "n"], default="y"
                        )
                        if continue_chat.lower() == "n":
                            break

                    elif response_type == ResponseType.CLOSE:
                        self.console.print(
                            "[yellow]⚠️  The agent has ended the conversation.[/yellow]"
                        )
                        self.console.print()
                        break

                except KeyboardInterrupt:
                    self.console.print("\n[yellow]Interrupted by user[/yellow]")
                    break

                except requests.HTTPError as e:
                    error_detail = "Unknown error"
                    try:
                        error_detail = e.response.json().get("detail", str(e))
                    except Exception:
                        error_detail = str(e)
                    self.console.print(f"[red]API Error: {error_detail}[/red]")
                    self.console.print()

            # Close session
            self.console.print()
            with self.console.status("[bold yellow]Closing session...", spinner="dots"):
                self.client.close_session()

            self.console.print("[green]✓ Session closed successfully[/green]")
            self.console.print()

            # Show conversation summary
            self.fetch_and_display_summary()

            # Show final metrics
            if self.metrics_history:
                self.print_metrics_summary()

        except Exception as e:
            self.console.print(f"[red]Fatal error: {e}[/red]")
            sys.exit(1)


# ============================================================================
# Main Entry Point
# ============================================================================


def main():
    parser = argparse.ArgumentParser(
        description="Interactive chatbot CLI client for REST Chat API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Environment Variables:
  CHAT_BASE_URL    Base URL for the chat API
  CHAT_API_KEY     API key for authentication
  CHAT_AGENT_ID    Agent ID to use

Examples:
  python chatbot_cli.py --base-url http://localhost:8080/v1/chat/rest \\
                        --api-key YOUR_KEY \\
                        --agent-id agent_12345

  # Or using environment variables:
  export CHAT_BASE_URL=http://localhost:8080/v1/chat/rest
  export CHAT_API_KEY=your_api_key_here
  export CHAT_AGENT_ID=agent_12345
  python chatbot_cli.py
        """,
    )

    parser.add_argument(
        "--base-url",
        default=os.getenv("CHAT_BASE_URL", "http://localhost:8080/v1/chat/rest"),
        help="Base URL for the chat API (default: http://localhost:8080/v1/chat/rest)",
    )
    parser.add_argument(
        "--api-key", default=os.getenv("CHAT_API_KEY"), help="API key for authentication (required)"
    )
    parser.add_argument(
        "--agent-id", default=os.getenv("CHAT_AGENT_ID"), help="Agent ID to use (required)"
    )

    args = parser.parse_args()

    # Validate required arguments
    if not args.api_key:
        print("Error: --api-key is required (or set CHAT_API_KEY environment variable)")
        sys.exit(1)

    if not args.agent_id:
        print("Error: --agent-id is required (or set CHAT_AGENT_ID environment variable)")
        sys.exit(1)

    # Create client and run CLI
    client = ChatClient(
        base_url=args.base_url,
        api_key=args.api_key,
        agent_id=args.agent_id,
    )

    cli = ChatbotCLI(client)
    cli.run()


if __name__ == "__main__":
    main()
