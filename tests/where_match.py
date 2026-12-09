"""One fake of the CRM's ``where`` for the Analytics tests' fake clients.

Covers the clause types the metrics send, nested ``or`` included, with SQL's
NULL rule: ``notEquals`` never matches an empty value, which is why
core/session_kinds and core/member_kinds add an ``isNull`` arm."""


def matches(r, clause):
    typ, val = clause["type"], clause.get("value")
    if typ == "or":
        return any(matches(r, c) for c in val)
    if typ == "and":
        return all(matches(r, c) for c in val)
    attr = clause.get("attribute")
    have = r.get(attr)
    if typ == "equals":
        return have == val
    if typ == "notEquals":
        return have is not None and have != val
    if typ == "isNull":
        return have is None
    if typ == "isTrue":
        return bool(have)
    if typ == "in":
        return have in set(val)
    if typ == "notIn":
        return have is not None and have not in set(val)
    if typ == "isNotNull":
        return have is not None
    if typ == "isFalse":
        return not have
    if typ == "arrayAnyOf":
        return bool(set(have or []) & set(val))
    if typ == "greaterThan":
        return (have or "") > val if isinstance(val, str) else (have or 0) > val
    if typ == "lessThan":
        return (have or "") < val if isinstance(val, str) else (have or 0) < val
    if typ == "greaterThanOrEquals":
        return (have or "") >= val
    if typ == "lessThanOrEquals":
        return (have or "") <= val
    return True


def where_rows(rows, where):
    return [r for r in rows if all(matches(r, c) for c in where or [])]
