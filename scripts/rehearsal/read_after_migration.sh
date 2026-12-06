#!/usr/bin/env bash
# Read, and change nothing: the rehearsal copy's state after the EspoCRM 10
# migration — what the image's "install" action may have reset, and why the
# readiness check did not pass. Streamed by scripts/on_crm.sh rehearsal.
set -uo pipefail
cd /var/www/espocrm || exit 1
c() { docker exec -u www-data -w /var/www/html espocrm bin/command "$@" 2>&1 | head -5; }
echo "== 1. Readiness check, as root and as www-data"
docker exec -w /var/www/html espocrm bin/command app-check 2>&1 | head -5; echo "  (exit ${PIPESTATUS[0]} as root)"
docker exec -u www-data -w /var/www/html espocrm bin/command app-check 2>&1 | head -5; echo "  (exit ${PIPESTATUS[0]} as www-data)"
echo; echo "== 2. Settings the install action would have reset"
for k in version isInstalled cronDisabled siteUrl defaultPermissions.user jobRunInParallel language database.dbname database.host; do
  printf '  %-24s %s\n' "$k" "$(c config:get "$k")"
done
echo; echo "== 3. Scheduled jobs and the admin user"
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$em = (new \Espo\Core\Application())->getContainer()->getByClass(\Espo\ORM\EntityManager::class);
$a = $em->getRDBRepository("ScheduledJob")->where(["status" => "Active"])->count();
$t = $em->getRDBRepository("ScheduledJob")->count();
echo "  scheduled jobs active: $a of $t\n";
foreach ($em->getRDBRepository("User")->where(["type" => "admin"])->find() as $u) {
    echo "  admin ", $u->get("userName"), " modified ", $u->get("modifiedAt"), "\n";
}
foreach ($em->getRDBRepository("Extension")->where(["isInstalled" => true])->find() as $e) {
    echo "  extension ", $e->get("name"), " ", $e->get("version"), "\n";
}' 2>&1 | grep -vE '^(PHP )?(Deprecated|Warning|Notice)'
echo; echo "== 4. Containers"
docker ps -a --format '  {{.Names}}  {{.Image}}  {{.Status}}'
echo; echo "Read only: nothing was changed."
