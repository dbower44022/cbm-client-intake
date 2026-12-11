#!/usr/bin/env bash
# Run the application on this computer against the Business Mentors
# Association's training CRM, with every UI standards switch on, so each
# screen can be checked rendered (prds/ui-standards-build-plan.md phase 6).
#
#   ./scripts/local_association.sh        then open http://localhost:8010/
#
# The CRM's API key is read from ~/.config/cbm-local/association-secrets.env
# (one line, ESPO_API_KEY=...), a file only its owner reads; this script never
# prints it. Sign-ins are typed by a person in the browser: the local
# application passes them to the Association's CRM.
set -euo pipefail
SECRETS="$HOME/.config/cbm-local/association-secrets.env"
if [ ! -f "$SECRETS" ]; then
  echo "Missing $SECRETS: create it with one line, ESPO_API_KEY=<the key>." >&2
  exit 1
fi
cd "$(dirname "$0")/.."
VENV="$HOME/Dropbox/Projects/cbm-client-intake/.venv"

docker start cbm-client-intake-db-1 >/dev/null
# Wait until the database answers (it takes a few seconds after a start).
for i in $(seq 1 60); do
  if docker exec cbm-client-intake-db-1 pg_isready -U cbm >/dev/null 2>&1; then break; fi
  sleep 1
done
# A database of its own, so the local copy never collides with tables other
# work left in the shared one.
if ! docker exec cbm-client-intake-db-1 psql -U cbm -d postgres -tAc \
     "SELECT 1 FROM pg_database WHERE datname='cbm_ui_local'" | grep -q 1; then
  docker exec cbm-client-intake-db-1 psql -U cbm -d postgres -c "CREATE DATABASE cbm_ui_local" >/dev/null
fi

export ESPO_DRY_RUN=false
export ESPO_BASE_URL="https://crm.businessmentorsassociation.org"
export DATABASE_URL="postgresql://cbm:cbm@localhost:5432/cbm_ui_local"
export SESSION_COOKIE_SECURE=false
export SESSION_SECRET="${SESSION_SECRET:-$(openssl rand -hex 32)}"
export APP_BASE_URL="http://localhost:8010"
export ORGANIZATION_NAME="Business Mentors Association"
export ORGANIZATION_ABBREVIATION="BMA"
export SANDBOX_ADDRESS_DOMAIN="bma.test"

# The UI standards, all on.
for k in UI_LOOK UI_POPUPS UI_HEADER UI_GRIDS UI_PILOT UI_SESSIONS UI_COURSES UI_HELP; do export "$k=true"; done
# The features the Association uses (from the repository's records).
for k in HOME_V2 MEMBER_SETTINGS SIGNIN_GUARD CHAPTER_NEWS PORTAL_CALENDAR \
         TRAINING_COURSES TRAINING_CENTER AMBASSADOR_PROGRAM BUSINESS_EVALUATION \
         INTAKE_SURVEY MENTOR_MATCH FEEDBACK_SURVEYS RECORD_HISTORY_TAB ACTIVITY_PAGE \
         USER_ADMIN EMAIL_TEMPLATE_EDITOR CAMPAIGNS_ENABLED ANALYTICS_ENABLED \
         SETUP_ENABLED HOME_OVERDUE_SESSIONS RECORD_QUICK_ADD; do export "$k=true"; done

set -a
# shellcheck disable=SC1090
. "$SECRETS"
set +a

"$VENV/bin/alembic" upgrade head
exec "$VENV/bin/uvicorn" main:app --port 8010
