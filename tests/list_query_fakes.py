"""A CRM's description of its records, for the tests of marketing lists read
from the CRM's database (#141, task 2): ``campaigns/list_fields.py`` and
``campaigns/audience_sql.py``.

The shapes are the ones a freshly installed EspoCRM 10.1.5 answered on
12-16-26 (the report of task 2): a built-in record's custom field carries a
``c`` before its name, a custom record's name a ``C``; a link to many records
through a joining table is ``hasMany`` on both sides.
"""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

OPTIONS = ["Alpha", "Beta", "It's \"quoted\"", "Café/Bar"]

DEFS: dict[str, dict[str, Any]] = {
    "CProspect": {
        "fields": {
            "name": {"type": "varchar"},
            "leadStatus": {"type": "enum", "options": ["", "Unqualified", "Qualified", "Disqualified"]},
            "industry": {"type": "varchar"},
            "notes": {"type": "text"},
            "body": {"type": "wysiwyg"},
            "score": {"type": "int"},
            "fit": {"type": "float"},
            "amount": {"type": "currency"},
            "amountCurrency": {"type": "enum", "options": ["USD"]},
            "amountConverted": {"type": "currencyConverted", "notStorable": True},
            "isHot": {"type": "bool"},
            "seenOn": {"type": "date"},
            "qualifiedAt": {"type": "datetime"},
            "meetAt": {"type": "datetimeOptional"},
            "tags": {"type": "multiEnum", "options": OPTIONS},
            "checks": {"type": "checklist", "options": OPTIONS},
            "things": {"type": "array"},
            "website": {"type": "url"},
            "email": {"type": "email", "notStorable": True},       # a custom one says so, and is still stored
            "emailIsOptedOut": {"type": "bool", "notStorable": True},
            "emailIsInvalid": {"type": "bool", "notStorable": True},
            "phone": {"type": "phone", "notStorable": True},
            "phoneIsOptedOut": {"type": "bool", "notStorable": True},
            "refNumber": {"type": "number"},
            "serial": {"type": "autoincrement"},
            "mailingAddress": {"type": "address"},
            "mailingAddressCity": {"type": "varchar"},
            "sameAsStatus": {"type": "enum", "optionsReference": "CProspect.leadStatus"},
            "promotedContact": {"type": "link"},
            "cBMOwner": {"type": "link"},
            "createdAt": {"type": "datetime"},
            # never offered, each for its own reason
            "privateNote": {"type": "text"},                       # named in the setting, in the tests that set it
            "computed": {"type": "varchar", "notStorable": True},  # not stored
            "helper": {"type": "varchar", "utility": True},        # not stored
            "switchedOff": {"type": "varchar", "disabled": True},  # not stored
            "externalId": {"type": "varchar"},                     # an internal identifier
            "resetToken": {"type": "varchar"},                     # not granted to the database user
            "passwordHint": {"type": "varchar"},                   # not granted
            "picture": {"type": "image"},                          # no comparison for its type
            "teams": {"type": "linkMultiple"},                     # no comparison for its type
            "parent": {"type": "linkParent"},                      # no comparison for its type
            "bad name": {"type": "varchar"},                       # a name never written
            "x`; DROP TABLE contact; --": {"type": "varchar"},     # a name never written
        },
        "links": {
            "promotedContact": {"type": "belongsTo", "entity": "Contact", "foreign": "cProspects"},
            "cBMOwner": {"type": "belongsTo", "entity": "User"},
            "events": {"type": "hasMany", "entity": "CEvent", "foreign": "prospects", "relationName": "cProspectCEvent"},
            "touches": {"type": "hasMany", "entity": "CTouch", "foreign": "prospect"},
            "cTouchesChildren": {"type": "hasChildren", "entity": "CTouch", "foreign": "parent"},
            "relatedProspects": {"type": "hasMany", "entity": "CProspect", "foreign": "relatedTo",
                                 "relationName": "cProspectCProspect"},
            "relatedTo": {"type": "hasMany", "entity": "CProspect", "foreign": "relatedProspects",
                          "relationName": "cProspectCProspect"},
            "teams": {"type": "hasMany", "entity": "Team", "relationName": "entityTeam"},
            # never followed
            "parent": {"type": "belongsToParent", "foreign": "cTouchesChildren"},
            "tokens": {"type": "hasMany", "entity": "AuthToken", "foreign": "prospect"},
            "preferences": {"type": "belongsTo", "entity": "Preferences"},
            "switchedOff": {"type": "belongsTo", "entity": "Contact", "disabled": True},
            "nowhere": {"type": "belongsTo", "entity": "Missing"},
            "x`; DROP": {"type": "belongsTo", "entity": "Contact"},
        },
    },
    "Contact": {
        "fields": {
            "name": {"type": "personName"},
            "firstName": {"type": "varchar"},
            "lastName": {"type": "varchar"},
            "title": {"type": "varchar", "notStorable": True},
            "description": {"type": "text"},
            "emailAddress": {"type": "email"},
            "emailAddressIsOptedOut": {"type": "bool", "notStorable": True},
            "phoneNumber": {"type": "phone"},
            "cContactType": {"type": "multiEnum", "options": ["Client", "Mentor", "Prospect"]},
            "cFunnelStage": {"type": "enum", "options": ["", "Prospect", "Engaged"]},
            "cMarketingOptIn": {"type": "bool"},
            "account": {"type": "link"},
            "createdAt": {"type": "datetime"},
        },
        "links": {
            "account": {"type": "belongsTo", "entity": "Account"},
            "accounts": {"type": "hasMany", "entity": "Account", "foreign": "contacts"},
            "cProspects": {"type": "hasMany", "entity": "CProspect", "foreign": "promotedContact"},
            "cEngagements": {"type": "hasMany", "entity": "CEngagement", "foreign": "engagementContacts",
                             "relationName": "cEngagementContact"},
            "cMentorOf": {"type": "hasMany", "entity": "Contact", "foreign": "cMentoredBy",
                          "relationName": "cContactContact", "midKeys": ["leftId", "rightId"]},
            "cMentoredBy": {"type": "hasMany", "entity": "Contact", "foreign": "cMentorOf",
                            "relationName": "cContactContact", "midKeys": ["rightId", "leftId"]},
        },
    },
    "Account": {
        "fields": {
            "name": {"type": "varchar"},
            "cIndustrySector": {"type": "enum", "options": ["", "Retail", "Food"]},
            "billingAddressCity": {"type": "varchar"},
            "cClientProfile": {"type": "link"},
            "createdBy": {"type": "link"},
        },
        "links": {
            "cClientProfile": {"type": "belongsTo", "entity": "CClientProfile", "foreign": "linkedCompany"},
            "contacts": {"type": "hasMany", "entity": "Contact", "foreign": "accounts"},
            "createdBy": {"type": "belongsTo", "entity": "User"},
        },
    },
    "CEngagement": {
        "fields": {
            "name": {"type": "varchar"},
            "engagementStatus": {"type": "enum", "options": ["", "Active", "Closed"]},
            "closeDate": {"type": "date"},
            "engagementClient": {"type": "link"},
        },
        "links": {
            "engagementClient": {"type": "belongsTo", "entity": "CClientProfile", "foreign": "engagements"},
            "engagementContacts": {"type": "hasMany", "entity": "Contact", "foreign": "cEngagements",
                                   "relationName": "cEngagementContact"},
        },
    },
    "CClientProfile": {
        "fields": {"name": {"type": "varchar"},
                   "industrySector": {"type": "enum", "options": ["", "Retail", "Food"]},
                   "annualRevenueRange": {"type": "enum", "options": ["", "Under 100k", "Over 100k"]}},
        "links": {
            "linkedCompany": {"type": "hasOne", "entity": "Account", "foreign": "cClientProfile"},
            "engagements": {"type": "hasMany", "entity": "CEngagement", "foreign": "engagementClient"},
        },
    },
    "CPartnerProfile": {
        "fields": {"name": {"type": "varchar"},
                   "partnershipStatus": {"type": "enum", "options": ["", "Active", "Lapsed"]},
                   "partnerCompany": {"type": "link"}},
        "links": {"partnerCompany": {"type": "belongsTo", "entity": "Account", "foreign": "cCompanyPartnerProfile"}},
    },
    "CSponsorProfile": {
        "fields": {"name": {"type": "varchar"}, "totalContribution": {"type": "currency"},
                   "lastContribution": {"type": "date"}, "cBMSponsorManager": {"type": "link"}},
        "links": {"cBMSponsorManager": {"type": "belongsTo", "entity": "User"}},
    },
    "CEvent": {
        "fields": {"name": {"type": "varchar"}, "eventKind": {"type": "enum", "options": ["", "Webinar", "Workshop"]}},
        "links": {"prospects": {"type": "hasMany", "entity": "CProspect", "foreign": "events",
                                "relationName": "cProspectCEvent"}},
    },
    "CTouch": {
        "fields": {"name": {"type": "varchar"}, "kind": {"type": "enum", "options": ["", "Email", "Call"]},
                   "prospect": {"type": "link"}},
        "links": {"prospect": {"type": "belongsTo", "entity": "CProspect", "foreign": "touches"},
                  "parent": {"type": "belongsToParent", "foreign": "cTouchesChildren"}},
    },
    "User": {
        "fields": {"userName": {"type": "varchar"}, "password": {"type": "password"},
                   "apiKey": {"type": "varchar"}, "defaultTeam": {"type": "link"}},
        "links": {"defaultTeam": {"type": "belongsTo", "entity": "Team"}},
    },
    "Team": {"fields": {"name": {"type": "varchar"}}, "links": {}},
    # A table the database user is never granted.
    "AuthToken": {"fields": {"token": {"type": "varchar"}, "lastAccess": {"type": "datetime"}}, "links": {}},
    # Kept as one block of text, with no deleted mark.
    "Preferences": {"noDeletedAttribute": True, "modifierClassName": "…JsonData",
                    "fields": {"timeZone": {"type": "enum"}}, "links": {}},
}

