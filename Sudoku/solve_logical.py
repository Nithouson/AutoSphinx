"""Logical Sudoku solvers for the supported difficulty profiles."""

from functools import partial

try:
    from .layout import SudokuLayout, get_layout
    from .strategies import (
        Candidates, Step, box_line_reduction, chute_remote_pairs, pairs, pointing,
        quads, rectangle_elimination, singles, swordfish, triples,
        unique_rectangles, w_wing, x_wing, xyz_wing, y_wing,
    )
except ImportError:
    from layout import SudokuLayout, get_layout
    from strategies import (
        Candidates, Step, box_line_reduction, chute_remote_pairs, pairs, pointing,
        quads, rectangle_elimination, singles, swordfish, triples,
        unique_rectangles, w_wing, x_wing, xyz_wing, y_wing,
    )


def _contradiction(cells: list[str], candidates: Candidates, layout: SudokuLayout) -> bool:
    if any(value == "." and not options for value, options in zip(cells, candidates)):
        return True
    for unit in layout.units:
        filled = [cells[cell] for cell in unit if cells[cell] != "."]
        if len(filled) != len(set(filled)):
            return True
        available = set(filled).union(*(candidates[cell] for cell in unit))
        if len(available) != layout.side:
            return True
    return False


def _cell_label(index: int, side: int) -> str:
    row, column = divmod(index, side)
    return f"R{row + 1}C{column + 1}"


def _trace_step(step: Step, side: int) -> dict:
    placement = step["placement"]
    return {
        **step,
        "cells": tuple(_cell_label(cell, side) for cell in step["cells"]),
        "placement": (_cell_label(placement[0], side), placement[1]) if placement else None,
        "eliminations": tuple((_cell_label(cell, side), digit) for cell, digit in step["eliminations"]),
    }


def solve_regular(board: str, side: int = 9) -> dict:
    """Solve a 6x6 or 9x9 row-major puzzle using Regular deductions.

    Return status ('solved', 'stalled', or 'contradiction'), the current board,
    and an ordered list of steps. A solved board contains the full solution.
    Steps use labels such as R1C1. Placements implicitly remove their digit
    from all empty peers. Malformed input raises ValueError.
    """
    return _solve(board, hard=False, unique_condition=False, side=side)


def solve_hard(board: str, unique_condition: bool = False, side: int = 9) -> dict:
    """Use Regular then Hard techniques. Return status, board, and ordered steps.

    Passing True asserts the puzzle has a unique solution and enables Unique
    Rectangles. The caller supplies this premise.
    """
    if not isinstance(unique_condition, bool):
        raise ValueError("unique_condition must be a boolean")
    return _solve(board, hard=True, unique_condition=unique_condition, side=side)


def _solve(board: str, hard: bool, unique_condition: bool, side: int) -> dict:
    layout = get_layout(side)
    if not isinstance(board, str) or len(board) != side * side or any(
        cell not in "." + layout.digits for cell in board
    ):
        raise ValueError(f"board must be a {side * side}-character string of digits 1-{side} and dots")

    cells = list(board)
    candidates = [
        set(layout.digits).difference(cells[peer] for peer in layout.peers[cell]) if value == "." else set()
        for cell, value in enumerate(cells)
    ]
    strategies = [
        partial(strategy, layout=layout)
        for strategy in (singles, pairs, pointing, box_line_reduction, triples)
    ]
    if hard:
        strategies.extend(partial(strategy, layout=layout) for strategy in (quads, x_wing, y_wing))
        if unique_condition:
            strategies.append(partial(unique_rectangles, layout=layout))
        strategies.extend(
            partial(strategy, layout=layout)
            for strategy in (swordfish, xyz_wing, rectangle_elimination, w_wing)
        )
        strategies.insert(
            -2, partial(chute_remote_pairs, board=cells, layout=layout)
        )

    steps = []
    while True:
        if _contradiction(cells, candidates, layout):
            status = "contradiction"
            break
        if "." not in cells:
            status = "solved"
            break
        for strategy in strategies:
            step = strategy(candidates)
            if step is not None:
                break
        else:
            status = "stalled"
            break

        steps.append(_trace_step(step, side))
        if step["placement"] is not None:
            cell, digit = step["placement"]
            cells[cell] = digit
            candidates[cell].clear()
            for peer in layout.peers[cell]:
                candidates[peer].discard(digit)
        else:
            for cell, digit in step["eliminations"]:
                candidates[cell].remove(digit)

    return {"status": status, "board": "".join(cells), "steps": steps}


