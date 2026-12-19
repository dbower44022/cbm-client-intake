/*
 * Member form value lists (#130, ruling MR3). Contact preference and "how did
 * you hear" are CRM-backed lists, kept in step with the CRM by:
 *   uv run python scripts/sync_form_options.py --write
 * "How would you like to help?" is the form's own list: the answer is stored
 * as words, the first line of the profile's "Tell us about yourself" text
 * (ruling MR9), so it needs no CRM list.
 */
window.MEMBER_OPTIONS = {
  phoneType: ["Mobile", "Home", "Work"],
  // >>> crm-enum key=contactPreference field=Contact.cPreferredContactMethod — generated; do not hand-edit between the markers.
  contactPreference: [
    "Email",
    "Phone",
    "Text",
  ],
  // <<< crm-enum

  // Synced to the profile field the orchestrator writes
  // (CMentorProfile.howDidYouHearAboutCBM), as on the volunteer form.
  // >>> crm-enum key=howDidYouHear field=CMentorProfile.howDidYouHearAboutCBM — generated; do not hand-edit between the markers.
  howDidYouHear: [
    "CBM Email",
    "Partner Referral",
    "Personal Referral",
    "News or Media",
    "Social Media",
    "Online Search",
    "CBM Client or Volunteer",
    "Workshop or Event",
    "Other",
  ],
  // <<< crm-enum

  // Ruling MR3. Public pages say Sponsor where the staff tools say Funder (UI-27).
  helpWith: [
    "Office and administration",
    "Partner or sponsor relations",
    "Ambassador",
    "Other",
  ],
};
