# Hardening backlog
Priorities apply to evidence, not estimates of severity. No untested fix enters integration.

- **P0** — database disappearance, silent archive loss, corrupt/partial restore, incorrect EV, packaging/start failures. Reproduce in temporary synthetic archives.
- **P1** — stale results across database revisions, unbounded Qt bridge requests, queued slow reads on shutdown, cancellation and repeated archive opens.
- **P2** — representative load profiles, graph/query/serialization latency, soak plateau, reproducible Windows path checks, local bounded privacy-preserving diagnostics.
- **P3** — cosmetic changes and optional global review UX. Persisted review is postponed until storage and task lifecycle are verified.
