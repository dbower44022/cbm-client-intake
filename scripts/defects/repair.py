"""One repair (#170, task 5): the tools it has, and the proof.

Claude writes files in one copy of the code. Everything that proves the repair
is done by the program, in closed spaces, on copies Claude cannot write to
while it runs:

1. The full test suite is run on the untouched code first, so that a test that
   already failed is not blamed on the repair.
2. The new test is run on the code **before** the repair, with the test files
   alone carried over. It must fail, by an assertion or an error of its own and
   not because it could not be loaded. One that passes there ends the run.
3. The same test, the same files, is run on the repaired code and must pass.
4. The full suite is run on the repaired code and may show no new failure.

Then the program makes one commit and offers it. It has no way to push: the
branch waits in one file (``git bundle``) that the coordinator can fetch from.
"""

from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Mapping

from . import sandbox
from .central import Central
from .local_copy import MEMBERS
from .repo import Repo, Tree
from .tools import FILES, LINES, TEXT, Code, Screen, Tool, ToolRefusal, one_of
from .verify import _send, reading

TEST = re.compile(r"^(tests/[\w/]+\.py)((?:::[\w.\-]+(?:\[[^\]\n]{1,200}\])?)*)$")
SUITE_SECONDS, TEST_SECONDS = 40 * 60, 10 * 60
FILE_MAX = 400_000


class EndRun(Exception):
    """The run is over without a repair; the words go to the central system."""


class Tests:
    """Runs the project's tests on a copy of the code, in a closed space."""

    def __init__(self, store: Path, alive: Callable[[], None]) -> None:
        self._store, self._alive = store, alive

    def run(self, tree: Tree, args: list[str], seconds: int) -> tuple[dict[str, int], str]:
        """The counts and the last words of ``pytest args``. The copy is
        read-only inside, and there is no network."""
        line = sandbox.command(
            [str(sandbox.python()), "-m", "pytest", "-q", "-p", "no:cacheprovider", "--color=no", "-rf", *args], cwd=tree.path,
            env={"PLAYWRIGHT_BROWSERS_PATH": str(sandbox.browsers())}, readable=[tree.path, self._store, sandbox.browsers()])
        proc = subprocess.Popen(line, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                                errors="replace", env={"PATH": "/usr/bin:/bin"}, start_new_session=True)
        end = time.monotonic() + seconds
        while True:
            try:
                out, _ = proc.communicate(timeout=min(240, max(1, end - time.monotonic())))
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() >= end:
                    sandbox.stop(proc)
                    raise ToolRefusal(f"The tests did not finish in {seconds // 60} minutes, and were stopped.") from None
                self._alive()
        return counts(out), out


def counts(out: str) -> dict[str, int]:
    """Pytest's own last line, as numbers."""
    last = next((x for x in reversed(out.splitlines()) if re.search(r"\d+ \w+.* in [\d.]+s", x)), "")
    found = {k: 0 for k in ("passed", "failed", "skipped", "error")}
    for n, word in re.findall(r"(\d+) (passed|failed|skipped|errors?)\b", last):
        found["error" if word.startswith("error") else word] = int(n)
    return found


def failures(out: str) -> set[str]:
    return set(re.findall(r"^(?:FAILED|ERROR) (\S+)", out, re.M))


def changed(tree: Tree, base: str) -> dict[str, str]:
    """The files changed since ``base``, new ones too: path to A, M or D."""
    tree.git("add", "-A")
    out = tree.git("diff", "--cached", "--no-renames", "--name-status", "-z", base).split("\0")
    return dict(zip(out[1::2], out[0::2]))


