# AutoSphinx: Sudoku Generator

Choose where the clues go in a standard 9×9 Sudoku. The generator fills exactly those positions and checks that the puzzle has one solution. By default, it also checks that a human can reach that solution using the Regular techniques below. The logical solver can show each deduction as a hint.

## Quick start

Run Python 3.10 or later from this directory. The modules use only the standard library. Boards and patterns are 81-character strings read left to right across each row, from the top row to the bottom. In a pattern, `x` marks a clue. In a board, digits `1` through `9` are filled cells. Both formats use `.` for an empty cell. For a board supplied with zeros, call `board.replace("0", ".")` first.

```python
from pattern_gen import generate_puzzle
from solve_logical import solve_regular

pattern = (
    "x.x...x.x"
    ".x..x..x."
    "x.x...x.x"
    "...x.x..."
    ".x..x..x."
    "...x.x..."
    "x.x...x.x"
    ".x..x..x."
    "x.x...x.x"
)
result = generate_puzzle(pattern, max_attempts=1000, difficulty="Regular")
if result["status"] == "success":
    print(result["puzzle"])
    print(result["solution"])
    print(solve_regular(result["puzzle"])["steps"][0])
else:
    print(result["status"], result["attempts"])
```

## API and return values

### Generate a puzzle

`pattern_gen.generate_puzzle(pattern, max_attempts=1000, difficulty="Regular")` generates a random completed grid per attempt, copies its digits into the requested clue positions, and checks uniqueness. The case-sensitive `difficulty` argument controls which unique puzzles qualify.

| Value | Acceptance condition |
|---|---|
| `"None"` (a string) | The puzzle has exactly one solution. |
| `"Regular"` (default) | `solve_regular` also reaches that solution. A singles-only puzzle qualifies. A stalled solve spends one attempt and generation continues. |
| `"Hard"` | Calls `solve_hard` on a unique candidate. The current placeholder raises `NotImplementedError` at that point. |

| Returned `status` | `attempts` | `puzzle` and `solution` |
|---|---|---|
| `"success"` | Number of grids tried, including the accepted grid | The puzzle with dots and its fully filled solution. |
| `"impossible"` | `0` | Both `None`. A precheck proved the pattern cannot yield a unique puzzle. |
| `"exhausted"` | `max_attempts` | Both `None`. The search used its budget. |

**Tip:** If generation returns `"exhausted"`, retry the same pattern to sample fresh grids, or increase the budget with `max_attempts=5000`. If your layout is flexible, change one or more `.` positions to `x` to add clues and try again.

The prechecks detect fewer than 17 clues, two empty rows in the same three-row band, or two empty columns in the same three-column stack. In the latter two cases, swapping the empty rows or columns gives another completion. Invalid patterns, unsupported difficulty values, and attempt limits other than nonnegative integers raise `ValueError`.

### Check uniqueness

`mrv.count_solutions(board)` uses bitmask backtracking, choosing an empty cell with the fewest candidate digits (minimum remaining values, MRV). It stops at the second distinct completion. Malformed input raises `ValueError`. Conflicting givens on a well-formed board yield status `0`.

| `status` | `solution` | `solution2` |
|---|---|---|
| `0` | `None` | `None` |
| `1` | Unique completed board | `None` |
| `2` (at least two) | First completed board | Second distinct completed board |

### Solve logically

`solve_logical.solve_regular(board)` returns a dictionary with `status`, `board`, and `steps`. The board contains all placements made so far. The ordered list of steps records each productive deduction. Malformed input raises `ValueError`.

- `"solved"` means the returned board is complete and valid.
- `"stalled"` means empty cells remain and a complete scan found no further Regular deduction.
- `"contradiction"` means the solver found a repeated digit in a unit, an empty cell with no candidate, or a missing digit with no possible location in a unit.

For example, this trace entry reserves digits 2 and 4 for two cells in row 4. It removes candidate 4 from three other cells.

```python
{
    "technique": "naked_pair",
    "cells": ("R4C2", "R4C7"),
    "digits": "24",
    "unit": "R4",
    "placement": None,
    "eliminations": (("R4C4", "4"), ("R4C5", "4"), ("R4C6", "4")),
}
```

`cells` identifies the cells establishing the deduction. `digits` contains the relevant digits in ascending order. Unit labels use `R1`–`R9`, `C1`–`C9`, or `B1`–`B9` (boxes numbered in row-major order). A naked single has `unit=None`. A placement step stores a `(cell, digit)` pair in `placement` and an empty tuple in `eliminations`. Replaying it also removes that digit from every empty peer.

## Regular techniques

A **unit** is a row, column, or 3×3 box. A **line** is a row or column. Distinct cells that share a unit are **peers**. Let `C(s)` be the current candidate digits for empty cell `s`. Initially, it contains every digit absent from its filled peers. For a digit `d` missing from unit `U`, let `P(U,d)` be the set of empty cells in `U` whose candidates include `d`.

The solver scans the following families in order. Within singles, pairs, and triples it tries the naked form first. It applies one placement or one group of eliminations, keeps all candidate removals, and restarts at singles. An elimination counts as a step only when it removes a current candidate.

| Family | Detection | Deduction |
|---|---|---|
| 1. Naked single | `C(s) = {d}`. | Place `d` in `s`. |
| 1. Hidden single | `P(U,d) = {s}`. | Place `d` in `s`. |
| 2. Naked pair | Two distinct cells in `U` each have exactly the same two candidates `{x,y}`. | Remove `x,y` from all other cells in `U`. |
| 2. Hidden pair | For two distinct missing digits, `P(U,x) = P(U,y) = {a,b}` with two distinct cells. | Keep only `x,y` in cells `a,b`. |
| 3. Pointing pair or triple | In box `B`, all locations in `P(B,d)` lie on one line `L`. There are exactly two locations for a pair or three for a triple. | Remove `d` from `L` outside `B`. |
| 4. Box/line reduction (claiming) | On line `L`, all two or three locations in `P(L,d)` lie in one box `B`. | Remove `d` from `B` outside `L`. |
| 5. Naked triple | Choose three distinct empty cells in `U`. The union of their candidates contains exactly three digits. | Remove those digits from every other cell in `U`. |
| 5. Hidden triple | Choose three distinct missing digits in `U`. The union of their possible locations contains exactly three cells. | In those cells, remove every candidate outside the chosen three digits. |

For example, `{2,5}`, `{2,8}`, and `{5,8}` form a naked triple. Together the three cells must use 2, 5, and 8, so all three digits can be removed elsewhere in the unit.

For a single hint, the functions `singles`, `pairs`, `pointing`, `box_line_reduction`, and `triples` in `strategies.py` each accept a row-major list of 81 candidate sets containing digit characters. Filled cells use empty sets. Each function leaves its input intact and returns the first productive step or `None`. These low-level steps use zero-based cell indices. The public `solve_regular` trace converts them to one-based row and column labels.

## References

- SudokuWiki introduction to techniques. [SudokuWiki](https://www.sudokuwiki.org/)
- McGuire, Tugemann, and Civario's proof of the 17-clue lower bound. [There Is No 16-Clue Sudoku](https://arxiv.org/abs/1201.0749)
