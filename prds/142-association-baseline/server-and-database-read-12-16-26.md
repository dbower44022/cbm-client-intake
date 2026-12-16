# 142 — the Association's CRM server reset state and the applications' database census

Last Updated: 12-16-26 02:34 · Revision 1.0 — change log at the end.

Read-only helper report under ruling AB1. Nothing was changed on a live system except the side effects named in section 0. Every fact is marked "read" (with how) or "inferred".

## 0. What this read left behind

- read (script source, function log): every command of reset_crm_sandbox.py, including status, deleted and the reset dry run, appends its output lines to /var/log/cbm-sandbox-reset.log. My three runs added 18 lines there (07:29:40 to 07:30:24 UTC, 12-16-26). The log's previous last line was 2026-12-08T02:46:50.
- read (script source): status, deleted and reset without --apply execute only SELECT statements and file reads; reset returns before "docker stop" when --apply is absent. No table, file or container is touched.
- An extra select-only script (crm_columns.py in this folder) ran through the installed script's own sql() helper with python3 -B; the database password stayed in the process, was never printed, and no __pycache__ was written (checked).
- In the web container a 2 KB script was written to /tmp, run and removed. It opened a read-only transaction and ran only SELECT.
- Not run: doctl apps update, create-deployment, spec get. No credential file was read. No environment value was printed.

## 1. The CRM server (104.131.180.52)

a. Baseline (read: status, ls, manifest.json)
- Captured 2026-12-08 02:46:17 UTC. NOT the 12-06-26 15:51 UTC capture SANDBOX-RESET.md revision 1.7 names: the log shows two further captures on 12-08-26 (02:41:53 and 02:46:17), the second after a purge-deleted --apply that removed 2 c_event rows. SANDBOX-RESET.md is out of date on this.
- Files in /var/lib/cbm-sandbox/golden: records.sql.gz 111,574 bytes (125 tables); upload.tar.gz 2,673,886 bytes; config-reference.sql.gz 13,169 bytes (47 tables, never restored); manifest.json 4,812 bytes.
- Manifest: 125 record tables, 47 config tables excluded, 22 runtime tables excluded, site https://crm.businessmentorsassociation.org.
- Live now: 196 tables = 127 record, 47 config (kept), 22 runtime (truncated).

b. Reset dry run (read: its output)
- "2 table(s) newer than the baseline will be truncated: c_assignment_decline, c_contact_detail". No stale tables. Exit 0.
- A restore would: restore 125 tables from the dump; truncate the 2 newer tables and the 22 runtime tables; leave 47 config tables untouched.
- read (select count): c_contact_detail holds 149 rows, c_assignment_decline 0. A restore today empties all 149 contact detail rows.

c. Soft-deleted rows (read: deleted) — 29 across 186 tables: entity_user 7, note_user 6, c_intake_submission 4, email_template 4, c_mentor_profile 2, contact 1, c_partner_profile_mentor_profile 1, c_prospect 1, entity_phone_number 1, team_user 1, user 1. Note: email_template is a KEEP table, but purge-deleted removes soft-deleted rows from every table with a deleted column, KEEP tables included (read from code).

d. Cron, hold, log (read: crontab -l, ls, tail)
- root's crontab has one line: 01:00 daily, command.sh cert-renew. No reset entry. /etc/cron.d holds only e2scrub_all and sysstat.
- /var/www/espocrm/.sandbox-hold does not exist.
- Log: 157 lines before my run; last 30 lines are the 12-08-26 02:41 to 02:46 baseline captures. No "reset:" line in the last 30, so no restore since at least 12-08-26 02:41 (the full log was not read further back).

e. Installed script vs worktree (read: sha256sum both) — identical, 11ea44e62a30…f29b91, 22,932 bytes, installed 11-12-26 16:01 UTC.

f. Clock, disk, version (read: date, timedatectl, df, docker ps)
- Etc/UTC, clock synchronised. 07:29 UTC = 02:29 Eastern at the time of the read. A cron hour on this server is a UTC hour.
- Disk: 77 GB, 9.1 GB used, 68 GB free (12%).
- EspoCRM image 10.1.5-fpm (three containers, up 9 days), nginx 1.31.9, mariadb:latest (up 13 days — an unpinned tag).