class Repair:
    def __init__(self, work: dict[str, Any], central: Central, repo: Repo, before: Tree, after: Tree, branch: str, folder: Path,
                 screen: Screen, tests: Tests, spent: Callable[[], float], gate: Any, hand_over: Path) -> None:
        self.work, self.central, self.repo, self.before, self.after, self.branch = work, central, repo, before, after, branch
        self.folder, self.screen, self.tests, self.spent, self.gate, self.hand_over = folder, screen, tests, spent, gate, hand_over
        self.failing: set[str] = set()
        self.pictures: list[dict[str, str]] = []
        self.kept = False
        self._n = 0

    # --- the proof ---

    def untouched(self) -> str:
        """Step 1: the suite on the code as it is. Answers what Claude is told."""
        n, out = self.tests.run(self.before, ["-n", "auto"], SUITE_SECONDS)
        if not n["passed"]:
            raise EndRun("The full test suite could not be run on the untouched code, so a repair could not be proven.")
        self.failing = failures(out)
        return (f"The full test suite on the untouched code: {n['passed']} passed, {n['failed']} failed, {n['error']} errors, "
                f"{n['skipped']} skipped."
                + (" These fail already, and are not yours to repair:\n" + "\n".join(sorted(self.failing)) if self.failing else ""))

    def _test_id(self, test: str) -> str:
        m = TEST.match(test)
        if not m or not m.group(2):
            raise ToolRefusal("Name one test, such as tests/test_x.py::test_name.")
        self.after.inside(m.group(1))
        return test

    def prove_before(self, test: str) -> str:
        """Step 2, on a copy made for it: the base with the test files alone."""
        self._n += 1
        tree = self.repo.tree(self.before.commit, self.folder / f"p{self._n}")
        try:
            for path, how in changed(self.after, self.before.commit).items():
                if path.startswith("tests/"):
                    target = tree.inside(path)
                    if how == "D":
                        target.unlink(missing_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(self.after.inside(path).read_bytes())
            n, out = self.tests.run(tree, [test], TEST_SECONDS)
        finally:
            self.repo.forget(tree)
        if n["error"] or not (n["failed"] or n["passed"]):
            raise ToolRefusal("The test could not be run on the code before the repair. A failure to load is not a proof:\n" + out[-6000:])
        if not n["failed"]:
            raise EndRun(f"The new test {test} passes on the code before the repair, so it does not show the defect.")
        return out

    # --- the tools ---

    def write_file(self, path: str, text: str) -> str:
        target = self.after.inside(path, writing=True)
        if len(text) > FILE_MAX or "\x00" in text:
            raise ToolRefusal("The file is too long, or is not text.")
        if target.is_dir():
            raise ToolRefusal("That is a folder.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return "Written."

    def replace_in_file(self, path: str, old: str, new: str) -> str:
        target = self.after.inside(path, writing=True)
        if not target.is_file():
            raise ToolRefusal(f"There is no file {path}.")
        have = target.read_text(encoding="utf-8")
        if not old or have.count(old) != 1:
            raise ToolRefusal(f"The old text stands {have.count(old) if old else 0} times in the file; it must stand there once.")
        return self.write_file(path, have.replace(old, new))

    def delete_file(self, path: str) -> str:
        target = self.after.inside(path, writing=True)
        if path.startswith("tests/") and (self.before.path / path).exists():
            raise ToolRefusal("An existing test is never deleted.")
        if not target.is_file():
            raise ToolRefusal(f"There is no file {path}.")
        target.unlink()
        return "Deleted."

    def see_changes(self) -> str:
        changed(self.after, self.before.commit)
        return self.after.git("diff", "--cached", "--no-renames", self.before.commit) or "Nothing has changed."

    def run_tests(self, tests: list[str]) -> str:
        for t in tests:
            m = TEST.match(t)
            if not m:
                raise ToolRefusal("Name test files or tests, such as tests/test_x.py or tests/test_x.py::test_name.")
            self.after.inside(m.group(1))
        if not tests or len(tests) > 40:
            raise ToolRefusal("Name 1 to 40 test files or tests.")
        return self.tests.run(self.after, tests, TEST_SECONDS)[1][-ANSWER:]

    def prove_test(self, test: str) -> str:
        return "It fails on the code before the repair:\n" + self.prove_before(self._test_id(test))[-6000:]

    def keep_picture(self, moment: str, label: str) -> str:
        running = self.screen._copies.running
        if running != moment:
            raise ToolRefusal(f"A picture of {moment} is taken in the copy named {moment}; {running or 'none'} runs now.")
        if len(self.pictures) >= 8:
            raise ToolRefusal("Eight pictures are kept already.")
        import base64

        data = base64.b64encode(self.screen.look().data).decode()
        self.pictures.append({"moment": moment, "label": label, "data": "data:image/png;base64," + data})
        return "Kept."

    def offer_repair(self, **given: Any) -> str:
        test, area, subject = self._test_id(given.pop("test")), given.pop("area"), " ".join(given.pop("subject").split())
        reference = self.work["report"]["reference"]
        if not re.fullmatch(r"[a-z][a-z0-9-]{1,24}", area) or not 8 <= len(subject) <= 90 or "#" in subject:
            raise ToolRefusal("area is one word such as sessions; subject is 8 to 90 characters, without #.")
        files = changed(self.after, self.before.commit)
        if not [f for f in files if not f.startswith("tests/")]:
            raise ToolRefusal("Nothing outside the tests has changed, so there is no repair.")
        if [f for f in files if "/frontend/" in f or f.startswith("frontend/")] and {p["moment"] for p in self.pictures} != {"before", "after"}:
            raise ToolRefusal("The repair changes a page. Keep a picture of it before and after first, with keep_picture.")
        if "GIT binary patch" in (patch := self.after.git("diff", "--cached", "--no-renames", "--binary", self.before.commit)):
            raise ToolRefusal("A repair changes text files only.")
        was = self.prove_before(test)
        n, now = self.tests.run(self.after, [test], TEST_SECONDS)
        if n["failed"] or n["error"] or not n["passed"]:
            raise ToolRefusal("The new test does not pass on the repaired code:\n" + now[-6000:])
        n, out = self.tests.run(self.after, ["-n", "auto"], SUITE_SECONDS)
        new = failures(out) - self.failing
        if new or not n["passed"]:
            raise ToolRefusal("The full test suite has failures the untouched code did not have:\n" + "\n".join(sorted(new)) + "\n" + out[-8000:])
        why = {f["path"]: f["why"] for f in given.pop("files")}
        message = f"fix({area}): {subject} (report {reference})"
        commit = self._commit(message, patch)
        weakened = [f for f, how in files.items() if how == "M" and f.startswith("tests/") and self._lost_lines(f)]
        notes = ["The program notes: existing lines were taken out of " + ", ".join(weakened) + "."] if weakened else []
        notes += ["These tests failed before the repair and still do: " + ", ".join(sorted(self.failing & failures(out)))] if self.failing else []
        body = {**given, "branch": self.branch, "commit": commit, "patch": patch, "commits": [message],
                "files": [{"path": f, "why": why.get(f, "")} for f in sorted(files)],
                "test": {"name": test, "before": was[-15_000:], "after": now[-15_000:]},
                "suite": {"passed": n["passed"], "failed": n["failed"] + n["error"], "skipped": n["skipped"]},
                "pictures": self.pictures, "testRecords": self.gate.records(), "cost": self.spent(),
                "notVerified": "\n".join(x for x in (given.get("notVerified") or "", *notes) if x)}
        # The file exists before the repair is offered, so an approval never waits for it.
        bundle = self.hand_over / f"{reference}-{commit[:12]}.bundle"
        self.repo.hand_over(self.branch, self.before.commit, bundle)
        said = _sent(self, body, bundle)
        if said.get("recorded") == "stopped":
            bundle.unlink(missing_ok=True)
            raise EndRun("The central system stopped this repair: " + str(said.get("why")))
        self.kept = True
        return "Received."

    def _lost_lines(self, path: str) -> bool:
        out = self.after.git("diff", "--numstat", "--no-renames", self.before.commit, "HEAD", "--", path).split()
        return len(out) > 1 and out[1] not in ("0", "-")

    def _commit(self, message: str, patch: str) -> str:
        """One commit on the branch, holding exactly ``patch``."""
        self.after.git("commit", "--quiet", "--no-verify", "-m", message, "-m", "Co-Authored-By: Claude <noreply@anthropic.com>")
        commit = self.after.git("rev-parse", "HEAD").strip()
        if self.after.git("diff", "--no-renames", "--binary", self.before.commit, commit) != patch:
            raise EndRun("The commit does not hold the change that was tested.")
        return commit

    def uncommit(self) -> None:
        """Back to the changes without the commit, when the offer was refused."""
        if self.after.git("rev-parse", "HEAD").strip() != self.before.commit:
            patch = self.after.git("diff", "--no-renames", "--binary", self.before.commit, "HEAD")
            self.after.git("checkout", "--quiet", "--force", "-B", self.branch, self.before.commit)
            self.after.git("apply", "--index", data=patch)

    def resume(self) -> None:
        """Puts the returned repair's change into the copy, when it still fits."""
        before = self.work.get("before") or {}
        old = before.get("commit") or ""
        try:
            patch = self.repo._git("diff", "--no-renames", "--binary", f"{old}~1", old) if re.fullmatch(r"[0-9a-f]{40}", old) else ""
            if patch:
                self.after.git("apply", "--index", data=patch)
        except Exception:  # noqa: BLE001 — Claude starts from the untouched code instead
            self.after.git("checkout", "--quiet", "--force", "HEAD")

    def tools(self, code: Code) -> dict[str, Tool]:
        return {
            **reading(self.work, self.central), **code.tools(), **self.screen.tools(tuple(code.trees), MEMBERS),
            "write_file": Tool("Writes a whole file in the copy named after.", {"path": TEXT, "text": TEXT}, ("path", "text"), self.write_file),
            "replace_in_file": Tool("Replaces one passage, which stands once in the file, in the copy named after.",
                                    {"path": TEXT, "old": TEXT, "new": TEXT}, ("path", "old", "new"), self.replace_in_file),
            "delete_file": Tool("Deletes a file in the copy named after. An existing test is never deleted.", {"path": TEXT}, ("path",),
                                self.delete_file),
            "see_changes": Tool("Everything changed so far.", {}, (), self.see_changes),
            "run_tests": Tool("Runs test files, or single tests, on the copy named after. There is no network there.", {"tests": LINES},
                              ("tests",), self.run_tests),
            "prove_test": Tool("Runs your new test on the code before the repair, with your test files alone. It must fail there. If it "
                               "passes, the run ends.", {"test": TEXT}, ("test",), self.prove_test),
            "keep_picture": Tool("Keeps a picture of the page now shown, for the Developer. Take one of the copy named before and one of "
                                 "the copy named after, at the same width.", {"moment": one_of("before", "after"), "label": TEXT},
                                 ("moment", "label"), self.keep_picture),
            "offer_repair": Tool(
                "Ends the run: proves the test, runs the full suite, makes the commit and offers it to a Developer. test: your new test. "
                "area and subject: the commit message fix(area): subject. changed: what changed, in plain words. files: why each file "
                "changed. notice: what members will notice. reproduction: what the same steps show now.",
                {"test": TEXT, "area": TEXT, "subject": TEXT, "changed": TEXT, "files": FILES, "notice": TEXT, "reproduction": TEXT,
                 "notVerified": TEXT, "confidence": one_of("verified", "partly", "uncertain"), "confidenceWhy": TEXT},
                ("test", "area", "subject", "changed", "files", "notice", "reproduction", "confidence"), self.offer_repair),
        }


ANSWER = 30_000


def _sent(r: Repair, body: Mapping[str, Any], bundle: Path) -> dict[str, Any]:
    """Sends the repair; an offer that was refused leaves nothing behind."""
    try:
        return _send(r.central, r.work, "repair", dict(body))
    except BaseException:
        bundle.unlink(missing_ok=True)
        r.uncommit()
        raise


def branch_name(work: Mapping[str, Any]) -> str:
    return f"repair/{work['report']['reference']}-{work['runId'][:8]}-{work['attempt']}"


