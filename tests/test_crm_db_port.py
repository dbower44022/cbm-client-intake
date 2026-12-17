"""The database's port, published from the CRM's own compose file (#141).

Plan: ``prds/141-crm-database-access-plan.md`` (revision 0.4, "The finding"
and "The options"); ``scripts/crm_db_reader.py``, the ``port`` and
``undo-port`` parts and ``status``.

The CRM's command script starts the CRM naming ``docker-compose.yml`` alone,
which ignores an override file, so the port lives in that file, between the
script's own marker lines. These tests hold: the block goes under the
database's service and nowhere else; nothing else in the file changes; the
undo gives back the file byte for byte; the file is saved before it is
changed; a file not as expected is refused; the database container is made
again naming the CRM's file alone, the way the command script starts it; a
dry run changes nothing; no password reaches a message; ``status`` says
truthfully what publishes the port.

No test here runs docker. The part was run against throwaway containers
(MariaDB 11.4, EspoCRM 10.1.5) and the CRM's own command script on 12-16-26;
the plan file records it.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ROOT_PASSWORD = "Zq9-root-never-shown"

#: The shape of the Association's docker-compose.yml (read 12-16-26, passwords
#: replaced), cut to what the script reads: the installer's first line, the
#: database's service, and a service that names the database under
#: depends_on, at a deeper indent.
COMPOSE = f"""# MODE: letsencrypt
# VERSION: 2.8.1

services:

  espocrm-db:
    image: mariadb@sha256:f4054da2
    container_name: espocrm-db
    command: --max-allowed-packet=64MB
    restart: always
    environment:
      MARIADB_ROOT_PASSWORD: {ROOT_PASSWORD}
      MARIADB_DATABASE: espocrm
    volumes:
      - ./data/mariadb/data:/var/lib/mysql
    networks:
      - espocrm-network

  espocrm:
    image: espocrm/espocrm:10.1.5-fpm
    container_name: espocrm
    volumes:
      - ./data/espocrm/persistent/data:/var/www/html/data
    depends_on:
      espocrm-db:
        condition: service_healthy
    networks:
      - espocrm-network

networks:
  espocrm-network:
    driver: bridge