g. Which class each table is in (read: KEEP_TABLES in the script and the manifest)
- user: RESTORED (record table). API users and administrators are rows of user, so they are restored too; an API key changed after the capture reverts.
- role: KEPT. role_team: KEPT. role_user: RESTORED.
- team: KEPT. team_user: RESTORED. entity_team: RESTORED.
- email_template (and its categories): KEPT.
- preferences: RESTORED (0 rows live now). user_data: RESTORED.
- portal, portal_role: KEPT. portal_user, portal_role_user, portal_portal_role: RESTORED.
- attachment: RESTORED, and the upload folder is overwritten from upload.tar.gz. read (code, _restore_uploads): tar extracts over the live folder and deletes nothing, so files uploaded after the capture stay on disk with no attachment row.
- read (select counts): users live 24 (admin 3, api 2, regular 17, system 1, deleted excluded from the by-type figure); 3 regular users were created after the capture and a restore would remove them.
- c_contact_detail: NOT in the dump (read: grep of CREATE TABLE in the dump; manifest). It is one of the two "newer" tables: truncated, not restored.
- c_session: in the dump, without 7 columns that exist live (read: live information_schema against the dump's CREATE TABLE): calendar_organizer_id, invitation_status, invitation_sent_at, invitation_sent_by, invitation_note, invitation_message, meeting_transcribed.
- Other tables with columns newer than the dump: c_ambassador_activity (social_platforms, social_platform_other, zip_code), c_client_profile (go_to_market_date), c_mentor_profile (client_preferences). No column was removed since the capture.
- read (select count where not null): all 14 newer columns hold zero non-null values today, so a restore today loses nothing in them.
- What a restore does to a newer column — READ FROM CODE, NOT TESTED: the dump is made with mariadb-dump --add-drop-table, so the import drops each dumped table and recreates it with the baseline's columns; the newer column and every value in it are gone. The script then runs "php command.php rebuild", which (inferred from SANDBOX-RESET.md and EspoCRM's documented behaviour, not tested here) adds the column back, empty, from the live metadata files. Net: the column survives, its values do not. The metadata files themselves are untouched (CSession.json last changed 12-16-26 06:04 UTC; 14 entityDefs files changed since the capture).
- Records created after the capture that a restore would remove (read: select count where created_at > capture): user 3, contact 5, account 2, c_mentor_profile 1, c_engagement 2, c_client_profile 2, c_prospect 2, c_event 1, c_event_registration 2, c_intake_submission 13, c_action_log 139 of 204, note 288 of 912. c_session, partner and funder profiles, conversations, attachments: 0 new.

## 2. The applications' own database (bma-intake, web container)

read (console census, one attempt, worked first time). Deployment ACTIVE on commit fcfec2b, /healthz version 0.495.0. Alembic version 0070_feedback_seen, which is the newest migration in the worktree. 74 tables: 35 RESET, 38 KEEP, 1 unclassified (alembic_version, 1 row). Every table on both lists exists live.

Total rows a reset would clear: 620 across 35 tables.

