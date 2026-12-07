"""Run the dependency-free plugin cost suite in marketplace checks too."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_tests(loader, tests, pattern):
    path = ROOT / "plugins/specialized/3d-printing/tests/test_print_cost.py"
    spec = importlib.util.spec_from_file_location("printing_cost_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return loader.loadTestsFromModule(module)


if __name__ == "__main__":
    unittest.main()
