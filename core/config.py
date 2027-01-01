"""Application configuration, loaded from environment / .env."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .version import release_stamp


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    espo_base_url: str = "https://crm.example.org"
    espo_api_key: str = ""
    espo_dry_run: bool = True
    allowed_origins: str = "http://localhost:8000"
    request_timeout_seconds: int = 20
    # How long the web process and the worker remember CRM metadata (field
    # definitions, layouts, labels, enum options) before re-reading it. A
    # feature-detected field therefore shows within this window of its build.
    # 0 = read the CRM every time. Scripts never cache (core/espo module note).
    crm_metadata_cache_seconds: int = 60
    # The web log carries one "timing" line per API request (total ms, CRM
    # calls and their ms). Raise this to log only requests slower than it.
    request_timing_log_ms: int = 0

    # --- public intake POST limits (Phase 6, decision D3: 2 MB / 30 per
    # 10 min). The volunteer form keeps a larger body cap sized for its
    # base64 resume (see core/app.py); photo/document uploads are separate
    # endpoints with their own caps. rate limit 0 = disabled.
    intake_max_body_mb: int = 2
    intake_rate_limit: int = 30
    intake_rate_window_seconds: int = 600

    # Environment label shown as a corner badge on every form (via /healthz ->
    # shared/footer.js). Empty => auto-derived from the CRM target below
    # ("production" / "test" / "dev"); set explicitly to override the wording.
    env_label: str = ""

    # WHOSE NAME THIS DEPLOYMENT CARRIES. Substituted into every page's
    # <title>, footer and body prose as the `{{org}}` token, server-side on
    # serve (core/branding.py) rather than filled by JS, so the browser tab and
    # the public forms' prose never flicker. Defaulting to Cleveland is the
    # point: an unconfigured deployment renders byte-identical to what it
    # rendered before the token existed.
    organization_name: str = "Cleveland Business Mentors"
    # The chapter's acronym, which every UI string that used to say "CBM" now
    # carries as the ``{{abbr}}`` token (Doug, 2026-09-25). Same safety property
    # as the name: the default renders exactly what the pages always said.
    organization_abbreviation: str = "CBM"
    # The chapter's postal address, appended with the opt-out sentence to every
    # personal email a lead receives (ruling 122: the two together are what
    # makes the message lawful). One or more lines; empty refuses the send,
    # naming this setting. Filled in at /setup on each deployment.
    chapter_postal_address: str = ""
    # The chapter's short label — the lower-case name the deployment guide builds
    # into everything for a chapter (``cleveland``, ``boston``). An event's reach
    # always includes this chapter (Doug's F3 ruling 6), stored as this value in
    # ``CEvent.reachChapters``, whose options are the CRM standard's chapter
    # list. Must be one of those options or the reach is left untouched.
    chapter_key: str = "cleveland"

    # The organization's logo as a PUBLICLY-HOSTED https URL (typically a file
    # already served by the org's own website). Powers the email-signature
    # editor's "Insert logo" button: a signature travels OUTSIDE the org, so
    # its images must be reachable with no login — which is exactly why the
    # editor refuses uploaded/pasted images (they live behind the app's proxy)
    # and offers this instead. Empty (the default) keeps the button, which
    # explains that no logo is configured. Per-chapter, like the name above.
    organization_logo_url: str = ""

    # The organization's own public website. The events programme this app
    # serves at /webinars/ is a page on the app's domain, reached by a redirect
    # from the marketing site, so every one of its pages needs a way BACK to
    # that site — a visitor who followed a link from the site's menu must not
    # be stranded on a page with no navigation. Per-chapter, like the name and
    # the logo above; empty hides the link rather than rendering a dead one.
    organization_website_url: str = "https://clevelandbusinessmentors.org"

    # A chapter's own visual identity: the URL of a stylesheet that REDEFINES
    # `--cbm-*` custom properties on `:root`. Loaded immediately after
    # /shared/tokens.css, so the cascade does the work — an override can only
    # shadow properties it names, and anything it omits falls back to the base
    # tokens. It must define custom properties only, never selectors: styling
    # rules would fight `cbm-` classes, which are IDENTIFIERS and not a theming
    # surface. That rule cannot be enforced against a remote stylesheet, so it
    # is a review item at chapter onboarding, not a guarantee.
    # Empty (the default) injects nothing at all.
    chapter_tokens_url: str = ""

    # --- The chapter website (prds/chapter-website-plan.md, piece A) --------
    # Read by the Association's chapter connector from GET /api/website/settings
    # (Association rulings 32 and 45). WEBSITE_API switches the public
    # addresses on, per request; off, they answer 404 as if absent.
    website_api: bool = False
    # Forms in frames (piece C, ruling 42): the frame allow-list on the public
    # form pages, the frame-sizing script and the embed styles. Off, nothing
    # changes for any site that frames a form today. Read per request.
    form_framing: bool = False
    # The newsletter signup form at /newsletter/ (piece E, ruling 43). Off, the
    # page and its intake address answer 404. Read per request.
    newsletter_form: bool = False
    # Business Evaluation (prds/business-evaluation-plan.md). Off, no evaluation
    # address answers and no existing page changes. Read per request.
    business_evaluation: bool = False
    # Days an evaluation link stays open after it is made (ruling BE12).
    evaluation_link_days: int = 30
    # Seconds between the worker's passes that retry a submitted survey the
    # CRM refused (phase 1 step 8). 0 stops the pass.
    evaluation_retry_seconds: int = 300
    # Seconds between the worker's passes that write a draft report for each
    # submitted evaluation through the Claude API (phase 3). 0, the default,
    # stops the analysis; it also needs ANTHROPIC_API_KEY.
    evaluation_analysis_seconds: int = 0
    # The Claude model that writes the draft reports.
    evaluation_model: str = "claude-opus-5-5"
    # The intake survey (ruling BE24): when a client intake is delivered, the
    # client is emailed a link to the business profile survey from the shared
    # mailbox. Needs BUSINESS_EVALUATION too. Read per delivery.
    intake_survey: bool = False
    # Ruling BE27: whether an area submitted before the engagement has a mentor
    # is analyzed at once (on) or waits for the assignment (off).
    evaluation_analyze_unassigned: bool = False
    # The mentor match (ruling BE28): Client Administration's AI analysis on an
    # engagement waiting for a mentor. Needs the Anthropic integration and key,
    # not BUSINESS_EVALUATION. Read per request.
    mentor_match: bool = False
    # The Claude model that writes the mentor match.
    mentor_match_model: str = "claude-opus-5-5"
    # Feedback surveys (rulings BE29 to BE33): the second survey purpose,
    # `feedback/`. Off, no feedback address answers, no tab shows and the
    # sweep sends nothing. Read per request.
    feedback_surveys: bool = False
    # Days a feedback survey link stays open after it is made.
    feedback_link_days: int = 30
    # Seconds between the worker's passes that hand on a submitted feedback
    # survey the CRM refused at the time. 0 stops the pass.
    feedback_retry_seconds: int = 300
    # The quiet period (BE33): days after any feedback survey during which the
    # same email address is not sent an automatic one. 0 turns it off.
    feedback_quiet_days: int = 30
    # Seconds between the worker's feedback sweeps (BE30). 0 stops the sweep.
    feedback_sweep_seconds: int = 3600
    # How far back the sweep looks for a moment, in days (decision 6, 11-20-26).
    feedback_lookback_days: int = 7
    # The number of Completed sessions that sends the session milestone survey.
    feedback_session_count: int = 3
    # One switch per automatic moment (BE30), each default off.
    feedback_on_close: bool = False
    feedback_on_sessions: bool = False
    feedback_on_event: bool = False
    feedback_on_evaluation: bool = False
    # The chapter website's own addresses (scheme + host, comma separated).
    # Only these may fetch /api/website/* from a browser. Deliberately NOT
    # `allowed_origins`, which applies to every address of the application.
    website_origins: str = ""
    # The website's eight colours, by the slugs the template's theme uses.
    # The defaults are Cleveland's brand tokens (frontend/shared/tokens.css),
    # like every other presentation default. Checked as #RRGGBB on save.
    website_color_base: str = "#FFFFFF"
    website_color_contrast: str = "#1E293B"
    website_color_accent_1: str = "#173B60"
    website_color_accent_2: str = "#E8EEF5"
    website_color_accent_3: str = "#CB963B"
    website_color_accent_4: str = "#7A7A7A"
    website_color_accent_5: str = "#F0F5FA"
    website_color_accent_6: str = "#D1D5DB"
    website_font_heading: str = "Roboto, system-ui, -apple-system, sans-serif"
    website_font_body: str = "Roboto, system-ui, -apple-system, sans-serif"
    # The chapter-wide values of ruling 45 that no other setting already holds.
    # The name, acronym and postal address are the settings above.
    chapter_email: str = ""
    chapter_phone: str = ""
    chapter_ein: str = ""
    chapter_payment_url: str = ""
    # "Label|https://…" pairs, comma separated, like the website menu.
    chapter_social_links: str = ""
    # One switch per key page (ruling 32). Switching on a page the
    # applications cannot yet serve is refused (WT-10,
    # settings_registry.WEBSITE_PAGES_SERVED).
    website_page_mentors: bool = False
    website_page_events: bool = False
    website_page_recordings: bool = False
    website_page_partners: bool = False
    website_page_sponsors: bool = False
    website_page_stories: bool = False
    # How long the key pages' CRM reads are kept (plan piece B). The mentor
    # search filters the kept roster, so a visitor typing never reaches the
    # CRM. WT-45: a CRM change reaches the website within a few minutes.
    website_cache_seconds: int = 300

    # The policy documents the consent checkbox links to on the public forms
    # (client-intake, volunteer, partner, sponsor). Substituted into
    # frontend/shared/legal-links.js as tokens, so a chapter points at its own
    # documents without a code change.
    #
    # These are what a member of the public is told they are agreeing to. Until
    # v0.206.0 three of the four were hardcoded to the WPEngine STAGING host
    # (cbmentostagdev.wpenginepowered.com); all four documents live at the same
    # slugs on the live site, verified 2026-08-20, so the fix was the host.
    policy_client_conduct_url: str = (
        "https://clevelandbusinessmentors.org/client-code-of-conduct/"
    )
    policy_mentor_ethics_url: str = (
        "https://clevelandbusinessmentors.org/mentor-code-of-ethics/"
    )
    policy_terms_url: str = "https://clevelandbusinessmentors.org/legal-notices/"
    policy_privacy_url: str = "https://clevelandbusinessmentors.org/privacy-policy/"

    # The CBM documentation site (BookStack), linked from the portal home page
    # so signed-in users can find the app user guides. Empty hides the link.
    docs_site_url: str = "https://docs.clevelandbusinessmentors.org"
    # This app's own public base URL (no trailing slash) — used to build
    # absolute record deep links in the daily email digest (§4.2.4). Empty =>
    # the digest lists records without hyperlinks (still useful). Prod:
    # https://apps.clevelandbusinessmentors.org
    app_base_url: str = ""

    # Logging level for both processes (web + worker) — e.g. "DEBUG" exposes
    # the comms triage decisions without a redeploy. See core/logging_setup.py.
    log_level: str = "INFO"

    # How long the staff session's cached team/role membership stays trusted
    # before the gates re-read it from the CRM (P1-12: a staffer removed from a
    # team — or whose token was revoked — loses app access within this window
    # even if they bookmark an app and never revisit the portal). Seconds.
    membership_refresh_seconds: int = 900

    # --- V2 Phase 0: durable submission store (prds/v2) ---
    # When set, every submission is captured to Postgres before any CRM work and
    # idempotency is enforced durably. Empty => the app keeps its V1 in-memory
    # behavior (no store), so this is a safe no-op until a database is attached.
    database_url: str = ""

    # --- V2 Phase 1: asynchronous delivery (worker) ---
    # When true (and a store is configured), the accept endpoint returns as soon
    # as the submission is captured and the background worker delivers it into the
    # CRM with retries. False => Phase 0 (synchronous) behavior.
    async_delivery: bool = False
    worker_poll_seconds: int = 5
    worker_batch_size: int = 10
    max_delivery_attempts: int = 8
    # How long a claimed ("processing") row stays leased to a worker. If the
    # worker dies mid-delivery (redeploy, OOM, SIGKILL), the row is reclaimable
    # once this lease expires — without it, a crash strands the row in
    # "processing" forever. Generous, because delivery is resumable: a rare
    # double-claim re-runs the same chain and skips already-created records.
    worker_lease_seconds: int = 900

    # --- Near-duplicate hold (2026-07-27) ---
    # A second submission of the SAME form from the SAME email within this window
    # is captured but NOT delivered: it is held for staff review in Submission
    # Admin, where Approve delivers it and Discard drops it. Prevents the
    # duplicate CClientProfile/CEngagement pairs that a client re-filling the
    # form produces (both observed cases were ~2 minutes apart; the window is
    # deliberately wider to also catch same-day second thoughts).
    # 0 disables the check entirely — every submission delivers as before.
    duplicate_hold_seconds: int = 86400

    # --- V2 Phase 3: monitoring + alerting (run as periodic worker tasks) ---
    # Where to send alerts (a Slack-compatible {"text": ...} webhook). Empty =>
    # webhook delivery is off.
    alert_webhook_url: str = ""
    # EMAIL alert delivery (2026-07-20 — CBM uses no messaging service): every
    # alert is emailed via the existing Gmail service-account delegation, sent
    # AS `alert_email_from` (must be a real @cbmentors.org Workspace mailbox;
    # falls back to OPS_MAILBOX when empty) TO `alert_email_to` (comma list —
    # any addresses, personal Gmail included). Both delivery channels can be
    # on at once; with NEITHER configured (or all deliveries failing), alerts
    # log at WARNING as before. Set on the WORKER component (alerts originate
    # there).
    alert_email_to: str = ""
    alert_email_from: str = ""
    # Nightly assignment-stamp reconciliation (layer 3 of the stamp-drift
    # prevention plan, 2026-07-20): the worker re-derives each assigned
    # engagement's entitled users from the CRM's own links (mentorProfile +
    # additionalMentors) and MERGES missing users onto the engagement /
    # contacts / client profile / company assignedUsers — merge-only, never
    # removes. Makes the Anthony-Sacco drift class self-healing regardless of
    # how the drift happened (pre-stamp-era records, the collaborators
    # switch, hand edits in the CRM UI). 0 disables.
    assignment_reconcile_seconds: int = 86400
    # --- Training-sandbox nightly reset (a training sandbox only) ---------
    # crm-test doubles as the training sandbox and the release-test
    # environment, so it is restored to a golden baseline every night: the CRM
    # half on the droplet (scripts/sandbox/reset_crm_sandbox.py), the app's own
    # Postgres here (core/sandbox_reset.py). Both halves refuse to run against
    # a CRM that is not a training sandbox, whatever the flag says: crm-test,
    # or a host on the fixed list in the code (core.sandbox_reset.is_sandbox;
    # the Business Mentors Association's CRM, topic 142). OFF by
    # default — this empties the Submission Admin queue and the Drive index.
    # Anchored to a local hour so it lands at the same time nightly rather than
    # at a worker-restart offset, and scheduled AFTER the droplet's CRM reset
    # so the two halves land in order.
    sandbox_nightly_reset: bool = False
    sandbox_reset_hour: int = 1             # local hour (0-23); CRM half runs at 00:00
    sandbox_reset_tz: str = "America/New_York"
    # The UTC hour (0-23) at which the CRM half restores the CRM on this
    # sandbox: the hour of the scheduled job on the CRM server, which this
    # setting does not move. The application reads it only to keep the login
    # integrity check and the report on the CRM's own screens out of the
    # quiet hours, from this hour to one hour after the application half
    # above (integrity/run.py, topic 142 draft D3). No effect off a sandbox.
    sandbox_crm_reset_hour_utc: int = 4
    # The hold on the nightly reset (topic 142, ruling AB4): a date written
    # YYYY-MM-DD, or empty for no hold. Both halves skip while the hold is in
    # force, which is through the END of that date in UTC, the clock both
    # halves run by (ruling AB5; core.sandbox_reset.reset_hold is the one
    # reading). The hold ends by itself: the first reset to run is the one on
    # the next UTC date. Read on every pass, so it needs no restart. The CRM
    # server's script learns of it from /healthz. No effect off a sandbox.
    sandbox_reset_hold_through: str = ""

    @field_validator("sandbox_reset_hold_through", mode="after")
    @classmethod
    def _hold_through_is_a_date_or_empty(cls, value: str) -> str:
        """Refuse anything that is not empty or a real date as YYYY-MM-DD.

        System Settings builds a ``Settings`` with a new value before storing
        it, so this is what tells an administrator a mistyped date was not
        saved. A date in the past is accepted on purpose: a stored hold
        becomes a past date by itself, and refusing it here would reject
        every stored setting with it on the day after the hold ends.
        """
        import re
        from datetime import date

        text = (value or "").strip()
        if not text:
            return ""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            raise ValueError(
                "write the date as YYYY-MM-DD, for example 2026-12-20, or leave it empty"
            )
        date.fromisoformat(text)  # raises ValueError for a date that does not exist
        return text
    # The domain this deployment's INVENTED training addresses sit on
    # (core/sandbox_addresses.py; Association ruling 77). Set, the app never
    # sends mail to, shares a Drive folder with, adds to a Google group, or
    # pushes to the mailing service an address on it. EMPTY = no effect.
    sandbox_address_domain: str = ""
    # Topic 146 (rulings TM1 to TM4): a mentor whose Contact email is on the
    # sandbox address domain is a TRAINING mentor. Mentor Administration makes
    # no Google mailbox for them, gives them firstname.lastname@ the sandbox
    # domain, and creates their CRM login with no welcome email. Acts only
    # while sandbox_address_domain is also set (core/sandbox_addresses.py).
    training_mentors: bool = False
    # The practice mailbox page of a training system (#156, ruling 156.7;
    # practicemail/rules.py): trainees read and answer practice mail in the
    # application. Both, and sandbox_address_domain, must be set; otherwise
    # the page answers 404 and no menu names it. The mailbox is a real Google
    # mailbox, never a member's (but the standing test member's) or the shared
    # one. practice_mail_domain is the training mail domain; empty, it is the
    # mailbox's own.
    practice_mail: bool = False
    practice_mailbox: str = ""
    practice_mail_domain: str = ""
    alert_check_seconds: int = 300          # how often the worker evaluates thresholds
    # WEB-side worker-liveness watch (2026-07-23): the web process checks the
    # worker's heartbeat row and alerts (email/webhook, same channels) when it
    # goes stale — a dead worker can't alert on itself. Runs only with a
    # durable store AND async delivery. 0 disables. Set ALERT_EMAIL_TO/FROM on
    # the WEB component too for email delivery of these.
    worker_liveness_check_seconds: int = 120
    worker_heartbeat_alert_seconds: int = 180
    alert_needs_attention_threshold: int = 1  # alert when this many are stuck
    alert_pending_age_minutes: int = 30     # alert when the oldest pending is older
    alert_cooldown_seconds: int = 3600      # minimum gap between repeats of an alert
    # The nightly integration test (prds/integrations-tab-plan.md § 5, phase 5):
    # the worker runs it at this local hour while INTEGRATIONS_TAB is on.
    integration_test_hour: int = 6
    integration_test_tz: str = "America/New_York"
    schema_check_seconds: int = 3600        # CRM schema-drift cadence (0 disables)

    # --- Mentor assignment tool (/assignments) ---
    # Staff-only dashboard; authenticates each user against EspoCRM and acts as
    # them. Disabled if no session secret is set (see ``assignments_active``).
    assignments_enabled: bool = True
    session_secret: str = ""
    # Comma-separated EspoCRM Team names / Role names allowed to use the tool.
    # A user passes if they are an admin, belong to an allowed Team, OR hold an
    # allowed Role. Both empty => admins only. Defaults to the real team name
    # (same convention as every other gate below) so a deploy that doesn't set
    # ASSIGN_ALLOWED_TEAMS doesn't silently hide the tool from team members.
    assign_allowed_teams: str = "Client Administration Team"
    assign_allowed_roles: str = ""
    # Mentor Admin app (/mentoradmin) — gated to its own team.
    mentor_admin_allowed_teams: str = "Mentor Administration Team"
    # Submission Admin app (/ops) — gated to its own team (v0.30.0; it
    # previously shared the assignments gate). The team must exist in the CRM.
    ops_allowed_teams: str = "Marketing Admin Team"
    # EspoCRM email template pre-applied when Submission Admin starts a NEW
    # conversation on an info-request (the canned reply; the compose opens
    # blank if no template with this name exists — silent fallback).
    ops_reply_template: str = "InfoRequestReply"
    # The SHARED mailbox Submission Admin speaks as (Doug's ruling 2026-07-19:
    # the public information channel is info@cbmentors.org, not any staffer's
    # personal CBM address). When set (and GMAIL_SYNC is on):
    #   * ops replies SEND as this mailbox (generic display name below),
    #   * the submission conversation READS this mailbox's threads — every
    #     admin sees the same conversation (the per-admin-visibility caveat of
    #     v0.106.0 goes away), and only the threads anchored to the submission
    #     (no more from:X OR to:X address search picking up unrelated mail),
    #   * the worker polls its inbox and captures each NEW inbound thread as a
    #     held info-email submission in the /ops work queue (triage-first —
    #     no CRM records until staff approve; Discard leaves no CRM residue).
    # Must be a REAL Workspace mailbox (not a group/alias) — Gmail delegation
    # only works against a licensed user mailbox. Empty = the pre-v0.110.0
    # behavior (per-admin mailbox + address search, no inbound capture).
    ops_mailbox: str = ""
    # From display name on shared sends. Empty => the organisation name above,
    # which is what a chapter wants without having to say it twice.
    ops_mailbox_name: str = ""
    ops_inbound_seconds: int = 300          # inbound info@ poll cadence (0 = off)
    # How far back the inbound poll sweeps each cycle (Gmail `newer_than:Nd`).
    # The poll paginates the WHOLE window (not just the newest 100) so a burst
    # can't scroll a new request past the page; dedup skips already-tracked
    # threads. 2 days is ~576× the 5-min cadence — ample margin for worker
    # downtime, while bounding the repeated listing.
    ops_inbound_window_days: int = 2
    # The CRM sends no email (prds/crm-email-elimination-plan.md, E1 = A): the
    # application makes its own set-password links and emails them from the
    # shared mailbox. Off, every place keeps asking the CRM to send, as before,
    # and /password/... answers 404. Read per request.
    app_password_mail: bool = False
    # Minutes a password-reset link works.
    password_reset_link_minutes: int = 120
    # Days a new sign-in's welcome link works.
    password_welcome_link_days: int = 7
    # The fewest characters a password chosen with the application's link may
    # have, on top of the CRM's own rules (which the CRM skips when the
    # application sets the password). Never below 6 (Doug, 12-09-26; was 8).
    password_min_length: int = 10
    # Intake-receipt reconciliation (the CRM-as-source-of-truth sweep, Doug's
    # 2026-07-27 redesign): every app-store submission row is compared against
    # its CIntakeSubmission receipt in the CRM — missing receipts created,
    # stale ones updated. 0 disables the timer (the manual /ops trigger and
    # the per-action writes still work).
    receipt_reconcile_seconds: int = 3600
    # Session Management tools — one engine, three team-gated routes
    # (/mentorsessions, /partnersessions, /sponsorsessions). Each lets its users
    # record CSession meetings against the records they own.
    session_mentor_allowed_teams: str = "Mentor Team"
    session_partner_allowed_teams: str = "Partner Management Team"
    session_sponsor_allowed_teams: str = "Sponsor Management Team"
    # My Profile (/mentorprofile) has no team gate: every signed-in member
    # edits their OWN record there (prds/my-profile-plan.md, MP7). The
    # setting MENTOR_PROFILE_ALLOWED_TEAMS was retired with that ruling; a
    # deployment that still sets it is unaffected (unknown variables are
    # ignored).
    # Workspace directories (/directory/{companies,contacts,mentors}) — the
    # CRM-style browsable grids launched from the portal. Gated to this team;
    # the real data scope is each user's EspoCRM ACL (reads run as them), so
    # this is only "who sees the workspace at all". Mentor Team by default.
    workspace_allowed_teams: str = "Mentor Team"
    # Team that approved mentors' new login users are placed in.
    mentor_team_name: str = "Mentor Team"
    # Quick add (Doug's request 2026-08-12): the "+ Add partner" / "+ Add
    # funder" button on the Partner and Funder Management grids, which runs the
    # same Account → Contact → profile create the public intake forms do, as
    # the signed-in user. Off by default — build dark, review on crm-test, then
    # enable on prod. Read per request (never at boot), so /setup can toggle it.
    record_quick_add: bool = False
    # Mentor login integrity (prds/mentor-login-integrity-plan.md § 4.3),
    # step 2. LOGIN_REPAIR_GUARDS: the three repair paths that copy a login
    # between a mentor profile and its Contact (the nightly clean-up's Phase A,
    # reconcile_user_links on a save or the status sweep, and provisioning's
    # login reuse) stop and log a fault when the login data disagrees, instead
    # of spreading it. MANAGER_PROFILE_STRICT: a login on several mentor
    # profiles resolves only to the one Active profile whose CBM email matches
    # the login; otherwise Client Management and My Profile show no
    # records. Both off by default; read per request (and per worker pass).
    login_repair_guards: bool = False
    manager_profile_strict: bool = False
    # CBM_EMAIL_LOCK was removed by topic 149 (ruling TP3, 12-21-26): the
    # chapter email lock is permanent in Mentor Administration, with no
    # switch. A stored override for it is an unknown key and ignored.
    # VOLUNTEER_PROFILE_HOLD (Doug, 12-05-26): a volunteer application from a
    # person who already has a mentor profile (the Contact with that email
    # links one, or a profile's CBM email is that address) is held in
    # Submission Admin instead of making a second profile. Off by default;
    # read per delivery, by the worker and the immediate delivery alike.
    volunteer_profile_hold: bool = False
    # MEMBER_REGISTRATION (#130, prds/130-member-registration-plan.md, D6):
    # the public member form at /member/ for a person who joins without
    # mentoring, and the rest of that arc. Off, /member/ answers 404 as an
    # unknown form. Off by default; read per request.
    member_registration: bool = False
    # MEMBER_ADD was retired 12-14-26 with Mentor Administration's Add a
    # member (Doug: every member joins through the registration form, where
    # they accept the terms and are reviewed). A deployment that still sets
    # it, or holds a stored override for it, is unaffected (unknown variables
    # and keys are ignored).
    # Step 4 (plan § 4.2), the integrity check. LOGIN_INTEGRITY_CHECK (4a):
    # once a day, at LOGIN_INTEGRITY_HOUR in LOGIN_INTEGRITY_TZ, the worker
    # reads every mentor profile, login and mentor Contact under the key-based
    # account and records conditions 1-6 as faults in the application's
    # database (integrity/). Report only: a log line and a read-only script,
    # never an email. On a training sandbox the run never lands in the quiet
    # hours, from SANDBOX_CRM_RESET_HOUR_UTC to one hour after the application
    # half of the nightly reset, while the CRM and the app disagree.
    login_integrity_check: bool = False
    login_integrity_hour: int = 7
    login_integrity_tz: str = "America/New_York"
    # 4b, telling people. INTEGRITY_DIGEST: the integrity digest (one email a
    # day after the check, listing every open fault not acknowledged), the
    # fault list and acknowledging in Mentor Administration, and the badge on
    # its portal tile. Its own switch so an instance emails only after Doug has
    # read its 4a report. INTEGRITY_DIGEST_TO: this chapter's recipients; empty
    # falls back to ALERT_EMAIL_TO.
    integrity_digest: bool = False
    integrity_digest_to: str = ""
    # 4c. INTEGRITY_SIGNIN_ALERT (web): a login with no mentor profile opens
    # Client Management or My Profile — condition 7, recorded at once
    # and emailed at once (only while INTEGRITY_DIGEST is on), at most once
    # per login per day.
    integrity_signin_alert: bool = False
    # 4c, items 8 and 9 (Doug's C2 ruling 11-05-26: on the web component,
    # which holds the administrator account). INTEGRITY_CRM_USE_REPORT: once a
    # day, an hour before the check, read the last 24 hours of Action History
    # and the sign-in log as the administrator and record who edited records
    # in the CRM's own screens (8) and any screen sign-in by a shared account
    # (9). INTEGRITY_SHARED_ACCOUNTS: empty = admin, admin@ and mentoradmin@
    # the mail domain. INTEGRITY_EXCLUDED_LOGINS: never reported under 8 (the
    # provisioning and key-based accounts are added automatically).
    # INTEGRITY_APP_ADDRESSES: network addresses known to be this application.
    # Step 5 (plan § 4.5): RECORD_HISTORY_TAB — the History tab on a mentor
    # profile (Mentor Administration), an engagement (Client Administration),
    # a partner or funder (Partner and Funder Management) and an event (Event
    # Administration): the application's action history merged with the CRM's
    # own record notes (core/history.py). Never in Client Management. Off by
    # default; read per request.
    record_history_tab: bool = False
    # MENTOR_PREVIEW_SHARED: My Profile's preview drawn by the website's
    # own mentor profile (website/content.profile_html) instead of the copy of
    # Cleveland's WordPress page (Doug, 11-16-26, chapter-website-plan § 4.5
    # option B). Off by default; read per request.
    mentor_preview_shared: bool = False
    # Step 6: ACTIVITY_PAGE — the activity page (/activity/): every change by
    # one person, or in a date range, across every record, with a CSV export.
    # Gated to SYSTEM_MANAGEMENT_ALLOWED_TEAMS (administrators always pass).
    # Off by default; read per request.
    activity_page: bool = False
    # The email template editor (prds/email-template-editor-plan.md, phase 1):
    # staff write, change and delete the CRM's email templates in the
    # application, from doors in Event Administration, Marketing Management,
    # Submission Admin and the staff email windows. Off: no door shows and
    # /email-templates/api answers 404. Read per request.
    email_template_editor: bool = False
    # Review email templates before release (prds/179-review-email-templates-plan.md):
    # the template editor saves drafts in the application's database, a second
    # person approves one, and only a release writes to the CRM
    # (comms/template_review.py). Off: the editor saves to the CRM at once, and
    # drafts already made are kept, unused. Needs a database. Read per request.
    template_review: bool = False
    # Whether a chapter's own templates need that approval (ruling RT5). Off,
    # an author may release a draft unreviewed. Read per request.
    template_approval_required: bool = True
    # Shared email templates from the central system
    # (prds/179-review-email-templates-plan.md, task 5; comms/template_sync.py):
    # the worker puts each released one into this CRM and keeps it up to date,
    # except where the chapter has its own version. Needs the connection to
    # central services, a database, and create, read and edit on EmailTemplate
    # for the applications' CRM account. Off by default, read per check-in and
    # per request; off, nothing more arrives and what was received stays in use.
    templates_from_central: bool = False
    # Server Administration (prds/server-admin-plan.md): the page at /servers/,
    # the agent's report endpoint and the worker's silence alarm and roll-up.
    # Off: all of it answers 404 and the worker skips it. Read per request.
    server_admin: bool = False
    # User Administration (prds/user-administration-plan.md): the page at
    # /users/, for CRM administrators only (ruling U1). Off: the page and its
    # API answer 404. Read per request.
    user_admin: bool = False
    # A login's link to its Contact (prds/user-administration-plan.md U6/U7,
    # phase 3a): the worker's nightly pass fills User.cLinkedContact from the
    # login's mentor profile and the report lists where the Contact's four
    # fields differ. Part 1 never changes those fields. Read per run.
    user_contact_link: bool = False
    # Part 2 of the same (phase 3a): the Contact's salutation, names and
    # primary phone are copied to its linked login — nightly, by Run the check
    # now, and at once when My Profile or Mentor Administration saves
    # one. Needs USER_CONTACT_LINK. Read per request and per run.
    user_contact_copy: bool = False
    # My settings (prds/member-settings-plan.md): the member's own settings
    # page at /mysettings/, for every signed-in member. Off: the page and its
    # API answer 404. Read per request.
    member_settings: bool = False
    # Minutes without a report before a server's silence alarm (SA2).
    server_silence_minutes: int = 5
    # Central services (prds/central-services-plan.md). CENTRAL_SERVICES turns
    # on the central role: the central/ package's screens at /central/ and the
    # API chapters call. CENTRAL_REPORTING turns on the chapter side (the
    # reporting/ package): the worker trades CENTRAL_ENROLLMENT_CODE for a
    # token at CENTRAL_SERVICES_URL and keeps in touch. All off or empty by
    # default; read per request and per worker pass.
    central_services: bool = False
    central_reporting: bool = False
    central_services_url: str = ""
    central_enrollment_code: str = ""
    # A second connection, to the production central system, beside the one
    # above (prds/169-central-modes-plan.md, #169): for the Association, whose
    # own connection goes to its own test copy. It has its own address, code
    # and token, and carries reports, and who a template review waits for
    # (179.5, with TEMPLATES_FROM_CENTRAL on); all else stays on the first. In
    # effect only where CENTRAL_SERVICES is on too and the second connection
    # is enrolled, so never at a chapter. Off by default; read per request and
    # per worker pass.
    central_modes: bool = False
    central_production_url: str = ""
    central_production_enrollment_code: str = ""
    # The central role alone (phase 6, OPEN-ITEMS #116): a deployment that is
    # ONLY the central system, with no CRM. Honoured only with
    # CENTRAL_SERVICES on and the CRM in dry run (``central_only_active``), so
    # a chapter with a CRM can never be shut into it by a mistaken switch.
    central_only: bool = False
    # Courses held on the central system (prds/145-course-editor-plan.md,
    # task 3): the course store, the chapter API's course endpoints (API 1.5)
    # and the Trainer and Course approver roles. Off by default, read per
    # request; off, the endpoints answer 404 and the roles are not offered.
    central_courses: bool = False
    # Review this draft in the course editor (prds/145-course-editor-plan.md
    # CE7, D11; task 6): Claude's notes beside each step, on this central
    # system's own ANTHROPIC_API_KEY. What it may spend in a calendar month,
    # in dollars; 0 (the default) turns it off. Read per request.
    course_review_monthly_budget: float = 0.0
    # What one review may cost at most, in dollars: a course too long for it
    # is refused before anything is sent.
    course_review_cost_ceiling: float = 1.0
    # The model that reviews.
    course_review_model: str = "claude-opus-5-5"
    # Release notes held on the central system (prds/132-release-notes-plan.md,
    # task 1, RN4): the publishing endpoint that takes the publishing key, the
    # chapter API's release notes endpoint (API 1.6) and the console command
    # that issues the key. Off by default, read per request; off, both
    # endpoints answer 404 and the console command refuses.
    central_release_notes: bool = False
    # Shared email templates held on the central system
    # (prds/179-review-email-templates-plan.md, task 4): the Email templates
    # tab, the Marketing role that writes and approves them, and the chapter
    # API's template endpoints (API 1.8). A shared template always needs an
    # approval (RT5): no setting turns that off. Off by default, read per
    # request; off, the endpoints answer 404 and the role is not offered.
    central_templates: bool = False
    # Defects verified and repaired by a program
    # (prds/170-defect-resolution-plan.md, DR1 to DR8): a new problem waits for
    # the program, which asks for work at /central/api/repairs with its own
    # key; a Developer approves each plan and each finished repair, and nothing
    # here pushes or releases. Off by default, read per request; off, those
    # addresses answer 404 and the Developer role is not offered.
    defect_verification: bool = False
    # After a plan is approved the program makes the repair, compares it with the
    # report and offers it to a Developer (task 5). Off, verifications and plans
    # go on and an approved plan waits. Read per request.
    defect_repairs: bool = False
    # What the program may spend on Claude: in a calendar month (UTC), for one
    # verification and for one repair, in dollars (DR8). 0 stops that work.
    defect_monthly_budget: float = 50.0
    defect_verify_ceiling: float = 10.0
    defect_repair_ceiling: float = 20.0
    # Release notes in Help (prds/132-release-notes-plan.md, task 3, RN1 to
    # RN3): every member reads the executive notes, the System Management
    # Team and CRM administrators the technical ones too, fetched from the
    # central system. Off by default, read per request; off, Help has no
    # Release notes section and its endpoints answer 404.
    release_notes: bool = False
    # Resources (prds/158-resources-design-plan.md). Every setting of the whole
    # plan is declared here by its task 2; the task that reads each is built
    # later. All off, empty or 0 where they would change anything.
    #
    # The central role: the records, the files, the review and the chapter
    # API's endpoints. Read per request; off, they answer 404.
    central_resources: bool = False
    # The object storage (RD1), one private bucket per central system. Any of
    # the four empty: there is no store. central/resources/files.py reads them.
    resources_storage_region: str = ""      # the provider's region, such as nyc3
    resources_storage_bucket: str = ""
    resources_storage_key_id: str = ""      # SECRET (web + worker)
    resources_storage_secret: str = ""      # SECRET (web + worker)
    # How long a link lasts (RD2). Never more than 12 hours, whatever is set.
    resources_file_link_minutes: int = 5
    resources_video_link_hours: int = 4
    resources_upload_link_minutes: int = 60
    # What an upload may be (RD4), and what a file may unpack to.
    resources_file_max_mb: int = 50
    resources_video_max_mb: int = 2048
    resources_unpacked_max_mb: int = 500
    # The worker's pass that checks new uploads. 0 stops it.
    resources_upload_check_seconds: int = 30
    # The assistant (RD6, RD7): a chapter's monthly limit in dollars until the
    # central administrator sets its own. 0 until go-live, when it is 25.
    resources_assistant_default_budget: float = 0.0
    resources_assistant_model: str = "claude-sonnet-5-6"
    resources_summary_model: str = "claude-sonnet-5-6"
    # The nightly copy at a second provider (RD3). Runs only when all four are
    # set; the key can add files and not delete them.
    resources_backup_endpoint: str = ""
    resources_backup_bucket: str = ""
    resources_backup_key_id: str = ""       # SECRET (worker)
    resources_backup_secret: str = ""       # SECRET (worker)
    resources_backup_hour_utc: int = 7
    # The chapter: the Resources application, its public page and the client's
    # link. Read per request; off, no entry and 404.
    resources: bool = False
    resources_public_page: bool = False
    resources_client_links: bool = False
    # The chapter committee (RS15).
    resources_committee_teams: str = "Marketing Admin Team"
    # Days a client's link works after the engagement closes (RS14), and the
    # questions one client may ask the assistant in a month (RD6).
    resources_client_grace_days: int = 90
    resources_client_questions: int = 10
    # How long the public page may reuse its list.
    resources_public_cache_seconds: int = 60
    # More in a defect report (#121; CS10 widened 12-13-26, Doug's option B):
    # the trail of what the member did, which form, the console, and what the
    # last 10 requests sent and got back. Off by default; read per request.
    report_detail: bool = False
    # The DigitalOcean API tokens (SA9): the server's hosting account, and the
    # application's only when it is a different account. Read-only scopes.
    do_api_token: str = ""
    do_app_api_token: str = ""
    # The snapshot token (SA12): droplet:update, used only to take the
    # snapshot before an action. Empty: actions needing one are refused.
    do_snapshot_token: str = ""
    # The alert thresholds on readings (plan § 5.4).
    server_disk_alert_percent: int = 85
    server_cert_alert_days: int = 14
    server_backup_alert_days: int = 2
    server_update_alert_days: int = 7
    # INTEGRATIONS_TAB — the Integrations tab of System Settings
    # (prds/integrations-tab-plan.md). Off: the page is exactly as before.
    # Read per request.
    integrations_tab: bool = False
    # SETTINGS_AREAS — the Settings tab of System Settings in sub-tabs, one per
    # application (prds/settings-page-areas-plan.md). Off: the tab is exactly
    # as before. Read per request.
    settings_areas: bool = False
    # Whether this chapter uses each integration (ruling I5). Default true, so
    # a deployment that never sets them behaves exactly as before. EspoCRM has
    # none: it is always in use. The guard is integrations/guard.py.
    google_workspace_in_use: bool = True
    zoom_in_use: bool = True                 # Zoom Webinars
    zoom_meetings_in_use: bool = True
    fathom_in_use: bool = True
    constant_contact_in_use: bool = True
    lob_in_use: bool = True
    twilio_in_use: bool = True
    anthropic_in_use: bool = True
    youtube_in_use: bool = True
    # DigitalOcean (Server Administration's tokens; prds/server-admin-plan.md
    # phase 5a). Only the Integrations tab's guard and test read it.
    digitalocean_in_use: bool = True
    system_management_allowed_teams: str = "System Management Team"
    integrity_crm_use_report: bool = False
    integrity_shared_accounts: str = ""
    integrity_excluded_logins: str = "crm.config"
    integrity_app_addresses: str = ""
    # Grants (prds/grant-management-plan.md): the Grants tab on a funder record,
    # its grant popup and the deliverables inside it. Off by default — build
    # dark, review on crm-test, then enable on prod. Read PER REQUEST (never at
    # boot) so /setup can toggle it, and paired with live CRM feature detection:
    # the tab stays hidden unless CGrant + CGrantDeliverable actually exist, so
    # switching this on ahead of the CRM build changes nothing.
    grants_enabled: bool = False
    # Team stamped onto every NEW CPartnerProfile the partner intake form
    # creates, so team-scoped roles (Partner Management Team members) can see
    # all partners in /partnersessions — also stamped by the quick add above.
    # Best-effort: an unresolvable team (e.g. the API role lacks Team read) logs
    # a WARNING and the partner is created without it. Empty disables the stamp.
    partner_team_name: str = "Partner Management Team"
    # Same stamp for every NEW CSponsorProfile the sponsor intake form creates
    # (all funders are visible to every sponsor-team member — /sponsorsessions
    # lists ALL sponsors the user's ACL can read). Empty string disables.
    sponsor_team_name: str = "Sponsor Management Team"
    # MANAGER_OWN_ACCESS (#111, plan prds/partner-manager-access-plan.md,
    # phase 2): a partner's or funder's Partner Manager and additional managers
    # are stamped on the record, its company, contacts and sessions, and put in
    # the domain's manager team; a person who stops managing it loses the
    # stamps (ruling PM2) and, managing none, the team (sessions/manager_access.py).
    # Off by default; read per request. The two team names are the teams
    # partner-manager-own-access-crm-handoff.md builds.
    manager_own_access: bool = False
    partner_manager_team_name: str = "Partner Manager Team"
    sponsor_manager_team_name: str = "Sponsor Manager Team"
    # Auto-provision a login User when a mentor is Approved. Off by default.
    # User creation is admin-only in EspoCRM (API keys can't do it), so this runs
    # as a dedicated admin service account via the App/user token flow — NEVER
    # the staff user's token. Mentor Admin staff stay non-admin.
    mentor_provision_users: bool = False
    # The domain mentor logins and mailboxes are minted in
    # (firstname.lastname@<domain>). Cleveland's is the default, so an
    # unconfigured deployment behaves exactly as before; a chapter with its own
    # Workspace sets its own (chapter-values § D, MENTOR_EMAIL_DOMAIN).
    mentor_email_domain: str = "cbmentors.org"
    # Credentials of that dedicated admin account (used only for provisioning).
    espo_provision_username: str = ""
    espo_provision_password: str = ""
    # Marks a session cookie Secure; set false only for plain-HTTP local dev.
    session_cookie_secure: bool = True

    # --- Google Workspace mailbox check (hard-gates mentor provisioning) ---
    # When on (and creds set), provisioning first verifies the mentor's CBM
    # mailbox actually exists in Google Workspace before creating the EspoCRM
    # login + welcome email — otherwise the credentials email bounces and the
    # mentor is stranded. A *confirmed-missing* mailbox blocks provisioning; an
    # inconclusive check (not configured, API/auth error) fails OPEN so a Google
    # outage can never freeze all approvals. Needs a Google Cloud service account
    # with domain-wide delegation for the read-only Directory scope, impersonating
    # a Workspace admin. Off (a no-op) until both values below are set.
    google_directory_check: bool = False
    google_service_account_json: str = ""   # the service-account JSON key (secret)
    google_delegated_admin: str = ""        # a Workspace admin to impersonate
    # When on (and the service account has the read-WRITE Directory scope), a
    # confirmed-missing CBM mailbox is CREATED in Google Workspace during mentor
    # approval instead of blocking — then the EspoCRM login is provisioned once
    # the new mailbox verifies. Off => the missing-mailbox check only blocks
    # (the pre-existing behavior). Can also be set via the in-app Email Setup
    # screen (DB config takes precedence over these env vars).
    google_create_mailbox: bool = False
    # Topic 149 (rulings TP1, TP2, TP6): a mailbox Mentor Administration creates
    # has its temporary password EMAILED from the shared mailbox (ops_mailbox)
    # to the recovery email set on it, and never shown in the status window.
    # Off = today's behaviour: the window shows the password for staff to relay.
    # Read per request.
    temp_password_email: bool = False
    # The "All Members" Google Group every CBM member belongs to. A mentor's new
    # mailbox is added to it when their account is created (mentor status
    # Accepted-Provisional), so CBM can reach them during the provisional period.
    # EMPTY = the group step is skipped entirely — the address is its own switch,
    # there is no separate flag. Needs the Directory *group* scope authorized for
    # domain-wide delegation. Also settable in the in-app Email Setup screen,
    # which (like the values above) takes precedence over this env var.
    google_members_group: str = ""

    # --- Communications: Gmail conversation integration (prds/communications-
    # gmail-integration.md). Master flag; the whole pipeline (sync, endpoints,
    # send) is a no-op until enabled. Needs the Google service account (above /
    # Email Setup) with gmail.readonly + gmail.send authorized for delegation.
    gmail_sync: bool = False
    gmail_sync_seconds: int = 300           # worker sync cadence
    # How long a pass may reuse the previous pass's mailbox scopes before a full
    # rebuild. In between, each pass asks the CRM only whether any watched
    # record changed (comms/scopes.py). 0 = rebuild every pass.
    comms_scope_rebuild_seconds: int = 3600
    # Every address of a contact (#136, prds/136-contact-details-plan.md,
    # task 1). On: the mail sync matches a record's mail by every email
    # address its contacts hold (one read per contact, repeated only when
    # the contact changes); a contact's form in Client, Partner and Funder
    # Management lists the contact's other addresses with Add; and a changed
    # email or phone of a contact keeps the old value as a further value.
    # Off: exactly the behaviour before it. Read per request by the web
    # process and per pass by the worker; set it on both components.
    contact_all_addresses: bool = False
    # Contact details with a history (#136, prds/136-contact-details-plan.md,
    # task 3, the engine). On, and where the CRM has the Contact Detail record
    # type (CContactDetail; feature-detected): the worker's nightly check
    # keeps one dated entry per email, phone, postal address, company and
    # record contact in step with the CRM's built-in fields, adopting an edit
    # made in the CRM directly as a change (ruling CD8), and System Settings
    # offers Check contact details now. Off: the engine works from the
    # built-in fields alone and the check does not run; entries already made
    # stay and are harmless. The worker reads it per pass; set it on both
    # components.
    contact_details: bool = False
    # What counts as contact with a client, partner or funder (#164, ruling
    # DR18). On: an email the record's mentor or manager sent from Gmail moves
    # its last contact date, creating a session moves it to today, completing
    # one moves it to the day held, and any other session save moves nothing.
    # Off: exactly the behaviour before it. Read per request by the web
    # process and per pass by the worker; set it on both components.
    contact_date_rules: bool = False
    # One-shot ops lever: on worker start, clear every mailbox's sync cursor so
    # the next pass re-runs the initial backfill (Message-ID dedup makes that
    # idempotent — already-stored mail is skipped). Set true, deploy, let one
    # pass complete, then unset. Used to re-drive messages a bug dropped.
    gmail_resync: bool = False
    gmail_backfill: str = "newer_than:365d"  # initial-sync history window
    # P1-5: a message failing ingest holds the cursor back (nothing skipped);
    # after this many CONSECUTIVE failing passes it is dead-lettered (skipped,
    # logged, visible in /ops metrics) so one poison message can't wedge the
    # mailbox forever. Doug's decision D6 (2026-07-18): 5.
    gmail_dead_letter_passes: int = 5
    # Statuses that make a record "active" (mail is only ingested for active
    # records). Comma-separated; engagement set matches the sessions tools.
    comms_engagement_statuses: str = "Active,Assigned,Pending Acceptance,On-Hold"
    comms_partner_excluded_statuses: str = "Ended,Declined"
    # File types an inbound attachment is never auto-filed as a document
    # (Doug 2026-08-23). Comma-separated; an entry containing "/" matches the
    # part's MIME type, anything else matches the filename (".ics" as a
    # suffix, "winmail.dat" as a whole name). The default set is the mail
    # plumbing that arrives looking like a document and is not one: calendar
    # invites (every reschedule and every acceptance sends another, all with
    # different bytes, so the SHA-256 dedup cannot collapse them), S/MIME
    # signature blobs and Outlook's TNEF envelope. Excluded parts are still
    # in the message — View original always has them. Empty disables the
    # filter and files everything, which is the pre-0.208.0 behaviour.
    comms_attachment_excluded_types: str = (
        "text/calendar,text/x-vcalendar,application/ics,.ics,"
        "application/pkcs7-signature,.p7s,application/ms-tnef,winmail.dat"
    )
    # Internal email domains (comma-separated). The background sync exists to
    # capture mentor↔client correspondence — addresses at these domains are
    # dropped from the sweep's match scope, and a message whose every
    # participant is internal is never auto-stored (Doug's ruling 2026-07-21:
    # cbmentor-to-cbmentor internal mail is useless in the CRM). Explicit user
    # actions (record-page compose, "Add emails" thread include) are exempt.
    comms_internal_domains: str = "cbmentors.org"
    # OPTIONAL AI layer: per-conversation Claude summaries/status/action items.
    # Off by default — with it off, nothing leaves Google/the CRM and no
    # Anthropic key is needed. Requires ANTHROPIC_API_KEY when on.
    comms_ai_summary: bool = False
    anthropic_api_key: str = ""
    summary_model: str = "claude-opus-4-8"
    # The diagnosis agent (prds/integrations-tab-plan.md § 6, phase 6): its own
    # model, separate from the summary model, and what it may spend a month.
    integration_agent_model: str = "claude-opus-5-5"
    integration_agent_monthly_budget: float = 25.0
    # Daily email digest (email-quality plan §4.2.4): a once-a-day worker job
    # that emails each manager a summary of their records with unread /
    # awaiting-reply conversations, each a deep link to the record page. Sent
    # from the shared identity (ops_mailbox / ops_mailbox_name) to the
    # manager's cbmEmail; nothing pending => no email (no empty digests).
    # Off by default; needs GMAIL_SYNC + OPS_MAILBOX (the send identity) + the
    # database (unread state). Anchored to comms_digest_hour in
    # comms_digest_tz so it lands each morning, not at a worker-restart offset.
    comms_digest: bool = False
    comms_digest_seconds: int = 86400       # re-check cadence (the hour gate does the timing)
    comms_digest_hour: int = 7              # local hour to send (0–23)
    comms_digest_tz: str = "America/New_York"

    # --- Google Calendar events for sessions (sessions/gcal.py). When on, saving
    # a Scheduled session in the session tools creates/updates a Google Calendar
    # event on the manager's OWN calendar (delegated as their cbmEmail), with a
    # Google Meet link written back to CSession.videoMeetingLink and the
    # attendees invited (Google emails the invitations). Also needs: the shared
    # service account (above / Email Setup) with the calendar.events scope
    # authorized for delegation, AND the CSession.googleCalendarEventId CRM field
    # (csession-calendar-field.md) — the hook feature-detects the field and stays
    # inert until it exists. Off => the hook is a silent no-op.
    gcal_events: bool = False
    # How many times one Google Calendar request is made when Google answers
    # "wait and repeat": HTTP 429, a 403 rateLimitExceeded, or (never for a
    # create) a 5xx. Read on every request by core/gcalendar.py. The waits are
    # 0.5 s doubling, and never more than 8 s in all for one save. 1 = one
    # attempt and no retry, the behaviour before v0.491.0 (#140, ruling SI5).
    gcal_retry_attempts: int = 4
    # --- Session invitations (prds/140-session-invitations-plan.md, task 3).
    # When on, and the CRM has the seven invitation fields on CSession
    # (csession-invitation-fields-crm-handoff.md), a session remembers whose
    # Google Calendar holds its event and what happened to its invitation;
    # every later change or cancel is made as that organizer's mailbox,
    # whoever saves; a session saved without an invitation stays uninvited;
    # a save that changes neither the title, the time, the status, the
    # invitees nor the message makes no calendar request; and the event's
    # description is the member's message. Read on every request. Off, or the
    # fields absent: sessions/gcal.py behaves as before.
    session_invitations: bool = False
    # The chapter's standard "Message to invitees" (rulings SI6, SI8), sent
    # as the calendar event's description. Placeholders: {{member}} (the
    # organizer's name), {{chapter}} (the chapter's name; {{org}} works too,
    # but the settings page's help cannot show it, since it fills {{org}} in),
    # {{member_email}} (the organizer's chapter email address). The two
    # characters \n start a new line, since System Settings takes one line.
    # Empty = the built-in text of ruling SI8 (sessions/gcal.BUILT_IN_MESSAGE).
    session_invitation_message: str = ""
    # --- Calendar meetings without a session
    # (prds/178-calendar-meetings-without-a-session-plan.md). When on, a
    # session can be saved tied to an entry already in the member's own Google
    # Calendar, with nothing sent. Read on every request. It does nothing
    # unless gcal_events, session_invitations (with its seven CRM fields),
    # home_v2, home_reminder_rules and member_settings are on too
    # (sessions/service.calendar_tie_on). Off: sessions already tied stay
    # tied, and an entry another person organizes is still never changed.
    calendar_reminders: bool = False

    # --- Meeting transcripts: Google Meet (prds/meet-transcript-integration.md).
    # When on, every Meet the calendar hook schedules gets auto-transcription
    # enabled on its Meet space (web), and the worker periodically retrieves
    # finished transcripts into CSession.sessionTranscription + transcriptDocUrl
    # (both CRM fields feature-detected — csession-transcript-fields.md). Needs
    # the shared service account with the meetings.space.created scope authorized
    # for delegation, the Meet API enabled in GCP, and Workspace licensing that
    # includes Meet transcripts (Business Standard+) for the session-hosting
    # users. Off => both hooks are silent no-ops.
    meet_transcripts: bool = False
    meet_transcripts_poll_seconds: int = 1800   # worker retrieval cadence
    # How many days after a session's start the worker keeps looking for a
    # transcript before giving up (a meeting never held / transcription off).
    # Keep comfortably inside Google's 30-day transcript-entries retention.
    transcript_give_up_days: int = 14

    # --- Meeting transcripts: Fathom note taker
    # (prds/fathom-transcript-integration.md). When on (worker only — there is
    # no schedule-time Fathom hook; Fathom auto-joins from the mentor's own
    # calendar), the retrieval cycle tries Fathom FIRST for every past session
    # with a meeting link on any platform Fathom records (Meet/Zoom/Teams),
    # falling back to the Meet-native source when both are enabled. Auth is ONE
    # team API key — Fathom keys are user-level and read meetings recorded by
    # that account or shared to its Team, so CBM's team-sharing setup is the
    # coverage prerequisite. Shares MEET_TRANSCRIPTS_POLL_SECONDS and
    # TRANSCRIPT_GIVE_UP_DAYS with the Meet path. Off => the source isn't built.
    fathom_transcripts: bool = False
    fathom_api_key: str = ""  # SECRET (worker component)
    fathom_base_url: str = "https://api.fathom.ai/external/v1"

    # --- Documents: Google Drive document management (DOC-MGMT Phase 1). When
    # on (and a database is attached), the session tools' Documents tab lets a
    # manager upload files to the "CBM Documents" shared drive and lists each
    # record's documents from the app_document metadata table. Drive access
    # impersonates the signed-in user's own cbmEmail via the shared service
    # account (above / Email Setup) — the https://www.googleapis.com/auth/drive
    # scope must be authorized for its domain-wide delegation. Off => the tab
    # stays a "coming soon" placeholder and the endpoints 503.
    gdrive_docs: bool = False
    # The shared drive ("CBM Documents") all managed documents live in.
    gdrive_shared_drive_id: str = ""
    # Whose Drive identity performs document operations:
    #   "user"    — impersonate the signed-in manager's own cbmEmail (PRD
    #               D-01; requires EVERY manager to be a shared-drive member).
    #   "service" — the service account acts as ITSELF (add the SA's
    #               client_email as a shared-drive member, Content Manager).
    #               Managers need NO Drive access at all — the app's CRM ACL
    #               check is the sole gate, and the app-level uploaded_by
    #               still records the real person.
    # Doug's ruling 2026-07-16: users are NOT drive members, so "service" is
    # the operational mode; "user" remains for compatibility. Literal so a
    # typo ("Service", "sa") fails the boot loudly instead of silently
    # meaning "user" (Phase 6, reliability review 2026-07-17).
    gdrive_identity: Literal["user", "service"] = "user"
    # Top-level Drive folders are DISPLAY LABELS mapped from anchor entity
    # types (PRD v1.2 §3.2 rule 3), not raw entity names: Mentors/, Clients/…
    # An unmapped entity type falls back to the raw name.
    gdrive_entity_labels: str = (
        "Contact=Mentors,CEngagement=Clients,"
        "CPartnerProfile=Partners,CSponsorProfile=Sponsors"
    )
    # The doc_type choices offered at upload time (comma-separated).
    gdrive_doc_types: str = "Resume,Agreement,Intake Document,Pitch Deck,Other"
    gdrive_max_file_mb: int = 100
    # How often the worker re-derives the complete Drive grant set from the
    # CRM and corrects drift in both directions (DOC-09's nightly
    # reconciliation; it also re-checks the DOC-08 documentsFolderUrl
    # write-back). Runs only under the service-identity access model
    # (GDRIVE_IDENTITY=service). 0 disables the job.
    gdrive_reconcile_seconds: int = 86400

    # --- Events & Webinars (prds/events/) — the public /webinars/ data layer,
    # registration into the CRM, Zoom webinar sync, attendance, and the /events
    # staff app. Master flag; nothing is mounted and no CRM write happens until
    # it is on. The public read API has its OWN flag so the website cutover is a
    # separate, instantly reversible switch from turning the feature on for
    # staff.
    events_enabled: bool = False
    events_public_api: bool = False
    # Zoom (PRD D-03/D-04) — the CBM webinar account, via a Server-to-Server
    # OAuth app. Off by default; with it off the feature still runs for
    # in-person events and simply provisions no webinars. NOTE this is the
    # public-webinar programme only — mentor 1:1 sessions keep using the
    # mentor's own personal meeting link and never touch this account.
    zoom_events: bool = False
    zoom_account_id: str = ""
    zoom_client_id: str = ""
    zoom_client_secret: str = ""      # SECRET (web + worker)
    # The single licensed host every webinar runs under.
    zoom_host_email: str = "zweb@cbmentors.org"
    zoom_base_url: str = "https://api.zoom.us/v2"
    # Zoom Meetings (prds/events/event-hosting-plan.md, rulings EH1, EH5 to
    # EH8): a second integration beside Zoom Webinars, with its own app.
    # ``zoom_meetings_events`` is the switch the Events side reads before it
    # creates a meeting. The four ``zoom_*`` settings above are Zoom
    # Webinars' own, used only when Webinars is on a separate account (EH7):
    # ``core/zoom.webinars_account`` is the one rule.
    zoom_meetings_events: bool = False
    zoom_meetings_account_id: str = ""
    zoom_meetings_client_id: str = ""
    zoom_meetings_client_secret: str = ""   # SECRET (web + worker)
    # The event host user (EH8): every Zoom event is created under this user,
    # webinars too when Zoom Webinars is on the same account.
    zoom_event_host_email: str = ""
    zoom_webinars_same_account: bool = True
    # EH6: a fully online event above this is refused for Zoom Meetings.
    zoom_meetings_capacity: int = 100
    # EH5: the hosting method a new event starts with, per audience. The
    # CRM's stored values (CEvent.hostedBy): "CBM Zoom" is Zoom Webinars.
    events_default_method_public: str = "CBM Zoom"
    events_default_method_members: str = "CBM Zoom"
    # EH3, EH12, EH13: an event on "Other platform" — staff type one shared
    # join link, the application keeps the registrations and its confirmation
    # carries the link. Off: such an event's link cannot be typed, so a public
    # one is never shown (D3-1). Read per request (events/hosting.py).
    events_other_platform: bool = False
    # Cancelling an event from Event Administration (prds/events/
    # event-cancellation-plan.md, rulings C1 and C2): one action sets the
    # status, deletes the Zoom event without Zoom's email and sends our
    # EventCancelled email to every registrant. Read per request.
    event_cancel: bool = False
    # --- Mailing service (Constant Contact, Phase C of the mailing-list arc) ---
    # The CRM is the system of record; the mailing service mirrors it (plan
    # § 11.4). One account per deployment, connected from /setup through OAuth2;
    # the connection itself lives in the mailing_connection table, not here.
    mailing_sync: bool = False                 # the switch (worker)
    mailing_client_id: str = ""                # the developer application's API key
    mailing_client_secret: str = ""            # SECRET (web + worker); shown once by the vendor
    mailing_list_name: str = "Event notices"   # find-or-create by name on the first push
    mailing_push_seconds: int = 86400          # 0 disables the push and leaves the pull
    mailing_pull_seconds: int = 3600           # 0 disables the pull
    mailing_base_url: str = "https://api.cc.email/v3"
    # --- Phase 6a: attendance from the Zoom participant report ---
    # The worker pulls each finished online event's report and matches
    # participants to registrations by email. Inert without Zoom. 0 disables.
    events_attendance_seconds: int = 1800
    # Zoom does not publish the report the instant a webinar ends, so the pull
    # waits this long after dateEnd before its first attempt...
    events_attendance_grace_minutes: int = 20
    # ...and stops retrying after this, so an event that was never held is not
    # polled forever (the transcript give-up pattern).
    events_attendance_give_up_hours: int = 72

    # --- Phase 6b: event follow-up email ---
    # Reminders are the only time-driven send; the rest are triggered by staff
    # from the Follow-up tab. Needs Gmail sync + OPS_MAILBOX (the shared info@
    # identity) and the five EspoCRM templates. Off by default.
    events_reminders: bool = False
    events_reminder_seconds: int = 3600       # how often the worker looks
    events_reminder_lead_hours: int = 24      # how far ahead a reminder goes out

    # Team gate for the /events staff app (Phase 5).
    events_allowed_teams: str = "Marketing Admin Team"
    # --- Prospect marketing and Campaign Management (prds/prospect-marketing/) ---
    # Phase 1: the Campaign Management tile, the Prospects grid and import, the
    # postcard kind with a dry-run vendor, the links at /c/{token}, the landing
    # page at /p/{token}. Read PER REQUEST (never at mount time), so a /setup
    # change needs no restart: the routers are mounted with the staff stack and
    # answer 404 while the switch is off. CM-1: the Marketing Admin Team.
    campaigns_enabled: bool = False
    campaigns_allowed_teams: str = "Marketing Admin Team"
    # The public postcard landing page /p/{token} (build plan § 4). Its own
    # switch so the staff tile can be reviewed before any card is mailed.
    campaigns_landing_public: bool = False
    # The mail vendor (build plan § 3.2). ``dryrun`` mails nothing and produces
    # the preview artefacts; ``lob`` is the one real adapter. A real key in test
    # mode still mails nothing (the vendor's own test environment).
    postal_provider: Literal["dryrun", "lob"] = "dryrun"
    postal_api_key: str = ""           # SECRET (worker + web for address checks)
    postal_webhook_secret: str = ""    # SECRET (web) — the vendor's event signature
    postal_test_mode: bool = True
    # The per-piece price from the vendor's price sheet, for the sign-off's
    # estimated cost (ruling 13); the dry run reports zero. The currency is the
    # CRM's companion field's value.
    postal_unit_cost: float = 0.0
    postal_currency: str = "USD"
    # How often the worker looks for a campaign at Signed off to run. 0 disables.
    campaigns_run_seconds: int = 60
    # Phase 3 (build plan § 7): the call kind and the Calls screen, inside
    # CAMPAIGNS_ENABLED. Read per request. Who calls is ruling 36: the members
    # of the teams named on the campaign, each acting as themself.
    campaigns_calls: bool = False
    # The Stale side exit (§ 1.2, § 6): an Unverified or Qualified prospect
    # record with no touch for this many days leaves by Stale. The worker runs
    # the sweep every PROSPECT_STALE_SWEEP_SECONDS (0 disables); /setup →
    # Operations runs it as dry-run then apply.
    prospect_stale_days: int = 180
    prospect_stale_sweep_seconds: int = 86400
    # The qualification ladder (build plan § 7e.3, § 7e.4; rulings 104-106,
    # 117): the level inside Qualified (Identified / Contactable / Referred),
    # placed by the system after every application write and by a worker sweep
    # over leads modified since its last pass; the Leads tab's counts, Level
    # and Reach columns, Assigned to and the lead's page. Read per request.
    # Needs marketing-redesign-crm-handoff.md on the CRM; feature-detected.
    lead_ladder: bool = False
    lead_level_sweep_seconds: int = 900   # 0 stops the sweep
    # The import tool (build plan § 7e.7; rulings 79-88, 111, 123, 127): saved
    # templates, Excel, recognition and the four fixes, the preview as a job
    # in the delivery worker, fills on known leads, the level per row, Undo.
    # Read per request. Off, the Imports tab and both import endpoints behave
    # exactly as before. The worker claims a queued preview every
    # IMPORT_PLAN_POLL_SECONDS (0 stops it; a deployment with no running
    # worker then never previews — the page says so after two minutes).
    import_templates: bool = False
    import_plan_poll_seconds: int = 5
    # Personal outreach from the lead's page (build plan § 7e.5; rulings 107-109,
    # 115, 118-120, 122, 128): *Email* through the shared composer from the
    # assignee's own chapter mailbox, *Log a call* with three outcomes, the
    # email sync attaching a reply to the assigned lead and flagging it
    # Replied. Read per request. Off, the two buttons say the feature is not
    # switched on and the sync is exactly as before.
    lead_outreach: bool = False
    # Campaign links fill in the form (build plan § 7d.6 D2; rulings 73, 75):
    # the per-form lookup answers the person's own details (name, email, phone,
    # ZIP) as well as the company's, and each public form fills them with a
    # "Not you? Clear the form" line. Off, the lookup answers the company half
    # only, exactly as before. Read per request.
    lead_prefill: bool = False
    # --- Lead enrichment, phase 1: the free pass (prds/lead-enrichment/) ---
    # The worker scores every open lead (design § 4, rulings E2, E12-E14):
    # the service-area gate, then three signals. Off by default; nothing is
    # written until the switch is on and the CRM has the nine fit fields.
    enrichment_free_pass: bool = False
    # Lets the free pass fetch guessed web addresses (build plan § 2). Off, the
    # score runs on what the lead holds and no outside request is made.
    enrichment_web_checks: bool = False
    enrichment_sweep_seconds: int = 900   # 0 stops the sweep
    enrichment_batch: int = 200           # leads per pass, never above 200
    # The service area as State:County pairs, e.g. OH:Cuyahoga|OH:Lake (E17).
    # Empty: the gate is skipped and every lead reads Passed.
    chapter_counties: str = ""
    # Weights for operating business, segment, findability.
    fit_weights: str = "1,1,1"
    # The chapter's segment list (design E2), a published JSON file with
    # "favoured" and "excluded" lists. Empty: the segment signal is 50.
    chapter_segments_url: str = ""
    # A chapter's override of enrichment/data/name_terms.json.
    enrichment_terms_url: str = ""
    # --- Lead enrichment, phase 2: the AI research pass (build-plan-phase-2.md) ---
    # A person starts every run (ruling E18); the worker researches the queue.
    # Needs ANTHROPIC_API_KEY and the CEnrichmentFinding entity. Off by default.
    enrichment_ai: bool = False
    enrichment_ai_model: str = "claude-opus-5-5"
    # Rulings E8, E9: a run that would pass the month's budget is refused.
    enrichment_monthly_budget: float = 50.0
    enrichment_ai_max_searches: int = 5        # web searches per business
    enrichment_ai_record_cap: float = 1.0      # dollars per business, then stop
    enrichment_ai_max_records: int = 500       # records per run
    # Re-run a declined request on the next model (the API's own fallback).
    enrichment_ai_fallback: bool = True
    enrichment_ai_poll_seconds: int = 15       # how often the worker takes the queue; 0 stops it
    # Phase 4, rulings 38 and 39: the text-message kind, which the application
    # sends itself. Read per request. The texting service is Twilio behind a
    # dry-run client that is the default — nothing is texted until
    # SMS_PROVIDER=twilio and the account, number and carrier registration exist.
    campaigns_sms: bool = False
    # Phase 4: the email kind — pushes each campaign's people as its own named
    # list at the mailing service; staff send the notice there (build plan § 3.3).
    campaigns_email: bool = False
    # Campaign audiences as named lists (build plan § 7c, rulings 58-68): the
    # Lists page and a campaign's List picker. Read per request. Off, every
    # campaign selects by its kind's own rule exactly as before.
    campaign_lists: bool = False
    # A list's kept-current copy in Constant Contact, and the email campaign
    # that sends to it (build plan § 7e.9, ruling 95). Read per request (web)
    # and per pass (worker). Off, every list and email campaign works as before.
    campaign_list_sync: bool = False
    # Every campaign sends to a list (build plan § 7e.9 second half, ruling
    # 99; M8): the rule boxes go, the five ready-made lists stand in for them,
    # and the campaign page gets its stage strip and tabs. Needs Campaign
    # lists. Read per request. Off, the rule boxes and the page work as before.
    campaign_lists_only: bool = False
    # The Constant Contact send report (build plan § 7e.9, ruling 96; M9): each
    # picked email's report read for 30 days, one touch per recipient. Needs
    # Campaign lists and Campaign list copies. Read per pass and per request.
    campaign_send_report: bool = False
    campaign_send_report_seconds: int = 86400   # how often the worker reads; 0 stops it
    # The Lists tab redesigned (build plan § 7e.14, rulings 129-132; M11): the
    # list view with Preview, Edit and View as separate screens. Needs Campaign
    # lists. Read per request. Off, the tab is the one built before.
    campaign_list_screens: bool = False
    # Promote this event and the event's Campaigns tab (build plan § 7e.9,
    # ruling 97; M10). Needs Marketing Management and Campaign lists. Read per
    # request. Off, Event Administration shows neither.
    event_promote: bool = False
    # The Calls tab laid out as ruling 116 drafts it (build plan § 7e.10; M10):
    # the side panel, Call again at a chosen time, attempts, Done today and
    # the caller's personal link. Read per request. Off, the tab as before.
    calls_panel: bool = False
    # Every list's stored counts (ruling 131): the worker re-runs each active
    # dynamic list and counts each active list this often. Rides Campaign
    # lists. 0 stops the pass; Refresh on a list still counts it.
    campaign_list_count_seconds: int = 86400
    # The fields a list step may use, per target type (ruling 63), as
    # "lead: leadStatus, leadSource; contact: cContactType" (a dotted name
    # follows links: client: engagementClient.industrySector). Empty: the
    # defaults in campaigns/audience.py. Checked against the CRM at /setup.
    campaign_list_fields: str = ""
    # The fields a marketing list never offers (#141, ruling LF7), in the same
    # form: "contact: description; client: engagementClient.annualRevenueRange".
    # A named field is withheld on its record however it is reached. The
    # default is the sixteen Cleveland settled (141.19 and 141.21): what is
    # written about a client, its sessions and its conversations, and staff's
    # private notes on a mentor. A chapter's own saved value replaces all of
    # it, and an empty one withholds nothing beyond what the database user
    # cannot read. Read per request by campaigns/list_fields.py; checked
    # against the CRM at /setup.
    campaign_list_withheld_fields: str = (
        "client: mentorProfile.clientPreferences, engagementNotes, "
        "engagementSessions.sessionNotes, engagementSessions.nextSteps, "
        "engagementSessions.sessionTranscription, engagementSessions.sessionAiSummary, "
        "conversations.summary, conversations.actionItems, "
        "conversations.communications.bodyCleaned, conversations.communications.snippet, "
        "description, mentorProfile.mentorStatusNotes, mentorProfile.onboardingNotes, "
        "mentorProfile.declinedReason, mentorProfile.rejectionReason, "
        "mentorProfile.felonyConfiction"
    )
    # --- The CRM's own database, read directly and read-only (#141,
    # prds/141-list-contact-fields-plan.md, rulings LF4 to LF6; core/crm_db.py).
    # The chapter CRM's MariaDB database, reached over the private network as
    # a database user that can read and nothing else
    # (scripts/crm_db_reader.py, prds/141-crm-database-access-plan.md). With
    # any of the address, the name, the user or the password empty, nothing
    # connects. Each is tried when saved at System Settings (setup/verify.py):
    # a user that may do more than read is refused.
    crm_db_host: str = ""             # the CRM server's PRIVATE address
    crm_db_port: int = 3306
    crm_db_name: str = ""             # the database's name on that server
    crm_db_user: str = ""
    crm_db_password: str = ""         # SECRET: stored encrypted, never shown, never logged
    # The longest one query may run, in seconds, enforced by the database
    # itself so that a bad query cannot slow the CRM. Read on every query;
    # held to 1..120 by core/crm_db.query_seconds.
    crm_db_query_seconds: int = 10
    # Marketing lists by any field, with nested conditions and chosen columns,
    # read from the CRM's database (#141, "The chosen design" § 8). Read per
    # request. Read by campaigns/audience.direct_reads (task 3); tasks 4 and 5
    # build the screens behind it. It acts only where the connection above is
    # set and the newer list screens are on.
    campaign_list_query: bool = False
    sms_provider: Literal["dryrun", "twilio"] = "dryrun"
    sms_account_sid: str = ""
    sms_auth_token: str = ""          # SECRET (worker sends, web verifies replies)
    sms_from_number: str = ""         # the sender number, E.164
    # Texts go out only inside these hours, chapter time ("9-20" = 9:00–19:59).
    sms_send_hours: str = "9-20"
    sms_timezone: str = "America/New_York"
    # --- The home page, phase 1 (prds/home-page-plan.md § 8) ---
    # The new signed-in home page: a header with the member's applications,
    # a greeting and the section frames. Off keeps today's page. Read per
    # request, so /setup switches it without a restart.
    home_v2: bool = False
    # --- The UI standards build, phase 1 (prds/ui-standards-build-plan.md) ---
    # The look of UI-STANDARDS.md: the panel head band (UI-6), filled and
    # compact buttons (UI-20), labels above values (UI-24) and the compact
    # reminder (UI-19). Read per request; core/branding.render_page injects
    # /shared/look.css and the body class `cbm-ui-look` only while it is on.
    ui_look: bool = False
    # Phase 2: the shared pop-up (UI-10, UI-18). core/branding.render_page
    # injects /shared/dialog.css and /shared/dialog.js and the body class
    # `cbm-ui-popups` only while it is on; page alerts then open as pop-ups.
    ui_popups: bool = False
    # Phase 3: one header, one menu, Help and the sign-in that never costs
    # work (UI-30, UI-33). Injects /shared/header.js and header.css (and the
    # shared pop-up when UI_POPUPS is off) and the body class `cbm-ui-header`.
    ui_header: bool = False
    # Phase 4: grids, copying and formats (UI-21, UI-22, UI-23, UI-31, UI-32).
    # Injects /shared/format.js and /shared/copy.js and the body class
    # `cbm-ui-grids`, which the shared grid reads.
    ui_grids: bool = False
    # Filters that take several values (#139,
    # prds/139-filter-multi-select-plan.md, rulings FM1 to FM4): a grid's
    # filter that chooses from a list takes several values. A page marks each
    # filter it converts (`was: "one"`); the shared toolbar
    # (frontend/shared/gridbar.js) reads a marked filter as several values
    # only while this is on. Read per request; core/branding.render_page puts
    # the body class `cbm-filter-several` on a staff page only while it is on.
    # Off, every filter is as it was.
    filter_several: bool = False
    # Phase 5: the pilot screen, the Workspace Directories' Company record
    # (UI-24, UI-25, UI-28, UI-36): its designed View screen, the Edit pop-up
    # with drafts, and the tabs. Injects /shared/viewscreen.js, editform.js
    # and viewscreen.css and the body class `cbm-ui-pilot`.
    ui_pilot: bool = False
    # Phase 6: Client, Partner and Funder Management converted (UI-8, UI-10,
    # UI-18, UI-25, UI-32, UI-36): messages in pop-ups, confirmations as
    # pop-ups, the pop-ups' buttons, dates in one style, and one Details page
    # that takes in the Overview, first in the tab bar. Marks the body
    # `cbm-ui-sessions` and loads the View screen's styles.
    ui_sessions: bool = False
    # Phase 7: course and runbook steps compact and easy to follow (UI-26).
    # Only marks the body `cbm-ui-courses`; the styles are the course page's.
    ui_courses: bool = False
    # Phase 8: Help completed (UI-30): the help agent, Report a defect and
    # Request an enhancement in the Help pop-up, and My Settings' date format.
    # Only marks the body `cbm-ui-help`; header.js and My Settings read it.
    ui_help: bool = False
    # Needs you (phase 3): a client with no contact for longer than this many
    # days is listed. Read per request; 0 leaves the kind out.
    home_no_contact_days: int = 21
    # Reminders: a session still Scheduled after its end time (an hour after
    # its start when it has none), on the client, partner and funder records
    # the member manages (Doug, 12-07-26). Read per request; off by default.
    home_overdue_sessions: bool = False
    # Reminders by rules (prds/164-dismiss-reminders-plan.md): every row can
    # be dismissed, clients are listed by their agreed cadence, and the Email
    # and Summary rows are gone. On, it takes the place of the two settings
    # above. Read per request.
    home_reminder_rules: bool = False
    # Which reminders show, their days and the contact rules, as JSON: written
    # by System Settings' Reminders tab, read by portal/reminder_rules.py.
    # Empty is the starting rules. Read per request.
    home_reminder_settings: str = ""
    # --- One sign-in per page (core/signin_guard.py; Doug's option A, 12-07-26) ---
    # Every staff answer names who it served; a page sends back the person it
    # was opened for, and a request from a page opened for someone else is
    # refused (409) with a pop-up offering to reload. Read per request.
    signin_guard: bool = False
    # --- The terms at sign-in (core/terms.py; prds/177-terms-at-first-sign-in-plan.md) ---
    # A person with a sign-in and no recorded acceptance meets the terms page in
    # front of every application until they accept. Read per request: off lets
    # everyone through at once.
    terms_at_sign_in: bool = False
    # "Terms last changed on", YYYY-MM-DD or empty: anyone whose acceptance is
    # earlier, or has no date, is asked once more at their next sign-in.
    terms_changed_on: str = ""

    @field_validator("terms_changed_on", mode="after")
    @classmethod
    def _terms_changed_on_is_a_date_or_empty(cls, value: str) -> str:
        """Refuse what is not empty or a real date, as the nightly reset's hold
        does. A day to come is refused where it is typed (core/settings_store)
        and ignored by core/terms.py, never here: this runs on every load."""
        import re
        from datetime import date

        text = (value or "").strip()
        if text and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            raise ValueError(
                "write the date as YYYY-MM-DD, for example 2026-12-20, or leave it empty"
            )
        if text:
            date.fromisoformat(text)  # raises ValueError for a date that does not exist
        return text
    # --- Chapter News (prds/home-page-plan.md § 6; phase 5) ---
    # The News section on the new home page, past news and the Chapter News
    # page for publishers. Needs HOME_V2 for the home page's part, and the
    # CRM's CChapterNews and CChapterNewsReceipt (detected from metadata; the
    # feature stays dark until they exist). Read per request.
    chapter_news: bool = False
    # Who may write and publish news (§ 6.3; Doug, 11-21-26: the marketing
    # team, in place of System Management Team). Administrators always pass.
    news_publish_allowed_teams: str = "Marketing Admin Team"
    # The weekly digest of unread news (phase 7): the worker emails each
    # member with unread items one list from OPS_MAILBOX, once a week on
    # NEWS_DIGEST_WEEKDAY (0 Monday ... 6 Sunday) at NEWS_DIGEST_HOUR in the
    # chapter's own time zone. Needs CHAPTER_NEWS. Read per pass.
    news_digest: bool = False
    news_digest_weekday: int = 0
    news_digest_hour: int = 8
    # --- The Ambassador Program (prds/Ambassador Program/ambassador-program-prd.md) ---
    # The activity page (/ambassador/), its review list, the portal tile, the
    # home page button and the worker's delivery of each report. Stays dark
    # until the CRM has CAmbassadorActivity (detected from metadata). Read per
    # request and per worker pass.
    ambassador_program: bool = False
    # Who may log activities (AM6: every mentor) and who answers them: the
    # follow-up alerts, the review list and the analytics page (AM4, AM6).
    ambassador_allowed_teams: str = "Mentor Team"
    ambassador_review_teams: str = "Marketing Admin Team"
    # Email domains never matched to a company (AM3a item 1).
    ambassador_free_mail_domains: str = (
        "gmail.com,googlemail.com,yahoo.com,ymail.com,outlook.com,hotmail.com,live.com,"
        "msn.com,icloud.com,me.com,mac.com,aol.com,comcast.net,sbcglobal.net,att.net,"
        "verizon.net,protonmail.com,proton.me,gmx.com,mail.com,zoho.com,roadrunner.com,"
        "charter.net,cox.net,bellsouth.net,frontier.com,windstream.net,earthlink.net")
    # How many days a mentor may correct their own entry (AM7).
    ambassador_edit_days: int = 14
    # How often the worker delivers reports the web could not (seconds).
    ambassador_delivery_seconds: int = 60
    # --- Training courses (prds/training-app-plan.md) ---
    # The course pages (/courses/) and their saved progress. Off: the pages and
    # their API answer 404. Read per request (decision 11).
    training_courses: bool = False
    # The Training center (prds/training-center-plan.md, decision 8): /courses/
    # becomes every course the member may take, grouped by team. Off: the list
    # is as before. Read per request.
    training_center: bool = False
    # Days a course stays New after its significant revision was first
    # published (decision 4).
    training_new_days: int = 30
    # The training system's address, for {{training_url}} in a course (TR8).
    training_system_url: str = ""
    # The training sign-ins, shown only on course pages (TR7). One entry per
    # line, or entries separated by ";": "role | username | password".
    training_signins: str = ""
    # Course ids this deployment hides (TR8), comma-separated.
    training_hidden_courses: str = ""
    # Courses from the central system (prds/145-course-editor-plan.md, task 4,
    # D9): the worker fetches the published courses on its check-in and keeps
    # them in this application's database, and the course pages serve them.
    # Off by default, read per request; off, or with no central connection or
    # a central system that offers no API 1.5, the repository copy is served.
    courses_from_central: bool = False
    # Who reads the training report, /courses/report (TR5; phase 3).
    # Administrators always pass.
    training_report_allowed_teams: str = "Mentor Administration Team"
    # The help agent, I need help on every course step (TR11, TR12, decisions
    # 13 to 15; phase 5). Off: the button says help is unavailable.
    training_help: bool = False
    # What the help agent may spend in a calendar month, in dollars (decision 14).
    training_help_monthly_budget: float = 25.0
    # The model it answers with (decided at stop 5a, 12-02-26).
    training_help_model: str = "claude-opus-5-5"
    # The training system's CRM address and the agent's read-only API key there
    # (decision 15). Empty: help is unavailable.
    training_system_crm_url: str = ""
    training_system_api_key: str = ""
    # --- F5: the portal calendar (prds/events/CBM_Events_Portal_Calendar_Design.md) ---
    # The rail of upcoming events on the portal home page and the member page
    # behind it. Off by default so crm-test can show it to a real member first:
    # until production's CRM carries the audience field, every published webinar
    # there reads as Public and would appear in every member's rail on push day.
    portal_calendar: bool = False
    # How many days ahead the rail lists in full; events beyond fold behind one
    # line (F5-2). 0 puts every event in the fold-out.
    portal_events_window_days: int = 30
    # Presenters on an event (Track F, F4): the Presenters group in the event
    # editor and the presenter cards on the event pages. Off by default, and
    # dark anyway until the CRM has CEventPresenter — the switch is the review
    # gate, the detection is the safety.
    event_presenters: bool = False
    # D3: CBM's own registration confirmation (and waiting-list / seat-offered
    # notes), the only email a registrant gets. Needs the follow-ups' send stack
    # (Gmail sync + the shared mailbox) and the EspoCRM templates; dark until
    # switched on here.
    events_confirmations: bool = False
    # In-process cache for the public read endpoints. The WordPress plugin
    # caches too, so a normal page load makes no live call to us at all.
    events_cache_seconds: int = 60
    # Where per-event pages live, for the `url` in the public payload.
    #
    # Empty (the default) means "this app's own /webinars/", derived from
    # APP_BASE_URL — which is correct now that the programme is served here and
    # the marketing site redirects to it. It used to name the marketing site's
    # own /webinars/, from when a WordPress plugin was going to own those URLs;
    # that address 404s today and would have sent every shared link nowhere.
    # Set it explicitly only to point the payload at some other host.
    events_public_base_url: str = ""
    # A publicly-hosted image used when an event has no picture of its own AND
    # no recording to take a video thumbnail from. It is the LAST fallback, not
    # the first: a recorded webinar's own video still says more than a house
    # card. Empty (the default) means an image-less event simply has no image,
    # exactly as before.
    #
    # What it actually fixes: an event with no graphic had an EMPTY `og:image`,
    # so sharing its page produced a card with no picture at all. That is the
    # visible cost, and it applies to every upcoming event until someone
    # uploads a graphic for it.
    events_default_graphic_url: str = ""

    # The address the "Interested in Presenting or Hosting?" panel invites
    # people to write to. Empty falls back to OPS_MAILBOX, and with both empty
    # the panel renders without a contact line rather than a broken mailto.
    events_contact_email: str = ""

    # --- the public programme page's chrome -------------------------------
    #
    # These four carry the marketing copy the organisation's own /webinars/
    # page shows today, so the page visitors are redirected to opens the way
    # the page they left did. Each defaults to Cleveland's live wording and
    # each may be emptied to drop that line entirely - a chapter with nothing
    # to say there gets a clean page, not a placeholder.
    #
    # The heading itself is not here: it is "{{org}} Webinars" in the markup,
    # substituted from ORGANIZATION_NAME like every other page.
    events_hero_tagline: str = "Free Education for Every Stage of Your Business"
    events_hero_pillars: str = "Launch • Grow • Thrive"
    # The three hero strings honour the branding tokens ({{org}}, {{abbr}}), so a
    # chapter's wording can name itself without repeating the name.
    events_hero_band: str = (
        "{{abbr}} Workshops Program | Business Questions, Answered Free, Live, "
        "Straightforward"
    )
    # The organisation's own top-level menu, reproduced across the top of the
    # public programme pages - a visitor who followed the site's Webinars link
    # arrives on our domain and must not lose the site's navigation.
    #
    # Format: "Label|path" pairs separated by commas. A path starting with "/"
    # is resolved against ORGANIZATION_WEBSITE_URL, so a chapter whose site has
    # the same shape needs to change only that one setting. An absolute URL is
    # used as given. Empty renders no menu, leaving just the back-link.
    organization_site_nav: str = (
        "Home|/,About|/about/,Mentoring|/mentoring/,Webinars|/webinars/,"
        "Resources|/resources/,Support Us|/support-us/,Contact|/contact/"
    )
    # YouTube: needed ONLY by the playlist backfill (EV-42). Rendering the
    # recorded library derives thumbnails from the video id with no key and no
    # API call - which is what gets the key out of the browser (EV-05).
    youtube_api_key: str = ""
    # One playlist id, or SEVERAL separated by commas. CBM keeps its recordings
    # in five topic playlists rather than one library, and the website's page
    # shows them mixed together — so the import has to read them all. A video
    # listed in two playlists is imported once; the plan deduplicates on the
    # video id, not on which list it came from.
    youtube_playlist_id: str = ""

    # --- Analytics (prds/analytics-app-plan.md) — the /analytics app + the
    # embedded record tabs + the portal dashboard. Master flag; the app is
    # absent (not mounted, no portal tile) until enabled. Metric definitions +
    # panels + pages are code-seeded in Phase A; cached-metric results live in
    # the analytics_cache table (needs DATABASE_URL — without it the app runs
    # live-only, recomputing each view). System pages compute under the org-wide
    # API key, so the team gates below (plus per-panel visibility) are the
    # access boundary.
    analytics_enabled: bool = False
    # How often the worker recomputes the seeded system dashboard's cached
    # metrics (0 disables the warm job; a cache miss still recomputes on view).
    analytics_refresh_seconds: int = 3600
    # Default TTL for a cached metric that doesn't set its own refresh_seconds.
    analytics_default_cache_ttl_seconds: int = 3600
    # Team(s) allowed to AUTHOR metrics/panels/pages (Phase B). CSV; admins pass.
    analytics_admin_allowed_teams: str = "Analytics Admin Team"
    # Team(s) allowed to VIEW analytics pages (per-panel visibility layers on
    # top). Defaults to the same team as authoring — widen per deploy if desired.
    analytics_view_allowed_teams: str = "Analytics Admin Team"
    # The analytics upgrade (prds/analytics-upgrade-plan.md, rulings AU1 to
    # AU9): fiscal periods, comparison, baselines, drill-down, export,
    # dashboard filters and the richer builder. Off: Analytics is exactly as
    # before. Read per request.
    analytics_upgrade: bool = False
    # The fiscal year's first month, 1 to 12 (AU2). January: the calendar year.
    analytics_fiscal_year_start_month: int = 1
    # The Analytics agent (AU9): a viewer describes a chart in words and gets a
    # metric drafted in the builder's form, with a preview. Its own switch.
    analytics_agent: bool = False
    # Teams whose agent charts are computed with the organisation-wide key;
    # everyone else's with their own CRM access (AU9, mirroring AU5).
    analytics_agent_full_teams: str = ""
    # What the agent may spend in a calendar month, in dollars.
    analytics_agent_monthly_budget: float = 25.0
    # The model it answers with. Empty: the training help model.
    analytics_agent_model: str = ""
    # Figures shown inside a team's own application (rulings AA1, AA2 and
    # AA4, topic 124; analytics/hosts.py): the Feedback page in Mentor
    # Administration and Submission Admin, the Ambassador Program page in
    # Ambassador Review, each under that application's team gate. Off, every
    # hosted endpoint answers 404 and the hosts leave their button out. Read
    # per request.
    hosted_figures: bool = False

    @property
    def analytics_agent_full_teams_list(self) -> list[str]:
        return [t.strip() for t in self.analytics_agent_full_teams.split(",") if t.strip()]

    # --- Encrypted runtime config (core/app_config.py) ---
    # Fernet key (urlsafe base64, 32 bytes) used to encrypt secrets stored in the
    # app_config table — currently the Google service-account credentials set via
    # the Email Setup screen. Empty => the in-app setup store is disabled and the
    # app uses only the GOOGLE_* env vars above. Generate with:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    app_encryption_key: str = ""

    # --- System Settings page (/setup, prds/system-settings-plan.md) ---
    # The admin-only page that overrides the settings below from the browser
    # instead of an overlay edit + `doctl apps update`. Off by default — the
    # feature ships dark like every other, which is the process it exists to
    # serve. Needs the staff stack (it uses the shared session) and a database
    # (overrides live in `app_setting`).
    setup_enabled: bool = False
    # BREAK-GLASS. False disables the override layer entirely and the app runs
    # on pure environment configuration. Env-only and denylisted, so a bad
    # override can never stop you from turning overrides off.
    settings_overrides: bool = True
    # How often each process re-reads the override table. This is the lag
    # between toggling something on web and the worker acting on it, so it is
    # also what the "worker picked up" indicator measures.
    setup_refresh_seconds: int = 45
    # Phase 3 — the environment diff. The OTHER deployment's base URL and a
    # shared token authorizing the read-only settings snapshot between them.
    setup_peer_url: str = ""
    setup_peer_token: str = ""

    # --- The chapter network's two version stamps (prds/chapter-network) ---
    # Stamp A, the release tag, reported at /healthz as `releaseTag`. It travels
    # in the source: `release-tag.txt`, written by scripts/cut_release.sh into
    # the commit the tag names, and read by core.version.release_stamp — which
    # returns it ONLY when it matches this build's version, so an untagged build
    # and a commit past the cut both report null rather than the last release
    # that went by. Setting RELEASE_TAG in the environment still overrides it
    # (that is how the Dockerfile ARG and any per-deployment pin work), but no
    # deployment needs to: that variable is what made promoting a deployment two
    # operations instead of one.
    release_tag: str = Field(default_factory=release_stamp)

    @field_validator("release_tag", mode="after")
    @classmethod
    def _empty_release_tag_means_use_the_stamp(cls, value: str) -> str:
        """An EMPTY ``RELEASE_TAG`` is not an override, it is an absence.

        The Dockerfile carries ``ARG RELEASE_TAG=""`` / ``ENV RELEASE_TAG=$RELEASE_TAG``,
        so **every** image has the variable set, empty, whether or not anyone
        passed one — and an empty environment value would otherwise beat the
        stamp and make every deployment report no release at all. That is
        exactly what v0.228.0 did on the dev app: version 0.228.0, releaseTag
        null, with the right value sitting unread in release-tag.txt. A
        deployment that wants to override still sets a real tag.
        """
        return value or release_stamp()
    # Stamp B, the CRM's configuration version: how often to re-read the
    # CNetworkStandard record behind this deployment. ZERO DISABLES THE PROBE
    # entirely, and zero is the default — this ships dark and is switched on
    # per deployment, crm-test first, which is this repo's standing gate for
    # anything that touches runtime. /healthz NEVER reads the CRM inline; it
    # serves whatever this background refresh last cached, because a CRM outage
    # must not take the web tier down.
    crm_config_refresh_seconds: int = 0

    @property
    def sender_display_name(self) -> str:
        """The From display name on shared-identity sends.

        ``ops_mailbox_name`` wins when set; otherwise the organisation's own
        name, so a chapter says who it is once. Never empty in practice —
        ``organization_name`` always has a value.
        """
        return self.ops_mailbox_name or self.organization_name

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def website_origins_list(self) -> list[str]:
        """The chapter website's addresses, without a trailing slash."""
        return [o.strip().rstrip("/") for o in self.website_origins.split(",") if o.strip()]

    @property
    def alert_email_to_list(self) -> list[str]:
        return [a.strip() for a in self.alert_email_to.split(",") if a.strip()]

    @property
    def integrity_recipients(self) -> list[str]:
        """Who the integrity digest and the sign-in alert go to: this chapter's
        own list, else the alert recipients."""
        own = [a.strip() for a in self.integrity_digest_to.split(",") if a.strip()]
        return own or self.alert_email_to_list

    @property
    def assign_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.assign_allowed_teams.split(",") if t.strip()]

    @property
    def assign_allowed_roles_list(self) -> list[str]:
        return [r.strip() for r in self.assign_allowed_roles.split(",") if r.strip()]

    @property
    def training_report_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.training_report_allowed_teams.split(",") if t.strip()]

    @property
    def training_hidden_courses_set(self) -> frozenset[str]:
        return frozenset(c.strip().lower() for c in self.training_hidden_courses.split(",")
                         if c.strip())

    @property
    def ambassador_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.ambassador_allowed_teams.split(",") if t.strip()]

    @property
    def ambassador_review_teams_list(self) -> list[str]:
        return [t.strip() for t in self.ambassador_review_teams.split(",") if t.strip()]

    @property
    def ambassador_free_mail_domains_set(self) -> frozenset[str]:
        return frozenset(d.strip().lower().lstrip("@") for d in
                         self.ambassador_free_mail_domains.split(",") if d.strip())

    @property
    def news_publish_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.news_publish_allowed_teams.split(",") if t.strip()]

    @property
    def system_management_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.system_management_allowed_teams.split(",") if t.strip()]

    @property
    def mentor_admin_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.mentor_admin_allowed_teams.split(",") if t.strip()]

    @property
    def resources_committee_teams_list(self) -> list[str]:
        return [t.strip() for t in self.resources_committee_teams.split(",") if t.strip()]

    @property
    def ops_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.ops_allowed_teams.split(",") if t.strip()]

    @property
    def session_mentor_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.session_mentor_allowed_teams.split(",") if t.strip()]

    @property
    def session_partner_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.session_partner_allowed_teams.split(",") if t.strip()]

    @property
    def session_sponsor_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.session_sponsor_allowed_teams.split(",") if t.strip()]

    @property
    def workspace_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.workspace_allowed_teams.split(",") if t.strip()]

    @property
    def comms_engagement_statuses_list(self) -> list[str]:
        return [s.strip() for s in self.comms_engagement_statuses.split(",") if s.strip()]

    @property
    def gdrive_doc_types_list(self) -> list[str]:
        return [t.strip() for t in self.gdrive_doc_types.split(",") if t.strip()]

    @property
    def gdrive_entity_labels_map(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for pair in self.gdrive_entity_labels.split(","):
            if "=" in pair:
                entity, label = pair.split("=", 1)
                if entity.strip() and label.strip():
                    out[entity.strip()] = label.strip()
        return out

    @property
    def comms_partner_excluded_statuses_list(self) -> list[str]:
        return [s.strip() for s in self.comms_partner_excluded_statuses.split(",") if s.strip()]

    @property
    def comms_attachment_excluded_types_list(self) -> list[str]:
        return [
            t.strip().lower()
            for t in self.comms_attachment_excluded_types.split(",")
            if t.strip()
        ]

    @property
    def comms_internal_domains_list(self) -> list[str]:
        return [
            d.strip().lower().lstrip("@")
            for d in self.comms_internal_domains.split(",")
            if d.strip()
        ]

    @property
    def assignments_active(self) -> bool:
        """The tool needs a session secret to sign cookies; off without one."""
        return self.assignments_enabled and bool(self.session_secret)

    @property
    def analytics_admin_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.analytics_admin_allowed_teams.split(",") if t.strip()]

    @property
    def analytics_view_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.analytics_view_allowed_teams.split(",") if t.strip()]

    @property
    def zoom_active(self) -> bool:
        """Zoom webinar calls are possible: enabled, credentialed, and a
        host set — with the credentials ``core/zoom.webinars_account`` chooses."""
        from core.zoom import webinars_account

        return bool(self.zoom_events and webinars_account(self).complete)

    @property
    def zoom_meetings_active(self) -> bool:
        """Zoom meeting calls are possible: enabled, credentialed, a host set."""
        from core.zoom import meetings_account

        return bool(self.zoom_meetings_events and meetings_account(self).complete)

    @property
    def events_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.events_allowed_teams.split(",") if t.strip()]

    @property
    def events_active(self) -> bool:
        """The Events feature as a whole (staff app + CRM writes)."""
        return self.events_enabled and self.assignments_active

    @property
    def campaigns_allowed_teams_list(self) -> list[str]:
        return [t.strip() for t in self.campaigns_allowed_teams.split(",") if t.strip()]

    @property
    def campaigns_active(self) -> bool:
        """Campaign Management: the switch AND the staff stack it lives in.
        Read per request — the routers are mounted whenever the staff stack is."""
        return self.campaigns_enabled and self.assignments_active

    @property
    def campaigns_landing_active(self) -> bool:
        """The public postcard landing page: both switches, and a real CRM to
        resolve the card's token against (nothing to show in dry-run)."""
        return (
            self.campaigns_enabled
            and self.campaigns_landing_public
            and not self.espo_dry_run
        )

    @property
    def portal_calendar_active(self) -> bool:
        """The portal's events rail and member page (F5): the switch AND the
        events feature it reads through."""
        return self.portal_calendar and self.events_active

    @property
    def event_presenters_active(self) -> bool:
        """Presenters on events (F4): the switch AND the events feature."""
        return self.event_presenters and self.events_active

    @property
    def events_public_active(self) -> bool:
        """The public read API. Needs the feature on AND its own flag, and a
        real CRM to read from - there is nothing to serve in dry-run."""
        return (
            self.events_enabled
            and self.events_public_api
            and not self.espo_dry_run
        )

    @property
    def events_public_base(self) -> str:
        """Where an individual event's page lives, absolute, no trailing slash.

        The explicit setting wins. With it empty this app serves the programme
        itself at ``/webinars/``, so the answer is its own public root — and if
        even that is unset the payload's ``url`` goes empty, which the renderer
        already handles by rendering a title as plain text instead of a link.
        An empty link is recoverable; one pointing at a 404 is not.
        """
        explicit = (self.events_public_base_url or "").strip()
        if explicit:
            return explicit.rstrip("/")
        root = (self.app_base_url or "").strip().rstrip("/")
        return f"{root}/webinars" if root else ""

    @property
    def mailing_redirect_uri(self) -> str:
        """The address the mailing service sends an authorisation back to.

        Built from ``APP_BASE_URL`` and NEVER from a request's Host header
        (plan § 11.2): production answers on two hostnames and only one is
        registered on the developer application. Empty when the base is unset,
        and the Connect button explains itself instead of guessing.
        """
        root = (self.app_base_url or "").strip().rstrip("/")
        return f"{root}/api/setup/mailing/callback" if root else ""

    @property
    def youtube_playlist_ids(self) -> list[str]:
        """Every configured playlist, in the order given, duplicates removed."""
        raw = (self.youtube_playlist_id or "").strip()
        if not raw:
            return []
        seen: list[str] = []
        for part in raw.replace("\n", ",").split(","):
            part = part.strip()
            if part and part not in seen:
                seen.append(part)
        return seen

    @property
    def events_contact_address(self) -> str:
        """Who the public programme page tells people to write to."""
        return (self.events_contact_email or "").strip() or (self.ops_mailbox or "").strip()

    @property
    def site_nav_items(self) -> list[dict[str, str]]:
        """The organisation's menu, as {label, url, current} rows.

        ``current`` marks the entry that leads back to this very page - the
        site's own Webinars link, which after the redirect returns the visitor
        here. It is matched on the last path segment rather than a configured
        flag, so a chapter that renames the page simply gets no highlight
        instead of a wrong one.
        """
        raw = (self.organization_site_nav or "").strip()
        if not raw:
            return []
        base = (self.organization_website_url or "").strip().rstrip("/")
        out: list[dict[str, str]] = []
        for part in raw.split(","):
            part = part.strip()
            if not part or "|" not in part:
                continue
            label, _, target = part.partition("|")
            label, target = label.strip(), target.strip()
            if not label or not target:
                continue
            if target.startswith("/"):
                url = f"{base}{target}" if base else target
            else:
                url = target
            segment = target.rstrip("/").rsplit("/", 1)[-1].lower()
            out.append({"label": label, "url": url,
                        "current": "yes" if segment == "webinars" else ""})
        return out

    @property
    def analytics_active(self) -> bool:
        """The Analytics app is mounted only when enabled AND the staff stack is
        on (it uses the shared session)."""
        return self.analytics_enabled and self.assignments_active

    @property
    def store_enabled(self) -> bool:
        """Durable submission store is active only when a database is configured."""
        return bool(self.database_url)

    @property
    def setup_active(self) -> bool:
        """The System Settings page: enabled, on the staff stack, with a database
        to hold the overrides. Without all three there is nothing to serve."""
        return self.setup_enabled and self.assignments_active and bool(self.database_url)

    @property
    def overrides_active(self) -> bool:
        """Whether the DB override layer is consulted at all (break-glass off =>
        pure environment configuration, whatever is in the table)."""
        return self.settings_overrides and bool(self.database_url)

    @property
    def central_only_active(self) -> bool:
        """This deployment is the central system alone, with no CRM (phase 6):
        ``CENTRAL_ONLY`` on, ``CENTRAL_SERVICES`` on and the CRM in dry run.
        Everything a chapter serves is then off (``core.central_only``)."""
        return bool(self.central_only and self.central_services and self.espo_dry_run)

    @property
    def environment(self) -> str:
        """Canonical deploy label for the form badge.

        Honors an explicit ``env_label`` override; otherwise derives from the
        CRM target: a dry-run app is ``"dev"``, a ``crm-test`` base URL is
        ``"test"``, and any other live CRM is ``"production"``. This resolves
        correctly for all three App Platform apps without per-deploy config.
        """
        if self.env_label:
            return self.env_label
        if self.central_only_active:
            # The central system runs in dry run (it has no CRM), which would
            # otherwise name it Dev (phase 6, OPEN-ITEMS #116 item 1).
            return "central"
        if self.espo_dry_run:
            return "dev"
        if "crm-test" in self.espo_base_url.lower():
            return "test"
        return "production"


