import unittest
from pathlib import Path


def run_tests() -> unittest.result.TestResult:
    """Descobre e executa todos os testes do projeto."""
    root = Path(__file__).resolve().parent
    tests_dir = root / "orm_for_postgres" / "tests"

    loader = unittest.TestLoader()
    suite = loader.discover(
        start_dir=str(tests_dir),
        top_level_dir=str(root),
        pattern="test_*.py",
    )

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result


if __name__ == "__main__":
    result = run_tests()
    raise SystemExit(0 if result.wasSuccessful() else 1)