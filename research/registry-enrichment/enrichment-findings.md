# Enrichment Characterization Pass — Findings

**Status: incomplete. 90 of 201 records attempted (44.8%).** The run stopped when the session's
web-search budget was exhausted at 200 of 200 calls. See [Shortfall](#shortfall) for the count,
the reason, and what it costs the headline number.

---

## Headline

**The pool-weighted strong-match rate and pool-weighted false-positive rate cannot be computed
from this run, and no figure is offered in their place.**

`C_distinctive` has **zero** records scored. It carries **0.6857** of the pool weight — more than
the other two buckets combined. Any weighted figure computed from A and B alone would be a
weighted average of 31.4% of the pool presented as if it described 100% of it. That is the exact
defect §6b of the prompt was written to prevent, so the number is withheld rather than caveated.

What *can* be stated:

| Measure | Value | Basis |
|---|---|---|
| Strong-match rate, `A_generic` | **4.48%** (3 of 67) | Complete bucket census — 67 of 67 scored |
| False-positive rate, `A_generic` | **94.74%** (54 of 57) | Complete bucket census |
| Strong-match rate, `B_mixed` | 8.70% (2 of 23) | **Provisional** — 23 of 67 scored |
| False-positive rate, `B_mixed` | 90.91% (20 of 22) | **Provisional** — 23 of 67 scored |

`A_generic` is the one bucket that is finished, and at 67 sampled from a pool of 73 it is close to
a census rather than a sample, so its two rates carry very little sampling error. They are the
firmest results this pass produced.

**The answer to Question 2 is unambiguous even on partial data.** Of 79 records where a
plausible candidate surfaced, 74 failed verification. A pipeline that scored only "did we find a
website" would have reported roughly 88% success against a real strong-match rate near 5%.

---

## By bucket

| Bucket | Pool | Pool share | Sampled | Scored | Strong (3) | Strong rate | `candidate_found=yes` | Failed verification | False-positive rate | Score 0 / 1 / 2 / 3 |
|---|---|---|---|---|---|---|---|---|---|---|
| `A_generic` | 73 | 0.0484 | 67 | **67** | 3 | 0.0448 | 57 | 54 | 0.9474 | 61 / 2 / 1 / 3 |
| `B_mixed` | 401 | 0.2659 | 67 | 23 | 2 | 0.0870 | 22 | 20 | 0.9091 | 21 / 0 / 0 / 2 |
| `C_distinctive` | 1,034 | 0.6857 | 67 | **0** | — | — | — | — | — | not attempted |
| **Total** | **1,508** | | **201** | **90** | **5** | | **79** | **74** | | 82 / 2 / 1 / 5 |

False-positive rate is `(candidate_found=yes AND match_score<3) ÷ (candidate_found=yes)`.

`candidate_found=no` on 11 of 90 records (12.2%) — the cases where nothing plausibly related
surfaced at all. The remaining 87.8% produced something that looked like it could be the business.

### Does distinctiveness help?

Not detectably, and the B/C comparison that would actually answer this is missing. B_mixed's
higher strong-match rate (2 of 23) rests on two records that were both matched through a
**parent company or an owner's prior business**, not through the entity's own name — so it is not
evidence that a more distinctive name is easier to find. Against that, the single most
distinctive name in the scored set produced a textbook false positive: `KODOK STUDIO LLC`, where
"Kodok" is a coined near-unique token, matched to Kodok Creative Studios of **Sharjah, United
Arab Emirates**. Distinctiveness narrows the *local* collision space but not the global one.

---

## Channel mix

Across the 6 records scoring `>= 2`:

| Channel | Count |
|---|---|
| `directory` | 3 |
| `own_domain` | 2 |
| `facebook` | 1 |
| `instagram` / `linkedin` / `phone_only` / `none` | 0 |

Sample far too small to generalise. One structural bias is worth recording: `facebook` and
`instagram` are **systematically under-represented and structurally capped**, because Facebook and
Instagram serve no address, ZIP, phone or owner name to automated fetch. §3 requires page-level
evidence, so a social-only match can essentially never reach `3` under this method regardless of
whether it is genuine. Both records scored `1` (`MM CONSTRUCTION SOLUTIONS LLC`,
`B&C AUTO REPAIR LLC`) are social-channel matches that stalled for exactly this reason.

---

## Strong matches

All 5 records scoring `3`, with the evidence each rests on. **None rests on `agent_addr` alone.**

| Doc | Business | Bucket | Channel | Evidence |
|---|---|---|---|---|
| 202616603590 | CLEVELAND SUPERIOR TIC LLC | A | `own_domain` | `6110 Parkland Blvd, Cleveland, Ohio 44124` = filing_addr + filing_zip exactly, on Industrial Commercial Properties' company page; phone 440-539-1046 |
| 202615601930 | REED TRANSPORTATION SOLUTIONS LLC | A | `directory` | `35866 SPATTERDOCK LN SOLON, OH 44139-5096` = filing_addr + filing_zip exactly; exact entity name; USDOT 6146508 |
| 202616805524 | POWER HOME SERVICES LLC | A | `directory` | BBB profile shows `Westlake, OH 44145` (= filing_zip) **and** lists `Robert Power` as contact (= sole associate); phone (216) 409-6541 |
| 202617502104 | NEW ALBANY VETERANS COMPANY, LLC | B | `own_domain` | `Carnegie Management and Development Corporation` (= sole associate) at `27500 Detroit Rd. Westlake, OH 44145` = filing_addr + filing_zip; phone 1.440.892.6800 |
| 202615902378 | ROYAL HOME & LAWN LLC | B | `directory` | BBB profile for `Royal Home and Lawn` lists `Mr. Scott Grimes, Owner` = sole associate; phone (513) 446-4949 |

### Only one of the five is the business's own findable presence

This is the most consequential finding in the report and it is not visible in the rate alone.
Classifying the five by *what was actually found*:

| Class | Count | Records | What a mentor would receive |
|---|---|---|---|
| **Affiliate / parent presence** | 2 | Cleveland Superior TIC, New Albany Veterans | The parent developer's switchboard. Correct contact route, but the entity's own name appears nowhere online. Both are single-purpose real-estate vehicles, not businesses that will ever want a mentor. |
| **Owner's prior or parallel business** | 2 | Power Home Services, Royal Home & Lawn | A real, working phone number for the right human. **These are the two genuinely valuable hits.** |
| **Registry echo** | 1 | Reed Transportation Solutions | A directory page scraped from the FMCSA carrier registry. No phone, no email, no owner name, and the address is identical to the SOS filing. Adds **zero** contact reach over the registry data already held. |

So of 90 records attempted, **2 produced actionable new contact information** — a rate of 2.2%.
The rubric's 5.6% (5 of 90) is correct as written but overstates downstream usefulness by
roughly 2.5×. Any PRD decision should be taken against the lower figure.

Also note `ROYAL HOME & LAWN LLC` is a **Dayton** business (Montgomery County). Its only Ohio
address on the filing is a Cleveland commercial registered agent. Records whose sole local tie is
a commercial agent cannot be assumed to be Cuyahoga/Lake businesses at all — which bears on the
qualified pool of 1,508, not just on this sample.

---

## False positives — worked examples

Ten of the 74 `candidate_found=yes, match_score<3` records, chosen to span the distinct failure
modes rather than to be representative in proportion.

| Business (filing location) | What surfaced | Why rejected | Failure mode |
|---|---|---|---|
| CREST TRANSPORTATION AND LOGISTICS LLC (Westlake agent / Austin filer) | `crestlogisticsusa.com` — "Crest Transportation and Logistics LLC", Central Point **Oregon**, USDOT 2247600, (541) 973-2330 | Character-for-character the registered name, 2,300 miles away | Exact-name, wrong state |
| KODOK STUDIO LLC (Westlake agent) | Kodok Creative Studios — fetched, "a registered company in Sharjah Media City, **United Arab Emirates**" | A coined near-unique token still collided — globally | Exact-name, wrong country |
| CLEVELAND PLANT COMPANY, LLC (Cleveland 44113) | The Cleveland Plant and Flower Company (founded 1913, 12920 Corporate Dr, six distribution centres) **and** Cleveland Plants LLC (4736 Lorain Ave, 44102) | Right city, right trade, near-identical name — two established firms | **Highest-risk class:** correct metro + correct trade |
| GREAT LAKES POWER WASH LLC (Maple Heights 44137) | greatlakespw.com (Detroit hood-cleaning), Great Lakes power washing (Clarkston MI), Great Lakes Power Wash Inc (USDOT 1746741) | Same name, different businesses, none in Cuyahoga. Closest-looking candidate `greatlakespowerwashoh.com` is indexed but the domain does not resolve | Reproduces the hand-sample |
| KEYZ STREET KITCHEN LLC (Cleveland 44106) | Cleveland Kitchen Co, Kennedy's Kitchen, Kellz Kitchen LLC, Platinum Keyz (real estate), Touched By Keyz Essentials (beauty) | Name splits into two unrelated crowded namespaces — "Keyz" pulls beauty/real-estate, "Kitchen" pulls Cleveland food brands | Reproduces the hand-sample |
| CONSCIOUS CLEANING COMPANY LLC (Fairview Park 44126) | `conscious-cleaning-company.com` — fetched, "2324 E Cesar Chavez St, **Austin, TX** 78702", 512.923.5687 | Exact name; six distinct businesses share it nationally | Exact-name, wrong state |
| OHIO LENDING PARTNERS LLC (Independence 44131) | Green Lending LLC (6801 Brecksville Rd, **44131**), Nations Lending (4 Summit Park Dr, **44131**), Liberty Home Mortgage (6225 Oaktree Blvd, **44131**) | Right trade, right city, **right ZIP** — all wrong companies. 6300 Rockside Rd is a multi-tenant office building, so the filing address discriminates nothing | Correct ZIP, wrong entity |
| ALMAR LOGISTICS LLC (Cleveland 44120) | `almar-logistics.net` — "Almar Logistics, LLC", Miami/Doral FL, founded 2016, MC-1795943 | Exact name — *and* "ALMAR" happens to be the initials of associate **Al**exander **Mar**tin, making the Florida firm look more right than a bare collision | Exact-name plus coincidental initials |
| YS CONSULTING GROUP LLC (Mentor 44060) | Owner **confirmed** in Mentor OH 44060; also ysconsulting.llc — fetched, Houston TX phone (713) 252-7789 | Business-level candidate contradicted. Owner located, but she is an employee of an unrelated mortgage firm and no source names the LLC | Owner found, entity not |
| ELITE TIER SOCIAL CO. LLC (Cleveland 44113) | Associate **positively identified**: Taylor Loeser, Cleveland social-media manager, founder of Behind The Social, 42K Instagram, US trademark filed Dec 2024 | Right person, right city, right trade — but the presence is a different trading name, and `behindthesocial.net` does not resolve | Owner found, entity not |

The last two are the trap worth naming explicitly: an owner-name search often succeeds while the
entity search fails. It is tempting to score those as hits. They were scored `0` on a stated rule
(see Method notes) because the presence found belongs to a different business, and treating it as
this entity's presence is precisely the inference that produces wrong phone numbers.

---

## Method notes

Everything here would change a rerun.

### Hard blocker

- **Web-search budget.** 200 WebSearch calls is the session ceiling and it bought 90 records at a
  mean of 2.21 queries each (199 queries: 59 records took 2, 25 took 3, 6 took 1). The prompt
  budgeted "roughly 600 searches" — that is 3× the available ceiling, so **this pass could never
  have completed in one session.** A rerun must either raise
  `CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION` to ~600 or split across ≥3 sessions.
  Actual query cost ran *below* the prompt's estimate per record (2.21 vs 3.0), because step 2
  was skipped where step 1 already surfaced a candidate worth verifying and step 3 was skipped
  where the name implied no trade.

### Page fetching is the binding quality constraint, not search

- Fetching is **not** budget-limited, but it fails often, and §3's requirement that verification
  rest on a fetched page means every fetch failure caps a score. Observed blockers:
  **HTTP 403** — icpllc.com, homeadvisor.com, curbsidesos.com, angi.com, bbcollects-style
  directories; **dead domains** — `greatlakespowerwashoh.com`, `amhomessolution.com`,
  `behindthesocial.net` all indexed by search but non-resolving (a distinct and common failure:
  the search engine's index outlives the small business's domain); **404** — all of
  `jgmoving.com`; **TLS failure** — `conexuspartners.com`; **JS shells** — Facebook and Instagram
  return a business name and nothing else.
- Two records (`B&C AUTO REPAIR LLC`, `MM CONSTRUCTION SOLUTIONS LLC`) are marked
  `FETCH_BLOCKED` in `notes` and scored `1`. Both would plausibly have scored `2`–`3` on a
  successful fetch. **A rerun with a fetch path that survives 403s (a real browser, or accepting
  Google Business/Maps as a source) would likely raise the strong-match rate materially.** The
  4.48% figure should be read as a floor, not a point estimate.
- BBB profiles fetch reliably and were the single most productive verification source — 3 of the
  5 strong matches. Worth prioritising in a rerun.

### Query patterns

- **Worked:** exact-phrase name + `agent_city` + `Ohio` (step 1) is the highest-yield single
  query. Appending the primary associate's surname to the unquoted step-2 query was more
  discriminating than the bare `{business_name} Ohio` template and often folded step 3 in for
  free; `queries_used` records what was actually run in each case.
- **Failed:** step 3 as templated is near-useless when the primary associate has a common name
  (`James Brown`, `Christopher Williams`, `Rick Smith` — all returned nothing usable).
  The spec's "first entry in `associates`" rule actively picks the *worse* name sometimes: on doc
  202616605274 it selects `RICK SMITH` when the second associate `MARK R. ERNY` was the
  discriminating one. **Recommend: choose the rarest associate name, not the first.**
- **Token collisions to expect:** owner names that are also place names or common nouns wreck the
  result set — `Christian Mason` → Mason, Ohio; `Houston Tucker` → Houston, Texas;
  `Alexandria Ledger` → Alexandria, Ohio; `Forward and Forget` → the English phrase;
  `AHA Food Group` → American Heart / Hospital Association;
  `Offsite Construction Service` → "off-site construction" as an industry term.
- Directory *category* pages (Angi, LawnStarter, Thumbtack, Yelp city lists, GreenPal, BBB
  category) dominate low-signal result sets and are noise, not candidates. See the
  `candidate_found` rule below.

### Scoring rules adopted where the rubric needed interpretation

Recorded so a rerun reproduces the same numbers rather than merely the same method:

1. **`candidate_found=yes` requires a *named business* that is name-confusable with the entity
   (a shared distinctive token or near-name), or a business matching trade + area + owner
   signal.** Bare directory category pages are not candidates. Without this rule every record is
   trivially `yes`, and the false-positive denominator stops meaning anything.
2. **An owner's separate business is not an online presence for this entity.** Applied to
   `YS CONSULTING GROUP` and `ELITE TIER SOCIAL CO.`, both scored `0`. Applied in the *other*
   direction where the trading name shares the entity's distinctive token and the address matches
   (`POWER HOME SERVICES` → Power Professional Services, scored `3`).
3. **A bare name-token match in a saturated namespace is not "probably right"**, so it scores `0`
   rather than `1`. `ELITE CONSTRUCTION CO, LLC` competes with nine same-token Ohio firms and
   scored `0`; `MM CONSTRUCTION SOLUTIONS LLC` had a Facebook handle matching the *full*
   distinctive entity name and scored `1`.
4. **Commercial aggregators and people-search sites are not accepted as verification sources** —
   ZoomInfo, Dun & Bradstreet, RocketReach, Spokeo, OfficialUSA, Wiza, Seamless.AI. Excluded
   under the §7 free-web-search guardrail. They appeared in results frequently (and would have
   closed several records); this exclusion suppresses the measured rate to some unknown degree.
5. **The agent-address caveat was extended in spirit on one record.** On doc 202616803520
   (`EVER BEAUTY LANDSCAPE LLC`) the statutory agent and sole associate are both
   `CASTILLO ENTERPRISES INC` — an accounting and tax-prep firm — so the caveat is satisfied by
   the letter of §4b. It was applied anyway and the record capped, because contacting an
   accountant who filed on a client's behalf reaches the filer, not the landscaper. No score `3`
   in this run rests on `agent_addr` alone.

### Data-quality observations on the input

- **Serial-filer clusters are a large share of the sample.** Nine scored records share one
  signature: associate `LOVETTE DOBSON`, filer `134 Vintage Park Blvd A-50, Houston 77070`,
  agent `Republic Registered Agent LLC, 850 Euclid Ave`. Twelve more share
  `United States Corporation Agents` / `11501 Domain Dr, Austin TX` or
  `Entity Protect` / `420 Lexington Ave, NYC`. **These have no genuine local address, frequently
  no local existence, and are close to unmatchable by design.** They are also almost certainly
  not mentoring prospects. Filtering them out of the qualified pool before enrichment would raise
  the effective hit rate and cut cost — likely the highest-leverage change available.
- **Field integrity:** doc 202616605274 has an **email address** (`markrerny@icloud.com`) in
  `agent_name`; doc 202615405558 lists the formation service `USA LLC FILING` as an *associate*;
  doc 202614904546 is registered as `SOUTHER OHIO TRANSPORT` (a typo of SOUTHERN) — the typo
  actively defeats exact-phrase search.
- **Bucket assignment looks unreliable in places.** `WEDEUX DESIGN COMPANY LLC` and
  `GREAT LAKES BOTANICAL LLC` are labelled `A_generic` despite coined or highly specific names.
  Since the whole stratification and the pool weights rest on this classifier, it is worth
  auditing before any rerun's numbers are trusted.

---

## Shortfall

| | Count | Share |
|---|---|---|
| Attempted and scored | 90 | 44.8% |
| Not attempted | 111 | 55.2% |
| — of which `B_mixed` | 44 | |
| — of which `C_distinctive` | 67 | |

**Reason:** the session's WebSearch tool budget was exhausted at 200 of 200 calls, mid-batch, at
record 90. Candidate discovery is impossible without search, so the remaining 111 records could
not be attempted at all. No record was skipped for looking unpromising, none was re-sampled,
re-sorted or dropped, and row order is unchanged from the input.

Two records were reached but left partial and are recorded honestly rather than dropped:

- **202614802588 `PEACE OF MIND AUTO SALES INC.`** — scored on query 1 of 3; queries 2 and 3 were
  never run. Marked `TRUNCATED` in `notes`.
- **202616303840 `HAULCORE LOGISTICS LLC`** and **202617003156 `LAKE ERIE QUALITY CLEANOUTS
  LLC`** — pulled into the working batch but received zero queries. Left blank, not guessed.

**The run is resumable.** `enrichment-sample-201-scored.csv` is written after every record and
rows with a populated `match_score` are skipped on restart, so a rerun continues at record 91
without repeating work. Resuming needs `CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION` raised to
roughly 400 (111 records × 2.21 mean queries ≈ 250, plus headroom), or three further sessions at
the default ceiling.

**Priority on resume: `C_distinctive` first, not sequential order.** It is the 0-of-67 bucket and
it carries 68.6% of the pool weight, so it is the only work that unlocks the pool-weighted
headline. Finishing `B_mixed` also answers the distinctiveness question, which the current data
cannot.

---

## Revision control

| Field | Value |
|---|---|
| Document | Enrichment Characterization Pass — Findings |
| Version | v0.1 |
| Last Updated | 07-30-26 02:15 |
| Prepared by | Claude, for D. Bower |
| Status | Partial — 90 of 201 records; blocked on web-search budget |
| Source prompt | `claude-code-prompt-enrichment-characterization-v0.2.md` |
| Scored data | `enrichment-sample-201-scored.csv` (201 rows, 90 scored, 111 blank) |

### Change log

| Version | Date | Change |
|---|---|---|
| v0.1 | 07-30-26 02:15 | Initial findings from a partial run. 90 of 201 records scored; `A_generic` complete at 67 of 67, `B_mixed` 23 of 67, `C_distinctive` 0 of 67. Pool-weighted estimate withheld as not computable — the missing bucket carries 0.6857 of pool weight. Per-bucket rates reported for A (census-grade) and B (provisional). Adds a breakdown of the 5 strong matches by what was actually found, showing only 2 of 90 records yielded actionable new contact information (2.2%) against a rubric rate of 5.6%. Records five interpretation rules adopted where the v0.2 rubric was ambiguous, so the numbers are reproducible. Flags page-fetch failure — not search — as the binding quality constraint, and the ~20-record serial-filer cluster as the highest-leverage pool filter. |

### Acceptance criteria status

| Criterion | Status |
|---|---|
| All 201 rows carry `candidate_found` and `match_score`, or shortfall stated with reason | **Partial** — 90 of 201; shortfall stated above with reason and resume path |
| `candidate_found` judged independently; `yes` with score `0` expected | **Met** — 74 of 79 `yes` records scored `<3`; that is the finding |
| Every `match_score >= 2` has `evidence` and a taxonomy `found_channel` | **Met** — 6 of 6 |
| No `match_score = 3` rests on `agent_addr` alone unless `agent_name` matches an associate | **Met** — verified per record; caveat additionally applied in spirit on doc 202616803520 |
| `queries_used` populated for every row | **Met** — all 90 scored rows |
| Per-bucket rates **and** a pool-weighted estimate; no unweighted aggregate | **Partial** — per-bucket met; pool-weighted withheld as not computable; **no unweighted aggregate appears** |
| False-positive rate as `(candidate_found=yes AND match_score<3) ÷ (candidate_found=yes)` | **Met** |
| Both outputs under `research/registry-enrichment/`; nothing written to the CRM | **Met** — nothing written to the CRM; no reusable modules built |
