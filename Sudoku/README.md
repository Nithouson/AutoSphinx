# AutoSphinx: Sudoku Generator

Choose where the clues go in standard 6×6 or 9×9 Sudoku. The generator fills exactly those positions and checks that the puzzle has one solution. By default, it also checks that a human can reach that solution using the Regular techniques below. The logical solver can show each deduction as a hint. The default side is 9. Side 6 uses 2×3 boxes.

## Quick start

Run Python 3.10 or later from the `Sudoku` directory. The modules use only the standard library. Boards and patterns are row-major strings. A 9×9 board has 81 characters and uses digits `1`–`9`. A 6×6 board has 36 characters and uses digits `1`–`6`. In a pattern, `x` marks a clue. Both formats use `.` for an empty cell. For a board supplied with zeros, call `board.replace("0", ".")` first.

```python
from generator import generate_puzzle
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
result = generate_puzzle(pattern, max_attempts=2000, difficulty="Regular")
if result["status"] == "success":
    print(result["puzzle"])
    print(result["solution"])
    print(solve_regular(result["puzzle"])["steps"][0])
else:
    print(result["status"], result["attempts"])
```

Pass `side=6` to use the same APIs with a 6×6 board and 2×3 boxes.

```python
from generator import generate_puzzle
from solve import count_solutions
from solve_logical import solve_regular

pattern = "x" * 36
result = generate_puzzle(pattern, side=6, difficulty="None")
if result["status"] == "success":
    print(count_solutions(result["puzzle"], side=6))
    print(solve_regular(result["puzzle"], side=6)["status"])
```

## API and return values

### Generate a puzzle

`generator.generate_puzzle(pattern, max_attempts=2000, difficulty="Regular", side=9)` generates a random completed grid per attempt, copies its digits into the requested clue positions, and checks uniqueness. Set `side=6` for a 6×6 board with 2×3 boxes. The case-sensitive `difficulty` argument controls which unique puzzles qualify.

| Value | Acceptance condition |
|---|---|
| `"None"` (a string) | The puzzle has exactly one solution. |
| `"Regular"` (default) | `solve_regular` also reaches that solution. A singles-only puzzle qualifies. A stalled solve spends one attempt and generation continues. |
| `"Hard"` | After uniqueness is confirmed, `solve_regular` must stall and `solve_hard(puzzle, unique_condition=True)` must reach the verified solution. A Regular-solvable puzzle or a stalled Hard solve spends one attempt and generation continues. |

| Returned `status` | `attempts` | `puzzle` and `solution` |
|---|---|---|
| `"success"` | Number of grids tried, including the accepted grid | The puzzle with dots and its fully filled solution. |
| `"impossible"` | `0` | Both `None`. A precheck proved the pattern cannot yield a unique puzzle. |
| `"exhausted"` | `max_attempts` | Both `None`. The search used its budget. |

An `"exhausted"` result includes three integer counts that sum to `attempts`.

- `multiple_solutions` counts puzzles with at least two solutions.
- `too_easy` counts unique puzzles solved by Regular when Hard was requested.
- `too_hard` counts unique puzzles on which the requested Regular or Hard solver stalled.

Unused categories have count zero.

**Tip:** If generation returns `"exhausted"`, retry the same pattern to sample fresh grids, or increase the budget with `max_attempts=5000`. If your layout is flexible, change one or more `.` positions to `x` to add clues and try again.

The prechecks detect fewer than 17 clues for 9×9 or fewer than 8 clues for 6×6, along with two empty rows in the same box band or two empty columns in the same box stack. In the latter cases, swapping the empty rows or columns gives another completion. Invalid sides, patterns, unsupported difficulty values, and attempt limits other than nonnegative integers raise `ValueError`.

### Check uniqueness

`solve.count_solutions(board, side=9)` uses bitmask backtracking, choosing an empty cell with the fewest candidate digits (minimum remaining values, MRV). Set `side=6` for a 36-character board. It stops at the second distinct completion. Malformed input raises `ValueError`. Conflicting givens on a well-formed board yield status `0`.

| `status` | `solution` | `solution2` |
|---|---|---|
| `0` | `None` | `None` |
| `1` | Unique completed board | `None` |
| `2` (at least two) | First completed board | Second distinct completed board |

### Solve logically

