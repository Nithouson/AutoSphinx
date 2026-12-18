from random import Random

try:
    from .layout import get_layout
    from .solve import _find_solutions, count_solutions
    from .solve_logical import solve_hard, solve_regular
except ImportError:
    from layout import get_layout
    from solve import _find_solutions, count_solutions
    from solve_logical import solve_hard, solve_regular


def _solved(result: dict, solution: str) -> bool:
    """Check a logical solver result against the known unique solution."""
    if result["status"] == "stalled":
        return False
    if result["status"] != "solved" or result["board"] != solution:
        raise RuntimeError("logical solver disagrees with the verified unique solution")
    return True


def generate_puzzle(
    pattern: str, max_attempts: int = 2000, difficulty: str = "Regular", side: int = 9
) -> dict[str, str | int | None]:
    """Generate a unique puzzle with clues at exactly the 'x' positions.

    Supply `side * side` row-major characters ('x' or '.') and a nonnegative
    attempt limit. `side` must be 6 or 9. Six-by-six boards use 2x3 boxes.
    "None" requires uniqueness alone. "Regular" requires a Regular solve.
    "Hard" (also "hard") requires Regular to stall and Hard to solve the puzzle.
    Hard permits Unique Rectangles after the uniqueness check.
    The result contains status, attempts, puzzle, and solution. On success the
    grids contain `side * side` characters. On failure both are None, and status is
    'impossible' for a proven obstruction or 'exhausted' for a spent budget. Exhausted results also count attempts rejected
    for multiple_solutions, too_easy, and too_hard.
    """
    layout = get_layout(side)
    cell_count = side * side
    if not isinstance(pattern, str) or len(pattern) != cell_count or any(
        cell not in ".x" for cell in pattern
    ):
        raise ValueError(f"pattern must be a {cell_count}-character string of 'x' and '.'")
    if type(max_attempts) is not int or max_attempts < 0:
        raise ValueError("max_attempts must be a nonnegative integer")
    if difficulty not in ("None", "Regular", "Hard"):
        raise ValueError('difficulty must be "None", "Regular", "Hard"')

    rows = [pattern[start:start + side] for start in range(0, cell_count, side)]
    columns = [pattern[column::side] for column in range(side)]
    row_band_has_two_empty = any(
        sum(row == "." * side for row in rows[start:start + layout.box_height]) >= 2
        for start in range(0, side, layout.box_height)
    )
    column_stack_has_two_empty = any(
        sum(column == "." * side for column in columns[start:start + layout.box_width]) >= 2
        for start in range(0, side, layout.box_width)
    )
    minimum_clues = 8 if side == 6 else 17
    if pattern.count("x") < minimum_clues or row_band_has_two_empty or column_stack_has_two_empty:
        return {"status": "impossible", "attempts": 0, "puzzle": None, "solution": None}

    multiple_solutions = 0
    too_easy = 0
    too_hard = 0
    rng = Random()
    for attempt in range(1, max_attempts + 1):
        solution, = _find_solutions("." * cell_count, limit=1, rng=rng, side=side)
        puzzle = "".join(digit if mark == "x" else "." for mark, digit in zip(pattern, solution))
        result = count_solutions(puzzle, side=side)
        if result["status"] == 2:
            multiple_solutions += 1
            continue
        if result["status"] == 0:
            raise RuntimeError("solver rejected a puzzle derived from a completed grid")
        if difficulty != "None":
            regular_solved = _solved(solve_regular(puzzle, side=side), solution)
            if difficulty == "Regular" and not regular_solved:
                too_hard += 1
                continue
            if difficulty == "Hard":
                if regular_solved:
                    too_easy += 1
                    continue
                if not _solved(solve_hard(puzzle, unique_condition=True, side=side), solution):
                    too_hard += 1
                    continue
        return {"status": "success", "attempts": attempt, "puzzle": puzzle, "solution": solution}

    return {
        "status": "exhausted",
        "attempts": max_attempts,
        "puzzle": None,
        "solution": None,
        "multiple_solutions": multiple_solutions,
        "too_easy": too_easy,
        "too_hard": too_hard,
    }
