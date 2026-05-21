from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from job_agent.config import AppConfig


JSON_REPAIR_SYSTEM_PROMPT = """You repair malformed JSON.
Return only valid JSON. Do not include markdown fences or explanations."""


class LLMClient:
    def __init__(self, config: AppConfig) -> None:
        self.model_name = config.model_name
        self.client = OpenAI(
            api_key=config.openai_api_key,
            base_url=config.openai_base_url,
        )

    def complete_text(self, system_prompt: str, user_prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("LLM returned an empty response.")
        return content.strip()

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        content = self._complete_json_text(system_prompt, user_prompt)
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            repaired_content = self.complete_text(JSON_REPAIR_SYSTEM_PROMPT, content)
            parsed = json.loads(repaired_content)

        if not isinstance(parsed, dict):
            raise ValueError("LLM JSON response must be an object.")
        return parsed

    def _complete_json_text(self, system_prompt: str, user_prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
        except Exception:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": f"{system_prompt}\nReturn only valid JSON.",
                    },
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
            )

        content = response.choices[0].message.content
        if not content:
            raise ValueError("LLM returned an empty JSON response.")
        return content.strip()

