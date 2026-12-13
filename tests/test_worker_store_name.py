"""The delivery loop's ``store`` is the submission store, and nothing in
``worker.main`` may rebind it (v0.460.2).

Phase 4's central sweep wrote ``store = _report_store(settings)`` inside the
loop. From the first sweep on, every delivery cycle and heartbeat ran against
the report store and failed (``'ReportStore' object has no attribute
'claim_batch'``), on the Association from the v0.455.0 deploy (12-13-26) until this fix.
"""

import ast
from pathlib import Path

WORKER = Path(__file__).resolve().parent.parent / "worker.py"


def _main() -> ast.AsyncFunctionDef:
    tree = ast.parse(WORKER.read_text())
    return next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "main")


def test_main_binds_store_once():
    binds = [
        t for node in ast.walk(_main()) if isinstance(node, (ast.Assign, ast.AnnAssign))
        for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(t, ast.Name) and t.id == "store"
    ]
    assert len(binds) == 1, (
        f"worker.main assigns `store` {len(binds)} times; it must hold the submission "
        "store for the whole loop. Give any other store its own name.")
