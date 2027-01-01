"""The set-up of the repair program's account (#170, task 6), over a stand-in
for the computer.

The script is never run here, and its ``Computer`` class is never made: every
test hands its functions a ``Pretend`` computer that only remembers what it was
told. ``nothing_real`` makes any real command, deletion or write fail at once,
should a test ever reach for one."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scripts.defects import account_check, keys, reach, set_up, store_key
from scripts.defects.local_copy import MEMBERS
from scripts.defects.repo import TRIAL
from scripts.defects.set_up import ACCOUNT, DISK, FILES, HAND_OVER, HOME, LIB, PASSWORDS, STATE, STORE, UNITS, SetUp, Stop, may_delete

UNPACKED = "dpkg-deb -x"
MINE = "/home/doug/.config/cbm-bma/tester-credentials.json"
HELD = {**{m: f"word-of-{m}" for m in MEMBERS}, "tester.admin@bma.test": "THE-ADMINS-WORD", "tess.tester@mentorsassociation.org": "TESS-WORD"}


@pytest.fixture(autouse=True)
def nothing_real(monkeypatch):
    def never(*a, **kw):
        raise AssertionError("a test reached for the real computer")

    for name in ("run", "write", "read", "delete", "exists", "account", "addresses", "files_in", "group", "mounted", "made_here",
                 "delete_empty_home", "__init__"):
        monkeypatch.setattr(set_up.Computer, name, never)
    for module, name in ((set_up, "subprocess"), (set_up, "shutil"), (set_up, "tempfile"), (set_up, "socket"), (set_up, "pwd"), (set_up, "grp")):
        monkeypatch.setattr(module, name, None)


class Pretend:
    """Files, accounts, services and the disk as plain data."""

    def __init__(self):
        self.files = {MINE: json.dumps(HELD), "/home/doug/.local/bin/uv": "uv", "/script/set_up.py": "the script",
                      "/script/store_key.py": "the other", **{found: "x" for _, found in set_up.NEEDS}}
        self.folders = {"/srv", str(UNITS), "/usr/local/lib", "/var/lib", "/mnt", "/data", "/etc", "/run/dbus", "/run/systemd", "/run/timeshift"}
        self.accounts = {"doug": 1000}
        self.services, self.table, self.disk, self.groups, self.walls = {}, None, False, set(), []
        self.ran, self.fail, self.clock, self.names, self.busy = [], None, 1_000_000.0, {}, False

    def state(self):
        return copy.deepcopy((self.files, self.folders, self.accounts, self.services, self.table, self.disk))

    def run(self, args, *, user="", env=None, ok=(0,), show=False, data=None):
        args = list(args)
        self.ran.append((user, args))
        if self.fail and self.fail(user, args):
            raise Stop("This command did not work: " + " ".join(args))
        assert not user or user in self.accounts, f"{user} does not exist yet"
        what = args[0].rsplit("/", 1)[-1]
        if what == "systemd-run":
            walls, inner = args[:args.index("--")], args[args.index("--") + 1:]
            self.walls.append(walls)
            return self.run(inner, user=next(w[5:] for w in walls if w.startswith("User=")))
        if what == "install" and "-d" in args:
            if "-o" in args:
                assert args[args.index("-o") + 1] in {*self.accounts, "root"}
            self.folders.add(args[-1])
        elif what == "install":
            self.files[args[-1]] = "copied"
        elif what == "truncate":
            self.files[args[-1]] = "an empty disk"
        elif what == "mkfs.ext4":
            assert args[-1] == str(set_up.IMAGE) and args[-1] in self.files, "only its own file is ever made into a disk"
        elif what == "sh" and args[2] == set_up.UNPACK:
            self.folders.add(args[4] + "/postgres")
        elif what == "useradd":
            self.accounts[args[-1]] = 900 + len(self.accounts)
        elif what == "userdel":
            del self.accounts[args[-1]]
        elif what == "git" and "clone" in args:
            self.files[args[-1] + "/.git"] = "x"
        elif what == "sh" and data is not None:
            self.files[args[-1]] = data
        elif what == "rm":
            for p in args[args.index("--") + 1:]:
                self._drop(p)
        elif what == "nft" and "-f" in args:
            if "-c" not in args:
                self.table = self.files[args[-1]]
        elif what == "nft" and args[1] == "delete":
            self.table = None
        elif what == "umount":
            self.disk = self.disk and self.busy
        elif what == "systemctl":
            return self._systemctl(args[1:])
        return ""

    def _systemctl(self, args):
        names = [a for a in args if a.startswith("cbm-defects")]
        for n in names:
            if args[0] == "enable":
                self.services[n] = self.services.get(n, "stopped")
            elif args[0] in ("start", "restart"):
                assert f"{UNITS}/{n}" in self.files
                self.services[n] = "active"
                if n == "cbm-defects-disk.service":
                    self.disk = True
                if n == "cbm-defects-firewall.service":
                    SetUp(self, "doug", say=lambda s: None).addresses()
            elif args[0] == "stop":
                self.services[n] = "stopped"
            elif args[0] == "disable":
                self.services.pop(n, None)
                if n == "cbm-defects-disk.service" and not self.busy:
                    self.disk = False
        return self.services.get(names[0], "inactive") if args[0] == "is-active" else ""

    def _drop(self, p):
        for k in [k for k in self.files if k == p or k.startswith(p + "/")]:
            del self.files[k]
        for k in [k for k in self.folders if k == p or k.startswith(p + "/")]:
            self.folders.discard(k)

    def write(self, path, text, mode=0o644):
        assert str(path.parent) in self.folders, path
        assert HOME not in path.parents and STORE not in path.parents, "the administrator writes in an account's folder"
        self.files[str(path)] = text

    def read(self, path):
        return self.files[str(path)]

    def exists(self, pattern):
        return pattern in self.files or pattern in self.folders

    def delete(self, path):
        assert may_delete(path), path
        self._drop(str(path))

    def delete_empty_home(self):
        assert not self.disk
        self._drop(str(HOME))           # what was in it was on the disk

    def mounted(self, path):
        return self.disk and path == HOME

    def group(self, name):
        return name in self.groups

    def made_here(self, name, home):
        return self.accounts[name] < 1000

    def account(self, name):
        return self.accounts.get(name)

    def addresses(self, name):
        return self.names.get(name, ["192.0.2.7"])

    def now(self):
        return self.clock

    def files_in(self, path):
        top = str(path).rstrip("/") + "/"
        return sorted({k[len(top):].split("/")[0] for k in (*self.files, *self.folders) if k.startswith(top)})


def _up(c):
    said = []
    return SetUp(c, "doug", say=said.append, source=Path("/script/set_up.py")), said


def _start(s, which):
    s.check = lambda: True
    s.start(which)


# --- showing, asking, doing ---------------------------------------------------------------------------------


def test_showing_the_steps_changes_nothing(capsys):
    c = Pretend()
    was = c.state()
    assert set_up.main([], c) == 0 and set_up.main(["plan"], c) == 0
    out = capsys.readouterr().out
    assert c.state() == was and c.ran == []
    assert "Nothing has been changed" in out and out.count("To take it back:") == 2 * len(set_up.STEPS) and "It costs nothing" in out


@pytest.mark.parametrize("word", ["", "y", "no", "do it"])
def test_nothing_is_done_until_the_whole_word_is_typed(monkeypatch, word):
    monkeypatch.setenv("SUDO_USER", "doug")
    c = Pretend()
    was = c.state()
    assert set_up.main(["do"], c, ask=lambda q: word) == 1 and set_up.main(["remove"], c, ask=lambda q: word) == 1
    assert c.state() == was and c.ran == []


def test_it_runs_from_dougs_own_account_alone(monkeypatch, capsys):
    for who in ("", "root", "a b", "../x"):
        monkeypatch.setenv("SUDO_USER", who)
        c = Pretend()
        assert set_up.main(["do"], c, ask=lambda q: "yes") == 2 and c.ran == []
    assert "from your own account" in capsys.readouterr().out


def test_everything_is_made_and_nothing_is_started():
    c = Pretend()
    s, said = _up(c)
    s.do()
    assert set(c.accounts) == {"doug", ACCOUNT, FILES} and c.disk
    assert c.services == {"cbm-defects-disk.service": "active", "cbm-defects-firewall.service": "active", "cbm-defects-addresses.timer": "active"}
    assert not [a for _, a in c.ran if "apt-get" in a[0]]                                # no package
    assert "DONE. The program is not started." in said[-1]
    made = [a for _, a in c.ran if a[0].endswith("useradd")]
    assert len(made) == 2 and all("/usr/sbin/nologin" in a and "-G" not in a and "--groups" not in a for a in made)
    # What is downloaded is downloaded by the files' owner, never by the administrator or the account with the keys.
    for user, a in c.ran:
        if a[0].endswith("systemd-run"):
            assert f"User={FILES}" in a and "ProtectHome=yes" in a and "InaccessiblePaths=-/data" in a
        elif {"clone", "fetch", "sync", "chromium", set_up.UNPACK} & set(a):
            assert user == FILES
    _up(c)[0].do()                                                 # again: nothing is made twice
    for word in ("useradd", "mkfs.ext4", "git clone", UNPACKED):
        assert len([a for _, a in c.ran if not a[0].endswith("systemd-run") and word in " ".join(a)]) == (2 if word == "useradd" else 1), word


def test_six_passwords_are_copied_and_no_secret_is_shown_or_put_on_a_command_line():
    c = Pretend()
    s, said = _up(c)
    s.do()
    assert json.loads(c.files[str(PASSWORDS)]) == {m: HELD[m] for m in MEMBERS} and c.files[MINE] == json.dumps(HELD)
    seen = json.dumps(c.ran) + "\n".join(said) + c.files[f"{STATE}/state.json"]
    assert not [w for w in HELD.values() if w in seen]


@pytest.mark.parametrize("held", ["not json THE-ADMINS-WORD", json.dumps({"joe.mentor@bma.test": "THE-ADMINS-WORD"}), "[]"],
                         ids=["not data", "one member", "a list"])
def test_a_password_file_that_lacks_someone_is_refused_without_its_words(held):
    c = Pretend()
    c.files[MINE] = held
    with pytest.raises(Stop) as no:
        _up(c)[0].do()
    assert "does not hold all six" in str(no.value) and "ADMIN" not in str(no.value) and str(PASSWORDS) not in c.files


# --- taking back ------------------------------------------------------------------------------------------------


def test_one_command_takes_everything_back():
    c = Pretend()
    was = c.state()
    s, said = _up(c)
    s.do()
    _start(s, "trial")
    s.remove(False)
    assert c.state() == was
    assert "REMOVED" in said[-1]


@pytest.mark.parametrize("which", [0, -1], ids=["first command", "last command"])
@pytest.mark.parametrize("step", [s.name for s in set_up.STEPS])
def test_a_set_up_that_broke_off_anywhere_is_taken_back_whole(step, which):
    c = Pretend()
    s, _ = _up(c)
    for x in set_up.STEPS:                                         # which commands does this step give?
        at = len(c.ran)
        x.do(s)
        if x.name == step:
            break
    broken = [r for r in c.ran[at:] if r[1][-1] != str(STATE)][which]
    c = Pretend()
    was = c.state()
    s, _ = _up(c)
    c.fail = lambda user, args: (user, args) == broken and s.notes.get("begun")[-1:] == [step]
    with pytest.raises(Stop, match="remove"):
        s.do()
    c.fail = None
    _up(c)[0].remove(False)
    assert c.state() == was


def test_what_was_there_before_is_never_touched():
    """Anything with one of its names, made by somebody else, stops it before
    the first change, and no word of the command line then does anything."""
    for name, put in {
            "account": lambda c: c.accounts.update({FILES: 1500}), "group": lambda c: c.groups.add(ACCOUNT),
            "folder": lambda c: c.folders.add(str(STORE)), "disk": lambda c: c.folders.add(str(DISK)),
            "its own notes": lambda c: c.folders.add(str(STATE)), "service": lambda c: c.files.update({f"{UNITS}/cbm-defects.service": "x"}),
            "lacking": lambda c: c.files.pop("/usr/bin/bwrap"), "no passwords": lambda c: c.files.pop(MINE)}.items():
        c = Pretend()
        put(c)
        was = c.state()
        with pytest.raises(Stop, match="Nothing was changed"):
            _up(c)[0].do()
        assert c.state() == was, name
        assert [a[0].rsplit("/", 1)[-1] for _, a in c.ran] in ([], ["nft"]), name


@pytest.mark.parametrize("words", [["stop"], ["remove"], ["start", "trial"], ["undo", "disk"], ["check"], ["key", "claude"], ["update"]], ids=" ".join)
def test_nothing_is_taken_back_that_was_never_made(monkeypatch, capsys, words):
    monkeypatch.setenv("SUDO_USER", "doug")
    c = Pretend()
    c.files[f"{UNITS}/cbm-defects.service"] = "somebody else's"
    was = c.state()
    assert set_up.main(words, c, ask=lambda q: "remove") == 1
    assert c.state() == was and c.ran == [] and "has made nothing" in capsys.readouterr().out


def test_an_account_that_was_changed_since_is_not_deleted():
    c = Pretend()
    s, _ = _up(c)
    s.do()
    c.accounts[FILES] = 1500
    with pytest.raises(Stop, match="not as this script made it"):
        s.remove(False)
    assert FILES in c.accounts and not [a for _, a in c.ran if a[0].endswith("userdel") and a[-1] == FILES]


def test_a_disk_still_in_use_is_not_deleted():
    c = Pretend()
    s, _ = _up(c)
    s.do()
    c.busy = True
    with pytest.raises(Stop, match="still in use"):
        s.remove(False)
    assert str(set_up.IMAGE) in c.files and ACCOUNT in c.accounts
    c.busy = False
    s.remove(False)
    assert str(DISK) not in c.folders and ACCOUNT not in c.accounts


def test_stopping_ends_every_process_or_says_that_it_did_not():
    c = Pretend()
    s, _ = _up(c)
    s.do()
    left, real = [3], c.run

    def run(args, **kw):
        if args[0].endswith("pgrep"):
            return "4711\n" * left[0]
        if args[0].endswith("pkill"):
            assert args[-1] == ACCOUNT
            left[0] = max(0, left[0] - 2)
        return real(args, **kw)

    c.run = run
    s.stop()
    assert left == [0]
    left[0] = 99
    with pytest.raises(Stop, match="does not end"):
        s.stop()


def test_finished_repairs_are_not_deleted_without_a_word():
    c = Pretend()
    s, _ = _up(c)
    s.do()
    c.files[f"{HAND_OVER}/AB12CD34-aaaaaaaaaaaa.bundle"] = "x"
    was = c.state()
    with pytest.raises(Stop, match="AB12CD34"):
        s.remove(False)
    assert c.state() == was
    s.remove(True)
    assert ACCOUNT not in c.accounts


def test_one_step_is_taken_back_when_nothing_stands_on_it():
    c = Pretend()
    s, _ = _up(c)
    s.do()
    with pytest.raises(Stop, match="service, firewall"):
        s.undo("passwords")
    for name in ("service", "firewall", "passwords"):
        s.undo(name)
    assert str(PASSWORDS) not in c.files and c.table is None and list(c.services) == ["cbm-defects-disk.service"] and ACCOUNT in c.accounts
    with pytest.raises(Stop, match="not finished"):
        s.start("trial")


def test_only_its_own_files_may_be_deleted():
    """The judgement alone is asked; nothing is deleted."""
    for path in ("/", "/home", "/home/doug", "/srv", "/etc", "/etc/passwd", "/etc/systemd/system", "/etc/systemd/system/ssh.service",
                 "/etc/postgresql-common", "/usr/local/lib", "/var/lib", "/var/lib/postgresql", "/mnt", "/mnt/NAS03", str(HOME), str(HOME / "x"), str(HOME) + "-other"):
        assert not may_delete(Path(path)), path
    for path in (STORE, LIB, STATE, DISK, UNITS / "cbm-defects.service", LIB / "uv"):
        assert may_delete(path), path


# --- the service, the firewall and the keys ------------------------------------------------------------------------


def test_the_program_starts_by_its_own_command_for_the_system_named():
    c = Pretend()
    s, said = _up(c)
    s.do()
    s.check = lambda: False
    with pytest.raises(Stop, match="not started"):
        s.start("trial")
    assert "cbm-defects.service" not in c.services
    _start(s, "trial")
    unit = c.files[f"{UNITS}/cbm-defects.service"]
    assert f"--loop --central {reach.CENTRALS[1]} --branch trial/170-defect" in unit and c.services["cbm-defects.service"] == "active" and "spends money" in said[-1]
    s.start("production")
    assert f"--central {reach.CENTRALS[0]} --branch main" in c.files[f"{UNITS}/cbm-defects.service"]
    s.update()
    assert c.services["cbm-defects.service"] == "active"
    s.stop()
    s.update()
    assert "cbm-defects.service" not in c.services


def test_the_two_lists_of_the_same_things_agree():
    """set_up.py runs before anything is installed, so it has its own."""
    assert len(MEMBERS) == 6 and "tom.gold@bma.test" not in MEMBERS     # a new tester's sign-in is not the program's (#177)
    assert set(set_up.CENTRALS.values()) == set(reach.CENTRALS) and set_up.MEMBERS == MEMBERS and set_up.CODE == reach.CODE
    hosts = {u.split("/")[2] for u in (*reach.CENTRALS, reach.CRM, reach.CLAUDE, reach.CODE)}
    assert TRIAL.match(set_up.BRANCHES["trial"]) and set_up.BRANCHES["production"] == "main"
    assert set(account_check.OPEN) < hosts == set(set_up.NAMES) and not set(account_check.SHUT) & hosts


def test_the_service_has_its_walls_and_limits_and_does_not_start_without_the_firewall():
    unit = set_up.service_text(reach.CENTRALS[0])
    for line in ("User=cbm-defects", "NoNewPrivileges=yes", "ProtectHome=yes", "ProtectSystem=strict", "MemoryMax=16G", "TasksMax=4096",
                 "Requires=cbm-defects-firewall.service cbm-defects-disk.service", "UMask=0077", "TemporaryFileSystem=/tmp:size=4G,mode=1777", "ExecStartPre=+/usr/sbin/nft list table inet cbm_defects", "ReadWritePaths=/srv/cbm-defects"):
        assert line in unit.splitlines(), line
    assert "ANTHROPIC" not in unit and "API_KEY" not in unit
    # Each of these would stop a closed space from having its own /proc.
    assert not [w for w in ("ProtectProc", "ProtectKernelTunables", "RestrictNamespaces", "ProcSubset") if w in unit]


def test_the_firewall_is_about_this_account_alone_and_remembers_an_address_for_a_day():
    c = Pretend()
    s, _ = _up(c)
    s.do()
    rules = [x.strip() for x in c.table.split("chain out {")[1].splitlines() if x.strip()]
    assert rules[1] == f"meta skuid != {c.accounts[ACCOUNT]} accept" and rules[-3].startswith("counter reject") and "192.0.2.7" in c.table
    assert all("dport 443" in r or "127.0.0.53" in r for r in rules[2:-3]) and "0.0.0.0/0" not in c.table
    hidden = [x for x in c.files[f"{UNITS}/cbm-defects.service"].splitlines() if x.startswith("Inaccessible")]
    assert hidden == [f"InaccessiblePaths=-{p}" for p in ("/data", "/mnt", "/script", "/run/dbus", "/run/timeshift")]
    loads = [a for _, a in c.ran if a[0].endswith("nft") and "-f" in a]
    assert "-c" in loads[0] and "-c" not in loads[1]               # read before it is put in place
    c.names, c.clock = {n: ["192.0.2.8"] for n in set_up.NAMES}, c.clock + 3600
    s.addresses()
    assert "192.0.2.7" in c.table and "192.0.2.8" in c.table
    c.clock += set_up.REMEMBER
    c.names = {n: [] for n in set_up.NAMES}                       # the names cannot be read: what is a day old goes
    s.addresses()
    assert "192.0.2" not in c.table and "160.79.104.0/23" in c.table


def test_a_key_is_checked_by_its_shape_and_never_shown(tmp_path, capsys):
    good = {"claude": "sk-ant-api03-" + "x" * 90, "central": "A" * 43}
    for which, name in (("claude", keys.CLAUDE), ("central", keys.CENTRAL)):
        other = good["central" if which == "claude" else "claude"]
        for bad in ("", "two words", other, good[which] + " more"):
            assert store_key.store(which, lambda q: bad, tmp_path) == 1
        assert not (tmp_path / name).exists()
        assert store_key.store(which, lambda q: f" {good[which]}\n", tmp_path) == 0
        assert keys.read(name, tmp_path).reveal() == good[which] and (tmp_path / name).stat().st_mode & 0o777 == 0o600
        assert store_key.KINDS[which][0] == name
    out = capsys.readouterr().out
    assert store_key.store("claude", lambda q: good["claude"], tmp_path / "no such folder") == 1
    assert "SAVED" in out and not [v for v in good.values() if v in out] and "two words" not in out


# --- the check -----------------------------------------------------------------------------------------------------------


def test_the_check_fails_when_one_thing_does_not_hold():
    c = Pretend()
    s, said = _up(c)
    s.do()
    good = {"systemd-run": "Holds: a\nHolds: b\n" + account_check.END + "\n", "sudo": "User cbm-defects is not allowed to run sudo on x.",
            "nft": "table inet cbm_defects", "systemctl": "MemoryMax=1\nTasksMax=2\nCPUQuotaPerSecUSec=12s"}
    answers, opens = dict(good), {str(HAND_OVER)}

    def run(args, *, user="", **kw):
        if user == "doug":
            return "yes" if args[-1] in opens else "no"
        return answers.get(args[0].rsplit("/", 1)[-1], "")

    c.run = run
    assert s.check() is True and "READY" in said[-1] and "NOT READY" not in said[-1]
    for change in ({"systemd-run": "Holds: a\nFAILS: b\n" + account_check.END}, {"systemd-run": "Holds: a\n"}, {"systemd-run": ""},
                   {"sudo": "may run ALL"}, {"nft": ""}, {"systemctl": "MemoryMax=infinity"}):
        answers.update(change)
        assert s.check() is False and "NOT READY" in said[-1], change
        answers.update(good)
    opens.add(str(HOME / ".config"))
    assert s.check() is False


def test_the_accounts_own_check_asks_what_the_plan_promises(monkeypatch, capsys):
    """The list is read, and its checks are not made here."""
    words = [w for w, _ in account_check.checks("doug")]
    for part in ("/home/doug", "administrator", "Docker", "group", "sign-in to GitHub", "cannot push", "network disks", "limits on memory", "disk is its own", "nowhere else", "pypi.org", "cannot change the program",
                 "closed spaces", "private", "six training members'"):
        assert [w for w in words if part in w], part

    def boom():
        raise RuntimeError("x")

    monkeypatch.setattr(account_check, "checks", lambda person: [("one", lambda: True), ("two", lambda: False), ("three", boom)])
    monkeypatch.setattr(account_check.program, "missing", lambda: [])
    monkeypatch.setattr(account_check.program, "account_problems", lambda: [])
    assert account_check.main() == 1
    assert capsys.readouterr().out.splitlines() == ["Holds: one", "FAILS: two", "FAILS: three (not checked: RuntimeError)", account_check.END]


def test_a_folder_that_can_be_read_is_named_and_a_hidden_one_is_not(tmp_path, monkeypatch):
    """Over a folder that stands in for the computer."""
    for name in ("usr/bin", "data/papers", "home/someone", "run/systemd", "run/dbus", "srv/other/x", "mnt"):
        (tmp_path / name).mkdir(parents=True)
    (tmp_path / "data/papers/x").write_text("x")
    (tmp_path / "run/dbus/bus").write_text("x")
    assert account_check.seen_folders(tmp_path) == [str(tmp_path / n) for n in ("data", "home", "run/dbus", "srv/other")]
    for name in ("data", "home", "run/dbus", "srv/other"):
        (tmp_path / name).chmod(0)
    try:
        assert account_check.seen_folders(tmp_path) == []
    finally:
        for name in ("data", "home", "run/dbus", "srv/other"):
            (tmp_path / name).chmod(0o700)


@pytest.mark.parametrize("words, holds", [("fatal: could not read Username for 'https://github.com': terminal prompts disabled", True),
                                          ("fatal: unable to access: Could not resolve host", False), ("fatal: detected dubious ownership", False)],
                         ids=["asked who it is", "no network", "another fault"])
def test_only_githubs_own_question_proves_that_it_cannot_push(monkeypatch, words, holds):
    class Done:
        def __init__(self, code, text=""):
            self.returncode, self.stderr = code, text

    monkeypatch.setattr(account_check, "_run", lambda *a, **kw: Done(128, words) if "push" in a else Done(0))
    assert account_check.push_is_refused() is holds


def test_dougs_page_says_what_the_script_does():
    page = (Path(set_up.__file__).parents[2] / "prds/170-defect-resolution-setup.html").read_text()
    source = Path(set_up.__file__).read_text()
    admins = source[source.index("def as_doug"):source.index("for x in lines:")].count("        line(")
    assert f"{len(account_check.checks('doug')) + admins} lines that each begin **Holds:**" in page
    assert f"`[1 of {len(set_up.STEPS)}]` to `[{len(set_up.STEPS)} of {len(set_up.STEPS)}]`" in page and "a list of seven numbered steps" in page
    for words in ("DONE. The program is not started.", "READY: the account is as it should be."):
        assert words in page and words in source
    for said in ("Paste the Claude key and press Enter. Nothing shows while you paste:", "SAVED. The repair program key, 43 characters, is in its file. It is not shown."):
        assert said in page
    assert "sk-ant" not in page
