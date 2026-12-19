# Architecture audit · starting alpha.1

`src/App → src/data call/bridge → desktop.run → database_manager.session →
SQLite`. Qt owns the window and file dialogs; the normal executor serializes
operations, including migrations and imports. Analysis executor freezes an
archived prefix/page, releases the database, then invokes Range Engine,
settlement and ICM. `store` owns SQLite schema and per-hand import writes;
`core` parses, existing `ev` calls C++ via ctypes, then database aggregates
feed `explorer`/profile/graphs. `decision_state` independently validates archive
prefixes; `hand_replay` combines recorded actions and those snapshots.
`night_archive → night_analyzer → night_ranges + night_math → mbr_math`.
Read-only review currently parses Decision State and separately reads actual
action labels from the same raw text; no suffix passes into the model.

UI request-key guards prevent stale display, not queued backend work. The
ordinary Qt executor uses an unbounded internal queue. The two analysis slots
are bounded separately, but SQLite catalogue leases can fail abruptly while
another worker snapshots or writes. `app.exec` return awaits both executors.
Target bounded scheduling, cooperative cancellation for reads and a drain
boundary for writes; do not interrupt a native write or migrate on a read-
only connection.

`Graphs → Explorer.useQuery` and App's typed fast view create import
coupling (type imports do not create a runtime cycle). Graph breakdown adds
a correlated live-seat existence check to establish a provable no-contest;
prove query costs before changing the classification. Static profiles and
native entry points are reused. Do not remove Qt WebEngine components to
improve size; they account for most of the compressed bundle.

Data findings to reproduce: old importer stops reading later ZIP members
after a member decode failure; unknown-only text may report an empty success.
Managed removal unlinks before catalogue commit, so interruption there can
leave a registered path missing. Import treats storage errors as per-hand
parse failures and may keep retrying; storage exhaustion should stop cleanly
while retaining commits. No shape-preserving schema change is justified yet.

Math issue: equity-share sampling SE is not USD EV sampling SE; use payout by
outcome and the same sampled probabilities. Keep range/rule uncertainty apart.

## Hardening outcomes
- Workers are now bounded and SQLite interruption is installed *after*
  mandatory schema preparation and outside mutations. UI request-ID guards
  still provide the final defense against stale responses; cancellation is
  resource management, not proof of data authorization or identity.
- The stats aggregation was a measured duplicate cost for Graphs (not a
  duplicate definition). A graph-only scope omits it; the original path
  remains authoritative for hit/opportunity views.
- Still open: archive parsing is repeated for Decision Review's candidate
  and observed-action passes. Profile and main report remain measurable
  query costs. No speculative indexes, recursive import changes, shared
  SQLite connections, runtime dependency removal, or broad module renames
  were justified by these measurements.

## Completion follow-through
Modern shell metadata/history and detailed views now use distinct bounded
projections; there is one stats definition. The genuine Qt soak found brief
catalogue lease contention in both domains; the bounded desktop wait is
before any work begins, not retrying a write. Bulk Review freezes one
read-only source snapshot while committing resumable progress independently,
with a physical receipt check at result paging; long held snapshots can
delay WAL truncation. No shared mutable model state or synchronous UI
archive scanning was added.
