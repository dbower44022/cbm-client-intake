#!/usr/bin/env bash
# Read, and change nothing: is this CRM ready for EspoCRM 10.1?
# Streamed to the server by scripts/on_crm.sh; nothing is copied there.
#
#   scripts/on_crm.sh production scripts/read_espocrm10_readiness.sh
#
# Phase 1 of prds/espocrm-10-upgrade-plan.md (12-06-26). Reads: the EspoCRM
# version, the installed extensions and their versions, our custom code in
# custom/Espo/Custom and client/custom/src scanned for what EspoCRM 10.0
# removed, every role's field entries checked against the entity
# definitions, and the database's version. Prints no password, key or
# environment variable. Runs PHP inside the espocrm container as www-data,
# read-only: it loads EspoCRM's metadata and the Role and Extension records
# and writes nothing.
set -uo pipefail
cd /var/www/espocrm 2>/dev/null || { echo "STOP: /var/www/espocrm not found"; exit 1; }
root=data/espocrm
h() { printf '\n== %s\n' "$1"; }

h "1. Versions"
echo "image: $(docker inspect -f '{{.Config.Image}}' espocrm)"
grep -oE "'version' => '[^']+'" "$root/data/config.php" | head -1
docker exec espocrm php -r 'echo "PHP ", PHP_VERSION, "\n";'
docker exec espocrm-db sh -c 'echo "MariaDB $MARIADB_VERSION"'

h "2. Extensions (installed and their versions) and records"
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$app = new \Espo\Core\Application();
$c = $app->getContainer();
$em = $c->getByClass(\Espo\ORM\EntityManager::class);
foreach ($em->getRDBRepository("Extension")->where(["isInstalled" => true])->find() as $e) {
    echo $e->get("name"), " ", $e->get("version"), " (installed ", $e->get("createdAt"), ")\n";
}
echo "\n-- roles whose field entries name a field the entity does not have:\n";
$md = $c->getByClass(\Espo\Core\Utils\Metadata::class);
$bad = 0;
foreach ($em->getRDBRepository("Role")->find() as $r) {
    $fd = $r->get("fieldData");
    $fd = is_object($fd) ? json_decode(json_encode($fd), true) : ($fd ?: []);
    foreach ($fd as $scope => $fields) {
        if (!is_array($fields)) continue;
        if (!$md->get(["scopes", $scope])) { echo "  ", $r->get("name"), ": scope $scope does not exist\n"; $bad++; continue; }
        foreach ($fields as $f => $v) {
            if (!$md->get(["entityDefs", $scope, "fields", $f])) { echo "  ", $r->get("name"), ": $scope.$f\n"; $bad++; }
        }
    }
    $d = $r->get("data");
    $d = is_object($d) ? json_decode(json_encode($d), true) : ($d ?: []);
    foreach ($d as $scope => $v) {
        if (!$md->get(["scopes", $scope])) { echo "  ", $r->get("name"), ": scope $scope does not exist (scope level)\n"; $bad++; }
    }
}
echo $bad ? "  $bad found\n" : "  none\n";
' 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'

h "3. Our custom code: what is there"
for d in custom/Espo/Custom client/custom/src custom/Espo/Modules client/custom/modules; do
  [ -d "$root/$d" ] || { echo "$d: absent"; continue; }
  echo "$d: $(find "$root/$d" -type f | wc -l) files; kinds: $(find "$root/$d" -type f | sed -E 's/.*\.//' | sort | uniq -c | tr -s ' ' | tr '\n' ' ')"
done
echo "-- custom/Espo/Custom code files (not JSON metadata):"
find "$root/custom/Espo/Custom" -type f ! -name '*.json' 2>/dev/null | sed "s#^$root/##" | head -40
echo "-- client/custom/src files:"
find "$root/client/custom/src" -type f 2>/dev/null | sed "s#^$root/##" | head -40
echo "-- modules present (extensions' own code): $(ls "$root/custom/Espo/Modules" 2>/dev/null | tr '\n' ' ')"

h "4. Our custom code: anything EspoCRM 10 removed"
pat='Espo\.ui\b|Espo\.utils\b|SelectManager|serviceName|getLinkMultipleIdList|->get\(.[a-z]+Ids?.\)|Espo\\\\Core\\\\Select\\\\|Espo\\Core\\SelectManagers|Espo\\Core\\Templates'
for d in custom/Espo/Custom client/custom/src; do
  [ -d "$root/$d" ] && grep -rnE "$pat" "$root/$d" 2>/dev/null | sed "s#^$root/##" | cut -c1-220
done
echo "-- scheduled jobs and their job names:"
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$em = (new \Espo\Core\Application())->getContainer()->getByClass(\Espo\ORM\EntityManager::class);
foreach ($em->getRDBRepository("ScheduledJob")->find() as $j) {
    echo "  ", $j->get("job"), " | ", $j->get("status"), " | ", $j->get("scheduling"), "\n";
}' 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'

h "5. Formula scripts in our metadata that call functions by name (for review)"
grep -rlE '"formula"|beforeSaveCustomScript' "$root/custom/Espo/Custom/Resources/metadata" 2>/dev/null | sed "s#^$root/##" | head -20

echo; echo "Read only: nothing was changed."
