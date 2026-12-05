# P204.6 — property-based bit mapping

Hypothesis now covers the pure concat/slice layout layer:

- flatten of arbitrary width lists is contiguous, LSB-offset and width-preserving;
- concat → wide signal pairs cover every bit exactly once, with equal lhs/rhs
  offsets and widths;
- width mismatch is `None` (explicit unknown), never truncated silently;
- slice preserves its declared `[hi:lo]` range and width.

Dependency: `hypothesis>=6.0` in the `dev` extra.
Regression: `test_p204_6_bit_properties.py` (4 property tests, 40 examples each).
Gate: 3659 passed.
