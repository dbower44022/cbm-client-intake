"""The action menu (prds/server-admin-plan.md § 5.3, SA4, SA5, SA8, SA10, SA12).

An action is named, never written as a command. Its life, in
``server_action.state``:

- An action that can change data takes the safety copy first (SA10):
  ``waiting`` → the agent writes a database copy (``dumping``) → ``dumped`` →
  the worker asks DigitalOcean for a snapshot with the snapshot token
  (``snapshotting``) → ``ready`` → the agent runs it (``running``) →
  ``finished`` or ``failed``. If the copy or the snapshot fails, the action
  is never run.
- An action that cannot lose data starts at ``ready``.
- ``take_snapshot`` ends when its snapshot completes.
- The agent may answer ``refused``: the action is switched off in its
  ``actions.conf`` (SA8), or its parameters do not hold on the server.

One action at a time per server. Every request and every outcome is in
``server_action``; requests are also in the CRM's action log (router).
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Optional

log = logging.getLogger("cbm_intake.servers")

#: name -> (label, needs the safety copy, what it does, in words)
MENU: dict[str, tuple[str, bool, str]] = {
    "take_snapshot": ("Take a snapshot", True,
                      "Writes a database copy on the server, then takes a DigitalOcean snapshot of "
                      "the running server. Changes nothing else."),
    "restart_container": ("Restart one container", False,
                          "Restarts the chosen CRM container. The CRM is unavailable for about a "
                          "minute if it is espocrm."),
    "clear_cache_rebuild": ("Clear cache and rebuild", True,
                            "Runs the CRM's clear-cache and rebuild commands."),
    "crm_patch": ("Apply a CRM patch", True,
                  "Moves the CRM to a later patch (10.1.5 to 10.1.6) or a later minor version "
                  "(10.1 to 10.2): it stops the CRM, empties its cache, starts the new release, "
                  "reads EspoCRM's own start-up and check, and restarts the web server. Never a "
                  "new major version."),
    "os_updates": ("Apply operating system updates", True,
                   "Installs the waiting operating system updates: security updates only, or "
                   "all. Containers may restart if Docker itself is updated."),
    "reboot": ("Reboot", True,
               "Restarts the server. The CRM is unavailable for a few minutes; the silence "
               "alarm is held for 10 minutes."),
    "clean_disk": ("Clean up disk space", True,
                   "Removes container images not used for 7 days, system logs older than 14 "
                   "days and the package cache. Never the database copies."),
    "renew_certificate": ("Renew the certificate", False,
                          "Runs the server's own certificate renewal, then reloads the web server."),
    "fix_upload_owner": ("Fix upload folder ownership", False,
                         "Gives the CRM's upload folder back to the web user (33), so uploads work."),
}

FINAL = ("finished", "failed", "refused")
#: States the agent is handed an action in, and the step it takes then.
AGENT_STEP = {"waiting": ("dump", "dumping"), "ready": ("run", "running")}
#: How long a step may take before the action is called failed.
STEP_LIMIT = {"dumping": timedelta(hours=1), "running": timedelta(hours=2),
              "snapshotting": timedelta(hours=3), "waiting": timedelta(hours=1),
              "ready": timedelta(hours=1), "dumped": timedelta(hours=1)}
REBOOT_HOLD = timedelta(minutes=10)
#: The snapshot must follow its database copy closely, or the copy no longer
#: describes the server the snapshot captures.
DUMP_FRESH = timedelta(minutes=10)
_TAG = re.compile(r"^\d+\.\d+\.\d+-fpm$")
_CONTAINER = re.compile(r"^espocrm[a-z0-9-]*$")


class ActionRefused(Exception):
    """The request cannot be accepted; ``status`` is the HTTP answer."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _now() -> datetime:
    return datetime.now(timezone.utc)


def label(action: str) -> str:
    return MENU.get(action, (action, False, ""))[0]


def menu() -> list[dict[str, Any]]:
    return [{"key": k, "label": v[0], "safety": v[1], "help": v[2]} for k, v in MENU.items()]


# The first agent that installs a minor version and reads EspoCRM's start-up
# (plan phase 8, SA15). Older agents refuse a minor version themselves.
MINOR_AGENT = (1, 4, 0)


def _agent_at_least(version: str, want: tuple[int, ...]) -> bool:
    try:
        return tuple(int(x) for x in (version or "").split(".")[:3]) >= want
    except ValueError:
        return False


