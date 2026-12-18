from random import Random

try:
    from .layout import get_layout
except ImportError:
    from layout import get_layout


def count_solutions(board: str, side: int = 9) -> dict[str, int | str | None]:
    """Return status (0, 1, or 2) and up to two distinct completed boards.

    Input uses digits 1 through `side` and dots in row-major order. `side` must
    be 6 or 9. A status of 2 means at least two solutions. Malformed input
    raises ValueError.
    """
    layout = get_layout(side)
    if not isinstance(board, str) or len(board) != side * side or any(
        cell not in "." + layout.digits for cell in board
    ):
        raise ValueError(f"board must be a {side * side}-character string of digits 1-{side} and dots")

    solutions = _find_solutions(board, limit=2, side=side)
    return {
        "status": len(solutions),
        "solution": solutions[0] if solutions else None,
        "solution2": solutions[1] if len(solutions) == 2 else None,
    }


def _find_solutions(
    board: str, limit: int, rng: Random | None = None, side: int = 9
) -> list[str]:
    """Search a validated board, optionally randomizing cell and digit order."""
    layout = get_layout(side)
    all_digits = (1 << side) - 1
    rows = [0] * side
    columns = [0] * side
    boxes = [0] * len(layout.boxes)
    empty = []

    for index, cell in enumerate(board):
        row, column = divmod(index, side)
        box = layout.box_index(index)
        if cell == ".":
            empty.append((row, column, box))
            continue
        digit = 1 << (int(cell) - 1)
        if (rows[row] | columns[column] | boxes[box]) & digit:
            return []
        rows[row] |= digit
        columns[column] |= digit
        boxes[box] |= digit

    cells = list(board)
    solutions = []
    if rng is not None:
        rng.shuffle(empty)  # Randomize the initial priority among tied MRV cells.

    def search(depth: int) -> None:
        if depth == len(empty):
            solutions.append("".join(cells))
            return

        fewest = 10
        for index in range(depth, len(empty)):
            row, column, box = empty[index]
            candidates = all_digits & ~(rows[row] | columns[column] | boxes[box])
            if candidates == 0:
                return
            count = candidates.bit_count()
            if count < fewest:
                fewest = count
                best = index
                choices = candidates

        # Keep the chosen cell outside the suffix searched by recursive calls.
        empty[depth], empty[best] = empty[best], empty[depth]
        row, column, box = empty[depth]
        cell_index = row * side + column
        if rng is not None and choices.bit_count() > 1:
            digits = [1 << i for i in range(side) if choices & (1 << i)]
            rng.shuffle(digits)
        else:
            digits = None
        while choices and len(solutions) < limit:
            digit = digits.pop() if digits else choices & -choices
            choices ^= digit
            rows[row] |= digit
            columns[column] |= digit
            boxes[box] |= digit
            cells[cell_index] = str(digit.bit_length())
            search(depth + 1)
            rows[row] ^= digit
            columns[column] ^= digit
            boxes[box] ^= digit

        cells[cell_index] = "."
        empty[depth], empty[best] = empty[best], empty[depth]

    search(0)
    return solutions
