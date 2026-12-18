"""Board geometry shared by the supported Sudoku sizes."""

from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class SudokuLayout:
    side: int
    box_height: int
    box_width: int
    rows: tuple[tuple[int, ...], ...]
    columns: tuple[tuple[int, ...], ...]
    boxes: tuple[tuple[int, ...], ...]
    lines: tuple[tuple[int, ...], ...]
    units: tuple[tuple[int, ...], ...]
    peers: tuple[frozenset[int], ...]
    digits: str

    def box_index(self, cell: int) -> int:
        row, column = divmod(cell, self.side)
        boxes_across = self.side // self.box_width
        return (row // self.box_height) * boxes_across + column // self.box_width

    def unit_name(self, index: int) -> str:
        if index < self.side:
            return f"R{index + 1}"
        if index < 2 * self.side:
            return f"C{index - self.side + 1}"
        return f"B{index - 2 * self.side + 1}"


@lru_cache(maxsize=2)
def get_layout(side: int = 9) -> SudokuLayout:
    if type(side) is not int or side not in (6, 9):
        raise ValueError("side must be 6 or 9")

    box_height, box_width = (2, 3) if side == 6 else (3, 3)
    rows = tuple(tuple(r * side + c for c in range(side)) for r in range(side))
    columns = tuple(tuple(r * side + c for r in range(side)) for c in range(side))
    boxes = tuple(
        tuple(
            (box_row + dr) * side + box_column + dc
            for dr in range(box_height)
            for dc in range(box_width)
        )
        for box_row in range(0, side, box_height)
        for box_column in range(0, side, box_width)
    )
    lines = rows + columns
    units = lines + boxes
    peers = tuple(
        frozenset(peer for unit in units if cell in unit for peer in unit if peer != cell)
        for cell in range(side * side)
    )
    return SudokuLayout(
        side=side,
        box_height=box_height,
        box_width=box_width,
        rows=rows,
        columns=columns,
        boxes=boxes,
        lines=lines,
        units=units,
        peers=peers,
        digits="123456789"[:side],
    )