### RESET tables (rows; date range)
    integration_test_run             187  started_at=2026-11-15 21:59..2026-12-15 11:00 ; finished_at=2026-11-15 21:59..2026-12-15 11:00
    analytics_cache                  151  computed_at=2026-12-04 06:33..2026-12-16 07:15 ; expires_at=2026-12-04 07:33..2026-12-16 08:15
    submission                        53  next_attempt_at=-..- ; received_at=2026-11-10 04:38..2026-12-13 22:58 ; processed_at=2026-11-10 04:49..2026-12-13 22:58 ; updated_at=2026-11-10 04:38..2026-12-13 22:58 ; locked_until=2026-11-10 05:04..2026-12-13 23:13
    submission_activity               40  created_at=2026-11-10 04:49..2026-12-13 22:58
    audience_list_member              30  added_at=2026-12-16 07:25..2026-12-16 07:25
    survey_answer                     22  updated_at=2026-11-17 04:16..2026-11-30 19:21 ; submitted_at=2026-11-17 04:16..2026-11-30 19:21 ; crm_started_at=2026-11-17 04:14..2026-11-21 17:38 ; delivered_at=2026-11-17 04:16..2026-11-30 19:21 ; next_attempt_at=-..-
    survey_link                       19  consent_at=2026-11-17 04:13..2026-12-07 01:04 ; created_at=2026-11-17 04:11..2026-12-14 06:51 ; expires_at=2026-12-17 04:11..2027-01-13 06:51 ; replaced_at=-..-
    ambassador_report                 15  next_attempt_at=2026-11-21 16:18..2026-11-27 16:39 ; lease_until=-..- ; created_at=2026-11-21 16:18..2026-11-27 16:39 ; updated_at=2026-11-21 16:18..2026-11-27 16:39
    submission_presence               15  viewed_at=2026-11-10 04:50..2026-12-14 00:52
    login_integrity_fault             14  first_seen=2026-12-14 11:08..2026-12-15 11:07 ; last_seen=2026-12-14 11:08..2026-12-15 12:00 ; closed_at=2026-12-15 12:00..2026-12-15 12:00 ; ack_at=-..- ; notified_at=-..-
    feedback_send                     12  created_at=2026-11-21 05:16..2026-12-14 06:51 ; updated_at=2026-11-21 05:16..2026-12-14 06:51
    integration_wizard                11  updated_at=2026-11-16 18:28..2026-12-05 04:22
    campaign_link                      7  created_at=2026-11-12 06:24..2026-12-05 05:29 ; retired_at=-..-
    app_job                            6  started_at=2026-11-12 06:24..2026-12-15 06:54 ; finished_at=2026-11-12 06:24..2026-12-15 06:54
    audience_list                      5  last_run_at=2026-12-16 07:25..2026-12-16 07:25 ; created_at=2026-11-10 04:38..2026-11-10 04:38 ; updated_at=2026-11-10 04:38..2026-11-10 04:38 ; retired_at=-..- ; cc_last_sync_at=-..-
    audience_list_version              5  saved_at=2026-11-10 04:38..2026-11-10 04:38
    feedback_alert                     5  created_at=2026-11-21 05:37..2026-11-30 19:21 ; updated_at=2026-11-21 07:29..2026-11-30 19:21
    app_document                       4  uploaded_at=2026-11-10 04:59..2026-12-05 05:18 ; modified_time=2026-11-10 04:59..2026-12-05 05:18
    campaign_link_visit                3  visited_at=2026-12-05 05:29..2026-12-05 05:32
    integration_agent_call             3  created_at=2026-11-16 18:35..2026-12-02 16:29
    conversation_seen                  2  last_seen_at=2026-11-20 17:06..2026-12-05 05:19
    mentor_match                       2  run_at=2026-11-20 05:30..2026-11-21 17:44
    password_link                      2  created_at=2026-12-08 03:46..2026-12-13 03:56 ; expires_at=2026-12-08 05:46..2026-12-13 05:56 ; closed_at=2026-12-08 03:47..2026-12-13 03:57
    prospect_import_batch              2  created_at=2026-12-05 05:29..2026-12-05 05:29 ; applied_at=2026-12-05 05:29..2026-12-05 05:29 ; undone_at=-..- ; plan_claimed_at=-..- ; write_lease_at=-..-
    comm_attachment                    1  updated_at=2026-12-05 05:18..2026-12-05 05:18
    conversation_thread                1  created_at=2026-12-05 05:13..2026-12-05 05:13
    import_template                    1  created_at=2026-11-12 06:24..2026-11-12 06:24 ; updated_at=2026-11-12 06:24..2026-11-12 06:24
    prospect_import_row                1  created_at=2026-12-05 05:29..2026-12-05 05:29
    submission_comment                 1  created_at=2026-11-16 20:42..2026-11-16 20:42
    campaign_audience                  0  set_at=-..- ; built_at=-..-
    conversation_override              0  created_at=-..-
    feedback_seen                      0  at=-..-
    integration_event                  0  created_at=-..-
    lead_level_manual                  0  set_at=-..-
    record_comment                     0  created_at=-..-

