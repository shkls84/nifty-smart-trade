"""Regression: combined readiness must not import an optional deployment module."""
import ast
from pathlib import Path

def test_combined_readiness_is_self_contained():
    tree = ast.parse(Path(__file__).with_name("main.py").read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "combined_readiness")
    assert not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(a.name == "readiness_merge" for a in n.names) for n in ast.walk(fn))
    assert any(isinstance(n, ast.FunctionDef) and n.name == "_merge_readiness" for n in tree.body)