| Function in `solve_logical.py` | Techniques available |
|---|---|
| `solve_regular(board, side=9)` | Families 1–5. |
| `solve_hard(board, unique_condition=False, side=9)` | Regular first, then families 6–14 in order. Only family 9 (Unique Rectangles) requires `unique_condition=True`. |

Passing `unique_condition=True` asserts that the input has a unique solution. The generator checks this with `count_solutions` before enabling Unique Rectangles. Both logical solvers raise `ValueError` for malformed boards. `solve_hard` also requires a boolean for `unique_condition`.

Both return a dictionary with `status`, `board`, and `steps`. The board includes all placements made so far. The steps record productive deductions in order.

- `"solved"` means the returned board is complete and valid.
- `"stalled"` means empty cells remain and a full scan found no further deduction in the selected profile.
- `"contradiction"` means a unit repeats a digit, an empty cell has no candidate, or a missing digit has no possible location in a unit.


#### Print the full solve path

Pass either logical solver's result to `format_solve_path` to print the status,
current board, and every deduction in order. Each numbered step names the
technique and shows the placement or candidate removals.

```python
from solve_logical import format_solve_path, solve_hard

puzzle = "018050000060000049900207000700006030000308000030500007000709004450000070000020360"
print(format_solve_path(solve_hard(puzzle.replace("0", "."))))
```

### Get one deduction

The functions in `strategies.py` accept row-major candidate sets containing digit characters. Filled cells use empty sets. Each function leaves its input intact and returns its first productive step or `None`. Low-level steps use zero-based cell indices. Both public logical solvers convert those indices to labels such as `R1C1`.

- Regular functions, in order, are `singles`, `pairs`, `pointing`, `box_line_reduction`, and `triples`.
- Hard adds `quads`, `x_wing`, `y_wing`, `unique_rectangles`, `swordfish`, `xyz_wing`, `chute_remote_pairs`, `rectangle_elimination`, and `w_wing`.
- Call `chute_remote_pairs(candidates, board)` with the **current** board so the strategy can read placed digits. All other strategy functions take only `candidates`. Calling `unique_rectangles` directly assumes uniqueness.

## Techniques

A **unit** is a row, column, or box. A box is 3×3 for side 9 and 2×3 for side 6. A **line** is a row or column. Distinct cells that share a unit are **peers**. Let `C(s)` be the current candidate digits for empty cell `s`. Initially, it contains every digit absent from its filled peers. For a digit `d` missing from unit `U`, let `P(U,d)` be the set of empty cells in `U` whose candidates include `d`.

The solver scans the following families in order. Within singles, pairs, and triples it tries the naked form first. It applies one placement or one group of eliminations, keeps all candidate removals, and restarts at singles. An elimination counts as a step only when it removes a current candidate.

### Regular techniques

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

### Hard techniques

Hard starts with all Regular techniques and continues with the following families. Only Unique Rectangles use the uniqueness premise.

#### 6. Quads (naked and hidden)

**Naked quad.** In one unit `U`, choose four distinct empty cells. If the union of their candidate sets is exactly four digits `D`, those cells must use all of `D`. Remove `D` from every other cell in `U`.

**Hidden quad.** Choose four distinct missing digits in `U`. If the union of their possible locations is exactly four cells, restrict those cells to the four digits. 

#### 7. X-Wing