### KEEP tables (rows; date range)
    server_reading                 10016  taken_at=2026-12-09 07:20..2026-12-16 07:31
    server_reading_hourly            328  hour=2026-12-02 18:00..2026-12-16 06:00
    app_setting_history              207  created_at=2026-11-10 04:45..2026-12-15 17:11
    training_progress                171  done_at=2026-11-21 17:31..2026-12-13 23:03
    app_setting                      129  review_at=-..- ; updated_at=2026-11-10 04:45..2026-12-15 17:11 ; revert_at=-..-
    user_preference                   38  updated_at=2026-11-30 13:00..2026-12-16 07:13
    email_sync_state                  28  last_synced_at=2026-12-06 05:33..2026-12-16 07:30
    central_report_event              15  at=2026-12-13 06:41..2026-12-13 16:39
    server_action                     13  asked_at=2026-12-02 21:31..2026-12-07 04:53 ; finished_at=2026-12-02 21:33..2026-12-07 04:58 ; step_at=2026-12-02 21:33..2026-12-07 04:58
    analytics_metric                  11  created_at=2026-12-04 06:40..2026-12-09 21:21 ; updated_at=2026-12-04 06:40..2026-12-09 21:21
    analytics_agent_spend             10  asked_at=2026-12-09 09:39..2026-12-09 21:21
    central_report                    10  filed_at=2026-12-13 05:11..2026-12-14 19:25 ; received_at=2026-12-13 05:11..2026-12-14 19:25 ; info_asked_at=-..- ; info_seen_at=-..- ; triaged_at=2026-12-13 06:41..2026-12-13 16:32
    central_report_screenshot         10  
    reporting_report                  10  created_at=2026-12-13 05:11..2026-12-14 19:25 ; next_attempt_at=2026-12-13 05:13..2026-12-14 19:27 ; delivered_at=2026-12-13 05:11..2026-12-14 19:25 ; alerted_at=-..-
    training_completion                7  completed_at=2026-11-21 20:57..2026-12-09 17:57 ; restarted_at=2026-12-08 17:25..2026-12-08 17:25
    training_help                      7  asked_at=2026-12-02 06:36..2026-12-06 15:47
    central_handoff                    6  created_at=2026-12-14 04:55..2026-12-15 03:16 ; expires_at=2026-12-14 04:56..2026-12-15 03:17 ; used_at=2026-12-14 04:55..2026-12-15 03:16
    central_person                     5  first_seen_at=2026-12-13 03:58..2026-12-14 22:12 ; last_seen_at=2026-12-13 06:54..2026-12-15 03:16 ; roles_changed_at=2026-12-13 04:12..2026-12-13 16:48
    server_cloud                       4  read_at=2026-12-16 07:27..2026-12-16 07:27
    training_dismissal                 4  dismissed_at=2026-11-22 02:52..2026-12-15 17:56
    analytics_agent_draft              3  created_at=2026-12-09 09:39..2026-12-09 21:21 ; updated_at=2026-12-09 09:41..2026-12-09 21:21
    analytics_page                     3  created_at=2026-12-04 06:37..2026-12-09 09:26 ; updated_at=2026-12-04 06:37..2026-12-09 21:21
    analytics_baseline                 2  updated_at=2026-12-09 09:16..2026-12-09 09:16
    reporting_dismissal                2  at=2026-12-13 16:40..2026-12-13 16:40
    server                             2  created_at=2026-12-02 18:07..2026-12-07 03:54 ; enroll_expires_at=-..- ; enrolled_at=2026-12-02 18:09..2026-12-07 03:54 ; removed_at=-..- ; last_report_at=2026-12-07 05:03..2026-12-16 07:31
    analytics_metric_goal              1  updated_at=2026-12-09 09:16..2026-12-09 09:16
    app_config                         1  updated_at=2026-12-16 03:06..2026-12-16 03:06
    central_chapter                    1  created_at=2026-12-13 02:01..2026-12-13 02:01 ; updated_at=2026-12-13 02:11..2026-12-13 02:11 ; enroll_expires_at=-..- ; enroll_issued_at=2026-12-13 02:09..2026-12-13 02:09 ; enrolled_at=2026-12-13 02:11..2026-12-13 02:11
    central_link                       1  enrolled_at=2026-12-13 02:11..2026-12-13 02:11 ; heard_at=2026-12-16 07:31..2026-12-16 07:31 ; attempt_at=2026-12-16 07:31..2026-12-16 07:31
    central_report_follower            1  followed_at=2026-12-13 16:36..2026-12-13 16:36 ; supported_at=2026-12-13 16:41..2026-12-13 16:41
    mailing_connection                 1  expires_at=2026-12-17 07:04..2026-12-17 07:04 ; connected_at=2026-12-05 04:20..2026-12-05 04:20 ; last_refresh_at=2026-12-16 07:04..2026-12-16 07:04 ; pull_cursor=2026-12-16 07:15..2026-12-16 07:15 ; last_push_at=2026-12-16 07:15..2026-12-16 07:15
    training_onboarding_write          1  written_at=2026-12-02 06:00..2026-12-02 06:00
    website_image                      1  updated_at=2026-11-10 14:37..2026-11-10 14:37
    worker_heartbeat                   1  beat_at=2026-12-16 07:32..2026-12-16 07:32
    central_admin_code                 0  created_at=-..- ; expires_at=-..- ; used_at=-..-
    central_history                    0  at=-..-
    enrichment_run                     0  started_at=-..- ; finished_at=-..-
    enrichment_run_item                0  finished_at=-..-

