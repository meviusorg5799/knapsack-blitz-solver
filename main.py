"""0/1 Knapsack Blitz solver.

Reads the single batch file /input/<id>.in, writes answers to /output/<id>.out.
Python 3.13, standard library only, no network.

Method per case (cheapest exact method wins):
  * every usable item fits -> their total value;
  * packed big-int (SWAR) DP over capacities when n*W is small;
  * packed big-int (SWAR) DP over values when the total value is small;
  * meet-in-the-middle when n is small and W / total value are huge.
A lane of the packed integer holds one DP cell plus a guard bit, so each
item is a handful of C-speed big-int ops instead of a Python loop over cells.
"""

import os
from bisect import bisect_right

INF = None  # placeholder, not used


def _swar_max(x, y, G, B, full):
    """Elementwise max of two packed lane vectors (guard bits clear)."""
    t = (x | G) - y
    g = t & G
    m = g - (g >> B)
    return (x & m) | (y & (full ^ m))


def _swar_min(x, y, G, B, full):
    """Elementwise min of two packed lane vectors (guard bits clear)."""
    t = (y | G) - x
    g = t & G
    m = g - (g >> B)
    return (x & m) | (y & (full ^ m))


def _cap_dp(items, W, total_v):
    """Max value per exact weight, lanes 0..W. Returns best value <= W."""
    B = total_v.bit_length() + 1
    k = B + 1
    L = W + 1
    R = ((1 << (L * k)) - 1) // ((1 << k) - 1)
    G = R << B
    full = (1 << (L * k)) - 1
    dp = 0
    for w, v in items:
        cand = ((dp << (w * k)) + (v * R << (w * k))) & full
        dp = _swar_max(dp, cand, G, B, full)
    # Prefix-max fold: lane c becomes max over lanes <= c.
    s = 1
    while s <= W:
        dp = _swar_max(dp, (dp << (s * k)) & full, G, B, full)
        s <<= 1
    return (dp >> (W * k)) & ((1 << B) - 1)


def _val_dp(items, W, total_v, max_w):
    """Min weight per exact value, lanes 0..total_v. Returns best value <= W."""
    B = (W + 1 + max_w).bit_length() + 1
    k = B + 1
    L = total_v + 1
    R = ((1 << (L * k)) - 1) // ((1 << k) - 1)
    G = R << B
    full = (1 << (L * k)) - 1
    inf = W + 1
    dp = inf * R - inf  # lane 0 = 0, other lanes = inf
    for w, v in items:
        cand = ((dp << (v * k)) + (w * R << (v * k))) & full
        # Vacated low lanes hold no subset with this item: fill with inf,
        # not 0, or the min below would invent weight-0 value.
        cand |= inf * (R & ((1 << (v * k)) - 1))
        dp = _swar_min(dp, cand, G, B, full)
    # Suffix-min fold: lane v becomes min weight for value >= v.
    s = 1
    while s <= total_v:
        sh = dp >> (s * k)
        # Vacated high lanes are unachievable: fill with inf, not 0.
        sh |= inf * (R ^ (R & ((1 << ((L - s) * k)) - 1)))
        dp = _swar_min(dp, sh, G, B, full)
        s <<= 1
    # Highest good lane (weight <= W); lanes are non-decreasing after fold.
    t = (dp | G) - inf * R
    good = G ^ (t & G)
    pos = good.bit_length() - 1
    return (pos - B) // k


def _mitm(items, W):
    """Meet in the middle for small n."""
    half = len(items) // 2
    first, second = items[:half], items[half:]

    def enum(part):
        subs = [(0, 0)]
        for w, v in part:
            subs += [(sw + w, sv + v) for sw, sv in subs if sw + w <= W]
        subs.sort()
        pruned = []
        best = -1
        for sw, sv in subs:
            if sv > best:
                pruned.append((sw, sv))
                best = sv
        return pruned

    a = enum(first)
    b = enum(second)
    if len(a) > len(b):
        a, b = b, a
    bw = [w for w, _ in b]
    best = 0
    for w1, v1 in a:
        j = bisect_right(bw, W - w1) - 1
        if j >= 0:
            tot = v1 + b[j][1]
            if tot > best:
                best = tot
    return best


def _pareto(items, W):
    """Nondominated (weight, value) frontier. Always correct; last resort."""
    pts = [(0, 0)]
    for w, v in items:
        new = [(sw + w, sv + v) for sw, sv in pts if sw + w <= W]
        pts += new
        pts.sort()
        pruned = []
        best = -1
        for sw, sv in pts:
            if sv > best:
                pruned.append((sw, sv))
                best = sv
        pts = pruned
    return pts[-1][1] if pts else 0


def solve_one(items, W):
    """items: usable (weight <= W, value > 0) pairs. Exact optimum value."""
    n = len(items)
    if n == 0 or W == 0:
        return 0
    total_w = 0
    total_v = 0
    max_w = 0
    for w, v in items:
        total_w += w
        total_v += v
        if w > max_w:
            max_w = w
    if total_w <= W:
        return total_v

    B_cap = total_v.bit_length() + 1
    k_cap = B_cap + 1
    work_cap = n * ((W + 1) * k_cap // 64 + 1)
    B_val = (W + 1 + max_w).bit_length() + 1
    k_val = B_val + 1
    work_val = n * ((total_v + 1) * k_val // 64 + 1)
    work_mitm = (1 << (n // 2 + 1)) * 30 if n <= 34 else None

    # Feasibility caps: never allocate a packed integer over ~12 MB.
    if (W + 1) * k_cap > 100_000_000:
        work_cap = None
    if (total_v + 1) * k_val > 100_000_000:
        work_val = None
    if work_mitm is not None and work_mitm <= (work_cap if work_cap is not None else 1 << 62) \
            and work_mitm <= (work_val if work_val is not None else 1 << 62):
        return _mitm(items, W)
    if work_cap is not None and (work_val is None or work_cap <= work_val):
        return _cap_dp(items, W, total_v)
    if work_val is not None:
        return _val_dp(items, W, total_v, max_w)
    return _pareto(items, W)


def main():
    # The grader mounts the batch at /input and collects /output; its local
    # process driver stands those mounts in with MAKEFUN_INPUT_DIR and
    # MAKEFUN_OUTPUT_DIR instead, so honour the env vars when set.
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = [f for f in os.listdir(in_dir) if f.endswith(".in")]
    names.sort()
    in_name = names[0]
    case_id = in_name[:-3]
    with open(os.path.join(in_dir, in_name), "rb") as fh:
        data = fh.read()
    nums = iter(map(int, data.split()))
    t = next(nums)
    out = []
    for _ in range(t):
        n = next(nums)
        W = next(nums)
        items = []
        for _ in range(n):
            w = next(nums)
            v = next(nums)
            if w <= W and v > 0:
                items.append((w, v))
        out.append(str(solve_one(items, W)))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, case_id + ".out"), "w") as fh:
        fh.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