def check_params(action: str, params: dict[str, Any], reading: dict[str, Any],
                 agent_version: str = "") -> dict[str, Any]:
    """The parameters an action takes, checked here as well as on the agent."""
    if action == "restart_container":
        name = str(params.get("container") or "")
        names = {c.get("name") for c in reading.get("containers") or []}
        if not _CONTAINER.match(name) or name not in names:
            raise ActionRefused(400, "Choose one of this server's CRM containers to restart.")
        return {"container": name}
    if action == "crm_patch":
        tag = str(params.get("tag") or "").strip()
        if not _TAG.match(tag):
            raise ActionRefused(400, "Type the CRM release as it is tagged, such as 10.0.13-fpm.")
        current = next((c.get("image", "").split(":")[-1] for c in reading.get("containers") or []
                        if c.get("name") == "espocrm"), "")
        if current and _TAG.match(current):
            cur = tuple(int(x) for x in current.split("-")[0].split("."))
            new = tuple(int(x) for x in tag.split("-")[0].split("."))
            if new[0] != cur[0]:
                raise ActionRefused(400, f"The CRM runs {current}. {tag} is a new major version, "
                                         "which is upgraded by hand, not by the button.")
            if new <= cur:
                raise ActionRefused(400, f"The CRM already runs {current}; choose a later release.")
            if new[1] != cur[1] and not _agent_at_least(agent_version, MINOR_AGENT):
                raise ActionRefused(409, f"{tag} is a new minor version, which needs agent "
                                         f"{'.'.join(map(str, MINOR_AGENT))} or later on the server "
                                         f"(it runs {agent_version or 'an older one'}); run the "
                                         "install command again without a code to update it.")
        return {"tag": tag}
    if action == "os_updates":
        mode = str(params.get("mode") or "security")
        if mode not in ("security", "all"):
            raise ActionRefused(400, "Choose security updates only, or all updates.")
        return {"mode": mode}
    return {}


