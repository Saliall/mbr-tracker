# MBR Tracker 0.3.0-alpha.22

Behavioral Statistics & Context Fixes. Cold Call now requires a remaining
legal re-raiser; grouping no longer implicitly limits the underlying sample.
Direct shove context uses the actual heads-up pusher and starting effective
stack. Postflop decision contexts separate active trading from pot eligibility.
Technical actions without a decision and incomplete showdown evidence no longer
generate false opportunities. Role-based stack analytics separate absent,
ambiguous and unknown roles; statistic tooltips escape clipped containers,
and small nonzero frequencies remain distinguishable from zero.

Existing analysis schema v6 is recalculated atomically from stored raw hands
to v7; no re-import or equity recomputation required. The v6 application
cannot use a v7 database; retain a pre-upgrade backup if rollback is needed.
The exact equity engine and updater are unchanged.
