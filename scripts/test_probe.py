#!/usr/bin/env python3
"""Dependency-free parser contract tests; never calls external CLIs."""
import importlib.util
from pathlib import Path

p=Path(__file__).resolve().parents[1]/"scripts"/"probe-harness.py"
spec=importlib.util.spec_from_file_location("probe",p)
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

assert m.model_lines("Available models:\n| Model | ID |\n| Hy4 | `hy4std` |\n") == ["hy4std"]
assert m.model_lines("Read `docs/technical/MODEL_ROLES.md` for details") == []
assert m.model_lines("person-qwen4-max  Qwen 4 Max  efforts: low, high") == ["person-qwen4-max"]
assert m.canonical("person-kimi-k3-1-pro-261111") == "kimi-k3.1"
assert m.canonical("anthropic/claude-opus-5.5") == "claude-opus-5.5"
print("parser tests: 5 passed")