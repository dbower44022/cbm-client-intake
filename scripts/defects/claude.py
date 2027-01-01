"""One conversation with Claude, and the ceiling that holds over it.

**How Claude is called, and why.** The Messages API, with a loop of the
program's own (Anthropic's *manual loop*). Managed Agents run in Anthropic's
containers, and DR2 puts the work on Doug's computer. The Claude Agent SDK
brings a shell, file and web tools that would have to be taken away one by one;
here Claude has the tools in ``tools.py`` and nothing else exists. The SDK's
tool runner sends the next call by itself; here each call is first counted and
may be refused. Sources, read 01-01-27:
https://platform.claude.com/docs/en/build-with-claude/token-counting,
https://platform.claude.com/docs/en/about-claude/pricing,
https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback and
https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks.

**The ceiling stops a run before the call that could pass it.** Each request is
counted first (free), priced as if nothing came from the cache and the answer
were as long as allowed, and the answer's length is cut to what is left. When
not even a short answer fits, no call is made. A call whose answer was lost
counts at that highest price.

The conversation only ever grows: this model refuses a history that was edited.
A refusal by Anthropic's safety classifiers ends the run with its reason; no
other model is tried, because its price and its rules would be different.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

import anthropic

from . import costs
from .tools import Toolbox

WAITS = (15, 60, 180)
#: With this part of the ceiling left, Claude is told to finish.
LAST_PART = 0.2


@dataclass
class Ending:
    finished: bool            # a result was accepted
    why: str = ""             # when not
    so_far: str = ""          # Claude's last words


class Talk:
    def __init__(self, client: Any, box: Toolbox, system: str, first: str, ceiling: float, tell: Callable[[float], bool],
                 model: str = costs.MODEL, sleep: Callable[[float], None] = time.sleep) -> None:
        costs.price(model)
        self._client, self._box, self._ceiling, self._tell, self._model, self._sleep = client, box, ceiling, tell, model, sleep
        self._system = [{"type": "text", "text": system}]
        self._messages: list[dict[str, Any]] = [{"role": "user", "content": first}]
        self._tools = box.described()
        self.spent = 0.0
        self.so_far = ""

    def _request(self) -> dict[str, Any]:
        return {"model": self._model, "system": self._system, "tools": self._tools, "messages": self._messages,
                "output_config": {"effort": costs.EFFORT}, "cache_control": {"type": "ephemeral"}}

    def _try(self, call: Callable[[], Any], worst: float) -> Any:
        """Asks again when Anthropic is busy. A lost answer may have been paid
        for, so it counts at ``worst`` and is not asked again."""
        for wait in (*WAITS, None):
            try:
                return call()
            except (anthropic.RateLimitError, anthropic.APIStatusError) as exc:
                busy = exc.status_code in (429, 529)
                if not busy and exc.status_code >= 500:
                    self.spent += worst
                if not busy or wait is None:
                    raise
            self._sleep(wait)

    def _ask(self) -> Any:
        """The next answer, or None when it could pass the ceiling."""
        request = self._request()
        counted = self._try(lambda: self._client.messages.count_tokens(**request), 0.0).input_tokens
        longest = costs.room(self._model, counted, self._ceiling - self.spent)
        if not longest:
            return None
        worst = costs.most(self._model, counted, longest)

        def call() -> Any:
            with self._client.messages.stream(max_tokens=longest, **request) as stream:
                return stream.get_final_message()
        try:
            answer = self._try(call, worst)
        except anthropic.APIStatusError:
            raise
        except Exception:
            # The connection broke, or the answer could not be read.
            self.spent += worst
            self._tell(self.spent)
            raise
        self.spent = round(self.spent + costs.cost(self._model, answer.usage), 4)
        return answer

    def run(self) -> Ending:
        told = cut = idle = 0
        while True:
            try:
                answer = self._ask()
            except anthropic.APIError as exc:
                self._tell(self.spent)
                return Ending(False, f"The Claude API could not be used ({type(exc).__name__}).", self.so_far)
            if answer is None:
                return Ending(False, f"The ceiling of ${self._ceiling:,.2f} was reached: the next call to Claude could have passed it.",
                              self.so_far)
            stop = self._tell(self.spent)
            self.so_far = "\n".join(b.text for b in answer.content if b.type == "text" and b.text) or self.so_far
            if answer.stop_reason == "refusal":
                about = getattr(answer.stop_details, "category", None) if answer.stop_details else None
                return Ending(False, "Claude's safety check declined to go on" + (f" (category: {about})." if about else "."), self.so_far)
            calls = [b for b in answer.content if b.type == "tool_use"]
            self._messages.append({"role": "assistant", "content": answer.content})
            if answer.stop_reason == "tool_use" and calls:
                results = []
                for c in calls:
                    results.append({"type": "tool_result", "tool_use_id": c.id, **self._box.use(c.name, c.input)})
                    if self._box.done:
                        return Ending(True)
                self._messages.append({"role": "user", "content": results})
                cut = idle = 0
            elif answer.stop_reason == "max_tokens" and cut < 3:
                cut += 1
                # A call that was cut off is never run.
                self._messages.append({"role": "user", "content": [
                    *({"type": "tool_result", "tool_use_id": c.id, "is_error": True, "content": "Not run: your answer was cut off."} for c in calls),
                    {"type": "text", "text": "Your answer was cut off because it was too long. Go on in smaller parts."}]})
            elif answer.stop_reason == "end_turn" and idle < 2:
                idle += 1
                self._messages.append({"role": "user", "content": f"Nobody reads this conversation. End the run with {self._box.ends}."})
            else:
                return Ending(False, f"Claude ended without a result ({answer.stop_reason}).", self.so_far)
            if stop:
                return Ending(False, f"The ceiling of ${self._ceiling:,.2f} was reached.", self.so_far)
            if not told and self._ceiling - self.spent < self._ceiling * LAST_PART:
                told = 1
                self._messages.append({"role": "system", "content":
                                       f"The spending limit of this run is near. Finish now with what you have, with {self._box.ends}."})
