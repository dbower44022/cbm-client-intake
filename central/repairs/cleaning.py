"""The copy of a report that Claude may read (#170, ruling DR6).

The screenshot stays behind. Email addresses, telephone numbers, street
addresses and the values of record fields are replaced by words in square
brackets, and the copy says what was replaced and where. Three ideas carry it:

- **A value is replaced because of where it stands**, not because of how it
  looks: everything typed on the page, searched for, sent or received is a
  value, whatever it says. Only its kind and length are told.
- **A value seen there is then looked for in the sentences**, so a client named
  on the page is also taken out of "What happened?".
- **A word that could be a name is withheld.** In a sentence, a word with a
  capital letter stays only when it is one of this application's own words
  (:data:`PRODUCT`) or an ordinary word that begins the sentence. That takes out
  too much rather than too little; the full report exists for when it matters
  (a support team member releases it).

What it cannot see (accepted in DR6): an uncommon name written in small letters
with nothing beside it that gives it away. ``names.txt`` holds the common first
names it does know in small letters; ``words.txt`` holds the ordinary words.

Every pattern works on the text with its replacements already in place, each
one private character (:data:`MARKS`), so no later pattern reads an earlier
replacement as text.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Optional

from central import reports as central_reports

_HERE = Path(__file__).parent
WORDS = frozenset((_HERE / "words.txt").read_text().split())
NAMES = frozenset((_HERE / "names.txt").read_text().split())

#: Words that stand with a capital letter on this application's own screens.
PRODUCT = frozenset("""
account accounts action actions active activity add address administration administrator agreement all analytics
ambassador applicant application applications apply approval approve approved archive archived assign assigned assignment
attachment attachments attendees audience back calendar campaign campaigns cancel candidate category center central change
chapter clear client clients close closed columns committee communications companies company completed compose confirmed
contact contacts contribution contributions conversation copy corporate course courses create created dashboard date
declined defect delete delivery description details directories directory discard dismiss document documentation documents
done download draft drafts edit editor email emails engagement engagements error evaluation evaluations event events
export feedback field file files filter first follow form forms full funder funders funding gmail google guide
header help hide history hold home image import inactive inbox info information intake integrations internal invitation
invite join lead leads library link list lists load login logo mail management manager managers marketing meet meeting
member members mentor mentoring mentors menu message messages metric metrics monthly my name network new news next no
note notes notice open options organization other overview owner page panel partner partners password pending people phone
photo picture preferences preview previous print priority problem profile program provisional public publish published
purpose queue rating reassign received record records recipients refresh region register registered registrants registration
reject release remove reminder reminders repeat reply report reports request requests reset resource resources response
responses restore results review role roles save saved schedule scheduled screen search select send sent server servers
service services session sessions settings show sign signature size sort sponsor sponsors staff start status stop
submission submissions submit submitted subject suggestions summary support survey surveys system tab table tags task
tasks team teams template templates terms test text time title to topic training transcript type undo update upload user
users value version view views visible volunteer volunteers webinar webinars website window wizard workshop workshops
workspace yes zoom
monday tuesday wednesday thursday friday saturday sunday january february march july september october november december
""".split()) - {"march"}

#: Words of computers, kept as they are written.
TECH = frozenset("""
ai api axios browser chrome chromebook chromium cors crm csrf css csv ctrl dns dom edge espocrm firefox get html http
https id ids ios ipad iphone ipados javascript jodit js json linux mac macbook macos mozilla nan null ok options os patch
pdf png jpeg jpg post promise put python referenceerror safari sql ssl syntaxerror tls typeerror uncaught undefined url
urls utc windows word excel outlook xhr xml enter escape shift alt f5 pm am est edt caction cactionitem cactionlog
cassignmentdecline cbusinessevaluation cclientprofile ccontactdetail ccontribution cconversation cengagement cevent
ceventpresenter ceventregistration cgrant cgrantdeliverable cinformationrequest cintakesubmission cmentorprofile
cnetworkstandard coutreachcampaign coutreachtouch cpartnerassociation cpartnerprofile cprospect csession csponsorprofile
csurveyresponse usa unexpected token doctype anytime
""".split())

#: Words that begin a sentence and are never part of a name.
STOP = frozenset("""
a about after again all also although an and another any anything are as at because before both but by can cannot could
did do does during each either every everything few finally first for from had has have he her here his how however i if
in instead is it its last later maybe me my neither never next no nobody none nor not nothing now of often on once one
only or our perhaps please she should since so some somehow someone something sometimes soon still such suddenly than
thank thanks that the their them then there therefore these they this those though three through today together tomorrow
too trying two under unless until up upon us usually was we were what whatever when whenever where whether which while
who whoever why with without would yes yesterday yet you your dear hello hi hey regards sincerely sorry ask asked call
called contacted emailed met saw tell told
""".split())

#: After one of these, a word in small letters that no list knows is a name.
_LEADS_TO_NAME = frozenset("""named name called client clients mentor mentors partner sponsor funder company contact
contacts mr mrs ms miss dr prof business customer with for from by and emailed met asked told texted""".split())
_TITLES = frozenset("mr mrs ms miss mx dr prof rev sir hon".split())
_PARTICLES = frozenset("van von der den de del della di da la le bin ibn al el st ben ter".split())
_CONTRACTIONS = {"can't": "can", "won't": "will", "shan't": "shall", "ain't": "is", "let's": "let", "cant": "can",
                 "wont": "will", "dont": "do", "didnt": "did", "doesnt": "does", "isnt": "is", "wasnt": "was",
                 "couldnt": "could", "im": "i", "ive": "i", "its": "it", "i'm": "i"}
#: A label of a record's field: what follows it on the line is a value.
_FIELD_LABELS = frozenset("""name names phone telephone mobile cell fax email mail address street city town state zip
postcode company business organization employer contact client mentor partner sponsor funder dob birthday birthdate born
ssn ein website web site notes title age spouse account""".split())

# --- the replacements ------------------------------------------------------------------------

_KINDS = (
    ("email", "[email address]", "an email address"),
    ("phone", "[telephone number]", "a telephone number"),
    ("number", "[number]", "a number of five digits or more"),
    ("date", "[date]", "a date"),
    ("address", "[street address]", "a street address"),
    ("site", "[web address]", "a web address"),
    ("money", "[amount]", "an amount of money"),
    ("code", "[code]", "a long code or a record's id"),
    ("secret", "[password or key]", "a password or key"),
    ("known", "[value from the page]", "a value that is also on the page"),
    ("name", "[possible name]", "a word that could be a name"),
    ("label", "[withheld]", "a word on the screen that could be a name"),
    ("value", "[value]", "the value of a field"),
    ("data", "[pasted data, withheld]", "pasted data"),
    ("table", "[pasted table, withheld]", "a pasted table"),
    ("unsure", "[withheld: it could not be cleaned with certainty]", "a text that could not be cleaned with certainty"),
)
#: One private character for each kind, while the text is being worked on.
MARKS = {kind: chr(0xE000 + i) for i, (kind, _, _) in enumerate(_KINDS)}
_WORDS_OF = {MARKS[kind]: words for kind, words, _ in _KINDS}
_SAID = {kind: said for kind, _, said in _KINDS}
_KEPT = 0xF0000                 # a piece kept exactly as it is: one more private character each
_PRIVATE = re.compile("[\ue000-\uf8ff\U000f0000-\U0010fffd]")

_TLD = r"(?:com|org|net|edu|gov|mil|us|io|co|biz|info|app|dev|test|example|me|ca|uk|online|site|shop|store)"
_AT = r"\s*(?:@|\(\s*at\s*\)|\[\s*at\s*\]|\{\s*at\s*\}|\bat\b)\s*"
_DOT = r"\s*(?:\.|\(\s*dot\s*\)|\[\s*dot\s*\]|\bdot\b)\s*"
_EMAILS = (
    re.compile(r"(?:(?<![^\s<>()\[\]\",;:])[^\s<>()\[\]\",;:@]+)?\s?@\s?[^\s<>()\[\]\",;:]*"),
    re.compile(r"(?<![\w.+\-])[\w.+\-]+" + _AT + r"[\w\-]+(?:" + _DOT + r"[\w\-]+)*?" + _DOT + _TLD + r"\b", re.I),
)
_URL = re.compile(r"(?:https?|wss?|ftp|file)://[^\s\"'<>]+", re.I)
_DOMAIN = re.compile(r"(?<![a-z0-9.\-])(?:[a-z0-9\-]+\.)+" + _TLD + r"\b(?::\d+)?(?:/[^\s\"'<>]*)?", re.I)
_PATH = re.compile(r"(?<![\w/.])/[A-Za-z][\w\-./]*(?:\?[^\s\"'<>]*)?")
_STREET = (r"(?:street|str|st|avenue|ave|av|road|rd|boulevard|blvd|drive|dr|lane|ln|court|ct|place|pl|parkway|pkwy|"
           r"highway|hwy|way|terrace|ter|circle|cir|trail|trl|square|sq|pike|plaza|row|loop|alley)")
_STATE = (r"(?:a[klrz]|c[aot]|d[ce]|fl|ga|hi|i[adln]|k[sy]|la|m[adeinost]|n[cdehjmvy]|o[hkr]|pa|ri|s[cd]|t[nx]|ut|"
          r"v[at]|w[aivy]|ohio|pennsylvania|michigan|indiana|kentucky|new york|california|texas|florida|illinois)")
_ZIP = r"\d{5}(?:\s?-\s?\d{4})?"
_ADDRESSES = (
    re.compile(r"\b\d{1,6}[a-z]?\s+(?:[\w.'\-]+\s+){1,5}?" + _STREET + r"\b\.?"
               r"(?:[^\n]{0,70}?\b" + _STATE + r"\.?,?\s+" + _ZIP + r"|(?:,?\s*(?:suite|ste|unit|apt|apartment|floor|fl|#)"
               r"\.?\s*[\w\-]+))?", re.I),
    re.compile(r"\bp\.?\s*o\.?\s*box\s+[\w\-]+", re.I),
    re.compile(r"(?<![A-Za-z.'\-])(?:[A-Za-z.'\-]{1,40}(?:\s?,)?\s{1,5}){1,3}" + _STATE + r"\.?,?\s+" + _ZIP + r"\b", re.I),
)
_MONEY = re.compile(r"(?:[$€£]|\busd\s?)\s?\d[\d,.]*(?:\s?(?:k|m|bn|thousand|million|billion)\b)?|"
                    r"\b\d[\d,.]*\s?(?:k\s?)?(?:dollars|usd|bucks)\b", re.I)
_VERSION = re.compile(r"(?<![\d.])v?\d{1,2}\.\d{1,3}\.\d{1,3}(?!\d|\.\d|[\s\-]\d)")
#: Digits with anything a person writes between them.
_DIGITS = re.compile(r"(?<![^\W_])[+(]{0,2}\d(?:[\s.,\-\u2010-\u2015()/|_\u00b7*]{0,3}\d){4,}")
_DATE = re.compile(r"(?<![\w/\-])\d{1,4}[/\-]\d{1,2}[/\-]\d{1,4}(?![\w/\-])")
_DIGIT_WORD = r"(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|double|triple|\d)"
_SPOKEN = re.compile(r"\b(?:" + _DIGIT_WORD + r"[\s,.\-]+){4,}" + _DIGIT_WORD + r"\b", re.I)
_CODE = re.compile(r"(?<![\w\-])(?=[\w\-]*\d)(?=[\w\-]*[A-Za-z])[\w\-]{9,}")
_LONG = re.compile(r"\S{41,}")
_PASSWORD = re.compile(r"\b(pass(?:word|code|phrase|wd)?|pwd|pin|login code)\b(\s*(?:is|was|=|:|->|set to)\s*)"
                       r"(?!(?:wrong|not|incorrect|rejected|refused|accepted|required|missing|empty|blank|too|the|a|"
                       r"correct|right|expired|reset|changed|never|invalid)\b)(\S+)", re.I)
_DATA = re.compile(r"[\"']\s*:\s*[\"'\d\[{tfn]|</?(?:div|span|table|tr|td|th|p|a|img|input|li|ul|br|script|body)\b[^>]*>?", re.I)
_LABELLED = re.compile(r"^(\s*(?:[-*\u2022]\s*)?)([A-Za-z][A-Za-z '/\-]{0,40}?)(\s*[:=]\s*)(\S.*)$")
_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|'(?=[^\W\d_])|-(?=[^\W\d_]))*")
_SENTENCE_END = set(".!?:;\n\u2022\"“”([{>=*/|\u2013\u2014")


def plain(text: Any) -> str:
    """The text with look-alike characters made ordinary and hidden ones gone."""
    s = unicodedata.normalize("NFKC", str(text or "")).replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    s = _PRIVATE.sub("", s)
    return "".join(ch for ch in s if ch in "\n\t" or unicodedata.category(ch)[0] != "C")


def _base(word: str) -> str:
    w = word.lower()
    if w in _CONTRACTIONS:
        return _CONTRACTIONS[w]
    return re.sub(r"(?:n't|'(?:s|ll|re|ve|d|m))$", "", w)


def _all_in(word: str, *lists: frozenset) -> bool:
    return all(any(p in known for known in lists) for p in re.split(r"['\-]", _base(word)) if p)


def _technical(word: str) -> bool:
    return word.lower() in TECH or bool(re.search(r"[a-z](?:Error|Exception)$", word))


class Cleaner:
    """Cleans the texts of one report and counts what it took out.

    :param known: values seen on the page, in what was sent or received, or of
        the reporter; each is looked for in every text."""

    def __init__(self, known: Iterable[str] = ()) -> None:
        self.removed: Counter[tuple[str, str]] = Counter()
        self.withheld: list[dict[str, str]] = []
        self._known = _known_pattern(known)

    # --- saying what was taken out ---

    def hold(self, what: str, why: str) -> None:
        """Something left out whole."""
        if {"what": what, "why": why} not in self.withheld:
            self.withheld.append({"what": what, "why": why})

    def said(self) -> list[dict[str, Any]]:
        return [{"where": where, "what": _SAID[kind], "count": n}
                for (where, kind), n in sorted(self.removed.items(), key=lambda kv: kv[0])]

    def _finish(self, text: str, kept: list[str], where: str) -> str:
        for mark, words in _WORDS_OF.items():
            n = text.count(mark)
            if n:
                self.removed[where, next(k for k, m in MARKS.items() if m == mark)] += n
                text = text.replace(mark, words)
        return re.sub("[\U000f0000-\U0010fffd]", lambda m: kept[ord(m.group(0)) - _KEPT], text).strip()

    # --- a text a person wrote, or a message on the screen ---

    def prose(self, text: Any, where: str, *, names: bool = True) -> str:
        """Sentences. ``names=False`` leaves out the guess at names: for a
        Developer's comment, which speaks of files and entities."""
        return self._clean(text, where, "prose" if names else "comment")

    def label(self, text: Any, where: str) -> str:
        """Words from the screen, such as a button or a pop-up's title. Only
        this application's own words stay: a client's name can stand there."""
        return self._clean(text, where, "label")

    def _clean(self, text: Any, where: str, how: str) -> str:
        s = plain(text)
        if not s.strip():
            return ""
        kept: list[str] = []

        def keep(piece: str) -> str:
            kept.append(piece)
            return chr(_KEPT + len(kept) - 1)

        s = central_reports.mask_secrets(s).replace('"(hidden)"', MARKS["secret"])
        s = _blocks(s)
        s = _PASSWORD.sub(lambda m: m.group(1) + m.group(2) + MARKS["secret"], s)
        s = _URL.sub(lambda m: MARKS["site"] + self._kept_path(m.group(0), keep), s)
        s = _PATH.sub(lambda m: keep(self.path(m.group(0), where)), s)
        for p in _EMAILS:
            s = p.sub(MARKS["email"], s)
        s = _DOMAIN.sub(MARKS["site"], s)
        for p in _ADDRESSES:
            s = p.sub(MARKS["address"], s)
        s = _MONEY.sub(MARKS["money"], s)
        s = _VERSION.sub(lambda m: keep(m.group(0)), s)
        # The CRM's own refusal of a long list; "Max" alone could be a person.
        s = re.sub(r"\bMax size\b", lambda m: keep(m.group(0)), s)
        s = _DIGITS.sub(_digits_mark, s)
        s = _DATE.sub(MARKS["date"], s)
        s = _SPOKEN.sub(MARKS["phone"], s)
        s = _CODE.sub(MARKS["code"], s)
        s = _LONG.sub(lambda m: m.group(0) if _PRIVATE.search(m.group(0)) else MARKS["code"], s)
        if self._known:
            s = self._known.sub(MARKS["known"], s)
        if how != "comment":
            s = _names(s, strict=how == "label")
        # The last look: whatever a pattern above let past is not handed out.
        if "@" in s or re.search(r"\d(?:[^\w\n]{0,3}\d){6,}", s):
            s = MARKS["unsure"]
        return self._finish(s, kept, where)

    def _kept_path(self, url: str, keep: Any) -> str:
        rest = re.sub(r"^[a-z]+://[^/?#]*", "", url, flags=re.I)
        return keep(self.path(rest, "")) if rest else ""

    # --- a page's or a request's address ---

    def path(self, value: Any, where: str) -> str:
        """An address without its host: the names of screens and endpoints
        stay, record ids and the values after "?" do not."""
        s = re.sub(r"^[a-z]+://[^/?#]*", "", plain(value).strip(), flags=re.I).split("#")[0]
        bare, _, query = s.partition("?")
        out = []
        for seg in bare.split("/"):
            m = re.match(r"^([A-Za-z][A-Za-z_\-]*|v\d)(\.(?:js|css|html|json|png|svg))?((?::\d{1,5}){0,2})[).,;]*$", seg)
            words = re.split(r"[_\-]", m.group(1)) if m else []
            whole = m and len(words) == 1 and words[0].lower() not in NAMES and not (
                self._known and self._known.fullmatch(words[0]))
            slug = m and len(words) > 1 and all(w.lower() in WORDS or w.lower() in PRODUCT for w in words if w)
            if not seg or whole or slug:
                out.append(seg)
            else:
                out.append("[id]")
                if where:
                    self.removed[where, "code"] += 1
        pairs = []
        for pair in [p for p in query.split("&") if p][:20]:
            k, _, v = pair.partition("=")
            name = k if re.fullmatch(r"[A-Za-z_]{1,30}", k) and k.lower() not in NAMES else "[name]"
            if k in ("view", "tab", "part") and v.isalpha() and v.lower() in PRODUCT:
                pairs.append(f"{name}={v}")
            else:
                pairs.append(f"{name}=[value]" if v else name)
                if v and where:
                    self.removed[where, "value"] += 1
        return "/".join(out) + ("?" + "&".join(pairs) if pairs else "")

    # --- a value, and what was sent and received ---

    def value(self, value: Any, where: str) -> str:
        """The value of a field: only what kind it is, and how long."""
        s = str(value if value is not None else "")
        if not s.strip():
            return ""
        if s.strip().lower() in ("yes", "no", "true", "false", "on", "off"):
            return s.strip()
        self.removed[where, "value"] += 1
        t = s.strip()
        kind = ("number" if re.fullmatch(r"[-+]?\d[\d,.]*", t) else
                "date" if re.fullmatch(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}(?:[T ][\d:.Z+\-]+)?", t) else "text")
        return f"[{kind}, {len(s)} character{'' if len(s) == 1 else 's'}]"

    def body(self, text: Any, where: str) -> str:
        """What a request sent or received: the names of its fields stay, and
        every value is replaced. A text that is not whole JSON is withheld."""
        s = str(text or "")
        if not s.strip():
            return ""
        try:
            data = json.loads(s)
        except (ValueError, RecursionError):
            self.hold(where, "It is not whole data (it was cut short, or is in another form), so its values cannot be "
                             "told from its field names.")
            return "[withheld]"
        return json.dumps(self._json(data, where, "", 0), ensure_ascii=False)

    def _json(self, v: Any, where: str, key: str, depth: int) -> Any:
        if v is None or isinstance(v, bool):
            return v
        if depth > 12:
            return "[withheld]"
        if isinstance(v, dict):
            out: dict[str, Any] = {}
            for k, x in v.items():
                name = k if re.fullmatch(r"[a-z][A-Za-z0-9_]{0,60}", k) and not re.search(r"\d{3}", k) \
                    and k.lower() not in NAMES and not (self._known and self._known.fullmatch(k)) else "[name]"
                n, unique = 2, name
                while unique in out:
                    unique, n = f"{name[:-1]} {n}]" if name.endswith("]") else f"{name}_{n}", n + 1
                out[unique] = self._json(x, where, k, depth + 1)
            return out
        if isinstance(v, list):
            first = [self._json(x, where, key, depth + 1) for x in v[:3]]
            return first + ([f"[and {len(v) - 3} more]"] if len(v) > 3 else [])
        if isinstance(v, str) and key in ("detail", "message", "error", "reason"):
            return self.prose(v, where)
        return self.value(v, where)


def _digits_mark(m: "re.Match[str]") -> str:
    return MARKS["phone" if sum(ch.isdigit() for ch in m.group(0)) in (7, 10, 11) else "number"]


# --- what was pasted into a text ----------------------------------------------------------------


def _cells(line: str) -> bool:
    return ("\t" in line.strip() or line.count("|") >= 2
            or len(re.findall(r"[^\s.!?] {2,}\S", line.strip())) >= 2)


def _separated(a: str, b: str) -> bool:
    """Two neighbouring lines of values with commas or semicolons between."""
    for sep in (",", ";"):
        n = a.count(sep)
        if n >= 2 and n == b.count(sep) and all(
                len(cell.split()) <= 5 for line in (a, b) for cell in line.split(sep)):
            return True
    return False


def _blocks(text: str) -> str:
    """Tables and data pasted into a text go whole; in a line such as
    "Phone: 555…", what follows the label goes."""
    lines = text.split("\n")
    table = [_cells(x) for x in lines]
    for i in range(len(lines) - 1):
        if _separated(lines[i], lines[i + 1]):
            table[i] = table[i + 1] = True
    out: list[str] = []
    for line, cells in zip(lines, table):
        m = _LABELLED.match(line)
        if cells or _DATA.search(line):
            mark = MARKS["table" if cells else "data"]
            if not (out and out[-1] == mark):
                out.append(mark)
        elif m and set(re.split(r"[\s/\-']+", m.group(2).lower())) & _FIELD_LABELS and "//" not in m.group(4)[:2]:
            out.append(m.group(1) + m.group(2) + m.group(3) + MARKS["value"])
        else:
            out.append(line)
    return "\n".join(out)


# --- names -----------------------------------------------------------------------------------------


def _names(text: str, strict: bool) -> str:
    """Every word that could be part of a name, replaced. ``strict`` keeps only
    this application's own words and the small words between them."""
    words = [(m.start(), m.end(), m.group(0)) for m in _WORD.finditer(text)]
    unsure = [False] * len(words)
    for i, (start, _, w) in enumerate(words):
        base, before = _base(w), text[:start].rstrip(" \t")
        begins = not before or before[-1] in _SENTENCE_END
        last = _base(words[i - 1][2]) if i else ""
        near = bool(i) and not text[words[i - 1][1]:start].strip(" .")
        if len(w) == 1 or _technical(w):
            continue
        if strict:
            unsure[i] = not (_all_in(w, PRODUCT) or base in STOP)
        elif w[0].isupper():
            unsure[i] = not (_all_in(w, PRODUCT) or begins and _all_in(w, WORDS, STOP)
                             or w.isupper() and len(w) > 3 and _all_in(w, WORDS, STOP)
                             and (i and words[i - 1][2].isupper() or i + 1 < len(words) and words[i + 1][2].isupper())
                             or base in STOP)
            if near and last in _TITLES:
                unsure[i] = True
        else:
            unsure[i] = (base in NAMES or near and last in _LEADS_TO_NAME and len(base) > 2
                         and not _all_in(w, WORDS, PRODUCT, STOP, TECH, _TITLES, _PARTICLES))
    # A word beside one that could be a name: the rest of the name.
    for order in (range(1, len(words)), range(len(words) - 2, -1, -1)):
        for i in order:
            j = i - 1 if order.step > 0 else i + 1
            if unsure[i] or not unsure[j]:
                continue
            a, b = min(i, j), max(i, j)
            gap, w = text[words[a][1]:words[b][0]], words[i][2]
            if gap.strip(" .&'-") or "\n" in gap or _technical(w):
                continue
            base = _base(w)
            if len(w) == 1:
                unsure[i] = w.isupper() and (text[words[i][1]:words[i][1] + 1] == "." or w not in "IA")
            elif base in _PARTICLES and (i + 1 < len(words) and i and unsure[i - 1] and words[i + 1][2][0].isupper()
                                         or not w[0].islower()):
                unsure[i] = True
            elif w[0].isupper() and not w.isupper():
                unsure[i] = base not in STOP and not _all_in(w, PRODUCT)
            else:
                unsure[i] = not _all_in(w, WORDS, PRODUCT, STOP, TECH)
    out, at, i = [], 0, 0
    mark = MARKS["label" if strict else "name"]
    while i < len(words):
        if not unsure[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(words) and unsure[j + 1] and not text[words[j][1]:words[j + 1][0]].strip(" .&'-") \
                and "\n" not in text[words[j][1]:words[j + 1][0]]:
            j += 1
        out.append(text[at:words[i][0]] + mark)
        at, i = words[j][1], j + 1
    return "".join(out) + text[at:]


# --- the values seen on the page ------------------------------------------------------------------


_LEAF = re.compile(r'"((?:[^"\\]|\\.){3,80})"(\s*:)?')
_MAX_KNOWN = 1500


def _known_pattern(values: Iterable[str]) -> Optional["re.Pattern[str]"]:
    found: set[str] = set()
    for raw in values:
        v = " ".join(plain(raw).split()).strip(" .,;:")
        if not 3 <= len(v) <= 80 or not any(ch.isalpha() for ch in v):
            continue
        words = _WORD.findall(v)
        if not words or all(_all_in(w, PRODUCT, STOP, TECH) for w in words):
            continue
        if len(words) == 1 and _all_in(words[0], WORDS):
            continue
        # Ordinary words alone are a name only when written as one.
        if all(_all_in(w, WORDS, PRODUCT, STOP) for w in words) and not all(w[0].isupper() for w in words):
            continue
        found.add(v.lower())
        if 1 < len(words) <= 5:
            found.update(w.lower() for w in words if len(w) > 2 and not _all_in(w, WORDS, PRODUCT, STOP, TECH, _NAME_WORDS))
    if not found:
        return None
    best = sorted(found, key=len, reverse=True)[:_MAX_KNOWN]
    return re.compile(r"(?<![^\W_])(?:" + "|".join(r"\s+".join(re.escape(p) for p in v.split()) for v in best)
                      + r")(?![^\W_])", re.I)


#: Names that are also ordinary words: with a capital letter the guess at names
#: takes them; in small letters they are far more often the word.
_NAME_WORDS = frozenset("""will mark bill grant rose art pat sue jack drew hope faith joy grace frank dean chase rob dot
gene ray guy don may june april dawn best good long day field park page price young king hill wood bell stone brown green
white black gray rich miles carter mason hunter cook baker west north south east summer autumn star sky art""".split())


def known_values(report: dict[str, Any]) -> list[str]:
    """Every value the report carries outside its sentences."""
    ctx = report.get("context") or {}
    state = ctx.get("state") or {}
    out = [report.get(k) or "" for k in ("reporter_name", "reporter_user_name", "reporter_email")]
    out += re.split(r"[._\-@]", report.get("reporter_user_name") or "")
    out += [f.get("value") or "" for f in state.get("fields") or []]
    out += list(state.get("searches") or []) + [state.get("selected") or ""]
    for b in ctx.get("bodies") or []:
        for side in ("sent", "received"):
            key = ""
            for m in _LEAF.finditer(b.get(side) or ""):
                if m.group(2):
                    key = m.group(1)
                elif key not in ("detail", "message", "error", "reason"):
                    out.append(m.group(1).replace("\\n", " ").replace('\\"', '"'))
    return [v for v in out if v][:6000]


# --- the whole report --------------------------------------------------------------------------------


def _stamp(value: Any) -> str:
    s = value.isoformat() if hasattr(value, "isoformat") else str(value or "")
    return s if re.fullmatch(r"\d{4}-\d\d-\d\d[T ][\d:.]+(?:Z|[+\-]\d\d:?\d\d)?", s) else ""


def _as(pattern: str, value: Any) -> str:
    s = str(value or "")
    return s if re.fullmatch(pattern, s) else ""


#: What a cleaned report never carries, said every time.
ALWAYS_WITHHELD = (
    ("The reporter's name, user name and email address", "They do not help to find a defect."),
    ("The support team's internal notes", "They are for the support team and the committee."),
)


def cleaned(report: dict[str, Any], events: Iterable[dict[str, Any]] = (), chapter: str = "") -> dict[str, Any]:
    """The cleaned copy of a stored report, with what was taken out of it."""
    c = Cleaner(known_values(report))
    ctx = report.get("context") or {}
    state, access, form = ctx.get("state") or {}, ctx.get("access") or {}, ctx.get("form") or {}
    for what, why in ALWAYS_WITHHELD:
        c.hold(what, why)
    if report.get("has_screenshot"):
        c.hold("The screenshot", "A picture cannot be cleaned.")
    if ctx.get("recordId"):
        c.hold("The id of the record that was open", "It names one client's record.")
    if state.get("selected"):
        c.hold("The selected row", "It names a record.")
    if state.get("searches"):
        c.hold("What was searched for", "It is often a person's or a company's name.")

    def requests(items: Any, where: str) -> list[dict[str, Any]]:
        return [{k: v for k, v in {
            "at": _stamp(q.get("at")), "kind": _as(r"[a-z\-]{1,20}", q.get("kind")),
            "method": _as(r"[A-Z]{1,7}", q.get("method")), "url": c.path(q.get("url"), where),
            "page": c.path(q.get("page"), where), "status": q.get("status"), "ms": q.get("ms"),
            "message": c.prose(q.get("message"), where)}.items() if v not in ("", None)} for q in items or []]

    out = {
        "full": False, "reference": report["reference"], "kind": report["kind"],
        "status": report.get("status") or "new", "chapter": chapter,
        "title": c.prose(report.get("title"), "The title"),
        "summary": c.prose(report.get("summary"), "The summary"),
        "trying": c.prose(report.get("trying"), "What were you trying to do?"),
        "happened": c.prose(report.get("happened"), "What happened?"),
        "expected": c.prose(report.get("expected"), "What did you expect?"),
        "urgency": central_reports.URGENCY_WORDS.get(report.get("urgency") or "", ""),
        "filedAt": _stamp(report.get("filed_at")), "receivedAt": _stamp(report.get("received_at")),
        "app": c.label(ctx.get("app"), "The application"), "page": c.path(ctx.get("page"), "The page's address"),
        "version": _as(r"\d{1,3}\.\d{1,4}\.\d{1,4}", ctx.get("version")),
        "releaseTag": _as(r"v?\d[\w.\-]{0,30}", ctx.get("releaseTag")),
        "browser": _as(r"[\w ./;:()\-,+]{1,300}", ctx.get("browser")), "pageAgeMs": ctx.get("pageAgeMs"),
        "access": {"teams": [c.label(t, "The reporter's teams") for t in access.get("teams") or []],
                   "isAdmin": bool(access.get("isAdmin")), "training": bool(access.get("training"))},
        "state": {**{k: c.label(state.get(k), "The screen") for k in ("tab", "dialog", "sort") if state.get(k)},
                  "textSize": _as(r"[A-Za-z ]{1,20}", state.get("textSize")),
                  "window": _as(r"[\dx× ,.a-z]{1,20}", state.get("window")),
                  "scroll": _as(r"[\dA-Za-z %,.]{1,30}", state.get("scroll")),
                  "fields": [{"label": c.label(f.get("label"), "What was filled in on the page"),
                              "value": c.value(f.get("value"), "What was filled in on the page")}
                             for f in state.get("fields") or []]},
        "form": {"name": c.label(form.get("name"), "The form"), "field": c.label(form.get("field"), "The form"),
                 "changed": [c.label(x, "The form") for x in form.get("changed") or []],
                 "messages": [c.prose(x, "The form") for x in form.get("messages") or []]},
        "actions": [{"at": _stamp(a.get("at")), "what": c.label(a.get("what"), "What the reporter did"),
                     "detail": c.label(a.get("detail"), "What the reporter did"),
                     "page": c.path(a.get("page"), "What the reporter did")} for a in ctx.get("actions") or []],
        "console": [{"at": _stamp(m.get("at")), "level": _as(r"error|warn", m.get("level")),
                     "message": c.prose(m.get("message"), "The console"), "page": c.path(m.get("page"), "The console")}
                    for m in ctx.get("console") or []],
        "failures": requests(ctx.get("failures"), "Recent problems in the browser"),
        "requests": requests(ctx.get("requests"), "The last requests"),
        "bodies": [{"at": _stamp(b.get("at")), "method": _as(r"[A-Z]{1,7}", b.get("method")),
                    "url": c.path(b.get("url"), "What the page sent and received"), "status": b.get("status"),
                    "ms": b.get("ms"), "sent": c.body(b.get("sent"), "What the page sent"),
                    "received": c.body(b.get("received"), "What the page received")} for b in ctx.get("bodies") or []],
        "conversation": [{"at": _stamp(e.get("at")), "from": "reporter" if e.get("side") == "reporter" else "support",
                          "question": bool((e.get("details") or {}).get("question")),
                          "text": c.prose(e.get("text"), "The conversation")}
                         for e in events if e.get("kind") == "message"],
    }
    out["removed"], out["withheld"] = c.said(), c.withheld
    return out


def other(report: dict[str, Any]) -> dict[str, Any]:
    """Another problem, as far as it takes to recognise a duplicate."""
    c = Cleaner(known_values(report))
    ctx = report.get("context") or {}
    return {"reference": report["reference"], "status": report.get("status") or "new",
            "title": c.prose(report.get("title"), ""), "summary": c.prose(report.get("summary"), ""),
            "app": c.label(ctx.get("app"), ""), "page": c.path(ctx.get("page"), ""),
            "version": _as(r"\d{1,3}\.\d{1,4}\.\d{1,4}", ctx.get("version")),
            "shippedVersion": _as(r"\d{1,3}\.\d{1,4}\.\d{1,4}", report.get("shipped_version")),
            "receivedAt": _stamp(report.get("received_at"))}
