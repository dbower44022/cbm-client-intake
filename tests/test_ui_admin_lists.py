"""Client Administration's engagement list and Mentor Administration's roster
follow UI-31 under UI_GRIDS (v0.443.0): filters first, chips with Clear
filters, a forgiving search with highlighting and Clear, a named count, the
member's memory, and UI-29's nothing-found line."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSIGN = (ROOT / "assignments" / "frontend" / "app.js").read_text()
MA = (ROOT / "mentoradmin" / "frontend" / "app.js").read_text()
ROUTER = (ROOT / "assignments" / "router.py").read_text()


def test_client_administration_list():
    for text in ("CBMGrid.filterChips(", "CBMGrid.matches(engHaystack(e), engQuery)", "CBMGrid.highlightRow(",
                 "engGrid.saveFilters({ statuses:", '"engagement|engagements"', '"Clear search"', '"Clear filters"'):
        assert text in ASSIGN, text
    assert '"allTotal": all_total' in ROUTER


def test_mentor_administration_roster():
    for text in ("controls.appendChild(search);", "CBMGrid.filterChips(", "CBMGrid.rowMatches(", "CBMGrid.highlightRow(",
                 "rosterGrid.saveFilters({ status:", '"mentor|mentors"', '"Clear search"', '"Clear filters"'):
        assert text in MA, text


def test_available_mentors_list():
    for text in ('cap.appendChild(new Option("Capacity: Any", ""))', "controls.appendChild(search);",
                 "mentorGrid.saveFilters(f)", "CBMGrid.rowMatches(tr, words)", 'label: "Capacity: Has capacity"',
                 "if (uiOn()) mfAfterRows(pool.length);"):
        assert text in ASSIGN, text


def test_submission_admin_lists():
    ops = (ROOT / "ops" / "frontend" / "app.js").read_text()
    for text in ("controls.insertBefore(search, anchor);", "CBMGrid.filterChips(", "CBMGrid.matches(", "CBMGrid.highlightRow(",
                 "subGrid.saveFilters({ intake:", '"submission|submissions"', '"thread|threads"', 'anchor.classList.add("ui-summary")'):
        assert text in ops, text
