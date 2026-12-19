# Decision State Oracle v1.2
Test-only independent prefix replay. Nominal BB in multiway, deferred refunds,
per-player reopening. Twelve local unittest tests passed including 10,000
seeded sequences (4.79 seconds). CI collects the tests via existing pytest.
The random generator uses the oracle's own legal actions: conservation and
termination checks, not independent legality proof. Provisional pot layers
and initial-stack coverage are not definitive bounty eligibility. Individual
ante edge cases, dead-button rules, short opening bets and room-specific rules
need differential validation. The original 50 DeepSeek cases have not all been
ported. No production imports or runtime changes. Next: compare with
decision_state.py using identical prefixes and actual histories.
