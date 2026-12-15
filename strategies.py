"""Regular and Hard Sudoku deductions on a row-major list of 81 candidate sets.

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



def quads(candidates: Candidates) -> Step | None:
    """Find a productive naked quad or hidden quad, in that order."""
    return _subset(candidates, 4, "quad")


def _eliminate(candidates, technique, cells, digits, targets):
    removals = [(s, d) for s in sorted(targets) for d in sorted(candidates[s].intersection(digits))]
    if removals:
        return _step(technique, cells, digits, eliminations=removals)
    return None


def _fish(candidates, size, technique):
    for lines in (ROWS, COLUMNS):
        for digit in DIGITS:
            positions = [{j for j, s in enumerate(line) if digit in candidates[s]} for line in lines]
            eligible = [i for i, places in enumerate(positions) if 2 <= len(places) <= size]
            for bases in combinations(eligible, size):
                covers = set.union(*(positions[i] for i in bases))
                if len(covers) != size:
                    continue
                cells = sorted(lines[i][j] for i in bases for j in positions[i])
                targets = [line[j] for i, line in enumerate(lines) if i not in bases for j in covers]
                step = _eliminate(candidates, technique, cells, digit, targets)
                if step:
                    return step
    return None


def x_wing(candidates: Candidates) -> Step | None:
    """Find a basic two-line fish in rows or columns."""
    return _fish(candidates, 2, "x_wing")


def swordfish(candidates: Candidates) -> Step | None:
    """Find a basic three-line fish in rows or columns."""
    return _fish(candidates, 3, "swordfish")


def _wing(candidates, pivot_size, technique):
    for pivot, options in enumerate(candidates):
        if len(options) != pivot_size:
            continue
        wings = [s for s in sorted(PEERS[pivot]) if len(candidates[s]) == 2]
        for a, b in combinations(wings, 2):
            left, right = candidates[a], candidates[b]
            shared = left & right
            if len(shared) != 1:
                continue
            pivot_digits = left ^ right if pivot_size == 2 else left | right
            if options != pivot_digits:
                continue
            targets = (PEERS[a] & PEERS[b]) - {pivot}
            if pivot_size == 3:
                targets &= PEERS[pivot]
            step = _eliminate(candidates, technique, (pivot, a, b), shared, targets)
            if step:
                return step
    return None


def y_wing(candidates: Candidates) -> Step | None:
    """XY pivot with XZ and YZ wings. Targets must see both wings."""
    return _wing(candidates, 2, "y_wing")


def xyz_wing(candidates: Candidates) -> Step | None:
    """XYZ pivot with XZ and YZ wings. Targets must see all three cells."""
    return _wing(candidates, 3, "xyz_wing")


def _box_index(cell):
    row, col = divmod(cell, 9)
    return 3 * (row // 3) + col // 3


# Cross a band boundary or a stack boundary, never both, to span exactly two boxes.
_RECTANGLES = tuple(
    (9 * r + c, 9 * r + d, 9 * s + c, 9 * s + d)
    for r, s in combinations(range(9), 2)
    for c, d in combinations(range(9), 2)
    if (r // 3 == s // 3) != (c // 3 == d // 3)
)


def _rectangle_step(candidates, corners, pair):
    roofs = [s for s in corners if candidates[s] != pair]
    if not roofs:
        return None
    if len(roofs) == 1:
        return _eliminate(candidates, "unique_rectangle_1", corners, pair, roofs)

    extras = set.union(*(candidates[s] - pair for s in roofs))
    if len(extras) == 1:
        targets = frozenset.intersection(*(PEERS[s] for s in roofs)).difference(corners)
        if len(roofs) > 2 or roofs[1] not in PEERS[roofs[0]]:
            subtype = "2c"
        elif _box_index(roofs[0]) == _box_index(roofs[1]):
            subtype = "2"
        else:
            subtype = "2b"
        step = _eliminate(candidates, "unique_rectangle_" + subtype, corners, extras, targets)
        if step:
            return step

    if len(roofs) == 2:
        for index, unit in enumerate(UNITS):
            if not all(s in unit for s in roofs):
                continue
            outside = [s for s in unit if s not in roofs and candidates[s] & pair]
            if len(outside) == 1:
                cell = outside[0]
                removals = [(cell, d) for d in sorted(candidates[cell] - pair)]
                if removals:
                    return _step("unique_rectangle_2d", corners, pair, _unit_name(index),
                                 eliminations=removals)
    return None


def unique_rectangles(candidates: Candidates) -> Step | None:
    """Types 1, 2, 2B, 2C and 2D. Caller must establish or assume uniqueness."""
    for corners in _RECTANGLES:
        # All supported types have at least one unextended two-digit floor cell.
        pair = next((candidates[s] for s in corners if len(candidates[s]) == 2), None)
        if pair is not None and all(pair <= candidates[s] for s in corners):
            step = _rectangle_step(candidates, corners, pair)
            if step:
                return step
    return None


def chute_remote_pairs(candidates: Candidates, board) -> Step | None:
    """Use current board values for filled cells, whose candidate sets are empty."""
    bivalue = [s for s, options in enumerate(candidates) if len(options) == 2]
    for a, b in combinations(bivalue, 2):
        pair = candidates[a]
        if pair != candidates[b] or b in PEERS[a]:
            continue
        box_a, box_b = _box_index(a), _box_index(b)
        if box_a // 3 == box_b // 3:
            lines, i, j = ROWS, a // 9, b // 9
            boxes = range(3 * (box_a // 3), 3 * (box_a // 3) + 3)
        elif box_a % 3 == box_b % 3:
            lines, i, j = COLUMNS, a % 9, b % 9
            boxes = range(box_a % 3, 9, 3)
        else:
            continue

        third_box, = set(boxes) - {box_a, box_b}
        first = 3 * (i // 3)
        third_line, = set(range(first, first + 3)) - {i, j}
        segment = sorted(set(lines[third_line]).intersection(BOXES[third_box]))
        available = {board[s] for s in segment}.union(*(candidates[s] for s in segment))
        absent = pair - available
        if not absent:
            continue
        targets = PEERS[a] & PEERS[b]
        if len(absent) == 2:
            # Opposite endpoints also exclude both digits in their own box-line segments.
            targets |= set(lines[i]).intersection(BOXES[box_a]) - {a}
            targets |= set(lines[j]).intersection(BOXES[box_b]) - {b}
            removed = pair
        else:
            removed = pair - absent
        step = _eliminate(candidates, "chute_remote_pairs", (a, b, *segment), removed, targets)
        if step:
            return step
    return None



def rectangle_elimination(candidates: Candidates) -> Step | None:
    """Find a line conjugate pair whose forced wing empties the fourth box."""
    for digit in DIGITS:
        for index, line in enumerate(LINES):
            pair = _locations(candidates, line, digit)
            if len(pair) != 2 or _box_index(pair[0]) == _box_index(pair[1]):
                continue
            for hinge, wing in (pair, pair[::-1]):
                horizontal = index < 9
                cross = COLUMNS[hinge % 9] if horizontal else ROWS[hinge // 9]
                cross_places = _locations(candidates, cross, digit)
                targets = []
                witnesses = {hinge, wing}
                for target in cross_places:
                    if _box_index(target) == _box_index(hinge):
                        continue
                    if horizontal:
                        corner = target // 9 * 9 + wing % 9
                    else:
                        corner = wing // 9 * 9 + target % 9
                    places = _locations(candidates, BOXES[_box_index(corner)], digit)
                    if places and all(s in PEERS[target] or s in PEERS[wing] for s in places):
                        targets.append(target)
                        witnesses.update(places)
                        if len(cross_places) == 2:
                            targets.append(wing)
                if targets:
                    # List the hinge and forced wing first, followed by the box evidence.
                    cells = (hinge, wing, *sorted(witnesses - {hinge, wing}))
                    return _step("rectangle_elimination", cells, digit, _unit_name(index),
                                 eliminations=[(s, digit) for s in targets])
    return None


def w_wing(candidates: Candidates) -> Step | None:
    """Find a single W-Wing, a four-cell remote pair, or a split double."""
    bivalue = [s for s, options in enumerate(candidates) if len(options) == 2]
    links = {digit: [] for digit in DIGITS}
    for index, unit in enumerate(UNITS):
        for digit in DIGITS:
            places = _locations(candidates, unit, digit)
            if len(places) == 2:
                links[digit].append((*places, _unit_name(index)))

    # Two identical bivalue peers must split their digits. They supply a
    # strong link on each digit even with other candidates in their unit.
    for a, b in combinations(bivalue, 2):
        if b in PEERS[a] and candidates[a] == candidates[b]:
            for digit in candidates[a]:
                links[digit].append((a, b, None))

    for left, right in combinations(bivalue, 2):
        pair = candidates[left]
        if right in PEERS[left] or candidates[right] != pair:
            continue
        targets = sorted(PEERS[left] & PEERS[right])
        removals = []
        witnesses = [left, right]
        units = []
        x, y = sorted(pair)
        for bridge, removed in ((x, y), (y, x)):
            affected = [(s, removed) for s in targets if removed in candidates[s]]
            if not affected:
                continue
            for a, b, unit in links[bridge]:
                if left in (a, b) or right in (a, b):
                    continue
                if b in PEERS[left] and a in PEERS[right]:
                    a, b = b, a
                if a in PEERS[left] and b in PEERS[right]:
                    witnesses.extend((a, b))
                    units.append(unit)
                    removals.extend(affected)
                    break
        if removals:
            unit = units[0] if len(set(units)) == 1 else None
            return _step("w_wing", dict.fromkeys(witnesses), pair, unit,
                         eliminations=sorted(removals))
    return None