async def request(store: Any, server: dict[str, Any], action: str, params: dict[str, Any],
                  confirm: str, actor: str, snapshot_token: str,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """Accept one action for one server, or refuse it in words."""
    if action not in MENU:
        raise ActionRefused(400, "That is not an action on the menu.")
    if (confirm or "").strip().lower() != server["name"].strip().lower():
        raise ActionRefused(400, f"Type the server's name, {server['name']}, to confirm.")
    if not server.get("token_hash"):
        raise ActionRefused(409, f"{server['name']} is not connected; its agent must report first.")
    reading = server.get("last_reading") or {}
    allowed = reading.get("actions_allowed")
    if allowed is not None and action != "take_snapshot" and action not in allowed:
        raise ActionRefused(409, f"{label(action)} is switched off on {server['name']} itself "
                                 "(/etc/cbm-agent/actions.conf).")
    if allowed is None and action != "take_snapshot":
        raise ActionRefused(409, f"{server['name']}'s agent is too old to run actions; run the "
                                 "install command again without a code to update it.")
    clean = check_params(action, params or {}, reading, str(server.get("agent_version") or ""))
    needs_safety = MENU[action][1]
    if needs_safety:
        if not server.get("droplet_id"):
            raise ActionRefused(409, f"{server['name']} is not linked to its droplet, so no snapshot "
                                     "can be taken first; link it on the Health tab.")
        if not (snapshot_token or "").strip():
            raise ActionRefused(409, "No snapshot token is set, so the snapshot this action needs "
                                     "first cannot be taken. An administrator sets it at System "
                                     "Settings, Server Administration — DigitalOcean snapshot token.")
    busy = [a for a in await store.actions(server["id"]) if a["state"] not in FINAL]
    if busy:
        raise ActionRefused(409, f"{label(busy[0]['action'])} is still under way on "
                                 f"{server['name']}; wait for it to finish.")
    return await store.add_action(server["id"], action, clean, actor,
                                  "waiting" if needs_safety else "ready", now=now)


# --- the agent's side -------------------------------------------------------------------


async def hand_out(store: Any, server: dict[str, Any],
                   now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """The actions this report's answer carries, each marked as handed out."""
    when = now or _now()
    out = []
    for a in await store.actions(server["id"], states=list(AGENT_STEP)):
        step, next_state = AGENT_STEP[a["state"]]
        await store.update_action(a["id"], now=when, state=next_state)
        if step == "run" and a["action"] == "reboot":
            await store.set_silence_hold(server["id"], when + REBOOT_HOLD)
        out.append({"id": a["id"], "action": a["action"], "params": a["params"], "step": step})
    return out


async def take_results(store: Any, server: dict[str, Any], results: list[Any],
                       alert: Optional[Callable[[str], Awaitable[None]]] = None,
                       now: Optional[datetime] = None) -> int:
    """Record what the agent reports about the actions it was handed."""
    when = now or _now()
    taken = 0
    for r in results or []:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        a = await store.get_action(str(r["id"]))
        if not a or a["server_id"] != server["id"] or a["state"] in FINAL:
            continue
        step = r.get("step") or ("dump" if a["state"] == "dumping" else "run")
        outcome = r.get("state")
        output = str(r.get("output") or "")
        if outcome == "refused":
            await store.update_action(a["id"], now=when, state="refused", output=output,
                                      finished_at=when)
        elif step == "dump" and outcome == "finished":
            await store.update_action(a["id"], now=when, state="dumped",
                                      dump_path=str(r.get("dump_path") or ""), output=output)
        elif outcome == "finished":
            await store.update_action(a["id"], now=when, state="finished", output=output,
                                      finished_at=when)
        else:
            why = ("The database copy failed, so nothing was changed." if step == "dump"
                   else f"{label(a['action'])} failed.")
            await store.update_action(a["id"], now=when, state="failed",
                                      output=f"{why}\n{output}".strip(), finished_at=when)
            if alert:
                await alert(f"Server Administration: {server['name']}: {why}")
        taken += 1
    return taken


# --- the worker's side: snapshots and stuck steps -------------------------------------------


#: ``server_action.snapshot_id`` is 64 characters. A longer name once failed
#: the write AFTER DigitalOcean had accepted the snapshot, so the next pass
#: asked again: 20 snapshots in 20 minutes (stop 3, 12-02-26).
SNAPSHOT_NAME_MAX = 64


def snapshot_name(server: dict[str, Any], action: str, when: datetime) -> str:
    tail = f"-{when:%Y%m%d-%H%M}-{action.replace('_', '-')}"
    slug = re.sub(r"[^a-z0-9]+", "-", server["name"].lower()).strip("-")
    room = SNAPSHOT_NAME_MAX - len("sa-") - len(tail)
    return f"sa-{slug[:max(room, 1)].rstrip('-')}{tail}"


async def advance(store: Any, snapshot_client: Any,
                  alert: Optional[Callable[[str], Awaitable[None]]] = None,
                  now: Optional[datetime] = None) -> int:
    """Move each action whose next step is the application's: start the
    snapshot after the copy, watch it, and fail a step that has stalled.
    Returns the actions moved."""
    when = now or _now()
    moved = 0
    servers = {s["id"]: s for s in await store.list_servers()}
    for a in await store.actions(states=["dumped", "snapshotting", "waiting", "ready",
                                         "dumping", "running"]):
        try:
            moved += await _advance_one(store, a, servers, snapshot_client, alert, when)
        except Exception as exc:  # noqa: BLE001 — one action's fault never stops the others
            log.warning("server administration: action %s could not be moved on: %s", a["id"], exc)
    return moved


async def _advance_one(store: Any, a: dict[str, Any], servers: dict[str, dict[str, Any]],
                       snapshot_client: Any,
                       alert: Optional[Callable[[str], Awaitable[None]]],
                       when: datetime) -> int:
    """One action's next application step; returns 1 when it moved."""
    from core.digitalocean import DOError

    server = servers.get(a["server_id"])
    if server is None:
        await store.update_action(a["id"], now=when, state="failed", finished_at=when,
                                  output="The server was removed before the action ran.")
        return 1

    async def fail(why: str) -> None:
        await store.update_action(a["id"], now=when, state="failed", finished_at=when,
                                  output=(f"{why}\n{a.get('output') or ''}").strip())
        if alert:
            await alert(f"Server Administration: {server['name']}: {label(a['action'])} — {why}")

    if a["state"] == "dumped":
        copied = a.get("step_at") or a["asked_at"]
        if copied.tzinfo is None:
            copied = copied.replace(tzinfo=timezone.utc)
        if when - copied > DUMP_FRESH:
            await fail("The database copy is more than 10 minutes old, so no snapshot was taken "
                       "after it and the action was not run. Ask for it again.")
            return 1
        if snapshot_client is None or not server.get("droplet_id"):
            await fail("No snapshot could be taken (no snapshot token, or no droplet linked), "
                       "so the action was not run.")
            return 1
        name = snapshot_name(server, a["action"], when)
        # Claim the step BEFORE asking DigitalOcean: whatever fails after the
        # request, it is never sent twice.
        await store.update_action(a["id"], now=when, state="snapshotting", snapshot_id=name)
        try:
            act = await snapshot_client.snapshot_droplet(server["droplet_id"], name)
        except DOError as exc:
            await fail(f"DigitalOcean refused the snapshot, so the action was not run: {exc}")
            return 1
        await store.update_action(a["id"], now=when, do_action_id=str(act.get("id", ""))[:32])
        return 1

    if a["state"] == "snapshotting" and snapshot_client is not None:
        try:
            if a.get("do_action_id"):
                status = (await snapshot_client.action(a["do_action_id"])).get("status")
            else:
                # The request went out but its id was never stored: find the
                # snapshot by the name it was given.
                names = {i.get("name") for i in await snapshot_client.snapshots(server["droplet_id"])}
                status = "completed" if a.get("snapshot_id") in names else None
        except DOError as exc:
            log.warning("server administration: snapshot status unreadable: %s", exc)
            status = None
        if status == "completed":
            final = a["action"] == "take_snapshot"
            await store.update_action(a["id"], now=when, state="finished" if final else "ready",
                                      output=f"Snapshot {a['snapshot_id']} taken.",
                                      **({"finished_at": when} if final else {}))
            return 1
        if status == "errored":
            await fail("DigitalOcean's snapshot failed, so the action was not run.")
            return 1

    step_at = a.get("step_at") or a["asked_at"]
    if step_at.tzinfo is None:
        step_at = step_at.replace(tzinfo=timezone.utc)
    limit = STEP_LIMIT.get(a["state"])
    if limit and when - step_at > limit:
        fresh = await store.get_action(a["id"])
        if fresh and fresh["state"] == a["state"]:
            await fail(f"No progress for {int(limit.total_seconds() // 60)} minutes at step "
                       f"{a['state']}; the action is given up.")
            return 1
    return 0
