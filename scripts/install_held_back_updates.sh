#!/usr/bin/env bash
# Install the updates `apt-get upgrade` holds back on a CRM server: the new
# kernel and nftables. Streamed to the server by scripts/on_crm.sh.
#
#   scripts/on_crm.sh production scripts/install_held_back_updates.sh           # dry run
#   scripts/on_crm.sh production scripts/install_held_back_updates.sh --apply   # install
#
# Written 12-06-26 (Doug's yes, step 4 of Cleveland production's maintenance).
# Server Administration's "Apply operating system updates" runs
# `apt-get upgrade`, which never installs a package that brings in a new one —
# a new kernel always does — so these stay waiting. fwupd (the firmware
# updater, 1.9 to 2.0) is left out on purpose: a virtual server has no
# firmware for it to update. Nothing restarts here: the new kernel takes
# effect at the next reboot, done afterwards with Server Administration's
# Reboot action (which takes its database copy and snapshot first).
#
# Undo: none needed — the running kernel stays installed and selectable.
set -euo pipefail
pkgs="linux-virtual linux-image-virtual linux-headers-virtual linux-headers-generic nftables libnftables1"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q >/dev/null
if [ "${1:-}" = "--apply" ]; then
  # shellcheck disable=SC2086
  apt-get install -y -q --only-upgrade $pkgs
  echo; echo "installed kernels: $(ls /boot/vmlinuz-* | sed 's#/boot/vmlinuz-##' | tr '\n' ' ')"
  echo "running kernel: $(uname -r); reboot needed: $([ -e /var/run/reboot-required ] && echo yes || echo no)"
  echo "still waiting:"; apt list --upgradable 2>/dev/null | tail -n +2
  echo "APPLY finished."
else
  # shellcheck disable=SC2086
  apt-get install -s --only-upgrade $pkgs | grep -E '^(Inst|Conf|Remv)' | grep -v '^Conf'
  echo "DRY RUN: nothing installed. Run again with --apply."
fi
