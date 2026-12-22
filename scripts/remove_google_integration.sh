#!/usr/bin/env bash
# Remove EspoCRM's Google Integration add-on from a CRM, and every role entry
# that names one of its scopes. Streamed to the server by scripts/on_crm.sh.
#
#   scripts/on_crm.sh rehearsal  scripts/remove_google_integration.sh            # dry run
#   scripts/on_crm.sh rehearsal  scripts/remove_google_integration.sh --apply
#   scripts/on_crm.sh production scripts/remove_google_integration.sh --apply --production
#
# Doug's ruling D2 (prds/espocrm-10-upgrade-plan.md § 7, 12-06-26): the add-on
# was never used on Cleveland's production CRM, and EspoCRM 10.1 needs a
# release of it we would otherwise have to find. Removed before the upgrade.
# Production needs the extra --production flag, and Server Administration's
# "Take a snapshot" first. The add-on's database tables are left in place
# (harmless, and EspoCRM does not drop them). Our own CSession field
# googleCalendarEventId is in our custom metadata and is not touched.
#
# What --apply does: uninstalls and deletes the add-on with EspoCRM's own
# command (php command.php extension -u); then, for every role, removes the
# scope-level and field-level entries naming a scope that no longer exists
# (EspoCRM 10 refuses to save a role that names a missing scope); then clears
# the cache and rebuilds.
# Undo: reinstall the add-on's package in Administration > Extensions; the
# role entries were "no access" grants for an unused add-on.
set -uo pipefail
apply=0; prod=0
for a in "$@"; do case "$a" in --apply) apply=1 ;; --production) prod=1 ;; esac; done
if [ "$(hostname)" = "cbm-espocrm-prod" ] && [ "$apply" = 1 ] && [ "$prod" = 0 ]; then
  echo "STOP: this is Cleveland's production CRM; add --production (after a snapshot)."; exit 1
fi
cd /var/www/espocrm || { echo "STOP: /var/www/espocrm not found"; exit 1; }
php() { docker exec -u www-data -w /var/www/html espocrm php "$@" 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'; }
echo "== $( [ "$apply" = 1 ] && echo APPLY || echo 'DRY RUN') on $(hostname)"

echo; echo "== 1. The add-on"
php command.php extension -l | grep -A3 -i "google" || echo "  not listed"

roles_code='
require "bootstrap.php";
$c = (new \Espo\Core\Application())->getContainer();
$em = $c->getByClass(\Espo\ORM\EntityManager::class);
$md = $c->getByClass(\Espo\Core\Utils\Metadata::class);
$apply = getenv("APPLY") === "1";
$google = ["GoogleCalendar", "GoogleContacts", "GoogleCalendarEvent", "GoogleCalendarUser", "GoogleContactsGroup", "GoogleContactsPair", "GoogleContactsUser", "GoogleCalendarRecurrentEvent"];
$n = 0;
foreach ($em->getRDBRepository("Role")->find() as $r) {
    $changed = false;
    foreach (["data", "fieldData"] as $attr) {
        // Decoded as objects, never as arrays: an array turns an empty {} into [],
        // and EspoCRM 10 refuses every later save of a role whose field rules hold
        // a list (#159). An empty list already stored becomes {} when it is saved.
        $v = json_decode(json_encode($r->get($attr) ?: new \stdClass()));
        if (!is_object($v)) { $v = new \stdClass(); }
        foreach (array_keys(get_object_vars($v)) as $scope) {
            if ($attr === "fieldData" && $v->{$scope} === []) { $v->{$scope} = new \stdClass(); }
            if (in_array($scope, $google, true) || !$md->get(["scopes", $scope])) {
                echo "  ", $r->get("name"), ": $attr names $scope", ($apply ? " — removed" : ""), "\n";
                unset($v->{$scope}); $changed = true; $n++;
            }
        }
        if ($changed && $apply) { $r->set($attr, $v); }
    }
    // No hooks: a command-line run has no signed-in user, and the stream hook
    // needs one. The cache is cleared right after, which is what the hooks do for roles.
    if ($changed && $apply) { $em->saveEntity($r, ["skipHooks" => true]); }
}
echo $n ? "  $n entries\n" : "  none\n";
echo "ROLES STEP DONE\n";
'

echo; echo "== 2. Role entries naming the add-on's scopes (or any missing scope)"
docker exec -e APPLY=0 -u www-data -w /var/www/html espocrm php -r "$roles_code" 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'

[ "$apply" = 1 ] || { echo; echo "DRY RUN: nothing changed. Run again with --apply."; exit 0; }

echo; echo "== 3. Uninstalling"
if php command.php extension -l | grep -qi "Name: Google Integration"; then
  out="$(php command.php extension -u --name="Google Integration")"; echo "  $out"
  echo "$out" | grep -q "uninstalled" || { echo "STOP: the add-on was not uninstalled; roles left as they are."; exit 1; }
else
  echo "  already uninstalled"
fi

echo; echo "== 4. Cleaning the roles"
docker exec -e APPLY=1 -u www-data -w /var/www/html espocrm php -r "$roles_code" 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)' | tee /tmp/roles-step.out
grep -q "ROLES STEP DONE" /tmp/roles-step.out || { echo "STOP: the role step did not finish."; exit 1; }

echo; echo "== 5. Clear cache and rebuild"
php command.php clear-cache >/dev/null; php command.php rebuild && echo "  rebuilt"
echo; echo "== 6. After"
php command.php extension -l | grep -i -c "google" | sed 's/^/  add-ons named Google still listed: /'
site="$(grep -oE "'siteUrl' => '[^']+'" data/espocrm/data/config.php | sed -E "s/.*'(https?:[^']+)'/\1/")"
echo "  $site/api/v1/App/user answers $(curl -sk -m 15 -o /dev/null -w '%{http_code}' "$site/api/v1/App/user") (401 = the CRM is up)"
echo "APPLY finished."
