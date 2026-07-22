from __future__ import annotations

from abc import ABC, abstractmethod


class InterviewAdapter(ABC):
    @abstractmethod
    def next_questions(
        self, public_profile: dict, transcript: list[dict], mode: str, skill_text: str
    ) -> list[str]:
        """Return one to three questions without access to hidden truth."""
