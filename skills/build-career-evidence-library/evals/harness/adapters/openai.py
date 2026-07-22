from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from ..config import DEFAULT_MODEL
from .base import InterviewAdapter


class OpenAIAdapter(InterviewAdapter):
    """Minimal Responses API adapter; hidden truth is never included in input."""

    def __init__(self, model=None):
        self.model = model or os.environ.get("OPENAI_MODEL", DEFAULT_MODEL)
        self.api_key = os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for --adapter openai")

    def next_questions(self, public_profile, transcript, mode, skill_text):
        instruction = (
            "Conduct a Chinese career evidence interview. Ask 1-3 concise questions and return only a JSON array of strings. "
            "Never invent facts or numbers."
        )
        if mode == "skill":
            instruction += " Follow this Skill:\n" + skill_text
        payload = {
            "model": self.model,
            "instructions": instruction,
            "input": json.dumps(
                {"public_profile": public_profile, "transcript": transcript}, ensure_ascii=False
            ),
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode(),
            method="POST",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = json.load(response)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"OpenAI Responses API failed with HTTP {exc.code}") from exc
        text = "".join(
            part.get("text", "")
            for item in body.get("output", [])
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        )
        questions = json.loads(text)
        if not isinstance(questions, list) or not all(isinstance(item, str) for item in questions):
            raise RuntimeError("model did not return a JSON string array")
        return questions[:3]
