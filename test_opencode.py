import json
import os
import sys
import time
from pathlib import Path

import httpx

BASE_URL = "http://localhost:4096"
SERVICE_FILE = Path.home() / ".config" / "opencode" / "service.json"
SERVER_USERNAME = os.environ.get("OPENCODE_SERVER_USERNAME", "opencode")
PROVIDER_ID = "openai"
MODEL_ID = "gpt-6.1-sol"
PROMPT = "Hello! Reply with a short sentence confirming you are reachable and name the model you are."
POLL_INTERVAL_SECONDS = 1.0
REPLY_TIMEOUT_SECONDS = 120.0
REQUEST_TIMEOUT_SECONDS = 30.0


def resolve_password():
    env_password = os.environ.get("OPENCODE_SERVER_PASSWORD")
    if env_password:
        return env_password
    if SERVICE_FILE.is_file():
        return json.loads(SERVICE_FILE.read_text()).get("password", "")
    return ""


def create_session(client):
    response = client.post("/api/session", json={})
    response.raise_for_status()
    return response.json()["data"]["id"]


def select_model(client, session_id):
    response = client.post(
        f"/api/session/{session_id}/model",
        json={"model": {"providerID": PROVIDER_ID, "id": MODEL_ID}},
    )
    response.raise_for_status()
    return response.status_code


def send_message(client, session_id, text):
    response = client.post(f"/api/session/{session_id}/prompt", json={"text": text})
    response.raise_for_status()
    body = response.json()
    return body.get("data", {}).get("id")


def extract_text(message):
    parts = []
    for part in message.get("content", []):
        if part.get("type") == "text":
            value = part.get("text")
            if value:
                parts.append(value)
    return "\n".join(parts)


def latest_completed_assistant(client, session_id):
    response = client.get(
        f"/api/session/{session_id}/message",
        params={"type": "assistant", "order": "desc"},
    )
    response.raise_for_status()
    for message in response.json().get("data", []):
        if message.get("type") != "assistant":
            continue
        if message.get("time", {}).get("completed") is not None:
            return message
    return None


def wait_for_reply(client, session_id):
    deadline = time.monotonic() + REPLY_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        message = latest_completed_assistant(client, session_id)
        if message is not None:
            return extract_text(message)
        time.sleep(POLL_INTERVAL_SECONDS)
    return None


def run():
    auth = httpx.BasicAuth(SERVER_USERNAME, resolve_password())
    with httpx.Client(base_url=BASE_URL, timeout=REQUEST_TIMEOUT_SECONDS, auth=auth) as client:
        session_id = create_session(client)
        print(f"session: {session_id}")

        status = select_model(client, session_id)
        print(f"model {PROVIDER_ID}/{MODEL_ID} selected (status {status})")

        message_id = send_message(client, session_id, PROMPT)
        print(f"message sent (id {message_id})")

        reply = wait_for_reply(client, session_id)
        if reply is None:
            print(f"no completed reply within {REPLY_TIMEOUT_SECONDS:.0f}s")
            return 1

        print(f"\n{PROVIDER_ID}/{MODEL_ID} reply:\n{reply}")
        return 0


def main():
    try:
        return run()
    except httpx.ConnectError:
        print(
            f"could not connect to {BASE_URL}; start the server with 'opencode serve' on port 4096"
        )
        return 1
    except httpx.HTTPStatusError as error:
        print(f"request failed: {error.response.status_code} {error.response.text}")
        return 1
    except httpx.HTTPError as error:
        print(f"http error: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
