"""Regular Sudoku deductions on a row-major list of 81 candidate sets.

Digits are characters '1' through '9'. Filled cells have empty sets. Each
strategy inspects the supplied candidates without modifying them and returns
the first productive step, or None. Cell indices in steps are zero-based.
"""

from itertools import combinations
from typing import TypedDict


DIGITS = "123456789"
ROWS = tuple(tuple(range(r * 9, r * 9 + 9)) for r in range(9))
COLUMNS = tuple(tuple(range(c, 81, 9)) for c in range(9))
BOXES = tuple(
    tuple(start + dr * 9 + dc for dr in range(3) for dc in range(3))
    for start in (0, 3, 6, 27, 30, 33, 54, 57, 60)
)
LINES = ROWS + COLUMNS
UNITS = LINES + BOXES
PEERS = tuple(
    frozenset(peer for unit in UNITS if cell in unit for peer in unit if peer != cell)
    for cell in range(81)
)

Candidates = list[set[str]]


class Step(TypedDict):
    technique: str
    cells: tuple[int, ...]  # Cells establishing the deduction.
    digits: str
    unit: str | None  # Source unit, e.g. R3, C7, B2 (boxes in row-major order).
    placement: tuple[int, str] | None
    eliminations: tuple[tuple[int, str], ...]  # Explicit removals for non-placement steps.


def _step(technique, cells, digits, unit=None, placement=None, eliminations=()) -> Step:
    return Step(technique=technique, cells=tuple(cells), digits="".join(sorted(digits)),
                unit=unit, placement=placement, eliminations=tuple(eliminations))


def _unit_name(index: int) -> str:
    return f"{'RCB'[index // 9]}{index % 9 + 1}"


def _locations(candidates, unit, digit):
    return tuple(cell for cell in unit if digit in candidates[cell])


def singles(candidates: Candidates) -> Step | None:
    """Find a naked single first, then a digit with just one location in a unit."""
    for cell, options in enumerate(candidates):
        if len(options) == 1:
            digit = next(iter(options))
            return _step("naked_single", (cell,), digit, placement=(cell, digit))
    for index, unit in enumerate(UNITS):
        for digit in DIGITS:
            cells = _locations(candidates, unit, digit)
            if len(cells) == 1:
                return _step("hidden_single", cells, digit, _unit_name(index), (cells[0], digit))
    return None


def _subset(candidates: Candidates, size: int, name: str) -> Step | None:
    minimum = 2 if size == 2 else 1
    # Naked subsets reserve their digits for the selected cells.
    for index, unit in enumerate(UNITS):
        eligible = [cell for cell in unit if minimum <= len(candidates[cell]) <= size]
        for cells in combinations(eligible, size):
            digits = set.union(*(candidates[cell] for cell in cells))
            if len(digits) != size:
                continue
            removals = [(cell, d) for cell in unit if cell not in cells
                        for d in sorted(candidates[cell] & digits)]
            if removals:
                return _step("naked_" + name, cells, digits, _unit_name(index), eliminations=removals)

    # Hidden subsets reserve their cells for the selected digits.
    for index, unit in enumerate(UNITS):
        positions = {d: _locations(candidates, unit, d) for d in DIGITS}
        eligible_digits = [d for d in DIGITS if minimum <= len(positions[d]) <= size]
        for digits in combinations(eligible_digits, size):
            cells = sorted(set().union(*(positions[d] for d in digits)))
            if len(cells) != size:
                continue
            removals = [(cell, d) for cell in cells for d in sorted(candidates[cell].difference(digits))]
            if removals:
                return _step("hidden_" + name, cells, digits, _unit_name(index), eliminations=removals)
    return None


def pairs(candidates: Candidates) -> Step | None:
    """Find a productive naked pair or hidden pair, in that order."""
    return _subset(candidates, 2, "pair")


def triples(candidates: Candidates) -> Step | None:
    """Find a productive naked triple or hidden triple, in that order."""
    return _subset(candidates, 3, "triple")


def _intersection(candidates, source, cells, digit, target, technique):
    if not all(cell in target for cell in cells):
        return None
    removals = [(cell, digit) for cell in target
                if cell not in UNITS[source] and digit in candidates[cell]]
    if removals:
        return _step(technique, cells, digit, _unit_name(source), eliminations=removals)
    return None


def pointing(candidates: Candidates) -> Step | None:
    """From a box, point along a row or column with either two or three cells."""
    for index, box in enumerate(BOXES, start=18):
        for digit in DIGITS:
            cells = _locations(candidates, box, digit)
            if len(cells) in (2, 3):
                row, col = divmod(cells[0], 9)
                technique = "pointing_pair" if len(cells) == 2 else "pointing_triple"
                for line in (ROWS[row], COLUMNS[col]):
                    step = _intersection(candidates, index, cells, digit, line, technique)
                    if step:
                        return step
    return None


def box_line_reduction(candidates: Candidates) -> Step | None:
    """From a row or column, claim a digit in its only possible box."""
    for index, line in enumerate(LINES):
        for digit in DIGITS:
            cells = _locations(candidates, line, digit)
            if len(cells) in (2, 3):
                row, col = divmod(cells[0], 9)
                box = BOXES[3 * (row // 3) + col // 3]
                step = _intersection(candidates, index, cells, digit, box, "box_line_reduction")
                if step:
                    return step
    return None
