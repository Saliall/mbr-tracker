# MBR Tracker 0.3.0-alpha.25

Independent continuation of the published alpha.24.2. The real-archive integrity audit branch is not included.

- Consolidated Player Profile with an interactive position-scoped statistic → starting-hand matrix → compact hand history path, frequency and observation states, per-cell Leak Tracker sources, and optional intersecting context controls.
- A single nonmodal movable/resizable replay window on top of the current application workspace; opening/closing does not navigate away or change the active filter scope.
- Current-decision call and pot odds use only the recorded prefix and exclude inaccessible side pots/unmatched contributions. Blinds, ante and level remain in chips irrespective of the selected display unit.
- No changes to the archive parser, stage classification, EV evaluator, finances, schema, or statistic definitions.

Windows prerelease; automated standard CI and targeted synthetic packaged-app verification.
