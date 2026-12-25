# Final role gate (product source tree of 6f54d3d4)

* `python -m pytest -q --benchmark-disable`: **544 passed, 16 subtests passed in 59.18s**, Linux, Python 3.12. This is the poker branch before the combined independent team's Windows gate, not a claim about the release.
* `tsc --noEmit` and `python -m ruff check .`: both exited 0. Native test evaluator built with `c++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so`; binary not committed.
* Checked all inferred records once more by invoking the corrected stage classifier with the independently imported original DB open read-only: large 46 tournament-summary terminals + 37 short chain before Final = 83/83 remain Rush; small 1/1 summary-verified terminal. This is a product retest, in addition to the independent raw census, not an independent proof on its own.
* Categorical definitions, archive incidence, exact membership and limits: [SEMANTICS](SEMANTICS.md). Reviewer counterexamples, fixes, and independent cross-checks: [CROSS_REVIEW](CROSS_REVIEW.md).