### app_setting — 129 keys (names only; no value was read)
    activity_page ambassador_program analytics_agent analytics_agent_full_teams analytics_fiscal_year_start_month 
    analytics_upgrade anthropic_api_key anthropic_in_use app_password_mail business_evaluation calls_panel 
    campaign_lists campaign_list_screens campaign_lists_only campaign_list_sync campaigns_calls campaigns_email 
    campaigns_enabled campaign_send_report campaigns_landing_public cbm_email_lock central_reporting 
    central_services central_services_url chapter_news comms_ai_summary comms_digest constant_contact_in_use 
    contact_all_addresses contact_details do_api_token docs_site_url do_snapshot_token email_template_editor 
    enrichment_ai enrichment_free_pass enrichment_web_checks espo_base_url espo_provision_username 
    evaluation_analysis_seconds evaluation_analyze_unassigned event_cancel event_presenters event_promote 
    events_confirmations events_default_method_members events_default_method_public events_enabled 
    events_other_platform events_reminders feedback_on_close feedback_on_evaluation feedback_on_event 
    feedback_on_sessions feedback_surveys feedback_sweep_seconds filter_forms form_framing google_create_mailbox 
    google_workspace_in_use grants_enabled home_no_contact_days home_overdue_sessions home_v2 import_templates 
    intake_survey integrations_tab integrity_crm_use_report integrity_signin_alert lead_ladder lead_prefill 
    login_integrity_check login_repair_guards mailing_client_id mailing_client_secret mailing_sync 
    manager_own_access member_add member_settings mentor_match mentor_preview_shared news_digest newsletter_form 
    organization_website_url portal_calendar record_history_tab report_detail sandbox_address_domain server_admin 
    settings_areas signin_guard training_center training_courses training_help training_signins 
    training_system_api_key training_system_crm_url training_system_url ui_courses ui_grids ui_header ui_help 
    ui_look ui_pilot ui_popups ui_sessions user_admin user_contact_copy user_contact_link volunteer_profile_hold 
    website_api website_cache_seconds website_origins website_page_events website_page_mentors 
    website_page_recordings zoom_account_id zoom_client_id zoom_client_secret zoom_event_host_email zoom_events 
    zoom_host_email zoom_in_use zoom_meetings_account_id zoom_meetings_capacity zoom_meetings_client_id 
    zoom_meetings_client_secret zoom_meetings_events zoom_meetings_in_use

