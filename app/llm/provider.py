import asyncio
from collections.abc import AsyncIterator
from typing import Protocol

import httpx

from app.core.exceptions import ProviderError, ProviderQuotaError

QUOTA_ERROR_TYPE = "provider.quota"


class LLMProvider(Protocol):
    def stream(self, prompt: str) -> AsyncIterator[str]: ...


def reply_error(error: dict) -> ProviderError:
    detail = error.get("message") or error.get("type") or "unknown error"
    if error.get("type") == QUOTA_ERROR_TYPE:
        return ProviderQuotaError(f"Language model quota exceeded: {detail}")
    return ProviderError(f"The language model returned an error: {detail}")


_FAKE_CHUNKS = [
    "***Prezentarea stării de fapt:***\n\n",
    "IOSUD-USVT are în structură componente organizatorice care funcționează pe baza ",
    "competențelor, atribuțiilor, proceselor și procedurilor adecvate, revizuite periodic. ",
    "Activitatea se desfășoară în conformitate cu regulamentele și metodologiile în vigoare.\n\n",
    "**Analiza stării de fapt**\n\n",
    "Analiza stării de fapt evidențiază că structurile și documentele existente ",
    "asigură respectarea standardului ARACIS.\n\n",
    "**Direcții viitoare de acțiune**\n\n",
    "În vederea menținerii și consolidării conformității cu standardele ARACIS, ",
    "se va continua revizuirea periodică a regulamentelor și procedurilor.\n",
]


class FakeProvider:
    async def stream(self, prompt: str) -> AsyncIterator[str]:
        for chunk in _FAKE_CHUNKS:
            await asyncio.sleep(0.05)
            yield chunk


class OpencodeProvider:
    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        provider_id: str,
        model: str,
    ):
        self._base_url = base_url
        self._auth = httpx.BasicAuth(username, password)
        self._provider_id = provider_id
        self._model = model
        self._poll_interval = 1.0
        self._reply_timeout = 120.0
        self._request_timeout = 30.0

    async def stream(self, prompt: str) -> AsyncIterator[str]:
        async with httpx.AsyncClient(
            base_url=self._base_url,
            auth=self._auth,
            timeout=self._request_timeout,
        ) as client:
            session_id = await self._create_session(client)
            await self._select_model(client, session_id)
            await self._send_prompt(client, session_id, prompt)
            reply = await self._wait_for_reply(client, session_id)
            yield reply

    async def _create_session(self, client: httpx.AsyncClient) -> str:
        try:
            response = await client.post("/api/session", json={})
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ProviderError(f"Failed to create opencode session: {error}")
        return response.json()["data"]["id"]

    async def _select_model(self, client: httpx.AsyncClient, session_id: str) -> None:
        try:
            response = await client.post(
                f"/api/session/{session_id}/model",
                json={"model": {"providerID": self._provider_id, "id": self._model}},
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ProviderError(f"Failed to select model: {error}")

    async def _send_prompt(
        self, client: httpx.AsyncClient, session_id: str, prompt: str
    ) -> None:
        try:
            response = await client.post(
                f"/api/session/{session_id}/prompt", json={"text": prompt}
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ProviderError(f"Failed to send prompt: {error}")

    async def _wait_for_reply(self, client: httpx.AsyncClient, session_id: str) -> str:
        deadline = asyncio.get_event_loop().time() + self._reply_timeout
        while asyncio.get_event_loop().time() < deadline:
            message = await self._latest_completed_assistant(client, session_id)
            if message is not None:
                return self._reply_text(message)
            await asyncio.sleep(self._poll_interval)
        raise ProviderError("Timed out waiting for opencode reply")

    async def _latest_completed_assistant(
        self, client: httpx.AsyncClient, session_id: str
    ) -> dict | None:
        try:
            response = await client.get(
                f"/api/session/{session_id}/message",
                params={"type": "assistant", "order": "desc"},
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ProviderError(f"Failed to read messages: {error}")
        for message in response.json().get("data", []):
            if message.get("type") != "assistant":
                continue
            if message.get("time", {}).get("completed") is not None:
                return message
        return None

    @classmethod
    def _reply_text(cls, message: dict) -> str:
        error = message.get("error")
        if error is not None or message.get("finish") == "error":
            raise reply_error(error or {})
        return cls._extract_text(message)

    @staticmethod
    def _extract_text(message: dict) -> str:
        parts = [
            part.get("text")
            for part in message.get("content", [])
            if part.get("type") == "text" and part.get("text")
        ]
        return "\n".join(parts)