def _deduction_text(step: dict) -> list[str]:
    technique = step["technique"]
    cells = step["cells"]
    locations = ", ".join(cells)
    digits = step["digits"]
    unit = step["unit"]
    if unit:
        kind = {"R": "row", "C": "column", "B": "box"}[unit[0]]
        unit = f"{kind} {unit[1:]}"
    if step["placement"]:
        cell, digit = step["placement"]
        context = f"  ({unit})" if unit else ""
        return [f"{cell} = {digit}{context}"]

    group = "{" + ",".join(digits) + "}"
    if technique.startswith(("naked_", "hidden_")):
        reason = f"In {unit}, {locations} reserve {group}."
    elif technique in ("pointing_pair", "pointing_triple", "box_line_reduction"):
        reason = f"In {unit}, only {locations} can hold {digits}."
    elif technique in ("x_wing", "swordfish"):
        rows = sorted({cell[1] for cell in cells})
        columns = sorted({cell[3] for cell in cells})
        if step["eliminations"][0][0][1] in rows:
            reason = f"Columns {', '.join(columns)} confine {digits} to rows {', '.join(rows)}."
        else:
            reason = f"Rows {', '.join(rows)} confine {digits} to columns {', '.join(columns)}."
    elif technique in ("y_wing", "xyz_wing"):
        reason = f"Pivot {cells[0]} with wings {cells[1]} and {cells[2]}."
    elif technique == "w_wing":
        reason = (f"Wings {cells[0]} and {cells[1]} both hold candidates {group}. "
                  f"Bridge cells: {', '.join(cells[2:])}.")
    elif technique == "rectangle_elimination":
        reason = (f"In {unit}, {digits} is confined to {cells[0]} and {cells[1]}. "
                  f"Opposite box candidates: {', '.join(cells[2:])}.")
    elif technique == "chute_remote_pairs":
        reason = f"Remote pair at {cells[0]} and {cells[1]}. Chute segment: {', '.join(cells[2:])}."
    else:
        reason = f"Rectangle corners: {locations}." if technique.startswith("unique_rectangle_") else locations
        if unit:
            reason += f" Source unit: {unit}."

    targets = {}
    for cell, digit in step["eliminations"]:
        targets.setdefault(digit, []).append(cell)
    return [reason] + [f"Remove {digit} from {', '.join(cells)}." for digit, cells in targets.items()]


def format_solve_path(result: dict) -> str:
    """Format a solve_regular or solve_hard result as a numbered plain-text path."""
    names = {"x_wing": "X-Wing", "y_wing": "Y-Wing", "xyz_wing": "XYZ-Wing",
             "w_wing": "W-Wing", "box_line_reduction": "Box/line reduction"}
    steps = result["steps"]
    rows = []
    for number, step in enumerate(steps, 1):
        technique = step["technique"]
        name = names.get(technique, technique.replace("_", " ").capitalize())
        rows.append((number, name, _deduction_text(step)))

    lines = [f"Status: {result['status']}", f"Board: {result['board']}", "",
             f"Full solve path ({len(steps)} steps)"]
    if rows:
        width = max(len("Technique"), max(len(name) for _, name, _ in rows))
        lines.append(f"{'#':>3}  {'Technique':<{width}}  Deduction")
        for number, name, deduction in rows:
            lines.append(f"{number:>3}  {name:<{width}}  {deduction[0]}")
            lines.extend(" " * (width + 7) + detail for detail in deduction[1:])
    return "\n".join(lines)
