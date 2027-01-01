#!/usr/bin/env python3
"""The program that verifies and repairs defects (#170,
prds/170-defect-resolution-plan.md, tasks 4 and 5).

    .venv/bin/python scripts/defects/program.py --check     what this account has and lacks
    .venv/bin/python scripts/defects/program.py --once      one run, if one is waiting
    .venv/bin/python scripts/defects/program.py --loop      asks every five minutes

It asks the central system for work, takes one run at a time, and reports back.
``--central`` names the central system: the production one unless told. It is
run from the program's own account (DR2); ``--check`` refuses an account that
can do more than it should, and both other ways of starting check first.

Everything a run makes is under ``~/cbm-defects/`` and is deleted when the run
ends, but for a finished repair's branch. ``set_up.py`` makes the account.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import anthropic  # noqa: E402

from scripts.defects import brief, keys, reach, sandbox  # noqa: E402
from scripts.defects import repair as repairing  # noqa: E402
from scripts.defects import verify as verifying  # noqa: E402
from scripts.defects.central import Central, CentralError, LeaseLost  # noqa: E402
from scripts.defects.claude import Ending, Talk  # noqa: E402
from scripts.defects.crm_gate import Gate  # noqa: E402
from scripts.defects.local_copy import Copies  # noqa: E402
from scripts.defects.repo import GitError, Repo  # noqa: E402
from scripts.defects.tools import Code, Screen, Toolbox  # noqa: E402
from scripts.tester import credentials  # noqa: E402

log = logging.getLogger("defects")
HOME = Path(os.environ.get("CBM_DEFECTS_HOME") or Path.home() / "cbm-defects")
EVERY = 300
AGAIN = (70, 70)


class Box(Toolbox):
    """Ends the talk once the result was received, or the run is lost."""

    def __init__(self, *a: Any) -> None:
        super().__init__(*a)
        self.ending: Optional[Ending] = None

    def use(self, name: str, given: Any) -> dict[str, Any]:
        try:
            out = super().use(name, given)
        except repairing.EndRun as exc:
            self.done, self.ending = True, Ending(False, str(exc))
            return {"is_error": True, "content": str(exc)}
        if name in ("report_findings", "offer_repair") and not out.get("is_error"):
            self.done = True
            self.ending = Ending(True)
        return out


class Program:
    """One central system, one Claude client, one folder."""

    def __init__(self, central: Central, claude: Any, repo: Repo, crm: Any, home: Path, scrub: keys.Scrubber,
                 password_file: Path, tests: Callable[..., Any] = repairing.Tests, copies: Callable[..., Any] = Copies) -> None:
        self.central, self.claude, self.repo, self.crm, self.home, self.scrub = central, claude, repo, crm, home, scrub
        self.passwords, self._tests, self._copies = password_file, tests, copies

    def once(self) -> str:
        """Takes one run, if one waits, and does it. Answers what happened."""
        work, words = self.central.work()
        if work is None:
            return words
        folder = self.home / "runs" / work["runId"][:8]
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, mode=0o700)
        run = _Run(self, work, folder)
        try:
            ending = run.go()
        except LeaseLost as exc:
            return f"The run was lost: {exc}"
        except Exception as exc:  # noqa: BLE001 — the central system is told, in words without detail
            log.exception("a run failed")
            ending = Ending(False, f"The program failed ({type(exc).__name__}).", run.so_far())
        finally:
            run.clean()
        if ending.finished:
            return f"Finished {work['kind']} of {work['report']['reference']}."
        try:
            self.central.run(work, "stopped", {"why": self.scrub(ending.why)[:2000], "soFar": self.scrub(ending.so_far)[:20_000],
                                               "testRecords": run.gate.records(), "cost": run.spent()})
        except LeaseLost:
            pass                # stopped by the central system itself, or offered again
        return f"Stopped {work['kind']} of {work['report']['reference']}: {ending.why}"


class _Run:
    def __init__(self, program: Program, work: dict[str, Any], folder: Path) -> None:
        self.p, self.work, self.folder = program, work, folder
        self.gate, self.trees, self.copies = Gate(program.crm), {}, None
        self.talk: Optional[Talk] = None
        self.repair: Optional[repairing.Repair] = None
        self.branch = ""

    def spent(self) -> float:
        return self.talk.spent if self.talk else 0.0

    def so_far(self) -> str:
        return self.talk.so_far if self.talk else ""

    def tell(self, spent: float) -> bool:
        return bool(self.p.central.run(self.work, "progress", {"cost": spent}).get("stop"))

    def alive(self) -> None:
        """Keeps the lease while something long runs."""
        self.tell(self.spent())

    def go(self) -> Ending:
        main = self._newest()
        return self._repair(main) if self.work["kind"] == "repair" else self._verify(main)

    def _newest(self) -> str:
        """The newest code. GitHub changes its address at times, and the firewall
        learns the new one within two minutes, so a refusal is tried again."""
        for wait in AGAIN:
            try:
                return self.p.repo.refresh()
            except GitError:
                time.sleep(wait)
                self.alive()
        return self.p.repo.refresh()

    def _converse(self, box: Box, first: str) -> Ending:
        self.talk = Talk(self.p.claude, box, brief.system(self.work["kind"]), first, float(self.work["ceiling"]), self.tell)
        ending = self.talk.run()
        return box.ending or ending

    def _verify(self, main: str) -> Ending:
        version = self.work["report"].get("version") or (self.work["report"].get("context") or {}).get("version") or ""
        then = self.p.repo.version_commit(version)
        self.trees["now"] = self.p.repo.tree(main, self.folder / "now")
        about, notes = {"now": f"main as it is now, commit {main[:12]}."}, []
        if then:
            self.trees["reported"] = self.p.repo.tree(then, self.folder / "reported")
            about["reported"] = f"version {version}, which the reporter used."
            if self.trees["now"].git("show", f"{main}:uv.lock") != self.trees["reported"].git("show", f"{then}:uv.lock"):
                notes.append(f"Version {version} named other Python packages than the local copy has, because no package site is reached; "
                             "a defect of an older package does not show here.")
        else:
            notes.append(f"The reporter's version ({version or 'not given'}) was not found on main, so only the newest code was used.")
        self.copies = self.p._copies(self.folder, self.trees, self.gate, self.p.passwords)
        code = Code(self.trees, self.p.repo)
        box = Box(verifying.tools(self.work, self.p.central, code, Screen(self.copies), self.gate, notes, self.spent),
                  "report_findings", self.p.scrub)
        return self._converse(box, brief.verify(self.work, about, " ".join(notes), datetime.now()))

    def _repair(self, main: str) -> Ending:
        self.branch = repairing.branch_name(self.work)
        before = self.trees["before"] = self.p.repo.tree(main, self.folder / "before")
        after = self.trees["after"] = self.p.repo.tree(main, self.folder / "after", self.branch)
        self.copies = self.p._copies(self.folder, self.trees, self.gate, self.p.passwords)
        r = self.repair = repairing.Repair(
            self.work, self.p.central, self.p.repo, before, after, self.branch, self.folder, Screen(self.copies),
            self.p._tests(self.p.repo.store, self.alive), self.spent, self.gate, self.p.home / "hand-over")
        try:
            note = ("The copy named before is main as it is now and is never written to. The copy named after is yours to change.\n"
                    + r.untouched())
        except repairing.EndRun as exc:
            return Ending(False, str(exc))
        r.resume()
        box = Box(r.tools(Code(self.trees, self.p.repo)), "offer_repair", self.p.scrub)
        return self._converse(box, brief.repair(self.work, note, datetime.now()))

    def clean(self) -> None:
        if self.copies:
            self.copies.stop()
        keep = self.repair is not None and self.repair.kept
        for name, tree in self.trees.items():
            try:
                self.p.repo.forget(tree, "" if keep or name != "after" else self.branch)
            except Exception as exc:  # noqa: BLE001
                log.warning("a copy of the code was not removed (%s)", type(exc).__name__)
        shutil.rmtree(self.folder, ignore_errors=True)


# --- the account ------------------------------------------------------------------------------------------


def account_problems() -> list[str]:
    """What this account can do and should not, as far as it can be seen from
    here. Task 6's set-up check proves the rest."""
    import grp

    out = []
    groups = {g.gr_name for g in grp.getgrall() if g.gr_gid in os.getgroups()}
    if os.geteuid() == 0:
        out.append("This is the administrator's own account (root).")
    for g in sorted(groups & {"docker", "sudo", "admin", "wheel", "lxd", "libvirt", "disk", "adm"}):
        out.append(f"This account is in the group {g}.")
    for p in sorted(Path("/home").glob("*")):
        if p != Path.home() and os.access(p, os.R_OK | os.X_OK):
            out.append(f"This account can read {p}.")
    for name in (".ssh", ".git-credentials", ".config/gh", ".netrc", ".aws", ".config/doctl", ".docker/config.json"):
        if (Path.home() / name).exists():
            out.append(f"This account holds {Path.home() / name}.")
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        out.append("A Claude key is in the environment; it belongs in the key file alone.")
    return out


