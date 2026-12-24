"""Inject business-rule mistakes in memory, run regressions on throwaway synthetic SQLite files."""
from pathlib import Path
import inspect
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import pytest
import store
from tests.test_audit_data_stage import test_split_import_and_joined_import_have_identical_evidence as stage
from tests.test_audit_data_import import test_identical_hand_not_rejected_after_windows_newline_translation as newline


def run(fn, case):
    with tempfile.TemporaryDirectory() as work, pytest.MonkeyPatch.context() as monkey:
        args=(Path(work),monkey)
        if fn is stage:
            fn(*args,case)
        else:
            fn(*args)


if __name__ == "__main__":
    for key,fn,case in (("retain-stale-stage",stage,"conflicting_place"),
                        ("ignore-late-final",stage,"later_final"),
                        ("treat-crlf-as-different-hand",newline,None)):
        run(fn,case)
        if fn is stage:
            mutation=patch.object(store,"_revoke_stale_stage",lambda *a,**kw:0)
        else:
            text=inspect.getsource(store._import_paths)
            old="if stored.replace('\\r\\n','\\n')!=raw.replace('\\r\\n','\\n'):"
            assert text.count(old)==1
            env=dict(vars(store))
            exec(compile(text.replace(old,"if stored!=raw:"),"<data audit mutant>","exec"),env)
            mutation=patch.object(store,"_import_paths",env["_import_paths"])
        with mutation:
            try: run(fn,case)
            except AssertionError: print(key,": detected")
            else: raise RuntimeError("Surviving mutation: "+key)