For digit `d`, choose two rows in which `P(row,d)` consists of exactly two cells in the same two columns. Each selected row must place one `d`, in a different column. Remove `d` from the two columns outside those rows. Also apply the rule with rows and columns exchanged. [X-Wing](https://www.sudokuwiki.org/X_Wing_Strategy)

#### 8. Y-Wing

For distinct digits `x,y,z`, a pivot with `C(p) = {x,y}` sees two wings with exact candidate sets `C(a) = {x,z}` and `C(b) = {y,z}`. Either pivot value forces one wing to take `z`. Remove `z` from every other cell that sees both wings. [Y-Wing](https://www.sudokuwiki.org/Y_Wing_Strategy)

#### 9. Unique Rectangles

Choose four empty corners in exactly two rows, two columns, and two boxes. Each corner contains the same base pair `D = {x,y}`. Under uniqueness, at least one corner must take a digit outside `D`. Otherwise the corners alternate between `x` and `y`, and swapping the two digits gives a second completion. A corner with candidates outside `D` is a **roof**.

| Type | Detection | Elimination |
|---|---|---|
| 1 | Three corners have exactly `D`. Only one roof has extra candidates. | Remove both base digits from the roof. |
| 2 | Two roofs share a line and box. Both have the same sole extra digit `z`. | Remove `z` from cells outside the rectangle that see both roofs. |
| 2B | As in Type 2, but the roofs share a line across different boxes. | Apply the same common-peer elimination. |
| 2C | The roofs are diagonal, with the same sole extra digit `z`. A third corner may also contain `z`. | Remove `z` from outside cells that see **every** corner containing `z`. |
| 2D | Two roofs share a unit `U`. Outside the roofs, the union of `P(U,x)` and `P(U,y)` contains exactly one cell `t`. | Restrict `C(t)` to `D`. At least one roof takes an extra digit, so a base digit must go in `t`. |

The subtype names follow SudokuWiki. [Unique Rectangles](https://www.sudokuwiki.org/Unique_Rectangles)

#### 10. Swordfish

Choose three rows where `d` has two or three possible locations per row and the union of their column indices is exactly three columns. Remove `d` from those columns outside the three rows. For example, column sets `{2,5}`, `{5,8}`, and `{2,8}` suffice. Also scan with rows and columns exchanged. [Swordfish](https://www.sudokuwiki.org/Sword_Fish_Strategy)

#### 11. XYZ-Wing

For distinct digits `x,y,z`, the pivot has exactly `{x,y,z}` and sees two wings with exactly `{x,z}` and `{y,z}`. One of the three cells must take `z`. Remove `z` from every other cell that sees **the pivot and both wings**. Visibility of the pivot matters because the pivot itself can take `z`. [XYZ-Wing](https://www.sudokuwiki.org/XYZ_Wing)

#### 12. Chute Remote Pairs

For 9×9, in a horizontal band or vertical stack, find two non-peer cells with the same pair `{x,y}` in different lines and boxes. Let `T` be the three cells where the unused line meets the unused box. For 6×6, this deduction applies in the vertical stack direction. The stack contains three boxes and three columns, while a band has only two rows and two boxes. A digit is absent from `T` only if it appears neither as a placed digit nor as a candidate there.

If `x` is absent from `T`, the two endpoints cannot both take `x`, since then the unused box would have nowhere for `x`. Remove **`y`** from every common peer. Test the converse by exchanging `x` and `y`. If both digits are absent, remove both from common peers and from all other cells in each endpoint’s own line–box intersection. [Chute Remote Pairs](https://www.sudokuwiki.org/Chute_Remote_Pairs)

#### 13. Rectangle Elimination

For digit `d`, choose a line with exactly two
candidate cells `h` and `a` in different boxes. On the perpendicular line
through `h`, choose a candidate `t` outside its box. If the opposite corner
box has at least one candidate for `d` and every such cell sees `t` or `a`,
remove `d` from `t`. Placing it there forces `a=d` and leaves the box
without a location for `d`. If the perpendicular line also has exactly two
locations, `h` and `t`, the same argument eliminates `d` from `a`. Both
orientations work independently of uniqueness. [Rectangle Elimination](https://www.sudokuwiki.org/Rectangle_Elimination)

#### 14. W-Wing

Choose non-peer cells `A,B` with `C(A) = C(B) = {x,y}`.
Find a unit `U` with `P(U,x) = {p,q}`, where the four cells are distinct,
`A` sees `p`, and `B` sees `q`. Both wings taking `x` would exclude it from
both locations in `U`. At least one wing therefore takes `y`. Remove `y`
from all common peers of the wings. Try each digit as the bridge digit.
Two peer cells with the same two candidates also supply a strong link on
each digit because they must take opposite values. This covers the four-cell
remote pair. When separate bridges prove both eliminations for the same
wings (a split double), record both in one step. Uniqueness is unnecessary.
[W-Wing](https://www.sudokuwiki.org/W_Wing_Strategy)

## References

- SudokuWiki introduction to techniques. [SudokuWiki](https://www.sudokuwiki.org/)
- McGuire, Tugemann, and Civario's proof of the 17-clue lower bound. [There Is No 16-Clue Sudoku](https://arxiv.org/abs/1201.0749)
