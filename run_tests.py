import sys
import unittest

from rich.console import Console


def main() -> int:
    console = Console()
    console.rule("[bold blue]Pipeline Test Suite")
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        console.print("[PASS] All tests passed", style="green")
        return 0
    console.print("[FAIL] Some tests failed", style="red")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