@lru_cache
def _env_settings() -> Settings:
    """The environment baseline — .env + process environment, no overrides."""
    return Settings()


# --- the runtime override layer (prds/system-settings-plan.md §3) -----------
#
# `get_settings()` stays the single accessor the whole codebase already calls;
# it just returns the env baseline with any admin overrides merged on top.
# Refreshing is out of band (a periodic task in each process calls
# `apply_overrides`), so reads stay synchronous and free.
#
# Ruling 6 — degrade to the OVERLAY, never to the code default: if merging the
# overrides fails for any reason, this returns the env baseline unchanged and
# logs. A database incident must not silently reconfigure the application.

_overrides: dict[str, object] = {}
_overrides_version = 0
_pristine: Optional[dict[str, object]] = None


def _baseline() -> dict[str, object]:
    """The environment's own values, captured before any override touched them.

    Taken once, from the singleton's initial state — everything after that is
    computed against this, so clearing an override restores the deployment value
    rather than the code default.
    """
    global _pristine
    if _pristine is None:
        _pristine = _env_settings().model_dump()
    return _pristine


def apply_overrides(values: dict[str, object]) -> None:
    """Install the current override set (called by the periodic refresher).

    Mutates the **one** ``Settings`` instance in place rather than replacing it.
    That matters: ``create_app`` captures a settings object at boot and its
    request handlers close over it, as do the intake handlers. Returning a new
    object from ``get_settings()`` would leave every one of those references
    frozen at boot — which is exactly the bug that made an override save
    correctly and change nothing (2026-08-09).
    """
    global _overrides, _overrides_version
    if values == _overrides:
        return
    baseline = _baseline()
    try:
        validated = Settings(**{**baseline, **values})
    except Exception as exc:  # noqa: BLE001 — a bad override changes nothing
        logging.getLogger("cbm_intake.config").warning(
            "settings overrides rejected, configuration unchanged: %s", exc
        )
        return
    live = _env_settings()
    for name in Settings.model_fields:
        new_value = getattr(validated, name)
        if getattr(live, name) != new_value:
            setattr(live, name, new_value)
    _overrides = dict(values)
    _overrides_version += 1


def env_values() -> dict[str, object]:
    """The DEPLOYMENT's own values — what each setting would be with no override.

    Since ``apply_overrides`` mutates the live instance in place, the live object
    can no longer answer "what does the overlay say?". This can, and it is what
    the page shows beside an overridden value so the overlay never silently lies
    about what the app is doing (ruling 2).
    """
    return dict(_baseline())


def env_value(key: str) -> object:
    return _baseline().get(key)


def override_values() -> dict[str, object]:
    """The overrides currently in effect in THIS process."""
    return dict(_overrides)


def overrides_version() -> int:
    """Bumped on every change — surfaced on /healthz so you can see a process
    pick a change up (the worker is a separate container from web)."""
    return _overrides_version


def get_settings() -> Settings:
    """The live configuration. Always the SAME object, so a reference captured
    at boot keeps reflecting later overrides."""
    return _env_settings()


def _clear_settings_cache() -> None:
    """Reset both layers. Exposed as ``get_settings.cache_clear`` so the many
    tests that call it keep working unchanged."""
    global _overrides, _overrides_version, _pristine
    _env_settings.cache_clear()
    _pristine = None
    _overrides = {}
    _overrides_version = 0


get_settings.cache_clear = _clear_settings_cache  # type: ignore[attr-defined]