def missing() -> list[str]:
    """What the program needs and this computer does not have."""
    import glob

    out = []
    try:
        sandbox.check()
    except sandbox.NoSandbox as exc:
        out.append(str(exc))
    if not [1 for root in ("", os.environ.get("DEFECTS_POSTGRES_ROOT") or "") if glob.glob(root + "/usr/lib/postgresql/*/bin/initdb")]:
        out.append("PostgreSQL's programs are not here (/usr/lib/postgresql/<version>/bin, or under DEFECTS_POSTGRES_ROOT).")
    if not list(sandbox.browsers().glob("chromium*")):
        out.append(f"Playwright's Chromium is not in {sandbox.browsers()}.")
    for tool in ("git", "node"):
        if not shutil.which(tool, path="/usr/bin:/bin"):
            out.append(f"{tool} is not in /usr/bin.")
    for name in (keys.CENTRAL, keys.CLAUDE):
        try:
            keys.read(name)
        except keys.KeyProblem as exc:
            out.append(str(exc))
    try:
        absent = set(credentials.TRAINING_SIGNINS) - set(credentials.signins())
        out += [f"No password is stored for {n}." for n in sorted(absent)]
    except credentials.CredentialError as exc:
        out.append(str(exc))
    return out


def build(base: str, branch: str = "main") -> Program:
    central_key, claude_key = keys.read(keys.CENTRAL), keys.read(keys.CLAUDE)
    HOME.mkdir(mode=0o711, parents=True, exist_ok=True)
    claude = anthropic.Anthropic(api_key=claude_key.reveal(), base_url=reach.CLAUDE, max_retries=0, timeout=900,
                                 http_client=reach.client(timeout=900))
    return Program(Central(base, central_key, reach.client()), claude, Repo(HOME, branch=branch), reach.client(), HOME,
                   keys.Scrubber(central_key, claude_key), credentials.credential_path())


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Verifies and repairs defects (#170).")
    how = p.add_mutually_exclusive_group(required=True)
    how.add_argument("--check", action="store_true", help="say what this account lacks, and what it can do and should not")
    how.add_argument("--once", action="store_true", help="do one run, if one is waiting")
    how.add_argument("--loop", action="store_true", help="ask every five minutes")
    p.add_argument("--central", default=reach.CENTRALS[0], choices=reach.CENTRALS)
    p.add_argument("--branch", default="main", help="main, or the trial's own branch")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    wrong = [*missing(), *account_problems()]
    for x in wrong:
        print("Not ready: " + x)
    if args.check or wrong:
        print("Ready." if not wrong else "The program does not start until each line above is settled.")
        return 1 if wrong else 0
    program = build(args.central, args.branch)
    while True:
        try:
            print(f"{datetime.now():%m-%d-%y %H:%M} {program.once()}", flush=True)
        except CentralError as exc:
            print(f"{datetime.now():%m-%d-%y %H:%M} {exc}", flush=True)
        if args.once:
            return 0
        time.sleep(EVERY)


if __name__ == "__main__":
    raise SystemExit(main())
