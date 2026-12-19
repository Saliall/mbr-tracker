# BUG-01: boundary-hand audit
The prior MBR_PROJECT_CONTEXT reports 3,527 originals: 2,319 Rush, 1,207
Final and one 2-max record stored as unknown (−714 chips). The original
hand text was not supplied; this is prior evidence, not a new scan of that
archive. Alpha.3 kept bare 2-max raw rows in the database but excluded them
from Rush/Final EV and statistics. The synthetic −714 analogue reproduces it.

A new 2-max hand is only moved to Rush when the same tournament, buy-in
and table label connect by exact stack conservation to proven Rush hands
on both sides, or to the immediately preceding proven Rush hand and a
standalone Hero finish 10–18 in that hand's summary, with zero final
stack and no contradictory Final/later rows. Partial database copies,
tied timestamps and absent evidence do not qualify. Final's already
supported 9-max archive convention and non-9-max Decision Analyzer
support were not expanded. The final classification pass is independent
of arrival order for the new batch. It cannot change existing archived rows.

Database Manager's explicit copy-and-classify command makes a detached
verified snapshot and applies the same checks to unknown rows inside it.
Neither source nor selected database is changed. IDs, raw text, loss and
digest are unchanged. Stage participates in Decision Review's fingerprint;
the copy also has new database identity. Duplicate imports keep archival
data intact and can report conflicting payloads.

Found = detected hand blocks visited (also unsupported headers). Imported =
newly saved rows; Unknown is a saved subset, not failure. Rejected hand
records and source/ZIP errors are counted separately. Fatal storage errors
report partial import rather than claiming unvisited hands. Do not use
table size alone to force an uncertain 2-max into Final or Rush.