"""


def _script():
    spec = importlib.util.spec_from_file_location("crm_db_reader_port", ROOT / "scripts/crm_db_reader.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["crm_db_reader_port"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def m():
    return _script()


# --- the block in the file -----------------------------------------------

def test_the_block_goes_under_the_database_service_and_nowhere_else(m):
    text = m.with_port(COMPOSE, "espocrm-db", "10.108.0.2")
    lines = text.split("\n")
    head = lines.index("  espocrm-db:")
    assert lines[head + 1:head + 5] == [
        f"    {m.BLOCK_BEGIN}",
        "    ports:",
        '      - "10.108.0.2:3306:3306"',
        f"    {m.BLOCK_END}",
    ]
    # nothing else moved: take the four lines out and the file is the CRM's own
    assert "\n".join(lines[:head + 1] + lines[head + 5:]) == COMPOSE
    assert m.without_block(text) == COMPOSE
    # the depends_on entry, deeper down, is not mistaken for the service
    assert text.count("ports:") == 1
    # the installer reads its mode from the first line; it stays first
    assert lines[0] == "# MODE: letsencrypt"
    assert m.block_address(text) == "10.108.0.2"
    assert m.block_address(COMPOSE) is None


def test_a_second_run_is_the_same_file_and_a_new_address_replaces_the_old(m):
    once = m.with_port(COMPOSE, "espocrm-db", "10.108.0.2")
    assert m.with_port(once, "espocrm-db", "10.108.0.2") == once
    moved = m.with_port(once, "espocrm-db", "10.108.0.9")
    assert "10.108.0.2" not in moved and m.block_address(moved) == "10.108.0.9"
    assert m.without_block(moved) == COMPOSE


def test_what_the_other_readers_of_the_file_read_is_unchanged(m):
    """The sandbox reset reads ``KEY: value`` lines and ``- ./`` mounts; the
    CRM's command script reads ``MARIADB_*`` from the database's section."""
    text = m.with_port(COMPOSE, "espocrm-db", "10.108.0.2")
    def keyed(t):
        return [ln.strip() for ln in t.splitlines() if ":" in ln and not ln.strip().startswith(("#", "-", "ports"))]
    def mounts(t):
        return [ln.strip() for ln in t.splitlines() if ln.strip().startswith("- ./")]
    assert keyed(text) == keyed(COMPOSE) and mounts(text) == mounts(COMPOSE)
    # the server agent's patch rewrites image lines only; the block survives it
    import re
    patched = re.sub(r"(image:\s*espocrm/espocrm:)\S+", r"\g<1>10.1.6-fpm", text)
    assert m.block_address(patched) == "10.108.0.2"


@pytest.mark.parametrize("bad, words", [
    (COMPOSE.replace("    container_name: espocrm-db\n",
                     "    container_name: espocrm-db\n    ports:\n      - \"3306:3306\"\n"), "did not write"),
    (COMPOSE.replace("    container_name: espocrm-db\n",
                     "    container_name: espocrm-db\n    network_mode: host\n"), "did not write"),
    (COMPOSE.replace("  espocrm-db:\n    image", "  espocrm-db:\n    # >>> cbm-crm-db-port: half\n    image"),
     "not as one"),
    (COMPOSE.replace("  espocrm-db:\n    image", "  espocrm-dbx:\n    image"), "exactly once"),
    (COMPOSE.replace("services:\n", "services:\n  espocrm-db:\n    image: x\n", 1), "exactly once"),
    (COMPOSE.replace("services:\n", "servicez:\n"), "services:"),
])
def test_a_file_not_as_expected_is_refused(m, bad, words):
    with pytest.raises(m.Stop) as caught:
        m.with_port(bad, "espocrm-db", "10.108.0.2")
    assert words in str(caught.value) and "Nothing was changed" in str(caught.value)


# --- docker compose's own reading ----------------------------------------

def _reading(ports=None, image="mariadb@sha256:f4054da2"):
    db = {"image": image, "environment": {"MARIADB_ROOT_PASSWORD": ROOT_PASSWORD}}
    if ports:
        db["ports"] = ports
    return {"name": "espocrm", "services": {"espocrm-db": db, "espocrm": {"image": "espocrm"}}}


PORT = [{"mode": "ingress", "host_ip": "10.108.0.2", "target": 3306, "published": "3306", "protocol": "tcp"}]


def _fake_compose(m, monkeypatch, readings):
    seen = []

    def run(argv, **kw):
        seen.append((argv, kw.get("cwd")))
        return 0, json.dumps(readings[len(seen) - 1]), ""
    monkeypatch.setattr(m, "run", run)
    return seen


def test_only_the_port_may_differ_in_docker_composes_reading(m, monkeypatch, tmp_path):
    seen = _fake_compose(m, monkeypatch, [_reading(), _reading(PORT)])
    m.check_only_the_port_differs(tmp_path, COMPOSE, "new", "espocrm-db", "10.108.0.2")
    # read in the CRM's own folder, so its paths and project name are its own;
    # the trial copy is gone afterwards
    assert all(cwd == tmp_path for _, cwd in seen) and list(tmp_path.iterdir()) == []
    assert all(argv[:3] == ["docker", "compose", "-f"] and argv[-3:] == ["config", "--format", "json"]
               for argv, _ in seen)

    for later in (_reading(PORT, image="mariadb:latest"),                       # something else moved
                  _reading([{**PORT[0], "host_ip": "0.0.0.0"}]),                 # every address
                  _reading(PORT + [{**PORT[0], "host_ip": "104.131.180.52"}])):  # a second one
        _fake_compose(m, monkeypatch, [_reading(), later])
        with pytest.raises(m.Stop):
            m.check_only_the_port_differs(tmp_path, COMPOSE, "new", "espocrm-db", "10.108.0.2")

    _fake_compose(m, monkeypatch, [_reading(PORT), _reading()])               # the undo
    m.check_only_the_port_differs(tmp_path, "old", COMPOSE, "espocrm-db", None)


def test_a_refusal_from_docker_compose_never_shows_a_password(m, monkeypatch, tmp_path):
    m.hide_compose_secrets(COMPOSE)
    monkeypatch.setattr(m, "run", lambda argv, **kw: (
        1, "", f"yaml: line 12: could not find expected ':' near MARIADB_ROOT_PASSWORD: {ROOT_PASSWORD}"))
    with pytest.raises(m.Stop) as caught:
        m.compose_json(tmp_path, "docker-compose.yml")
    assert ROOT_PASSWORD not in str(caught.value) and "(hidden)" in str(caught.value)


# --- the part, end to end against fakes ----------------------------------

class Server:
    """The CRM's compose folder and Docker, faked: what is published follows
    the file the last ``up`` read."""

    def __init__(self, m, monkeypatch, tmp_path, text=COMPOSE, published=(), rules=True):
        self.folder = tmp_path
        (tmp_path / "docker-compose.yml").write_text(text)
        (tmp_path / "docker-compose.yml").chmod(0o644)
        self.now = list(published)
        self.ups: list[list[str]] = []
        monkeypatch.setattr(m, "compose_place", lambda: (tmp_path, "espocrm-db"))
        monkeypatch.setattr(m, "published", lambda: list(self.now))
        monkeypatch.setattr(m, "firewall_rules", lambda: ["-A DOCKER-USER ... cbm-crm-db"] * 2 if rules else [])
        monkeypatch.setattr(m, "wait_for_database", lambda seconds=90: True)
        monkeypatch.setattr(m, "check_only_the_port_differs", lambda *a: None)
        monkeypatch.setattr(m, "run", self.run)

    def run(self, argv, **kw):
        if argv[:2] == ["docker", "compose"] and "up" in argv:
            self.ups.append(argv)
            address = m_block_address((self.folder / argv[argv.index("-f") + 1]).read_text())
            self.now = [f"{address}:3306"] if address else []
            return 0, "", ""
        raise AssertionError(f"unexpected command {argv}")

    @property
    def text(self):
        return (self.folder / "docker-compose.yml").read_text()

    def backups(self):
        return sorted(p.name for p in self.folder.glob("docker-compose.yml.pre-cbm-db-port-*"))


def m_block_address(text):
    return sys.modules["crm_db_reader_port"].block_address(text)


def _args(apply=False, without_firewall=False):
    return argparse.Namespace(apply=apply, without_firewall=without_firewall)


def test_a_dry_run_changes_nothing_and_starts_nothing(m, monkeypatch, tmp_path, capsys):
    server = Server(m, monkeypatch, tmp_path)
    m._change_port(_args(), "10.108.0.2")
    out = capsys.readouterr().out
    assert server.text == COMPOSE and server.ups == [] and server.backups() == []
    assert "DRY RUN: nothing was changed" in out
    assert '- "10.108.0.2:3306:3306"' in out                  # the lines it would add are shown
    assert ROOT_PASSWORD not in out


def test_apply_saves_the_file_writes_the_block_and_starts_the_database_as_command_sh_does(
        m, monkeypatch, tmp_path, capsys):
    server = Server(m, monkeypatch, tmp_path)
    m._change_port(_args(apply=True), "10.108.0.2")
    out = capsys.readouterr().out
    assert server.text == m.with_port(COMPOSE, "espocrm-db", "10.108.0.2")
    assert (tmp_path / "docker-compose.yml").stat().st_mode & 0o777 == 0o644
    [backup] = server.backups()
    assert (tmp_path / backup).read_text() == COMPOSE
    # the CRM's own file named alone, as command.sh names it; the database alone
    assert server.ups == [["docker", "compose", "-f", "docker-compose.yml", "up", "-d", "--no-deps", "espocrm-db"]]
    assert "Published now: 10.108.0.2:3306." in out and "every start of the CRM keeps it" in out
    assert ROOT_PASSWORD not in out
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []   # no trial file left

    # a second run: nothing to do, nothing started
    m._change_port(_args(apply=True), "10.108.0.2")
    assert "Already so; nothing to do." in capsys.readouterr().out
    assert len(server.ups) == 1 and len(server.backups()) == 1


def test_the_undo_gives_back_the_crms_file_byte_for_byte(m, monkeypatch, tmp_path, capsys):
    server = Server(m, monkeypatch, tmp_path, text=m.with_port(COMPOSE, "espocrm-db", "10.108.0.2"),
                    published=["10.108.0.2:3306"])
    m._change_port(_args(), None)
    assert server.ups == [] and "DRY RUN" in capsys.readouterr().out
    m._change_port(_args(apply=True), None)
    out = capsys.readouterr().out
    assert server.text == COMPOSE and server.now == []
    assert "published nowhere" in out
    # nothing of this script's left: a further undo starts nothing
    m._change_port(_args(apply=True), None)
    assert len(server.ups) == 1 and "nothing to undo" in capsys.readouterr().out


def test_the_undo_leaves_alone_a_port_this_script_did_not_publish(m, monkeypatch, tmp_path, capsys):
    server = Server(m, monkeypatch, tmp_path, published=["10.108.0.2:3306"])
    m._change_port(_args(apply=True), None)
    assert server.ups == [] and server.text == COMPOSE and "left alone" in capsys.readouterr().out


def test_no_port_before_the_firewall_rule(m, monkeypatch, tmp_path):
    server = Server(m, monkeypatch, tmp_path, rules=False)
    with pytest.raises(m.Stop) as caught:
        m._change_port(_args(apply=True), "10.108.0.2")
    assert "firewall" in str(caught.value) and server.text == COMPOSE and server.ups == []


def test_an_override_file_this_script_wrote_once_is_taken_away(m, monkeypatch, tmp_path):
    server = Server(m, monkeypatch, tmp_path)
    (tmp_path / m.OVERRIDE_NAME).write_text(f"# {m.MARK}\nservices: {{}}\n")
    m._change_port(_args(apply=True), "10.108.0.2")
    assert not (tmp_path / m.OVERRIDE_NAME).exists() and m.block_address(server.text) == "10.108.0.2"


def test_an_override_file_someone_else_wrote_stops_everything(m, monkeypatch, tmp_path):
    server = Server(m, monkeypatch, tmp_path)
    (tmp_path / m.OVERRIDE_NAME).write_text("services: {}\n")
    for address in ("10.108.0.2", None):
        with pytest.raises(m.Stop):
            m._change_port(_args(apply=True), address)
    assert server.text == COMPOSE and server.ups == [] and (tmp_path / m.OVERRIDE_NAME).exists()


def test_when_docker_compose_cannot_start_it_the_crms_file_is_put_back(m, monkeypatch, tmp_path):
    server = Server(m, monkeypatch, tmp_path)
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        return (1, "", f"failed near {ROOT_PASSWORD}") if len(calls) == 1 else (0, "", "")
    monkeypatch.setattr(m, "run", run)
    m.hide_compose_secrets(COMPOSE)
    with pytest.raises(m.Stop) as caught:
        m._change_port(_args(apply=True), "10.108.0.2")
    assert server.text == COMPOSE and len(calls) == 2           # put back, and started again
    assert ROOT_PASSWORD not in str(caught.value) and "back as it was" in str(caught.value)


# --- status ----------------------------------------------------------------

@pytest.mark.parametrize("now, in_file, override, words", [
    (["10.108.0.2:3306"], "10.108.0.2", "absent", "keeps it"),
    ([], "10.108.0.2", "absent", "has not been made again"),
    (["10.108.0.9:3306"], "10.108.0.2", "absent", "WARNING"),
    (["10.108.0.2:3306"], None, "mine", "takes it away"),
    (["10.108.0.2:3306"], None, "absent", "takes it away"),
    ([], None, "foreign", "WARNING"),
    ([], None, "absent", "published nowhere"),
])
def test_status_says_what_publishes_the_port_and_whether_it_lasts(m, now, in_file, override, words):
    assert words in " ".join(m.port_verdict(now, in_file, override))


def test_status_looks_in_the_crms_own_folder_for_commands_naming_the_file(m):
    import inspect

    source = inspect.getsource(m.cmd_status)
    assert "/var/www/espocrm/*.sh" in source and '\\"$1\\"/*.sh' in source
    assert "made_from()" in source and "port_verdict(" in source


def test_every_docker_command_has_its_standard_input_closed(m):
    import inspect

    source = inspect.getsource(m)
    assert "stdin=None if text_in is not None else subprocess.DEVNULL" in source
    assert source.count("subprocess.run(") == 1 and "subprocess.Popen" not in source
