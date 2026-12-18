"""Regular and Hard Sudoku deductions on row-major candidate sets.

Digits are characters '1' through '6' or '1' through '9'. Filled cells have
empty sets. Each strategy inspects candidates without modifying them.
"""

from itertools import combinations
from functools import lru_cache
from typing import TypedDict

try:
    from .layout import SudokuLayout, get_layout
except ImportError:
    from layout import SudokuLayout, get_layout

_DEFAULT = get_layout(9)
DIGITS = _DEFAULT.digits
ROWS = _DEFAULT.rows
COLUMNS = _DEFAULT.columns
BOXES = _DEFAULT.boxes
LINES = _DEFAULT.lines
UNITS = _DEFAULT.units
PEERS = _DEFAULT.peers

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


def _unit_name(index: int, layout: SudokuLayout = _DEFAULT) -> str:
    return layout.unit_name(index)


def _locations(candidates, unit, digit):
    return tuple(cell for cell in unit if digit in candidates[cell])


def singles(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a naked single first, then a digit with just one location in a unit."""
    for cell, options in enumerate(candidates):
        if len(options) == 1:
            digit = next(iter(options))
            return _step("naked_single", (cell,), digit, placement=(cell, digit))
    for index, unit in enumerate(layout.units):
        for digit in layout.digits:
            cells = _locations(candidates, unit, digit)
            if len(cells) == 1:
                return _step("hidden_single", cells, digit, _unit_name(index, layout), (cells[0], digit))
    return None


def _subset(candidates: Candidates, size: int, name: str, layout: SudokuLayout) -> Step | None:
    minimum = 2 if size == 2 else 1
    # Naked subsets reserve their digits for the selected cells.
    for index, unit in enumerate(layout.units):
        eligible = [cell for cell in unit if minimum <= len(candidates[cell]) <= size]
        for cells in combinations(eligible, size):
            digits = set.union(*(candidates[cell] for cell in cells))
            if len(digits) != size:
                continue
            removals = [(cell, d) for cell in unit if cell not in cells
                        for d in sorted(candidates[cell] & digits)]
            if removals:
                return _step("naked_" + name, cells, digits, _unit_name(index, layout), eliminations=removals)

    # Hidden subsets reserve their cells for the selected digits.
    for index, unit in enumerate(layout.units):
        positions = {d: _locations(candidates, unit, d) for d in layout.digits}
        eligible_digits = [d for d in layout.digits if minimum <= len(positions[d]) <= size]
        for digits in combinations(eligible_digits, size):
            cells = sorted(set().union(*(positions[d] for d in digits)))
            if len(cells) != size:
                continue
            removals = [(cell, d) for cell in cells for d in sorted(candidates[cell].difference(digits))]
            if removals:
                return _step("hidden_" + name, cells, digits, _unit_name(index, layout), eliminations=removals)
    return None


def pairs(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a productive naked pair or hidden pair, in that order."""
    return _subset(candidates, 2, "pair", layout)


def triples(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a productive naked triple or hidden triple, in that order."""
    return _subset(candidates, 3, "triple", layout)


def _intersection(candidates, source, cells, digit, target, technique, layout):
    if not all(cell in target for cell in cells):
        return None
    removals = [(cell, digit) for cell in target
                if cell not in layout.units[source] and digit in candidates[cell]]
    if removals:
        return _step(technique, cells, digit, _unit_name(source, layout), eliminations=removals)
    return None


def pointing(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """From a box, point along a row or column with either two or three cells."""
    for index, box in enumerate(layout.boxes, start=2 * layout.side):
        for digit in layout.digits:
            cells = _locations(candidates, box, digit)
            if len(cells) in (2, 3):
                row, col = divmod(cells[0], layout.side)
                technique = "pointing_pair" if len(cells) == 2 else "pointing_triple"
                for line in (layout.rows[row], layout.columns[col]):
                    step = _intersection(candidates, index, cells, digit, line, technique, layout)
                    if step:
                        return step
    return None


def box_line_reduction(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """From a row or column, claim a digit in its only possible box."""
    for index, line in enumerate(layout.lines):
        for digit in layout.digits:
            cells = _locations(candidates, line, digit)
            if len(cells) in (2, 3):
                box = layout.boxes[layout.box_index(cells[0])]
                step = _intersection(candidates, index, cells, digit, box, "box_line_reduction", layout)
                if step:
                    return step
    return None



def quads(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a productive naked quad or hidden quad, in that order."""
    return _subset(candidates, 4, "quad", layout)


def _eliminate(candidates, technique, cells, digits, targets):
    removals = [(s, d) for s in sorted(targets) for d in sorted(candidates[s].intersection(digits))]
    if removals:
        return _step(technique, cells, digits, eliminations=removals)
    return None


def _fish(candidates, size, technique, layout):
    for lines in (layout.rows, layout.columns):
        for digit in layout.digits:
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


def x_wing(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a basic two-line fish in rows or columns."""
    return _fish(candidates, 2, "x_wing", layout)


def swordfish(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a basic three-line fish in rows or columns."""
    return _fish(candidates, 3, "swordfish", layout)


def _wing(candidates, pivot_size, technique, layout):
    for pivot, options in enumerate(candidates):
        if len(options) != pivot_size:
            continue
        wings = [s for s in sorted(layout.peers[pivot]) if len(candidates[s]) == 2]
        for a, b in combinations(wings, 2):
            left, right = candidates[a], candidates[b]
            shared = left & right
            if len(shared) != 1:
                continue
            pivot_digits = left ^ right if pivot_size == 2 else left | right
            if options != pivot_digits:
                continue
            targets = (layout.peers[a] & layout.peers[b]) - {pivot}
            if pivot_size == 3:
                targets &= layout.peers[pivot]
            step = _eliminate(candidates, technique, (pivot, a, b), shared, targets)
            if step:
                return step
    return None


def y_wing(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """XY pivot with XZ and YZ wings. Targets must see both wings."""
    return _wing(candidates, 2, "y_wing", layout)


def xyz_wing(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """XYZ pivot with XZ and YZ wings. Targets must see all three cells."""
    return _wing(candidates, 3, "xyz_wing", layout)


def _box_index(cell, layout):
    return layout.box_index(cell)


@lru_cache(maxsize=2)
def _rectangles(layout):
    rectangles = []
    for r, s in combinations(range(layout.side), 2):
        for c, d in combinations(range(layout.side), 2):
            corners = (r * layout.side + c, r * layout.side + d,
                       s * layout.side + c, s * layout.side + d)
            if len({_box_index(cell, layout) for cell in corners}) == 2:
                rectangles.append(corners)
    return tuple(rectangles)


def _rectangle_step(candidates, corners, pair, layout):
    roofs = [s for s in corners if candidates[s] != pair]
    if not roofs:
        return None
    if len(roofs) == 1:
        return _eliminate(candidates, "unique_rectangle_1", corners, pair, roofs)

    extras = set.union(*(candidates[s] - pair for s in roofs))
    if len(extras) == 1:
        targets = frozenset.intersection(*(layout.peers[s] for s in roofs)).difference(corners)
        if len(roofs) > 2 or roofs[1] not in layout.peers[roofs[0]]:
            subtype = "2c"
        elif _box_index(roofs[0], layout) == _box_index(roofs[1], layout):
            subtype = "2"
        else:
            subtype = "2b"
        step = _eliminate(candidates, "unique_rectangle_" + subtype, corners, extras, targets)
        if step:
            return step

    if len(roofs) == 2:
        for index, unit in enumerate(layout.units):
            if not all(s in unit for s in roofs):
                continue
            outside = [s for s in unit if s not in roofs and candidates[s] & pair]
            if len(outside) == 1:
                cell = outside[0]
                removals = [(cell, d) for d in sorted(candidates[cell] - pair)]
                if removals:
                    return _step("unique_rectangle_2d", corners, pair, _unit_name(index, layout),
                                 eliminations=removals)
    return None


def unique_rectangles(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Types 1, 2, 2B, 2C and 2D. Caller must establish or assume uniqueness."""
    for corners in _rectangles(layout):
        # All supported types have at least one unextended two-digit floor cell.
        pair = next((candidates[s] for s in corners if len(candidates[s]) == 2), None)
        if pair is not None and all(pair <= candidates[s] for s in corners):
            step = _rectangle_step(candidates, corners, pair, layout)
            if step:
                return step
    return None


def chute_remote_pairs(
    candidates: Candidates, board, layout: SudokuLayout = _DEFAULT
) -> Step | None:
    """Use current board values for filled cells, whose candidate sets are empty."""
    bivalue = [s for s, options in enumerate(candidates) if len(options) == 2]
    for a, b in combinations(bivalue, 2):
        pair = candidates[a]
        if pair != candidates[b] or b in layout.peers[a]:
            continue
        box_a, box_b = _box_index(a, layout), _box_index(b, layout)
        box_columns = layout.side // layout.box_width
        box_rows = layout.side // layout.box_height
        box_row_a, box_column_a = divmod(box_a, box_columns)
        box_row_b, box_column_b = divmod(box_b, box_columns)

        if (box_row_a == box_row_b and box_column_a != box_column_b
                and layout.box_height == box_columns == 3):
            lines, i, j = layout.rows, a // layout.side, b // layout.side
            boxes = range(box_row_a * box_columns, (box_row_a + 1) * box_columns)
            line_group_start = layout.box_height * (i // layout.box_height)
        elif (box_column_a == box_column_b and box_row_a != box_row_b
              and layout.box_width == box_rows == 3):
            lines, i, j = layout.columns, a % layout.side, b % layout.side
            boxes = range(box_column_a, len(layout.boxes), box_columns)
            line_group_start = layout.box_width * (i // layout.box_width)
        else:
            continue

        third_box, = set(boxes) - {box_a, box_b}
        third_line, = set(range(line_group_start, line_group_start + 3)) - {i, j}
        segment = sorted(set(lines[third_line]).intersection(layout.boxes[third_box]))
        available = {board[s] for s in segment}.union(*(candidates[s] for s in segment))
        absent = pair - available
        if not absent:
            continue
        targets = layout.peers[a] & layout.peers[b]
        if len(absent) == 2:
            # Opposite endpoints also exclude both digits in their own box-line segments.
            targets |= set(lines[i]).intersection(layout.boxes[box_a]) - {a}
            targets |= set(lines[j]).intersection(layout.boxes[box_b]) - {b}
            removed = pair
        else:
            removed = pair - absent
        step = _eliminate(candidates, "chute_remote_pairs", (a, b, *segment), removed, targets)
        if step:
            return step
    return None



def rectangle_elimination(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a line conjugate pair whose forced wing empties the fourth box."""
    for digit in layout.digits:
        for index, line in enumerate(layout.lines):
            pair = _locations(candidates, line, digit)
            if len(pair) != 2 or _box_index(pair[0], layout) == _box_index(pair[1], layout):
                continue
            for hinge, wing in (pair, pair[::-1]):
                horizontal = index < layout.side
                cross = layout.columns[hinge % layout.side] if horizontal else layout.rows[hinge // layout.side]
                cross_places = _locations(candidates, cross, digit)
                targets = []
                witnesses = {hinge, wing}
                for target in cross_places:
                    if _box_index(target, layout) == _box_index(hinge, layout):
                        continue
                    if horizontal:
                        corner = target // layout.side * layout.side + wing % layout.side
                    else:
                        corner = wing // layout.side * layout.side + target % layout.side
                    places = _locations(candidates, layout.boxes[_box_index(corner, layout)], digit)
                    if places and all(s in layout.peers[target] or s in layout.peers[wing] for s in places):
                        targets.append(target)
                        witnesses.update(places)
                        if len(cross_places) == 2:
                            targets.append(wing)
                if targets:
                    # List the hinge and forced wing first, followed by the box evidence.
                    cells = (hinge, wing, *sorted(witnesses - {hinge, wing}))
                    return _step("rectangle_elimination", cells, digit, _unit_name(index, layout),
                                 eliminations=[(s, digit) for s in targets])
    return None


def w_wing(candidates: Candidates, layout: SudokuLayout = _DEFAULT) -> Step | None:
    """Find a single W-Wing, a four-cell remote pair, or a split double."""
    bivalue = [s for s, options in enumerate(candidates) if len(options) == 2]
    links = {digit: [] for digit in layout.digits}
    for index, unit in enumerate(layout.units):
        for digit in layout.digits:
            places = _locations(candidates, unit, digit)
            if len(places) == 2:
                links[digit].append((*places, _unit_name(index, layout)))

    # Two identical bivalue peers must split their digits. They supply a
    # strong link on each digit even with other candidates in their unit.
    for a, b in combinations(bivalue, 2):
        if b in layout.peers[a] and candidates[a] == candidates[b]:
            for digit in candidates[a]:
                links[digit].append((a, b, None))

    for left, right in combinations(bivalue, 2):
        pair = candidates[left]
        if right in layout.peers[left] or candidates[right] != pair:
            continue
        targets = sorted(layout.peers[left] & layout.peers[right])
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
                if b in layout.peers[left] and a in layout.peers[right]:
                    a, b = b, a
                if a in layout.peers[left] and b in layout.peers[right]:
                    witnesses.extend((a, b))
                    units.append(unit)
                    removals.extend(affected)
                    break
        if removals:
            unit = units[0] if len(set(units)) == 1 else None
            return _step("w_wing", dict.fromkeys(witnesses), pair, unit,
                         eliminations=sorted(removals))
    return None
