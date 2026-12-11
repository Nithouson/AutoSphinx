from random import Random

from mrv import _find_solutions, count_solutions
from solve_logical import solve_hard, solve_regular


def generate_puzzle(
    pattern: str, max_attempts: int = 1000, difficulty: str = "Regular"
) -> dict[str, str | int | None]:
    """Generate a unique puzzle with clues at exactly the 'x' positions.

    Supply 81 row-major characters ('x' or '.') and a nonnegative attempt limit.
    difficulty is "None" for uniqueness alone, or "Regular" or "Hard" to
    require completion by the corresponding logical solver. The Hard solver
    currently raises NotImplementedError when called on a unique candidate.
    The result contains status, attempts, puzzle, and solution. On success the
    grids are 81-character strings. On failure both are None, and status is
    'impossible' for a proven obstruction or 'exhausted' for a spent budget.
    """
    if not isinstance(pattern, str) or len(pattern) != 81 or any(
        cell not in ".x" for cell in pattern
    ):
        raise ValueError("pattern must be an 81-character string of 'x' and '.'")
    if type(max_attempts) is not int or max_attempts < 0:
        raise ValueError("max_attempts must be a nonnegative integer")
    solvers = {"None": None, "Regular": solve_regular, "Hard": solve_hard}
    if not isinstance(difficulty, str) or difficulty not in solvers:
        raise ValueError('difficulty must be "None", "Regular", or "Hard"')
    logical_solver = solvers[difficulty]

    rows = [pattern[start:start + 9] for start in range(0, 81, 9)]
    columns = [pattern[column::9] for column in range(9)]
    # Two unclued rows in a band (or columns in a stack) can be swapped.
    if pattern.count("x") < 17 or any(
        lines[start:start + 3].count("." * 9) >= 2
        for lines in (rows, columns)
        for start in (0, 3, 6)
    ):
        return {"status": "impossible", "attempts": 0, "puzzle": None, "solution": None}

    rng = Random()
    for attempt in range(1, max_attempts + 1):
        solution, = _find_solutions("." * 81, limit=1, rng=rng)
        puzzle = "".join(digit if mark == "x" else "." for mark, digit in zip(pattern, solution))
        result = count_solutions(puzzle)
        if result["status"] == 1:
            if logical_solver is not None:
                logical = logical_solver(puzzle)
                if logical["status"] == "stalled":
                    continue
                if logical["status"] != "solved" or logical["board"] != solution:
                    raise RuntimeError("logical solver disagrees with the verified unique solution")
            return {"status": "success", "attempts": attempt, "puzzle": puzzle, "solution": solution}
        if result["status"] == 0:
            raise RuntimeError("solver rejected a puzzle derived from a completed grid")

    return {"status": "exhausted", "attempts": max_attempts, "puzzle": None, "solution": None}
