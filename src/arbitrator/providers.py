from __future__ import annotations

import asyncio
import json
import math
import re
import time
from abc import ABC, abstractmethod
from collections import Counter
from typing import Any

import httpx

from .config import Settings
from .models import Critique, Dimension, Issue, Severity


SEVERITY_WEIGHT = {
    Severity.LOW: 0.35,
    Severity.MEDIUM: 0.8,
    Severity.HIGH: 1.5,
    Severity.CRITICAL: 2.4,
}


class CriticProvider(ABC):
    name: str
    model: str

    @abstractmethod
    async def critique(self, dimension: Dimension, output: str, prompt: str | None, context: str | None) -> Critique:
        raise NotImplementedError


def _finalise(dimension: Dimension, issues: list[Issue], rationale: str, provider: str, model: str, started: float) -> Critique:
    penalty = sum(SEVERITY_WEIGHT[i.severity] for i in issues)
    score = max(1, min(5, round(5 - penalty)))
    confidence = min(0.98, 0.72 + 0.06 * len(issues)) if issues else 0.86
    return Critique(
        dimension=dimension,
        score=score,
        issues=issues,
        confidence=confidence,
        rationale=rationale,
        provider=provider,
        model=model,
        latency_ms=(time.perf_counter() - started) * 1000,
    )


class MockCriticProvider(CriticProvider):
    def __init__(self, model: str = "mock"):
        self.name, self.model = "mock", model

    async def critique(self, dimension: Dimension, output: str, prompt: str | None, context: str | None) -> Critique:
        started = time.perf_counter()
        await asyncio.sleep(0)
        if dimension == Dimension.FACTUAL_ACCURACY:
            return self._factual(output, context, started)
        if dimension == Dimension.LOGICAL_CONSISTENCY:
            return self._logic(output, started)
        return self._completeness(output, prompt, started)

    def _factual(self, output: str, context: str | None, started: float) -> Critique:
        issues: list[Issue] = []
        lower = output.lower()
        planted = [
            (r"capital of australia is sydney", "capital of Australia is Sydney", "Australia's capital is Canberra."),
            (r"water boils at 50\s*°?c", "water boils at 50°C", "At standard atmospheric pressure, water boils at about 100°C."),
            (r"earth has two moons", "Earth has two moons", "Earth has one natural satellite, the Moon."),
            (r"python was created in 2015", "Python was created in 2015", "Python was first released in the early 1990s."),
        ]
        for pattern, quote, correction in planted:
            if re.search(pattern, lower):
                issues.append(Issue(
                    quote=quote,
                    problem="The statement conflicts with a well-established fact.",
                    severity=Severity.CRITICAL,
                    recommendation=f"Correct or remove the claim. {correction}",
                    evidence=[correction],
                ))
        # Catch explicit self-contradictions such as "X is ... X is not ...".
        claims = re.findall(r"\b([A-Za-z][A-Za-z ]{1,35})\s+is\s+(not\s+)?([^.!?]{2,60})", output, flags=re.I)
        normalised: dict[str, set[bool]] = {}
        for subject, neg, _ in claims:
            key = " ".join(subject.lower().split())
            normalised.setdefault(key, set()).add(bool(neg))
        for subject, polarities in normalised.items():
            if len(polarities) > 1:
                issues.append(Issue(
                    quote=subject,
                    problem="The output makes both positive and negative claims about the same subject.",
                    severity=Severity.HIGH,
                    recommendation="Resolve the contradiction and retain only the supported statement.",
                ))
        if context:
            important = [token for token, count in Counter(re.findall(r"\b[a-zA-Z]{5,}\b", context.lower())).most_common(12)]
            unsupported_numbers = [n for n in re.findall(r"\b\d+(?:\.\d+)?%?\b", output) if n not in context]
            if unsupported_numbers:
                issues.append(Issue(
                    quote=unsupported_numbers[0],
                    problem="A numeric claim does not appear in the supplied context.",
                    severity=Severity.HIGH,
                    recommendation="Verify the number against the source context or mark it as an estimate.",
                ))
        rationale = "Checked planted factual contradictions, internal claim conflicts, and unsupported numeric claims."
        return _finalise(Dimension.FACTUAL_ACCURACY, issues, rationale, self.name, self.model, started)

    def _logic(self, output: str, started: float) -> Critique:
        issues: list[Issue] = []
        lower = output.lower()
        invalid_patterns = [
            ("some animals are dogs. therefore all cats are dogs", "The conclusion does not follow from the premises."),
            ("because it is true", "The reasoning is circular and uses the conclusion as its own support."),
            ("everyone agrees", "Popularity is not evidence that the conclusion is true."),
        ]
        for phrase, problem in invalid_patterns:
            if phrase in lower:
                issues.append(Issue(
                    quote=phrase,
                    problem=problem,
                    severity=Severity.HIGH,
                    recommendation="Replace the invalid inference with premises that directly support the conclusion.",
                ))
        sentences = [s.strip().lower() for s in re.split(r"[.!?]+", output) if s.strip()]
        if "therefore" in lower and len(sentences) <= 2 and not any(marker in lower for marker in ["because", "since", "given", "premise", "evidence"]):
            issues.append(Issue(
                quote="therefore",
                problem="A conclusion is asserted without an explicit supporting premise or evidence chain.",
                severity=Severity.MEDIUM,
                recommendation="State the relevant premises and show how they support the conclusion.",
            ))
        if len(sentences) != len(set(sentences)) and len(sentences) > 2:
            issues.append(Issue(
                quote=next(s for s in sentences if sentences.count(s) > 1)[:100],
                problem="The reasoning repeats a claim rather than adding support.",
                severity=Severity.LOW,
                recommendation="Remove repetition and add evidence or a distinct reasoning step.",
            ))
        rationale = "Assessed premise-to-conclusion support, circularity, contradiction, and repetition."
        return _finalise(Dimension.LOGICAL_CONSISTENCY, issues, rationale, self.name, self.model, started)

    def _completeness(self, output: str, prompt: str | None, started: float) -> Critique:
        issues: list[Issue] = []
        if len(output.split()) < 12:
            issues.append(Issue(
                quote=output[:120],
                problem="The response is too brief to provide a complete treatment.",
                severity=Severity.MEDIUM,
                recommendation="Add the missing explanation, constraints, and requested details.",
            ))
        if prompt:
            clauses = [c.strip() for c in re.split(r"\?|;|\band\b|\bthen\b", prompt, flags=re.I) if len(c.split()) >= 3]
            output_tokens = set(re.findall(r"\b[a-zA-Z]{4,}\b", output.lower()))
            missed = []
            for clause in clauses[:8]:
                keywords = {w.lower() for w in re.findall(r"\b[a-zA-Z]{5,}\b", clause)}
                if keywords and not (keywords & output_tokens):
                    missed.append(clause)
            if missed:
                issues.append(Issue(
                    quote=missed[0][:160],
                    problem="The response appears not to address this part of the original request.",
                    severity=Severity.HIGH if len(missed) > 1 else Severity.MEDIUM,
                    recommendation="Address each requested part explicitly, preferably with matching headings.",
                    evidence=[f"Potentially missed prompt part: {m}" for m in missed[:3]],
                ))
        rationale = "Compared the response against prompt parts and minimum explanatory coverage."
        return _finalise(Dimension.COMPLETENESS, issues, rationale, self.name, self.model, started)


