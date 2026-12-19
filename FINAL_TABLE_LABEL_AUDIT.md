# PokerCraft wire labels in the original sample

An aggregate-only audit compared the literal table header, independent
literal seat count and terminal ranking from the corresponding official
summary: 3,527 originals, 136 tournaments and 136 resolved sidecars.
No original histories or account-specific data are tracked.

- 1,207 hands advertised `9-max`. Of these, 161 had two occupied seats
  (17 different tournaments) and 191 had three (26 tournaments).
- As independent position evidence, 17 tournaments finishing in the top
  three ended their archived play on a two-seat table labelled `9-max`;
  another ten such tournaments ended on a three-seat `9-max` table.
- No non-9-max hand followed a 9-max hand within the 72 tournaments with
  visible 9-max records in this sample.
- The only literal `2-max` header belonged to a terminal hand after 26
  5-max hands; the official result of 10/18 and chip continuity confirm
  Rush for that hand. This is one positive example, not global validation.

Conclusion: retain the existing `9-max` convention regardless of occupied
seat count. A literal `2-max` is good evidence worth prioritizing for
diagnostics, but do not promote it to a sole rule based on one observation.
Do not change the verified conservative sidecar-based recovery. To justify
a simpler future default, validate raw exports from multiple periods,
buy-ins, locale variants or PokerCraft versions and keep explicit Final
or contradictory sidecars as hard vetoes. No runtime changes from this audit.
