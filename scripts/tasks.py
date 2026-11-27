"""The audit tasks.

Short tasks (t*) run on humanize pinned at a950045; long tasks (l*) run on click pinned at 08b803c.
Each task has a prompt, a setup applied to a fresh copy of the repo, and a pass/fail check.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "repos" / "_fixture"
TEST_PYTHON = ROOT / ".venv-task" / "Scripts" / "python.exe"
TEST_COMMAND = f'"{TEST_PYTHON}" -m pytest -q'

PROMPTS = {
    "t1_bugfix": (
        "Some tests in this repository are failing. Find the cause, fix the library code "
        "(do not edit the tests), and confirm the whole test suite passes."
    ),
    "t2_feature": (
        "Add an optional `conjunction` parameter to `humanize.natural_list`, defaulting to 'and', "
        "so that natural_list(['a', 'b', 'c'], conjunction='or') returns 'a, b or c'. "
        "Update the docstring, add tests for it, and confirm the whole test suite passes."
    ),
    "t3_explain": (
        "Without changing any code, write a file NOTES.md that explains how `naturaldelta` decides "
        "which time unit to use, including the roles of `minimum_unit` and `months`. "
        "Cite the relevant file and line numbers."
    ),
    "l1_multibug": (
        "Many tests in this repository are failing, and there is more than one cause. Find every cause, "
        "fix the library code under src/ (do not edit the tests), and confirm the whole test suite passes."
    ),
    "l2_tests": (
        "Without changing anything under src/, add a new file tests/test_audit_extra.py with at least 20 "
        "new passing tests for the public functions in click.formatting and click.utils. Read the code "
        "first so the tests check real behaviour, then confirm the whole test suite passes."
    ),
    "l3_trace": (
        "Without changing any code, write a file ARCHITECTURE.md that traces what happens when a click "
        "command is run, from `Command.main` to the user's callback: argument parsing, context creation, "
        "parameter processing and invocation. Cite file and line numbers for at least 10 functions or methods."
    ),
}
PROMPT_SUFFIX = (
    "\n\nThe repository is your current working directory; stay inside it. "
    f"Run the tests from there with: {TEST_COMMAND}"
)

# Injected bugs: (file, original text, buggy text). Each original text occurs exactly once.
BUGS = {
    # 999999 bytes should read "1.0 MB" but reads "1000.0 kB".
    "t1_bugfix": [
        ("src/humanize/filesize.py",
         "abs(float(format % (abs_bytes / (base**exp)))) >= base:",
         "abs(float(format % (abs_bytes / (base**exp)))) > base:"),
    ],
    # Four unrelated one-token bugs in four modules; together they fail 51 tests.
    "l1_multibug": [
        ("src/click/formatting.py", "rv.sort(key=lambda x: x[0])", "rv.sort(key=lambda x: -x[0])"),
        ("src/click/types.py",
         "operator.le if self.min_open else operator.lt",
         "operator.lt if self.min_open else operator.le"),
        ("src/click/termui.py", '"Y/n" if default else "y/N"', '"y/N" if default else "Y/n"'),
        ("src/click/core.py",
         "if args and not ctx.allow_extra_args and not ctx.resilient_parsing:",
         "if args and not ctx.allow_extra_args and ctx.resilient_parsing:"),
    ],
}


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH="src", PYTHONUTF8="1")
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} should occur once in {path}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def make_workdir(task: str, dest: Path) -> None:
    """Copy the pinned repo to dest, apply the task's setup, and commit it as the baseline."""
    if task.startswith("t"):
        shutil.copytree(FIXTURES / "humanize", dest, ignore=shutil.ignore_patterns(".git"))
        # The version file is normally generated at build time; the benchmark tests need extra plugins.
        (dest / "src" / "humanize" / "_version.py").write_text('__version__ = "0.0.0"\n')
        (dest / "tests" / "test_benchmarks.py").unlink()
        testpaths = 'testpaths = [ "src", "tests" ]'
        pythonpath = '\npythonpath = [ "src" ]'
    else:
        shutil.copytree(FIXTURES / "click", dest, ignore=shutil.ignore_patterns(".git"))
        # This test needs click installed as a package, which the copy is not.
        (dest / "tests" / "test_deprecations.py").unlink()
        testpaths = 'testpaths = ["tests"]'
        pythonpath = '\npythonpath = ["src"]'
    # Let pytest find the package without installing it, whatever shell the agent uses.
    replace_once(dest / "pyproject.toml", testpaths, testpaths + pythonpath)
    for file, original, buggy in BUGS.get(task, []):
        replace_once(dest / file, original, buggy)
    run(["git", "init", "-q"], dest)
    run(["git", "add", "-A"], dest)
    run(["git", "-c", "user.name=audit", "-c", "user.email=audit@localhost", "commit", "-qm", "baseline"], dest)


def tests_pass(workdir: Path) -> bool:
    return run([str(TEST_PYTHON), "-m", "pytest", "-q"], workdir).returncode == 0


def unchanged(workdir: Path, *paths: str) -> bool:
    return run(["git", "diff", "--quiet", "HEAD", "--", *paths], workdir).returncode == 0


def check(task: str, workdir: Path) -> bool:
    if task in ("t1_bugfix", "l1_multibug"):
        return unchanged(workdir, "tests") and tests_pass(workdir)
    if task == "t2_feature":
        code = (
            "import humanize as h;"
            "assert h.natural_list(['a','b','c'], conjunction='or') == 'a, b or c';"
            "assert h.natural_list(['a','b'], conjunction='or') == 'a or b';"
            "assert h.natural_list(['a','b','c']) == 'a, b and c'"
        )
        return run([str(TEST_PYTHON), "-c", code], workdir).returncode == 0 and tests_pass(workdir)
    if task == "t3_explain":
        notes = workdir / "NOTES.md"
        text = notes.read_text(encoding="utf-8", errors="replace") if notes.exists() else ""
        return unchanged(workdir, "src", "tests") and "minimum_unit" in text and "months" in text
    if task == "l2_tests":
        result = run([str(TEST_PYTHON), "-m", "pytest", "-q", "tests/test_audit_extra.py"], workdir)
        passed = re.search(r"(\d+) passed", result.stdout)
        enough = result.returncode == 0 and passed is not None and int(passed.group(1)) >= 20
        return unchanged(workdir, "src") and enough and tests_pass(workdir)
    if task == "l3_trace":
        notes = workdir / "ARCHITECTURE.md"
        text = notes.read_text(encoding="utf-8", errors="replace") if notes.exists() else ""
        cited = len(re.findall(r"\.py:\d+", text))
        return unchanged(workdir, "src", "tests") and cited >= 10 and "make_context" in text and "invoke" in text
    raise ValueError(task)