Notable key names: espo_base_url is overridden in app_setting (the guard reads the merged setting; value not read). sandbox_address_domain is set. sandbox_nightly_reset is not among the overrides.

### Which RESET rows look like real work (by volume and dates only; contents not read)
- submission 53 (11-10-26 to 12-13-26), submission_activity 40, submission_presence 15, submission_comment 1: the Submission Admin queue over five weeks. 13 CRM receipts were made after the 12-08-26 capture, so about a quarter is recent testing. Inferred: test submissions, since the Association's forms are the test gate; a reset removes the queue's whole history.
- survey_link 19 and survey_answer 22 (11-17-26 to 12-14-26), feedback_send 12, feedback_alert 5, mentor_match 2: Business Evaluation and feedback survey trials. Links expire 12-17-26 to 01-13-27, so some are still open.
- ambassador_report 15 (11-21-26 to 11-27-26): one week of trials.
- integration_test_run 187 (11-15-26 to 12-15-26): nightly integration test history, machine-made. integration_wizard 11 and integration_agent_call 3 (11-16-26 to 12-05-26): setup wizard progress — inferred to be real setup work on a real chapter's integrations, the one RESET table whose loss would cost a person something to redo.
- audience_list 5, audience_list_version 5 (all created 11-10-26 04:38, the first boot: the ready-made lists) and audience_list_member 30 (rebuilt 12-16-26 07:25): machine-made; run_after_reset recreates the ready-made lists.
- campaign_link 7 (6 fixed demo links expected plus 1 from 12-05-26), import_template 1 (11-12-26, the demo template): put back by run_after_reset.
- analytics_cache 151, app_job 6, login_integrity_fault 14: derived or bookkeeping; rebuild themselves.
- app_document 4, comm_attachment 1, conversation_thread 1, conversation_seen 2, password_link 2 (both closed and expired), prospect_import_batch 2 and row 1, campaign_link_visit 3: small test litter.
- Empty: campaign_audience, conversation_override, feedback_seen, integration_event, lead_level_manual, record_comment.

## 3. From the code (worktree at 543948b3) — who decides "this is the sandbox" by the string crm-test

All read from source.
1. core/sandbox_reset.py:49 and :207-219, guard — requires sandbox_nightly_reset on AND "crm-test" in espo_base_url. At the Association the address is crm.businessmentorsassociation.org, so the guard raises SandboxResetRefused. reset_app_tables calls guard first (line 229), so even a dry run refuses there.
2. worker.py:480-496 — at start, with the switch on, calls guard; on refusal logs "training-sandbox reset NOT armed: …" and sandbox_on stays False. At the Association today: setting the switch does nothing but that warning. worker.py:1043-1056 is the nightly call (reset_app_tables apply=True, then run_after_reset).
3. campaigns/sandbox_demo.py:229-245, _parts — allows crm-test OR a non-empty sandbox address domain. The Association sets sandbox_address_domain, so the demo links job already runs there (from System Settings). It would also run after a reset there.
4. integrity/run.py:29-45 and integrity/web_loop.py:25-31, is_sandbox — moves a login integrity check or CRM-use report that would land in 04:00–06:00 UTC to 06:00 UTC, on crm-test only. At the Association nothing moves it: if a reset were armed there, a check landing between the CRM restore and the application-database reset would read disagreeing data and could raise faults or alerts.
5. core/config.py:1721-1739, environment — "test" only for crm-test; the Association reads "production". Used only for wording: /healthz, the footer, alert subjects and bodies (core/monitoring.py, integrity/signin.py, integrity/digest.py, core/receipts.py:723, integrations/nightly.py:90, setup snapshots). No behaviour branches on it. Alerts from the Association say "production".
6. scripts/sandbox/reset_crm_sandbox.py:72-75 — the server script accepts crm-test by substring and the Association by exact host name. Already allows the Association.
7. scripts/sandbox/targets.py:60-68 — the seeders accept exactly crm-test and the Association.
8. core/settings_registry.py:158 and :1630 — sandbox_nightly_reset is on a restricted list and is described as "checked before it is stored"; setup/jobs.py:300 words the demo links job as "Refused on any CRM but crm-test, unless …". I did not find the check itself in setup/verify.py by grep; not traced further.
Other hits for crm-test in application code are comments.

