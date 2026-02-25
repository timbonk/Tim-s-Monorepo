#!/usr/bin/env python3
"""
Simple integration check for /v1/chat/rest endpoints.
Set these before running:
    BASE_URL
    API_KEY
    AGENT_ID

Then run: python tests/chat/test_rest_chat_smoke.py
"""

import time
import uuid

import requests

BASE_URL = "http://localhost:8080/v1/chat/rest"
API_KEY = "238ccb9911d3ac70b3fa09396a95898eb10f792278bad875330452589d7fddd857af38a1f6529bf41e4ccccf6d3f6b25"
AGENT_ID = "agent_c50dcef2-99d3-4b96-aa1e-6e6dc7660733"
TICKET_ID = f"coinbase_{uuid.uuid4().hex[:8]}"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}


def initiate():
    payload = {
        "ticket_id": TICKET_ID,
        "agent_id": AGENT_ID,
        "chat_history": [],
        "initialization_values": {},
    }
    r = requests.post(f"{BASE_URL}/initiate-session", json=payload, headers=HEADERS)
    r.raise_for_status()
    print("Initiate:", r.json())
    return r.json().get("message")


def send_message(msg_text: str):
    payload = {
        "ticket_id": TICKET_ID,
        "message": {
            "message_id": str(uuid.uuid4()),
            "role": "user",
            "content": [{"type": "text", "text": msg_text}],
        },
    }
    r = requests.post(f"{BASE_URL}/send-message", json=payload, headers=HEADERS)
    r.raise_for_status()
    print("Send:", r.json())
    return r.json()


def summarize():
    r = requests.get(
        f"{BASE_URL}/summarize/{TICKET_ID}",
        headers=HEADERS,
    )
    r.raise_for_status()
    print("Summary:", r.json())


def close():
    payload = {
        "ticket_id": TICKET_ID,
        "reason": "end_of_test",
        "status": "resolved",
    }
    r = requests.put(f"{BASE_URL}/close-session", json=payload, headers=HEADERS)
    r.raise_for_status()
    print("Close:", r.json())


if __name__ == "__main__":
    welcome = initiate()
    print("Welcome message:", welcome)

    send_message("hello there my name is Khang")
    send_message("what can you do?")
    send_message("what is my name?")
    send_message("hello")
    send_message("I'm hungry")
    send_message("you are doing great, keep it up! bye for now!")

    time.sleep(10)
    summarize()
