# Hardening backlog
Priorities apply to evidence, not estimates of severity. No untested fix enters integration.

- **P0** — database disappearance, silent archive loss, corrupt/partial restore, incorrect EV, packaging/start failures. Reproduce in temporary synthetic archives.
- **P1** — stale results across database revisions, unbounded Qt bridge requests, queued slow reads on shutdown, cancellation and repeated archive opens.
- **P2** — representative load profiles, graph/query/serialization latency, soak plateau, reproducible Windows path checks, local bounded privacy-preserving diagnostics.
- **P3** — cosmetic changes and optional global review UX. Persisted review is postponed until storage and task lifecycle are verified.

## Hardening evidence and remaining work
- P0: ZIP isolation, write-stop and managed-remove crash test implemented.
  Real disk exhaustion/power loss not tested; injected faults are evidence
  for app recovery only. No user database or migration scheme was changed.
- P1: ordinary worker queue/cancellation tested; 10k archive-service stress and
  real cancellation passed. Longer live Qt/WebEngine stress with concurrent
  archive mutations remains open.
- P2: chart query improvement measured; profile and main report are next
  largest observed reads on mixed archives. 500k/1M mixed benchmarks and
  true frontend tracing remain. Keep scoped results independent of DB ID.
- P3: persistent global Decision Review and diagnostics expansion deferred.
  Keep current paged Review (100 hands, 20 modeled decisions per page).

## Completion residual backlog
- P0: no open reproduced corruption in supported scenarios. Physical disk
  exhaustion/power loss and readonly non-NTFS combinations still untested.
- P1: long Qt soak on real Windows, clean OS with no Python/no network,
  and manual usability review remain distinct from packaged smoke.
- P2: further refine deep large-archive queries, Qt rendering attribution,
  automatic purge controls for derived review jobs, and multihour memory
  run. Keep Stat Detail's verified definition.