So arming the application half at the Association needs a code change to guard (1), and the quiet window (4) needs the same widening or the two halves' hours must avoid the integrity check's hour.

What the worker does right after a reset (campaigns/sandbox_demo.py:257-289, run_after_reset; best-effort, never raises): recreates the fixed demo campaign links for demo campaigns the CRM holds (skips and logs the rest); sets the demo lead codes on CRM records (a CRM write); recreates the ready-made audience lists; recreates the one demo import template.

## 4. Ids that would dangle

Read from the table definitions; which rows actually dangle is inferred, since no row was read.

A CRM restore keeps the id of every record that existed at the capture. Only records made after the capture disappear (section 1g counts them), plus all 149 c_contact_detail rows.

RESET tables holding CRM ids (cleared by an armed application half, so they cannot dangle; they dangle only if the CRM is restored and the application database is not, which is today's on-demand arrangement):
- submission (progress and crm_receipt_id: the records each delivery created; acted_by, closed_by), submission_activity, submission_comment, submission_presence (people).
- app_document (entity_type, record_id, client_record_id, drive ids — the Drive files themselves are never removed by either half), comm_attachment (record_id, document_id).
- conversation_thread, conversation_seen, conversation_override (conversation_id, parent_id).
- record_comment (parent_id), survey_link and survey_answer (record_id, crm_record_id), feedback_send (record_id, contact_id), feedback_alert and feedback_seen (response_id), mentor_match (engagement_id), ambassador_report (user_id, mentor_profile_id, activity_id), password_link (user_id), lead_level_manual (lead_id), prospect_import_row (prospect_id), campaign_link and campaign_audience (campaign_id), import_template (referrer_partner_id), login_integrity_fault (login, mentors).

KEEP tables holding CRM user ids (never cleared; would point at a user the restore removed — today at most the 3 users made after the capture):
- user_preference (user_id, 38 rows), training_progress (171), training_completion (7), training_dismissal (4), training_onboarding_write (user_id and mentor_profile_id, 1), reporting_report (user_id, 10), reporting_dismissal (2), analytics_agent_spend and analytics_agent_draft (user_id), central_person, central_handoff, central_report, central_report_event, central_report_follower (user ids of this chapter's people, held as central data), enrichment_run_item (target_id, 0 rows).
- Names only, not ids: app_setting.updated_by and scope_users, app_setting_history.actor, analytics_metric / page / baseline / goal (created_by, updated_by), website_image.updated_by, server.created_by, server_action.asked_by, mailing_connection.connected_by.
- email_sync_state is keyed by mailbox address, not a CRM id (28 rows). Its cursors are kept on purpose; after a restore the sync carries on and does not re-read old mail into the emptied CRM conversation tables. Inferred: mail synced after the capture is not re-created in the CRM after a restore.
- Inferred risk, not tested: a user removed by a restore and later remade gets a new id, so that person's training progress, preferences and reports are orphaned, not lost; nothing in the code read here re-links them.

## 5. Not read, and why

- Row contents of any table: out of scope by the brief.
- The full reset log before its last 30 lines.
- Whether EspoCRM's rebuild re-adds a dropped column on this server: not tested (a test would change the system).
- The live value of any setting, including sandbox_nightly_reset in the worker's environment and the espo_base_url override: reading a value or the app spec was forbidden. The worker's start-up log line ("NOT armed" or "enabled") would answer it without a value; not read.
- The worker container: the census ran in web only; both use the same database.

## Files in this folder

/tmp/claude-1000/s/651888269667/scratchpad/142/part1-pre.txt, part1-run.txt, part1-columns.txt (raw server output), census.out and census-classified.txt (raw census), census.py and crm_columns.py (the two select-only scripts), census.raw (console stream).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-16-26 02:34 | Claude (Claude Code, helper) | First version. |
