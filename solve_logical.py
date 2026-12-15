"""Logical Sudoku solvers for the supported difficulty profiles."""

from functools import partial

from strategies import (
    DIGITS, PEERS, UNITS, Candidates, Step, box_line_reduction, pairs,
    chute_remote_pairs, pointing, quads, rectangle_elimination, singles, swordfish, triples,
    unique_rectangles, w_wing, x_wing, xyz_wing, y_wing,
)


def _contradiction(cells: list[str], candidates: Candidates) -> bool:
    if any(value == "." and not options for value, options in zip(cells, candidates)):
        return True
    for unit in UNITS:
        filled = [cells[cell] for cell in unit if cells[cell] != "."]
        if len(filled) != len(set(filled)):
            return True
        available = set(filled).union(*(candidates[cell] for cell in unit))
        if len(available) != 9:
            return True
    return False


def _cell_label(index: int) -> str:
    row, column = divmod(index, 9)
    return f"R{row + 1}C{column + 1}"


def _trace_step(step: Step) -> dict:
    placement = step["placement"]
    return {
        **step,
        "cells": tuple(_cell_label(cell) for cell in step["cells"]),
        "placement": (_cell_label(placement[0]), placement[1]) if placement else None,
        "eliminations": tuple((_cell_label(cell), digit) for cell, digit in step["eliminations"]),
    }


def solve_regular(board: str) -> dict:
    """Solve an 81-character row-major puzzle using Regular deductions.

    Return status ('solved', 'stalled', or 'contradiction'), the current board,
    and an ordered list of steps. A solved board contains the full solution.
    Steps label cells R1C1 through R9C9. Placements implicitly remove their
    digit from all empty peers. Malformed input raises ValueError.
    """
    return _solve(board, hard=False, unique_condition=False)


def solve_hard(board: str, unique_condition: bool = False) -> dict:
    """Use Regular then Hard techniques. Return status, board, and ordered steps.

    Passing True asserts the puzzle has a unique solution and enables Unique
    Rectangles. The caller supplies this premise.
    """
    if not isinstance(unique_condition, bool):
        raise ValueError("unique_condition must be a boolean")
    return _solve(board, hard=True, unique_condition=unique_condition)


def _solve(board: str, hard: bool, unique_condition: bool) -> dict:
    if not isinstance(board, str) or len(board) != 81 or any(
        cell not in ".123456789" for cell in board
    ):
        raise ValueError("board must be an 81-character string of digits 1-9 and dots")

    cells = list(board)
    candidates = [
        set(DIGITS).difference(cells[peer] for peer in PEERS[cell]) if value == "." else set()
        for cell, value in enumerate(cells)
    ]
    strategies = [singles, pairs, pointing, box_line_reduction, triples]
    if hard:
        strategies.extend((quads, x_wing, y_wing))
        if unique_condition:
            strategies.append(unique_rectangles)
        strategies.extend((swordfish, xyz_wing, partial(chute_remote_pairs, board=cells),
                           rectangle_elimination, w_wing))

    steps = []
    while True:
        if _contradiction(cells, candidates):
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

        steps.append(_trace_step(step))
        if step["placement"] is not None:
            cell, digit = step["placement"]
            cells[cell] = digit
            candidates[cell].clear()
            for peer in PEERS[cell]:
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
