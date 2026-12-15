from random import Random

from mrv import _find_solutions, count_solutions
from solve_logical import solve_hard, solve_regular


def _solved(result: dict, solution: str) -> bool:
    """Check a logical solver result against the known unique solution."""
    if result["status"] == "stalled":
        return False
    if result["status"] != "solved" or result["board"] != solution:
        raise RuntimeError("logical solver disagrees with the verified unique solution")
    return True


def generate_puzzle(
    pattern: str, max_attempts: int = 2000, difficulty: str = "Regular"
) -> dict[str, str | int | None]:
    """Generate a unique puzzle with clues at exactly the 'x' positions.

    Supply 81 row-major characters ('x' or '.') and a nonnegative attempt limit.
    "None" requires uniqueness alone. "Regular" requires a Regular solve.
    "Hard" (also "hard") requires Regular to stall and Hard to solve the puzzle.
    Hard permits Unique Rectangles after the uniqueness check.
    The result contains status, attempts, puzzle, and solution. On success the
    grids are 81-character strings. On failure both are None, and status is
    'impossible' for a proven obstruction or 'exhausted' for a spent budget. Exhausted results also count attempts rejected
    for multiple_solutions, too_easy, and too_hard.
    """
    if not isinstance(pattern, str) or len(pattern) != 81 or any(
        cell not in ".x" for cell in pattern
    ):
        raise ValueError("pattern must be an 81-character string of 'x' and '.'")
    if type(max_attempts) is not int or max_attempts < 0:
        raise ValueError("max_attempts must be a nonnegative integer")
    if difficulty not in ("None", "Regular", "Hard"):
        raise ValueError('difficulty must be "None", "Regular", "Hard"')

    rows = [pattern[start:start + 9] for start in range(0, 81, 9)]
    columns = [pattern[column::9] for column in range(9)]
    # Two unclued rows in a band (or columns in a stack) can be swapped.
    if pattern.count("x") < 17 or any(
        lines[start:start + 3].count("." * 9) >= 2
        for lines in (rows, columns)
        for start in (0, 3, 6)
    ):
        return {"status": "impossible", "attempts": 0, "puzzle": None, "solution": None}

    multiple_solutions = 0
    too_easy = 0
    too_hard = 0
    rng = Random()
    for attempt in range(1, max_attempts + 1):
        solution, = _find_solutions("." * 81, limit=1, rng=rng)
        puzzle = "".join(digit if mark == "x" else "." for mark, digit in zip(pattern, solution))
        result = count_solutions(puzzle)
        if result["status"] == 2:
            multiple_solutions += 1
            continue
        if result["status"] == 0:
            raise RuntimeError("solver rejected a puzzle derived from a completed grid")
        if difficulty != "None":
            regular_solved = _solved(solve_regular(puzzle), solution)
            if difficulty == "Regular" and not regular_solved:
                too_hard += 1
                continue
            if difficulty == "Hard":
                if regular_solved:
                    too_easy += 1
                    continue
                if not _solved(solve_hard(puzzle, unique_condition=True), solution):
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
