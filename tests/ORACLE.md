# Independent mathematical oracle

CI runs tests/test_oracle_differential.py through the existing pytest workflow.
This is the compact differential subset of Oracle v1.3: exact rational ICM
via permutations, chip-by-chip settlement, 1,000 ICM and 10,000 seeded
settlement scenarios, and a nine-player call/fold EV comparison.
No production imports in the reference implementation. The tests use the
production payout profile as an input, not as an independently verified rule.
Scope: terminal single-shove scenarios, ascending seat odd-chip priority,
split last-pot bounty convention. Not a proof of room rules, betting replay,
future bounty EV, range equity, or all possible action sequences.
