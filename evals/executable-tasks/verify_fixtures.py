"""Verify curated executable fixtures offline, not model-generated submissions."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
CASES = ("receipts", "migration", "pagination", "release-proof", "draft-sync")
TIMEOUT_SECONDS = 15
REQUIRED_FILES = (
    "starter/README.md",
    "starter/domain.py",
    "starter/test_public.py",
    "reviewer/reference.py",
    "reviewer/test_hidden.py",
)

# -I excludes the working directory from imports by default. Add only the
# disposable fixture directory so the known tests import that copy of domain.py.
# The child succeeds when it can report results, not when its tests pass.
RUNNER = """
import contextlib
import json
import sys
import unittest

sys.path.insert(0, ".")

class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started = []

    def startTest(self, test):
        self.started.append(test.id())
        super().startTest(test)

def test_id(test):
    return getattr(test, "test_case", test).id()

with contextlib.redirect_stdout(sys.stderr):
    suite = unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
    result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)

print(json.dumps({
    "started": result.started,
    "failed": sorted({test_id(t) for t, _ in result.failures}),
    "errors": [test_id(t) for t, _ in result.errors],
    "skipped": [test_id(t) for t, _ in result.skipped],
    "expected_failures": [test_id(t) for t, _ in result.expectedFailures],
    "unexpected_successes": [test_id(t) for t in result.unexpectedSuccesses],
}))
"""


class VerificationError(RuntimeError):
    """A fixture failed to establish its advertised test contract."""


@dataclass(frozen=True)
class SuiteResult:
    tests: tuple[str, ...]
    failed: tuple[str, ...]

    @property
    def count(self) -> int:
        return len(self.tests)


def require_files(case: Path) -> None:
    if case.is_symlink():
        raise VerificationError(f"{case.name}: case directory must not be a symbolic link")
    for relative in REQUIRED_FILES:
        path = case / relative
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(case.resolve()):
            raise VerificationError(f"{case.name}: missing or non-local required file {relative}")


def run_suite(case: Path, arm: str, suite: str) -> SuiteResult:
    source = {
        "starter": case / "starter/domain.py",
        "reference": case / "reviewer/reference.py",
    }[arm]
    test_file = {
        "public": case / "starter/test_public.py",
        "hidden": case / "reviewer/test_hidden.py",
    }[suite]
    label = f"{case.name}/{arm}/{suite}"

    with tempfile.TemporaryDirectory(prefix="skill-fixture-") as temporary:
        directory = Path(temporary)
        shutil.copyfile(source, directory / "domain.py")
        # Hidden cases may reuse public fixture setup without running public tests.
        shutil.copyfile(case / "starter/test_public.py", directory / "test_public.py")
        if suite == "hidden":
            shutil.copyfile(test_file, directory / test_file.name)
        try:
            child = subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", "-c", RUNNER, test_file.stem],
                cwd=directory,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise VerificationError(f"{label}: timed out after {TIMEOUT_SECONDS}s") from error

    if child.returncode:
        raise VerificationError(f"{label}: runner exited {child.returncode}\n{child.stderr}")
    try:
        data = json.loads(child.stdout)
    except (ValueError, TypeError) as error:
        raise VerificationError(f"{label}: missing valid test receipt\n{child.stderr}") from error

    tests = tuple(data["started"])
    failed = tuple(data["failed"])
    if not tests or len(tests) != len(set(tests)):
        raise VerificationError(f"{label}: requires distinct, nonempty tests")
    for status in ("errors", "skipped", "expected_failures", "unexpected_successes"):
        if data[status]:
            raise VerificationError(f"{label}: {status}: {data[status]}\n{child.stderr}")
    if not set(failed).issubset(tests):
        raise VerificationError(f"{label}: failure not attributable to a named test")
    return SuiteResult(tests, failed)


def verify_case(case: Path) -> dict[str, SuiteResult]:
    require_files(case)
    checks = {
        f"{arm}/{suite}": run_suite(case, arm, suite)
        for arm in ("starter", "reference")
        for suite in ("public", "hidden")
    }
    for suite in ("public", "hidden"):
        if checks[f"starter/{suite}"].tests != checks[f"reference/{suite}"].tests:
            raise VerificationError(f"{case.name}/{suite}: test IDs differ by implementation")
    for key in ("starter/public", "reference/public", "reference/hidden"):
        if checks[key].failed:
            raise VerificationError(f"{case.name}/{key}: unexpected failures: {checks[key].failed}")
    if len(checks["starter/hidden"].failed) < 2:
        raise VerificationError(
            f"{case.name}/starter/hidden: expected at least two distinct assertion failures, "
            f"got {checks['starter/hidden'].failed}"
        )
    return checks


def main() -> int:
    # Paths are fixed: CI never accepts a user-supplied solution, arbitrary
    # module path, command, or model output.
    if len(sys.argv) != 1:
        print("usage: python3 evals/executable-tasks/verify_fixtures.py", file=sys.stderr)
        return 2
    try:
        for name in CASES:
            checks = verify_case(ROOT / name)
            print(f"{name}:")
            for label, result in checks.items():
                print(f"  {label}: {result.count - len(result.failed)}/{result.count} passed")
                for test in result.failed:
                    print(f"    expected starter regression: {test}")
    except (VerificationError, OSError) as error:
        print(f"fixture verification failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified {len(CASES)} curated fixtures; no model submissions were executed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
