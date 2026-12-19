# Stability evidence · isolated synthetic archives
Source: 0.3.0-alpha.1, PR #6. Tests in test_hardening_storage.py and existing
test_database_manager.py/test_adapter.py. No private histories or files.

| Scenario | Reproduction / assertion |
|---|---|
| Invalid UTF-8 ZIP entry between valid hands | Red on alpha.1 (later valid hand omitted). Both valid entries now commit; bad entry is reported. |
| Unsupported-only TXT / truncated BR record | Red for silently empty unknown TXT; now both reported. |
| SQLite FULL | Injected actual SQLite error class/code during the second write; prefix committed, second rolled back, third not attempted. No real full filesystem. |
| Forced child exit mid import | Real child process `os._exit` after dependent writes but before commit; integrity/foreign keys OK, retry imports exactly the missing hands. |
| Roll back managed removal | Red on alpha.1 (registered file gone). Restore the original usable file from a same-directory hardlink on ordinary rollback. |
| Child dies after unlink | Real child exit before catalogue commit; registry remains, byte-for-byte safety link remains valid; UI refuses to open missing original and points to recovery. |
| Existing regressions | Hot WAL backup excludes uncommitted changes, restore, schema version, missing active file, bad SQLite, duplicate conflicts, file permission injection, lock and analysis rechecks. |

If interrupted while removing an owned database, the recovery entry is
`.mbr-retained-<original filename>` next to original; don't delete it before
copying/validating. Copy it under a separate SQLite filename, use Open, verify
history/counts, then switch. Keep the original retained file until recovery is
verified. Filesystems without same-volume hardlinks reject managed removal
before unlink. Linux child-exit tests are not physical power-cut or Windows
filesystem durability tests. No automatic overwrite or new schema.