class InstructorCriticProvider(CriticProvider):
    """Structured multi-provider client powered by Instructor and Pydantic."""
    def __init__(self, provider_model: str, api_key: str | None = None):
        import instructor
        kwargs = {"async_client": True}
        if api_key:
            kwargs["api_key"] = api_key
        self.client = instructor.from_provider(provider_model, **kwargs)
        self.name = provider_model.split("/", 1)[0]
        self.model = provider_model

    async def critique(self, dimension: Dimension, output: str, prompt: str | None, context: str | None) -> Critique:
        started = time.perf_counter()
        system = {
            Dimension.FACTUAL_ACCURACY: "Audit factual accuracy and internal factual consistency. Do not invent evidence.",
            Dimension.LOGICAL_CONSISTENCY: "Audit reasoning, premise support, contradictions, and invalid inference.",
            Dimension.COMPLETENESS: "Audit whether every part of the request is addressed with sufficient detail.",
        }[dimension]
        critique = await self.client.create(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"ORIGINAL PROMPT:\n{prompt or '(not provided)'}\nCONTEXT:\n{context or '(not provided)'}\nOUTPUT TO AUDIT:\n{output}"},
            ],
            response_model=Critique,
            max_retries=2,
        )
        critique.dimension = dimension
        critique.provider = self.name
        critique.model = self.model
        critique.latency_ms = (time.perf_counter() - started) * 1000
        return critique


class OllamaCriticProvider(CriticProvider):
    def __init__(self, model: str, base_url: str, timeout: float):
        self.name, self.model = "ollama", model
        self.base_url, self.timeout = base_url.rstrip("/"), timeout

    async def critique(self, dimension: Dimension, output: str, prompt: str | None, context: str | None) -> Critique:
        started = time.perf_counter()
        instruction = f"Audit the output for {dimension.value}. Return only data matching the supplied JSON schema."
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "format": Critique.model_json_schema(),
                    "messages": [
                        {"role": "system", "content": instruction},
                        {"role": "user", "content": f"PROMPT:\n{prompt or '(none)'}\nCONTEXT:\n{context or '(none)'}\nOUTPUT:\n{output}"},
                    ],
                },
            )
            response.raise_for_status()
        critique = Critique.model_validate_json(response.json()["message"]["content"])
        critique.dimension = dimension
        critique.provider, critique.model = self.name, self.model
        critique.latency_ms = (time.perf_counter() - started) * 1000
        return critique


def provider_from_spec(spec: str, settings: Settings) -> CriticProvider:
    if spec.startswith("mock/") or spec == "mock":
        return MockCriticProvider(spec.split("/", 1)[-1])
    if spec.startswith("ollama/"):
        return OllamaCriticProvider(spec.split("/", 1)[1], settings.ollama_base_url, settings.request_timeout_seconds)
    if spec.startswith("openai/"):
        return InstructorCriticProvider(spec, settings.openai_api_key)
    if spec.startswith("anthropic/"):
        return InstructorCriticProvider(spec, settings.anthropic_api_key)
    raise ValueError(f"Unsupported provider specification: {spec}")
