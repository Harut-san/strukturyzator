from __future__ import annotations

import json
from typing import Any, get_args

from dotenv import load_dotenv
from openai import OpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from src.schema import LLMJobExtraction, SkillName

load_dotenv()


class LLMClient:
    def __init__(self, model: str = "gpt-4.1-mini") -> None:
        self.model = model
        self.client = OpenAI()
        self.allowed_skills = [s for s in get_args(SkillName) if s != "Other"]
        self._instructor_client: Any | None = None

        # Prefer Instructor for strict schema-enforced extraction.
        try:
            import instructor  # type: ignore

            self._instructor_client = instructor.from_openai(self.client)
        except Exception:
            self._instructor_client = None

    def _build_messages(self, raw_title: str, raw_description: str) -> list[dict[str, str]]:
        skills_str = ", ".join(self.allowed_skills)
        system = (
            "You extract structured job information. "
            "Return data matching the provided Pydantic schema exactly. "
            "Use only schema fields and valid Literal enum values; do not invent fields. "
            "seniority_level must be one of: Intern, Junior, Mid-Level, Senior, Lead, Staff, Principal, Manager, Director, Executive, or null when unclear. "
            "salary_min and salary_max must be numbers or null. "
            "salary_currency should be uppercase code like PLN/EUR/USD or null. "
            "salary_period must be one of: hour, month, year, or null. "
            "city and country must be strings or null. "
            "remote_mode must be one of: onsite, hybrid, remote, unknown. "
            "is_management is true only for people-management roles (manager/director/vp/head/chief), "
            "false for technical leadership without HR responsibility. "
            "is_research is true for research-focused roles. "
            "is_consulting is true for consulting/client-facing roles. "
            "is_operations is true for DevOps/MLOps/operations roles. "
            "is_contractor is true for contract/freelance/B2B/fixed-term roles. "
            "Extract only from provided title/description text; do not guess missing money/location. "
            "skills must contain values only from this list: "
            f"{skills_str}. If none match, return an empty list."
        )
        user = (
            f"raw_title: {raw_title}\n"
            f"raw_description: {raw_description}\n"
            "Normalize title by removing seniority/location/contract noise."
        )
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type((ValueError, json.JSONDecodeError)),
    )
    def extract(self, raw_title: str, raw_description: str = "") -> LLMJobExtraction:
        messages = self._build_messages(raw_title=raw_title, raw_description=raw_description)

        if self._instructor_client is not None:
            return self._instructor_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0,
                response_model=LLMJobExtraction,
                max_retries=2,
            )

        # Fallback path: plain JSON mode + BaseModel validation.
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("LLM response is not a JSON object")
        return LLMJobExtraction.model_validate(data)
