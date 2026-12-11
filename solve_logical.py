"""Logical Sudoku solvers for the supported difficulty profiles."""

from strategies import (
    DIGITS, PEERS, UNITS, Candidates, Step, box_line_reduction, pairs,
    pointing, singles, triples,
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
    if not isinstance(board, str) or len(board) != 81 or any(
        cell not in ".123456789" for cell in board
    ):
        raise ValueError("board must be an 81-character string of digits 1-9 and dots")

    cells = list(board)
    candidates = [
        set(DIGITS).difference(cells[peer] for peer in PEERS[cell]) if value == "." else set()
        for cell, value in enumerate(cells)
    ]
    steps = []
    while True:
        if _contradiction(cells, candidates):
            status = "contradiction"
            break
        if "." not in cells:
            status = "solved"
            break
        for strategy in (singles, pairs, pointing, box_line_reduction, triples):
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


def solve_hard(board: str) -> dict:
    """Reserved for the Hard profile, with the same result format as solve_regular."""
    raise NotImplementedError("The Hard difficulty solver is not implemented yet")
