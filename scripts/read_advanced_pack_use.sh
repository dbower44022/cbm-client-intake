#!/usr/bin/env bash
# Read, and change nothing: is EspoCRM's Advanced Pack add-on in use?
# Streamed to the server by scripts/on_crm.sh.
#
#   scripts/on_crm.sh production scripts/read_advanced_pack_use.sh
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md, after the same
# question about Google Integration. Advanced Pack brings Reports, Workflows
# and BPM (process flowcharts). Reads how many of each exist, which are
# active, and what has run in the last 90 days. Prints names and counts only.
set -uo pipefail
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$c = (new \Espo\Core\Application())->getContainer();
$em = $c->getByClass(\Espo\ORM\EntityManager::class);
$md = $c->getByClass(\Espo\Core\Utils\Metadata::class);
$since = date("Y-m-d H:i:s", time() - 90 * 86400);
$has = fn ($et) => (bool) $md->get(["entityDefs", $et]);

echo "== 1. Workflows\n";
if ($has("Workflow")) {
    foreach ($em->getRDBRepository("Workflow")->find() as $w) {
        echo "  ", ($w->get("isActive") ? "ACTIVE  " : "inactive"), " | ", $w->get("entityType"), " | ", $w->get("type"), " | ", $w->get("name"), "\n";
    }
    if ($has("WorkflowLogRecord")) {
        echo "  runs in the last 90 days: ", $em->getRDBRepository("WorkflowLogRecord")->where(["createdAt>=" => $since])->count(), "\n";
    }
}
echo "\n== 2. Reports\n";
if ($has("Report")) {
    foreach ($em->getRDBRepository("Report")->find() as $r) {
        $sched = $r->get("emailSendingInterval");
        echo "  ", $r->get("entityType"), " | ", $r->get("type"), " | ", $r->get("name"),
             " | emailed: ", ($sched ? $sched : "no"), " | modified ", substr((string) $r->get("modifiedAt"), 0, 10), "\n";
    }
}
echo "\n== 3. BPM process flowcharts and processes\n";
if ($has("BpmnFlowchart")) {
    foreach ($em->getRDBRepository("BpmnFlowchart")->find() as $f) {
        echo "  ", ($f->get("isActive") ? "ACTIVE  " : "inactive"), " | ", $f->get("targetType"), " | ", $f->get("name"), "\n";
    }
    if ($has("BpmnProcess")) {
        echo "  processes started in the last 90 days: ", $em->getRDBRepository("BpmnProcess")->where(["createdAt>=" => $since])->count(),
             "; running now: ", $em->getRDBRepository("BpmnProcess")->where(["status" => "Started"])->count(), "\n";
    }
}
echo "\n== 4. Report panels and dashlets that would lose their report\n";
foreach (["ReportPanel"] as $et) {
    if ($has($et)) { echo "  $et: ", $em->getRDBRepository($et)->count(), "\n"; }
}
echo "\nRead only: nothing was changed.\n";
' 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'
