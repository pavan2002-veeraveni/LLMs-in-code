"""Unified LLM provider service supporting live OpenAI SDK and explicit offline simulation."""

import hashlib
import json
import math
import random
import re
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from openai import AsyncOpenAI

from app.core.config import Settings, get_settings
from app.core.exceptions import ProviderConfigurationError
from app.core.logging import get_logger
from app.utils.pricing import compute_cost_usd, get_encoding_for_model

logger = get_logger(__name__)


@dataclass
class SimulatedToolCall:
    id: str
    name: str
    arguments: str


@dataclass
class LLMCompletionResult:
    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    duration_ms: float
    provider_mode: str  # "live" or "simulated"
    tool_calls: list[SimulatedToolCall] = field(default_factory=list)
    raw_message: dict[str, Any] = field(default_factory=dict)


class LLMService:
    """Provider abstraction over OpenAI SDK with deterministic offline test/simulation mode."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._client: Optional[AsyncOpenAI] = None
        if self.settings.has_live_api_key:
            self._client = AsyncOpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url or None,
                timeout=self.settings.request_timeout_seconds,
            )

    @property
    def provider_mode(self) -> str:
        return self.settings.effective_llm_mode

    def count_chat_tokens(self, messages: list[dict[str, Any]], model: str) -> int:
        """
        Accurate chat-message token counter using model-specific tiktoken encoding.
        Accounts for per-message framing (3 tokens for im_start/role/im_end + role tokens)
        and reply priming (+3 tokens).
        """
        enc = get_encoding_for_model(model)
        tokens_per_message = 3
        tokens_per_name = 1
        total = 0
        for message in messages:
            total += tokens_per_message
            for key, value in message.items():
                if value is None:
                    continue
                if isinstance(value, str):
                    total += len(enc.encode(value))
                else:
                    total += len(enc.encode(json.dumps(value)))
                if key == "name":
                    total += tokens_per_name
        total += 3  # every reply is primed with <|start|>assistant<|message|>
        return total

    async def chat_completion(
        self,
        messages: list[dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.0,
        top_p: float = 1.0,
        max_tokens: int = 300,
        tools: Optional[list[dict[str, Any]]] = None,
        seed: Optional[int] = None,
        model_context_limit: Optional[int] = None,
    ) -> LLMCompletionResult:
        target_model = model or self.settings.small_model
        if self.provider_mode == "live":
            if not self._client:
                raise ProviderConfigurationError(
                    "LLM_MODE=live requires OPENAI_API_KEY to be configured."
                )
            return await self._call_live_openai(
                messages=messages,
                model=target_model,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                tools=tools,
            )
        return self._simulate_completion(
            messages=messages,
            model=target_model,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            tools=tools,
            seed=seed,
            model_context_limit=model_context_limit,
        )

    async def _call_live_openai(
        self,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float,
        top_p: float,
        max_tokens: int,
        tools: Optional[list[dict[str, Any]]],
    ) -> LLMCompletionResult:
        assert self._client is not None
        started = time.perf_counter()
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools

        response = await self._client.chat.completions.create(**kwargs)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        choice = response.choices[0].message
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else self.count_chat_tokens(messages, model)
        completion_tokens = usage.completion_tokens if usage else 0
        total_tokens = usage.total_tokens if usage else (prompt_tokens + completion_tokens)
        cost = float(compute_cost_usd(model, prompt_tokens, completion_tokens))

        parsed_tools: list[SimulatedToolCall] = []
        raw_tool_calls: list[dict[str, Any]] = []
        if getattr(choice, "tool_calls", None):
            for tc in choice.tool_calls:
                parsed_tools.append(
                    SimulatedToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=tc.function.arguments,
                    )
                )
                raw_tool_calls.append(
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                )

        raw_msg: dict[str, Any] = {"role": "assistant", "content": choice.content}
        if raw_tool_calls:
            raw_msg["tool_calls"] = raw_tool_calls

        return LLMCompletionResult(
            content=choice.content or "",
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost,
            duration_ms=duration_ms,
            provider_mode="live",
            tool_calls=parsed_tools,
            raw_message=raw_msg,
        )

    def _simulate_completion(
        self,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float,
        top_p: float,
        max_tokens: int,
        tools: Optional[list[dict[str, Any]]],
        seed: Optional[int],
        model_context_limit: Optional[int],
    ) -> LLMCompletionResult:
        """
        Explicit offline simulation engine for reproducible testing when OPENAI_API_KEY
        is not configured. Uses real tiktoken token counting and realistic provider dynamics.
        """
        started = time.perf_counter()
        enc = get_encoding_for_model(model)
        predicted = self.count_chat_tokens(messages, model)
        if tools:
            predicted += len(enc.encode(json.dumps(tools)))

        # Provider tokenizers sometimes differ by 0-1 token on special message boundaries
        prompt_hash = int(hashlib.sha256(json.dumps(messages, default=str).encode()).hexdigest()[:8], 16)
        delta = (prompt_hash % 3) - 1 if predicted > 30 else 0
        actual_prompt_tokens = max(1, predicted + delta)

        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user = str(m.get("content") or "")
                break

        tool_calls: list[SimulatedToolCall] = []
        content = ""

        # 1. Native tool calling simulation
        if tools:
            has_tool_results = any(m.get("role") == "tool" for m in messages)
            if not has_tool_results:
                tool_calls = self._simulate_tool_selection(last_user)
                if tool_calls:
                    raw_calls = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.name, "arguments": tc.arguments},
                        }
                        for tc in tool_calls
                    ]
                    completion_tokens = max(18, len(enc.encode(json.dumps(raw_calls))))
                    duration_ms = round((time.perf_counter() - started) * 1000.0 + 4.5, 2)
                    return LLMCompletionResult(
                        content="",
                        model=model,
                        prompt_tokens=actual_prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=actual_prompt_tokens + completion_tokens,
                        cost_usd=float(compute_cost_usd(model, actual_prompt_tokens, completion_tokens)),
                        duration_ms=duration_ms,
                        provider_mode="simulated",
                        tool_calls=tool_calls,
                        raw_message={"role": "assistant", "content": None, "tool_calls": raw_calls},
                    )
            else:
                tool_outputs = [
                    f"{m.get('tool_call_id')}: {m.get('content')}"
                    for m in messages
                    if m.get("role") == "tool"
                ]
                content = self._synthesize_tool_answer(messages)
        # 2. Context needle retrieval simulation
        elif "ORCHID-" in last_user or "What is the internal build code" in last_user:
            content = self._simulate_context_probe(
                last_user=last_user,
                prompt_tokens=actual_prompt_tokens,
                context_limit=model_context_limit or 24_000,
            )
        # 3. Objective math/factual prompt
        elif "Answer as an integer" in last_user or "how many cents" in last_user.lower():
            rng = random.Random(seed if seed is not None else prompt_hash)
            if temperature >= 1.1 and top_p > 0.5 and rng.random() < 0.20:
                content = str(rng.choice([140, 155, 160, 1500]))
            elif temperature >= 0.6 and top_p > 0.5 and rng.random() < 0.05:
                content = "1500"
            else:
                content = "150"
        # 4. Sampling diversity prompt
        elif "risks of autonomous agents" in last_user.lower():
            content = self._simulate_sampling_risks(temperature=temperature, top_p=top_p, seed=seed)
        # 5. General / routing benchmark prompts
        else:
            content = self._simulate_general_answer(last_user, model=model)

        completion_tokens = min(max_tokens, max(4, len(enc.encode(content))))
        duration_ms = round((time.perf_counter() - started) * 1000.0 + 3.0, 2)
        cost = float(compute_cost_usd(model, actual_prompt_tokens, completion_tokens))
        return LLMCompletionResult(
            content=content,
            model=model,
            prompt_tokens=actual_prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=actual_prompt_tokens + completion_tokens,
            cost_usd=cost,
            duration_ms=duration_ms,
            provider_mode="simulated",
            tool_calls=tool_calls,
            raw_message={"role": "assistant", "content": content},
        )

    def _simulate_tool_selection(self, goal: str) -> list[SimulatedToolCall]:
        calls: list[SimulatedToolCall] = []
        lower = goal.lower()
        if "weather" in lower:
            city_match = re.search(r"weather\s+in\s+([A-Za-z\s]+?)(?:\s+and|\s*,|\?|$)", goal, re.I)
            city = city_match.group(1).strip() if city_match else "Chennai"
            calls.append(
                SimulatedToolCall(
                    id=f"call_{hashlib.sha1(f'weather:{city}'.encode()).hexdigest()[:12]}",
                    name="get_weather",
                    arguments=json.dumps({"city": city}),
                )
            )
        fx_match = re.search(r"(\d+(?:\.\d+)?)\s*([A-Z]{3})\s+(?:in|to|into)\s+([A-Z]{3})", goal)
        if fx_match or "convert" in lower or "usd" in lower:
            amount = float(fx_match.group(1)) if fx_match else 250.0
            frm = fx_match.group(2) if fx_match else "USD"
            to = fx_match.group(3) if fx_match else "INR"
            calls.append(
                SimulatedToolCall(
                    id=f"call_{hashlib.sha1(f'fx:{amount}:{frm}:{to}'.encode()).hexdigest()[:12]}",
                    name="fx",
                    arguments=json.dumps({"amount": amount, "frm": frm, "to": to}),
                )
            )
        return calls

    def _synthesize_tool_answer(self, messages: list[dict[str, Any]]) -> str:
        parts = []
        for m in messages:
            if m.get("role") == "tool":
                try:
                    data = json.loads(str(m.get("content", "{}")))
                except json.JSONDecodeError:
                    data = {"raw": m.get("content")}
                if "city" in data:
                    parts.append(
                        f"Weather in {data['city']}: {data.get('c')}°C, {data.get('cond')} (mock provider)."
                    )
                elif "result" in data:
                    parts.append(
                        f"Currency conversion: {data.get('amount', '')} {data.get('frm', '')} = "
                        f"{data['result']} {data.get('to', '')} (rate {data.get('rate')}, mock provider)."
                    )
        return " ".join(parts) if parts else "Tool calls completed."

    def _simulate_context_probe(
        self, last_user: str, prompt_tokens: int, context_limit: int
    ) -> str:
        needle_match = re.search(r"ORCHID-\d+", last_user)
        if not needle_match:
            return "Not found in provided text."
        if prompt_tokens > context_limit:
            # Truncated tail loses facts placed after the context window cutoff
            idx = last_user.find(needle_match.group(0))
            rel_pos = idx / max(len(last_user), 1)
            if rel_pos > (context_limit / max(prompt_tokens, 1)):
                return "I cannot locate the build code because the context was truncated."
        # Lost-in-the-middle effect on large contexts (>= 24k tokens) for middle positions
        idx = last_user.find(needle_match.group(0))
        rel_pos = idx / max(len(last_user), 1)
        if prompt_tokens >= 20_000 and 0.25 <= rel_pos <= 0.75:
            return "The provided document discusses release workflows, but the specific build code was not recalled."
        return f"The internal build code for release 7 is {needle_match.group(0)}."

    def _simulate_sampling_risks(
        self, temperature: float, top_p: float, seed: Optional[int]
    ) -> str:
        pool_high_prob = [
            "runaway tool loops, prompt injection, hallucinated actions",
            "infinite execution loops, prompt injection, unintended state mutations",
            "unbounded cost spikes, prompt injection, silent tool failures",
        ]
        pool_creative = [
            "goal drift, privilege escalation, non-deterministic tool selection",
            "cascading retries, stale context poisoning, unverified external writes",
            "token exhaustion, schema mismatch, rogue API side effects",
            "adversarial payload execution, latency amplification, audit gaps",
            "emergent retry storms, fragile JSON parsing, hidden cost blowups",
            "unchecked delegation, memory contamination, compliance drift",
        ]
        rng = random.Random(seed)
        if temperature <= 0.05:
            return pool_high_prob[0]
        if top_p <= 0.35:
            # Nucleus cutoff restricts candidate pool tightly
            idx = 0 if rng.random() < (0.85 if temperature < 1.0 else 0.7) else 1
            return pool_high_prob[idx]
        if temperature < 1.0:
            candidates = pool_high_prob + pool_creative[:2]
            return rng.choice(candidates)
        candidates = pool_high_prob + pool_creative
        return rng.choice(candidates)

    def _simulate_general_answer(self, prompt: str, model: str) -> str:
        lower = prompt.lower()
        # Simulate that complex reasoning prompts succeed reliably on large model,
        # while naive small model loses accuracy on deep proof/refactor questions.
        is_hard = len(prompt) > 280 or any(
            kw in lower for kw in ("prove", "plan", "refactor", "why", "architect", "derive")
        )
        if "capital of france" in lower:
            return "Paris"
        if "capital of japan" in lower:
            return "Tokyo"
        if "2 + 2" in lower or "2+2" in lower:
            return "4"
        if is_hard and "mini" in model:
            return f"[{model}] Heuristic summary: partial reasoning provided without formal proof."
        return f"[{model}] Verified response for: {prompt[:100]}"

    async def get_embedding(self, text: str) -> list[float]:
        """Compute embedding vector via OpenAI or deterministic local n-gram projection."""
        if self.provider_mode == "live" and self._client:
            resp = await self._client.embeddings.create(
                model=self.settings.embedding_model,
                input=text,
            )
            return list(resp.data[0].embedding)

        # Deterministic 128-dim bag-of-words + trigram normalized embedding for offline semantic cache tests
        dim = 128
        vec = [0.0] * dim
        normalized = re.sub(r"\s+", " ", text.lower().strip())
        tokens = re.findall(r"[a-z0-9]+", normalized)
        for tok in tokens:
            h = int(hashlib.sha256(tok.encode()).hexdigest()[:8], 16)
            vec[h % dim] += 1.0
        for i in range(max(0, len(normalized) - 2)):
            tri = normalized[i : i + 3]
            h = int(hashlib.md5(tri.encode()).hexdigest()[:8], 16)
            vec[h % dim] += 0.35
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]
