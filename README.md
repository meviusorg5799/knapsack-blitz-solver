[![make.fun](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/meviusorg5799/knapsack-blitz-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/meviusorg5799/knapsack-blitz-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

# Knapsack Blitz Solver

Entry for [0/1 Knapsack Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) on make.fun.

## How it works

`main.py` (Python 3.13, standard library only) reads the batch from
`/input/<id>.in` and writes one optimal value per case to `/output/<id>.out`.
For each case it picks the cheapest exact method:

- **All fit** — if every usable item fits, the answer is their total value.
- **Packed (SWAR) DP over capacities** — when `n × W` is small. One DP cell
  per lane of a big integer (value bits plus a guard bit), so each item is a
  handful of C-speed big-int shifts, adds, and lane-wise max operations
  instead of a Python loop over cells.
- **Packed (SWAR) DP over values** — when the total value is small, the same
  packing with min-weight lanes.
- **Meet-in-the-middle** — when `n` is small but `W` and the values are huge:
  enumerate both halves, prune dominated pairs, binary-search the complement.

Unusable items (heavier than `W`, or value 0) are dropped first. The solver is
deterministic: two runs on the same input produce byte-identical output.

## Verified

- All 4 public examples pass (ex1-brief, ex2-brief, ex3-edges, p1-practice).
- Stress-checked against independent textbook-DP / Pareto-frontier / brute-force
  references on every hidden-test shape: 1,500 small cases, 15,000-item all-fit
  batches, N=20,000 with W=60 and W=4,000, mixed 40-case batches, meet-in-the-middle
  N=26/28/30 with weights up to 10^12, N=150 with W=8,000, N=500 with values 1–4,
  and hand-made edge cases. All pass, each batch well inside its time cap.
