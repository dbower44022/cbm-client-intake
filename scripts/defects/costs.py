"""Which Claude model the program uses, and what it costs: the one place.

Read on 01-01-27 from Anthropic's documentation:

- prices: https://platform.claude.com/docs/en/about-claude/pricing
- the usage of an answer, and that the three input figures add up:
  https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- counting before a call is free and an estimate that "might differ by a small
  amount": https://platform.claude.com/docs/en/build-with-claude/token-counting

A model that is not in :data:`PRICES` is refused, never guessed: an unknown
price would make the ceiling worthless.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

MODEL = "claude-opus-5-6"
#: This model's own default, named because the default differs between models.
EFFORT = "medium"
#: The most one answer may hold, thinking included.
MAX_TOKENS = 32_000
#: An answer shorter than this cannot hold a plan or a file.
LEAST_TOKENS = 6_000


@dataclass(frozen=True)
class Price:
    """Dollars for a million tokens."""
    fresh: float          # input not in the cache
    write: float          # written to the cache for 5 minutes
    write_hour: float     # written to the cache for an hour
    read: float           # read from the cache
    output: float


PRICES = {"claude-opus-5-6": Price(4.0, 5.0, 8.0, 0.20, 20.0),
          "claude-sonnet-5-6": Price(2.0, 2.5, 4.0, 0.10, 10.0)}

#: Room for the difference between a count and the bill.
COUNT_MARGIN = 1.03
COUNT_EXTRA = 1_000


def price(model: str) -> Price:
    if model not in PRICES:
        raise ValueError(f"No price is known for {model}. Add it to scripts/defects/costs.py first.")
    return PRICES[model]


def _up(dollars: float) -> float:
    """Rounded up to a hundredth of a cent, so that rounding never hides money."""
    return math.ceil(round(dollars * 10_000, 6)) / 10_000


def cost(model: str, usage: Any) -> float:
    """What one answer cost, from its own ``usage``."""
    p = price(model)
    made = getattr(usage, "cache_creation_input_tokens", None) or 0
    hour = getattr(getattr(usage, "cache_creation", None), "ephemeral_1h_input_tokens", None) or 0
    return _up(((usage.input_tokens or 0) * p.fresh + max(0, made - hour) * p.write + hour * p.write_hour
                + (getattr(usage, "cache_read_input_tokens", None) or 0) * p.read
                + (usage.output_tokens or 0) * p.output) / 1_000_000)


def most(model: str, counted: int, max_tokens: int) -> float:
    """The most the next call can cost: nothing read from the cache, all of it
    written there, and an answer as long as it may be."""
    p = price(model)
    return _up(((counted * COUNT_MARGIN + COUNT_EXTRA) * max(p.fresh, p.write) + max_tokens * p.output) / 1_000_000)


def room(model: str, counted: int, left: float) -> int:
    """How long the next answer may be so that the call cannot pass what is
    left; 0 when even a short one could."""
    p = price(model)
    after = left - most(model, counted, 0)
    tokens = int(after * 1_000_000 / p.output)
    return min(MAX_TOKENS, tokens) if tokens >= LEAST_TOKENS else 0
