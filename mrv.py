from random import Random


def count_solutions(board: str) -> dict[str, int | str | None]:
    """Return status (0, 1, or 2) and up to two distinct completed boards.

    Input uses digits 1-9 and dots in row-major order. The solution and
    solution2 fields hold 81-character row-major strings when found, or None.
    A status of 2 means at least two solutions. Malformed input raises ValueError.
    """
    if not isinstance(board, str) or len(board) != 81 or any(
        cell not in ".123456789" for cell in board
    ):
        raise ValueError("board must be an 81-character string of digits 1-9 and dots")

    solutions = _find_solutions(board, limit=2)
    return {
        "status": len(solutions),
        "solution": solutions[0] if solutions else None,
        "solution2": solutions[1] if len(solutions) == 2 else None,
    }


def _find_solutions(board: str, limit: int, rng: Random | None = None) -> list[str]:
    """Search a validated board, optionally randomizing cell and digit order."""
    all_digits = 0x1FF
    rows = [0] * 9
    columns = [0] * 9
    boxes = [0] * 9
    empty = []

    for index, cell in enumerate(board):
        row, column = divmod(index, 9)
        box = (row // 3) * 3 + column // 3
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
        cell_index = row * 9 + column
        if rng is not None and choices.bit_count() > 1:
            digits = [1 << i for i in range(9) if choices & (1 << i)]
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