WORDS: dict[str, Any] = {
    "Global": {"scopeNames": {"CProspect": "Lead", "Contact": "Contact", "Account": "Company",
                              "CEngagement": "Engagement", "CClientProfile": "Client Profile", "User": "User"}},
    "CProspect": {"fields": {"leadStatus": "Lead status", "cBMOwner": "Owner", "promotedContact": "Promoted contact",
                             "tags": "Tags", "email": "Email address", "emailIsOptedOut": "Email opted out"},
                  "links": {"promotedContact": "Promoted contact", "events": "Events", "touches": "Touches"}},
    "Contact": {"fields": {"cFunnelStage": "Funnel stage", "cContactType": "Contact type", "emailAddress": "Email",
                           "account": "Company"},
                "links": {"account": "Company", "cEngagements": "Engagements"}},
    "Account": {"fields": {"cIndustrySector": "Industry sector", "billingAddressCity": "City"},
                "links": {"createdBy": "Created by", "cClientProfile": "Client profile"}},
    "CEngagement": {"fields": {"engagementStatus": "Engagement status"},
                    "links": {"engagementClient": "Client profile", "engagementContacts": "Contacts"}},
    "CClientProfile": {"fields": {"industrySector": "Industry sector"}, "links": {"linkedCompany": "Company"}},
    "User": {"fields": {"userName": "User name"}},
}


class FakeCrm:
    """Answers metadata and words as the CRM's API does. It has no way to
    write, and counts what it was asked."""

    def __init__(self, defs: dict[str, Any] | None = None, words: dict[str, Any] | None = None):
        self.defs = copy.deepcopy(DEFS if defs is None else defs)
        self.words = copy.deepcopy(WORDS if words is None else words)
        self.asked: list[str] = []

    async def metadata(self, key: str) -> Any:
        self.asked.append(key)
        node: Any = {"entityDefs": self.defs}
        for part in key.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return copy.deepcopy(node)

    async def i18n(self, scope: str) -> dict[str, Any]:
        self.asked.append("i18n:" + scope)
        return copy.deepcopy(self.words)


def settings(withheld: str = "", **more: Any) -> SimpleNamespace:
    return SimpleNamespace(campaign_list_withheld_fields=withheld, campaign_list_fields="", **more)
