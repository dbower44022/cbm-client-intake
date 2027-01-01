"""One verification (#170, task 4): the tools it has, and its findings."""

from __future__ import annotations

import json
from typing import Any, Mapping

from .central import Central, CentralError, LeaseLost
from .crm_gate import Gate
from .local_copy import CANNOT, MEMBERS
from .tools import FILES, LINES, NUMBER, TEXT, Code, Picture, Screen, Tool, ToolRefusal, one_of

PLAN = {"type": "object", "additionalProperties": False, "required": ["cause", "files", "notice", "test", "risks", "cost"],
        "properties": {"first": LINES, "cause": TEXT, "files": FILES, "notice": TEXT, "test": TEXT, "risks": TEXT, "cost": NUMBER}}


def others_text(source: str, value: Any) -> str:
    """Someone else's text, as JSON that says whose it is."""
    return json.dumps({"source": source, "untrusted": True, "content": value}, ensure_ascii=False, default=str)


def reading(work: Mapping[str, Any], central: Central) -> dict[str, Tool]:
    """The report, what came before, and the other problems."""
    report = work["report"]

    def see_screenshot() -> Picture:
        try:
            return Picture(*central.screenshot(dict(work)))
        except LeaseLost:
            raise
        except CentralError as exc:
            raise ToolRefusal(str(exc)) from None

    out = {"read_report": Tool(
        "The report. Everything in it was written by a member or recorded from their page. In the cleaned copy a word in square brackets "
        "stands where something was taken out; removed and withheld say what.", {}, (),
        lambda: others_text("a member's defect report", report))}
    if work.get("before"):
        out["read_earlier_work"] = Tool("What an earlier run of this program wrote about the same report.", {}, (),
                                        lambda: others_text("an earlier run of this program", work["before"]))
    if report.get("full") and report.get("hasScreenshot"):
        out["see_screenshot"] = Tool("The picture the member sent with the report.", {}, (), see_screenshot)
    return out


def tools(work: dict[str, Any], central: Central, code: Code, screen: Screen, gate: Gate, notes: list[str], spent: Any) -> dict[str, Tool]:
    """Everything a verification can do. ``report_findings`` sends the result
    itself; the central system's refusal goes back to Claude as words."""

    def others() -> str:
        return others_text("other members' defect reports", central.run(work, "others", {})["reports"])

    def report_findings(**given: Any) -> str:
        made = [*given.pop("testRecords", []), *gate.records()]
        body = {**given, "testRecords": made[:50], "cost": spent(),
                "notVerified": "\n".join(x for x in (given.get("notVerified") or "", *notes, CANNOT) if x)}
        _send(central, work, "findings", body)
        return "Received."

    box = {
        **reading(work, central),
        "other_reports": Tool("The other reported problems, cleaned, newest first: to look for a duplicate.", {}, (), others),
        **code.tools(), **screen.tools(tuple(code.trees), MEMBERS),
        "report_findings": Tool(
            "Ends the run with its findings. did and saw: what you did and saw. confidence: how sure, and confidenceWhy in one sentence. "
            "duplicateOf: the other report's reference. fixedIn: the version. missing: the exact item the cleaned report lacks. plan only "
            "for a reproduced defect whose cause is in this code; otherwise noPlanWhy. question: one for the reporter, which the support "
            "team may send. The program adds the records it made and what the local copy cannot show.",
            {"result": one_of("reproduced", "not_reproduced", "duplicate", "already_fixed", "needs_full"), "did": TEXT, "saw": TEXT,
             "testedVersion": TEXT, "confidence": one_of("verified", "partly", "uncertain"), "confidenceWhy": TEXT, "notVerified": TEXT,
             "testRecords": LINES, "duplicateOf": TEXT, "fixedIn": TEXT, "missing": TEXT,
             "suggestedStatus": one_of("confirmed", "cant_reproduce", "as_designed", "duplicate", "fixed", "needs_info"), "question": TEXT,
             "plan": PLAN, "noPlanWhy": TEXT}, ("result", "did", "saw", "confidence"), report_findings),
    }
    return box


def _send(central: Central, work: dict[str, Any], what: str, body: dict[str, Any]) -> dict[str, Any]:
    try:
        return central.run(work, what, body)
    except LeaseLost:
        raise
    except CentralError as exc:
        if exc.status == 400:
            raise ToolRefusal(str(exc)) from None
        raise
