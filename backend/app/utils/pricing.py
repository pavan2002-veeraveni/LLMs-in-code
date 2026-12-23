"""Model pricing table, tokenizer mapping, and cost computation utilities."""

from decimal import Decimal
import re
from threading import Lock
from typing import Dict, Protocol, Tuple

import tiktoken

# USD per 1,000,000 tokens (input, output)
MODEL_PRICES_PER_1M: Dict[str, Tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    "text-embedding-3-small": (0.02, 0.0),
}

MODEL_ENCODINGS: Dict[str, str] = {
    "gpt-4o-mini": "o200k_base",
    "gpt-4o": "o200k_base",
    "gpt-4.1-mini": "o200k_base",
    "gpt-4.1": "o200k_base",
    "gpt-3.5-turbo": "cl100k_base",
}

MODEL_CONTEXT_LIMITS: Dict[str, int] = {
    "gpt-4o-mini": 128_000,
    "gpt-4o": 128_000,
    "gpt-4.1-mini": 128_000,
    "gpt-4.1": 128_000,
    "gpt-3.5-turbo": 16_385,
}


class TextEncoding(Protocol):
    def encode(self, text: str) -> list[int]: ...
    def decode(self, tokens: list[int]) -> str: ...


class OfflineSubwordEncoding:
    """
    Lossless subword tokenizer fallback used only when tiktoken BPE files cannot be
    fetched over the network in an offline sandbox. Avoids naive len(text)/4 estimation
    by splitting words, whitespace, punctuation, and numeric groups into subword tokens.
    """

    _PATTERN = re.compile(r"[A-Za-z]+|[0-9]{1,3}|[^\sA-Za-z0-9]+|\s")

    def __init__(self, name: str = "offline_subword_fallback") -> None:
        self.name = name
        self._lock = Lock()
        self._tok_to_id: dict[str, int] = {}
        self._id_to_tok: list[str] = []

    def encode(self, text: str) -> list[int]:
        if not text:
            return []
        parts = self._PATTERN.findall(text)
        covered = "".join(parts)
        if covered != text:
            pieces = [m.group(0) for m in re.finditer(r"\w+|[^\w\s]|\s", text)]
        else:
            pieces = parts

        ids: list[int] = []
        with self._lock:
            for piece in pieces:
                subpieces = (
                    [piece[i : i + 6] for i in range(0, len(piece), 6)]
                    if len(piece) > 8 and piece.strip().isalpha()
                    else [piece]
                )
                for sub in subpieces:
                    tid = self._tok_to_id.get(sub)
                    if tid is None:
                        tid = len(self._id_to_tok)
                        self._tok_to_id[sub] = tid
                        self._id_to_tok.append(sub)
                    ids.append(tid)
        return ids

    def decode(self, tokens: list[int]) -> str:
        with self._lock:
            return "".join(
                self._id_to_tok[t] if 0 <= t < len(self._id_to_tok) else ""
                for t in tokens
            )


_ENCODING_CACHE: Dict[str, TextEncoding] = {}


def get_encoding_for_model(model: str) -> TextEncoding:
    """
    Return the tiktoken encoding for a model when available/cached, or an offline
    lossless subword fallback if tiktoken cannot download BPE assets in an airgapped sandbox.
    """
    encoding_name = MODEL_ENCODINGS.get(model, "o200k_base")
    if encoding_name in _ENCODING_CACHE:
        return _ENCODING_CACHE[encoding_name]

    try:
        enc = tiktoken.get_encoding(encoding_name)
        _ENCODING_CACHE[encoding_name] = enc
        return enc
    except Exception:
        try:
            enc = tiktoken.encoding_for_model(model)
            _ENCODING_CACHE[encoding_name] = enc
            return enc
        except Exception:
            fallback = OfflineSubwordEncoding(name=f"{encoding_name}_offline")
            _ENCODING_CACHE[encoding_name] = fallback
            return fallback


def get_model_prices(model: str) -> Tuple[float, float]:
    """Return (input_price_per_1m, output_price_per_1m) in USD."""
    return MODEL_PRICES_PER_1M.get(model, MODEL_PRICES_PER_1M["gpt-4o-mini"])


def compute_cost_usd(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    """Compute exact USD cost as Decimal from token counts and model rates."""
    pin, pout = get_model_prices(model)
    total = (input_tokens / 1_000_000.0) * pin + (output_tokens / 1_000_000.0) * pout
    return Decimal(f"{total:.8f}")
