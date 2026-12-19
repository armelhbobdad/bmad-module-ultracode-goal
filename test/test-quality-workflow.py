#!/usr/bin/env python3
"""quality.yaml: the legs that run the Python tests, the Windows legs and the macOS job.

The scripts' headers declare the Python range `>=3.11,<3.16`, and the quality
workflow runs the Python tests on every minor in it, on Linux. The `python`
job keeps its two legs and their check names: `python (ubuntu-latest)`, a
check the ruleset of `next` requires, and `python (windows-latest)`, both on
3.11. Then 3.12, 3.13, 3.14 and 3.15 each run as a job of their own, placed
after it, whose one-dimension `os` matrix holds `ubuntu-latest` alone, so
each reports a check of its own name (`python 3.12 (ubuntu-latest)` and so on,
as tools/check-required-checks.js reads them) and no check the ruleset
requires is renamed. Each copies the `python` job's checkout and setup-uv
steps with a literal `python-version`. No further leg runs on Windows.

The two Windows legs run what runs on native Windows, where UCG 9.0.0
refuses: `python (windows-latest)` runs `npm run test:native-windows`, which
runs `test/test-native-windows.py` alone, and no other Python test, and
`validate (windows-latest)` runs `npm run test:install` and `npm run
test:cli` and none of its job's other checks. Both keep their names, and
every other leg runs as before. They report without being required: each of
their test steps carries `continue-on-error: true`, on the Windows leg only,
a last step of each job prints a warning naming each test step that failed,
and their checkout and install steps carry no such setting. No leg that runs
on Linux carries it.

One job runs on macOS, and reports the check `macos`. It runs the tests that
need that system, on one minor of the range: the process walk's
(`test_process_walk.py`), since macOS has no /proc, and, named by id, the
three of `test_claim_check.py` that need a file system that ignores letter
case. Each of its two pytest runs uses the pytest the suite's own script pins
and prints why a test was skipped, since the three skip themselves on a volume
where case counts. Nothing keeps the two runs from running each test: the job
has no `if` and waits on no other job, no `env` hands pytest options, a step
hands it no option but the one that prints the skips, and no step has an `if`
this check cannot read. The job reports without being required as the Windows legs
do: its test steps carry `continue-on-error: true`, its checkout and install
steps do not, and its last step prints a warning naming each test step that
failed. No other leg runs on a system that is neither Linux nor Windows.

`python_leg_problems`, `windows_leg_run_problems` and
`windows_leg_report_problems` read a parsed workflow and return one line per
problem, and so do the functions in MACOS_RUNS and MACOS_REPORTS, one per rule
of the macOS job. Each test runs its function on quality.yaml and on copies of
it written to a temporary folder, each with one problem seeded, on which it
must report that problem. The macOS job's warning step is also run, in bash,
with each outcome its test steps can have.

Needs PyYAML (`npm run test:python` provides it).
"""

from __future__ import annotations

import ast
import copy
import itertools
import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any, Callable, NamedTuple

import pytest
import yaml

REPO_ROOT = Path(__file__).parent.parent
QUALITY = REPO_ROOT / ".github" / "workflows" / "quality.yaml"
PACKAGE = REPO_ROOT / "package.json"

MINORS = ("3.11", "3.12", "3.13", "3.14", "3.15")
MINIMUM = MINORS[0]
SUITE = "npm run test:python"
CHECKOUT = "actions/checkout@"
SETUP_UV = "astral-sh/setup-uv@"
LINUX = "ubuntu-latest"
WINDOWS = "windows-latest"
MACOS = "macos-latest"
# The one macOS job: its key, which is also the check it reports.
MACOS_JOB = "macos"
# The python job's two legs: their check names, and where each runs.
KEPT = {f"python ({LINUX})": LINUX, f"python ({WINDOWS})": WINDOWS}
MATRIX_OS = re.compile(r"\$\{\{\s*matrix\.os\s*\}\}")


class Leg(NamedTuple):
    job: str
    check: str
    runner: str
    versions: tuple[str, ...]


def python_legs(workflow: dict) -> list[Leg]:
    """Each leg of each job one of whose steps runs the Python tests.

    A job with an `os` matrix has one leg per value, its check named
    `<name> (<value>)` as GitHub names it; any other job has one leg, named by
    its `name:` or its key. A leg runs the `python-version` of each setup-uv
    step of its job.
    """
    legs = []
    for job_id, job in workflow["jobs"].items():
        steps = job.get("steps", [])
        if not any(str(step.get("run", "")).strip() == SUITE for step in steps):
            continue
        versions = tuple(
            str((step.get("with") or {}).get("python-version"))
            for step in steps
            if str(step.get("uses", "")).startswith(SETUP_UV)
        )
        name = str(job.get("name", job_id))
        runs_on = str(job.get("runs-on"))
        values = ((job.get("strategy") or {}).get("matrix") or {}).get("os")
        if values is None:
            legs.append(Leg(job_id, name, runs_on, versions))
            continue
        for value in values:
            legs.append(Leg(job_id, f"{name} ({value})", MATRIX_OS.sub(str(value), runs_on), versions))
    return legs


def step_of(job: dict, prefix: str) -> dict:
    """The job's first step using an action `prefix` names, its python-version
    left out (an empty step when it has none)."""
    found = next((step for step in job.get("steps", []) if str(step.get("uses", "")).startswith(prefix)), {})
    given = {key: value for key, value in (found.get("with") or {}).items() if key != "python-version"}
    return {**found, "with": given}


def python_leg_problems(workflow: dict) -> list[str]:
    jobs = workflow["jobs"]
    legs = python_legs(workflow)
    problems = []
    checks = [leg.check for leg in legs]
    for check in sorted(set(checks)):
        if checks.count(check) > 1:
            problems.append(f"{checks.count(check)} legs report the check {check}")
    for check, runner in KEPT.items():
        found = [leg for leg in legs if leg.check == check]
        if not found:
            problems.append(f"no leg reports the check {check}")
        elif any(leg.runner != runner or leg.versions != (MINIMUM,) for leg in found):
            problems.append(f"the leg {check} does not run {MINIMUM} on {runner}")
    for minor in MINORS:
        own = [leg for leg in legs if leg.runner == LINUX and leg.versions == (minor,)]
        if len(own) != 1:
            problems.append(f"{minor} has {len(own)} Linux legs of its own, not one")
    for leg in legs:
        if leg.runner == LINUX and leg.versions not in {(minor,) for minor in MINORS}:
            problems.append(f"the leg {leg.check} runs {', '.join(leg.versions)} on Linux, outside the range")
        if leg.runner != LINUX and leg.check != f"python ({WINDOWS})":
            problems.append(f"the leg {leg.check} runs on {leg.runner}")
    order = list(jobs)
    for job_id in sorted({leg.job for leg in legs} - {"python"}):
        job = jobs[job_id]
        if order.index(job_id) < order.index("python"):
            problems.append(f"the job {job_id} stands before the python job")
        if (job.get("strategy") or {}).get("matrix") != {"os": [LINUX]}:
            problems.append(f"the job {job_id} has no os matrix that holds {LINUX} alone")
        for prefix, action in ((CHECKOUT, "checkout"), (SETUP_UV, "setup-uv")):
            if step_of(job, prefix) != step_of(jobs["python"], prefix):
                problems.append(f"the job {job_id}'s {action} step is not the python job's")
    return problems


def _set_version(workflow: dict, job: str, version: str) -> None:
    step = next(s for s in workflow["jobs"][job]["steps"] if str(s.get("uses", "")).startswith(SETUP_UV))
    step["with"]["python-version"] = version


def _set_step(workflow: dict, job: str, prefix: str, change: Callable[[dict], None]) -> None:
    change(next(s for s in workflow["jobs"][job]["steps"] if str(s.get("uses", "")).startswith(prefix)))


def _move_before_python(workflow: dict, job: str) -> None:
    jobs = workflow["jobs"]
    moved = {}
    for job_id in list(jobs):
        if job_id == "python":
            moved[job] = jobs[job]
        if job_id != job:
            moved[job_id] = jobs[job_id]
    workflow["jobs"] = moved


def _no_matrix(workflow: dict, job: str) -> None:
    del workflow["jobs"][job]["strategy"]
    workflow["jobs"][job]["runs-on"] = LINUX


class Seed(NamedTuple):
    change: Callable[[dict], None]
    expected: tuple[str, ...]


SEEDS = {
    "seeded-two-legs-report-one-check": Seed(
        lambda w: w["jobs"]["python313"].update(name="python 3.12"),
        ("2 legs report the check python 3.12 (ubuntu-latest)",),
    ),
    "seeded-the-python-job-renamed": Seed(
        lambda w: w["jobs"]["python"].update(name="python tests"),
        ("no leg reports the check python (ubuntu-latest)", "no leg reports the check python (windows-latest)"),
    ),
    "seeded-the-python-job-on-another-minor": Seed(
        lambda w: _set_version(w, "python", "3.12"),
        ("the leg python (ubuntu-latest) does not run 3.11", "the leg python (windows-latest) does not run 3.11"),
    ),
    "seeded-the-python-job-on-one-runner": Seed(
        lambda w: w["jobs"]["python"].update({"runs-on": LINUX}),
        ("the leg python (windows-latest) does not run 3.11 on windows-latest",),
    ),
    "seeded-a-minor-with-no-linux-leg": Seed(
        lambda w: w["jobs"].pop("python314"),
        ("3.14 has 0 Linux legs of its own",),
    ),
    "seeded-a-minor-with-two-linux-legs": Seed(
        lambda w: _set_version(w, "python315", "3.13"),
        ("3.13 has 2 Linux legs of its own",),
    ),
    "seeded-a-leg-past-the-range": Seed(
        lambda w: _set_version(w, "python315", "3.16"),
        ("the leg python 3.15 (ubuntu-latest) runs 3.16 on Linux, outside the range",),
    ),
    "seeded-a-further-leg-on-windows": Seed(
        lambda w: w["jobs"]["python312"]["strategy"]["matrix"].update(os=[LINUX, WINDOWS]),
        ("the leg python 3.12 (windows-latest) runs on windows-latest",),
    ),
    "seeded-a-leg-before-the-python-job": Seed(
        lambda w: _move_before_python(w, "python312"),
        ("the job python312 stands before the python job",),
    ),
    "seeded-a-leg-with-no-os-matrix": Seed(
        lambda w: _no_matrix(w, "python313"),
        ("the job python313 has no os matrix that holds ubuntu-latest alone",),
    ),
    "seeded-a-leg-whose-checkout-is-not-the-python-jobs": Seed(
        lambda w: _set_step(w, "python314", CHECKOUT, lambda s: s.update({"with": {"fetch-depth": 0}})),
        ("the job python314's checkout step is not the python job's",),
    ),
    "seeded-a-leg-whose-setup-uv-is-not-the-python-jobs": Seed(
        lambda w: _set_step(w, "python312", SETUP_UV, lambda s: s["with"].pop("cache-dependency-glob")),
        ("the job python312's setup-uv step is not the python job's",),
    ),
}


@pytest.mark.parametrize("seed", [None, *SEEDS], ids=["quality-workflow", *SEEDS])
def test_python_matrix_covers_range(seed, tmp_path):
    workflow = yaml.safe_load(QUALITY.read_text(encoding="utf-8"))
    if seed is None:
        assert python_leg_problems(workflow) == []
        return
    seeded = copy.deepcopy(workflow)
    SEEDS[seed].change(seeded)
    written = tmp_path / "quality.yaml"
    written.write_text(yaml.safe_dump(seeded, sort_keys=False), encoding="utf-8")
    problems = python_leg_problems(yaml.safe_load(written.read_text(encoding="utf-8")))
    for expected in SEEDS[seed].expected:
        assert any(expected in problem for problem in problems), problems


# --- The Windows legs --------------------------------------------------------

# What each Windows leg runs, and what the Linux leg of the same job runs among
# its other checks.
WINDOWS_RUNS = {
    "python": ("npm run test:native-windows",),
    "validate": ("npm run test:install", "npm run test:cli"),
}
LINUX_RUNS = {
    "python": (SUITE,),
    "validate": ("npm run test:install", "npm run test:cli"),
}
NATIVE_WINDOWS_SCRIPT = "test:native-windows"
NATIVE_WINDOWS_MODULE = "test/test-native-windows.py"
INSTALL = "npm ci"
WARNING = "::warning"
# The `runner.os` of a GitHub-hosted runner, from the start of its label.
RUNNER_OS = {"ubuntu": "Linux", "windows": "Windows", "macos": "macOS"}
# What a status function returns in the run this check pictures: nothing is
# cancelled, and each step before succeeded or carries continue-on-error.
STATUS = {"always": True, "success": True, "failure": False, "cancelled": False}
UNKNOWN = object()

_TOKEN = re.compile(
    r"\s*(?:(?P<string>'(?:[^']|'')*')|(?P<number>\d+(?:\.\d+)?)"
    r"|(?P<op>==|!=|&&|\|\||[!(),])|(?P<word>[A-Za-z_][\w-]*(?:\.[\w*-]+)*))"
)


def _tokens(text: str) -> list[tuple[str, str]]:
    text = text.strip()
    if text.startswith("${{") and text.endswith("}}"):
        text = text[3:-2].strip()
    tokens, at = [], 0
    while at < len(text):
        match = _TOKEN.match(text, at)
        if match is None or match.lastgroup is None:
            raise ValueError(f"cannot read {text[at:]!r}")
        tokens.append((match.lastgroup, match.group(match.lastgroup)))
        at = match.end()
    return tokens


def _truth(value: Any) -> Any:
    if value is UNKNOWN or isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value != ""
    return value != 0


def _either(left: Any, right: Any) -> Any:
    left, right = _truth(left), _truth(right)
    if left is True or right is True:
        return True
    return False if left is False and right is False else UNKNOWN


def _both(left: Any, right: Any) -> Any:
    left, right = _truth(left), _truth(right)
    if left is False or right is False:
        return False
    return True if left is True and right is True else UNKNOWN


class _Expression:
    """A GitHub Actions expression read in three values: true, false, or UNKNOWN
    where it reads a context the check does not know (a context `context` does
    not give, or a function other than the status functions)."""

    def __init__(self, text: str, context: dict[str, str]):
        self.tokens = _tokens(text)
        self.context = context
        self.at = 0

    def _peek(self) -> tuple[str | None, str | None]:
        return self.tokens[self.at] if self.at < len(self.tokens) else (None, None)

    def _take(self, expected: str | None = None) -> tuple[str, str]:
        kind, text = self._peek()
        if kind is None or (expected is not None and text != expected):
            raise ValueError(f"expected {expected or 'a value'} at token {self.at}")
        self.at += 1
        return kind, text

    def value(self) -> Any:
        value = self._or()
        if self.at != len(self.tokens):
            raise ValueError(f"cannot read past token {self.at}")
        return _truth(value)

    def _or(self) -> Any:
        value = self._and()
        while self._peek() == ("op", "||"):
            self._take()
            value = _either(value, self._and())
        return value

    def _and(self) -> Any:
        value = self._compare()
        while self._peek() == ("op", "&&"):
            self._take()
            value = _both(value, self._compare())
        return value

    def _compare(self) -> Any:
        left = self._not()
        if self._peek() in (("op", "=="), ("op", "!=")):
            operator = self._take()[1]
            right = self._not()
            if left is UNKNOWN or right is UNKNOWN:
                return UNKNOWN
            if isinstance(left, str) and isinstance(right, str):
                same = left.lower() == right.lower()
            else:
                same = left == right
            return same if operator == "==" else not same
        return left

    def _not(self) -> Any:
        if self._peek() == ("op", "!"):
            self._take()
            value = _truth(self._not())
            return UNKNOWN if value is UNKNOWN else not value
        return self._atom()

    def _atom(self) -> Any:
        kind, text = self._take()
        if (kind, text) == ("op", "("):
            value = self._or()
            self._take(")")
            return value
        if kind == "string":
            return text[1:-1].replace("''", "'")
        if kind == "number":
            return float(text)
        if kind != "word":
            raise ValueError(f"unexpected {text!r}")
        if self._peek() == ("op", "("):
            self._take()
            if self._peek() != ("op", ")"):
                self._or()
                while self._peek() == ("op", ","):
                    self._take()
                    self._or()
            self._take(")")
            return STATUS.get(text.lower(), UNKNOWN)
        literal = {"true": True, "false": False, "null": None}
        if text.lower() in literal:
            return literal[text.lower()]
        return self.context.get(text.lower(), UNKNOWN)


def _read(value: Any, context: dict[str, str], default: bool) -> Any:
    """A condition or a setting as YAML gives it, read on a leg: True, False or UNKNOWN."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    try:
        return _Expression(str(value), context).value()
    except ValueError:
        return UNKNOWN


class WorkflowLeg(NamedTuple):
    job: str
    check: str
    runner: str
    context: dict[str, str]


def workflow_legs(workflow: dict) -> list[WorkflowLeg]:
    """Each leg of each job: one per value of an `os` matrix, named
    `<name> (<value>)`, else one named by its `name:` or its key, with the
    `runner.os` and `matrix.os` its steps read."""
    legs = []
    for job_id, job in workflow["jobs"].items():
        name = str(job.get("name", job_id))
        runs_on = str(job.get("runs-on"))
        values = ((job.get("strategy") or {}).get("matrix") or {}).get("os")
        for value in values if values is not None else [None]:
            runner = runs_on if value is None else MATRIX_OS.sub(str(value), runs_on)
            context = {"runner.os": next((os for start, os in RUNNER_OS.items() if runner.startswith(start)), UNKNOWN)}
            if value is not None:
                context["matrix.os"] = str(value)
            legs.append(WorkflowLeg(job_id, name if value is None else f"{name} ({value})", runner, context))
    return legs


def _name(step: dict) -> str:
    return str(step.get("name") or step.get("uses") or (_command(step).splitlines() or ["a step"])[0])


def _command(step: dict) -> str:
    return str(step.get("run", "")).strip()


def _runs(step: dict, leg: WorkflowLeg, outcomes: dict[str, str] | None = None) -> Any:
    return _read(step.get("if"), {**leg.context, **(outcomes or {})}, True)


def _carries(value: Any, leg: WorkflowLeg) -> Any:
    return _read(value, leg.context, False)


def _is_warning(step: dict) -> bool:
    return WARNING in _command(step)


def _is_setup(step: dict) -> bool:
    """A checkout, setup or install step: one that uses an action, or `npm ci`."""
    return "uses" in step or _command(step) == INSTALL


def _checks(job: dict, leg: WorkflowLeg) -> list[dict]:
    """The steps the leg runs that run a check: each with a `run`, other than
    `npm ci` and a step that prints a warning."""
    return [
        step
        for step in job.get("steps", [])
        if "run" in step and not _is_setup(step) and not _is_warning(step) and _runs(step, leg) is not False
    ]


def _leg(legs: list[WorkflowLeg], check: str, runner: str) -> WorkflowLeg | None:
    found = [leg for leg in legs if leg.check == check and leg.runner == runner]
    return found[0] if len(found) == 1 else None


def native_windows_script_problems(scripts: dict) -> list[str]:
    """`npm run test:native-windows` runs pytest on the refusal's module alone."""
    script = scripts.get(NATIVE_WINDOWS_SCRIPT)
    if not script:
        return [f"package.json has no {NATIVE_WINDOWS_SCRIPT} script"]
    words = shlex.split(script)
    problems = []
    if "pytest" not in words:
        problems.append(f"npm run {NATIVE_WINDOWS_SCRIPT} runs no pytest")
    if any(word in {"&&", "||", ";", "|", "&"} or word.endswith(";") for word in words):
        problems.append(f"npm run {NATIVE_WINDOWS_SCRIPT} runs a second command")
    paths = [word for word in words if "=" not in word and not word.startswith("-") and ("/" in word or word.endswith(".py"))]
    if paths != [NATIVE_WINDOWS_MODULE]:
        problems.append(
            f"npm run {NATIVE_WINDOWS_SCRIPT} runs {', '.join(paths) or 'no test file'}, not {NATIVE_WINDOWS_MODULE} alone"
        )
    return problems


def windows_leg_run_problems(workflow: dict, scripts: dict) -> list[str]:
    """What the two Windows legs run, that every other leg but the macOS job's runs on Linux, and that each Linux leg
    runs as before."""
    jobs = workflow["jobs"]
    legs = workflow_legs(workflow)
    problems = []
    for runner, runs in ((WINDOWS, WINDOWS_RUNS), (LINUX, LINUX_RUNS)):
        for job_id, expected in runs.items():
            check = f"{job_id} ({runner})"
            leg = _leg(legs, check, runner)
            if leg is None:
                problems.append(f"no leg on {runner} reports the check {check}")
                continue
            commands = [_command(step) for step in _checks(jobs[leg.job], leg)]
            for command in expected:
                if command not in commands:
                    problems.append(f"the leg {check} does not run {command}")
            if runner == WINDOWS:
                for command in commands:
                    if command not in expected:
                        problems.append(f"the leg {check} also runs {command.splitlines()[0]}")
    off_linux = {*((f"{job_id} ({WINDOWS})", WINDOWS) for job_id in WINDOWS_RUNS), (MACOS_JOB, MACOS)}
    for leg in legs:
        if leg.context["runner.os"] != "Linux":
            if (leg.check, leg.runner) not in off_linux:
                problems.append(f"the leg {leg.check} runs on {leg.runner}")
            continue
        windows = [other for other in legs if other.job == leg.job and other.context["runner.os"] == "Windows"]
        for step in jobs[leg.job].get("steps", []):
            written_for_windows = any(_runs(step, other) is not False for other in windows)
            if _runs(step, leg) is False and not written_for_windows:
                problems.append(f"the leg {leg.check} skips {_name(step)}")
    problems.extend(native_windows_script_problems(scripts))
    return problems


def windows_leg_report_problems(workflow: dict) -> list[str]:
    """The two Windows legs report without being required, and no Linux leg carries continue-on-error."""
    jobs = workflow["jobs"]
    legs = workflow_legs(workflow)
    problems = []
    for leg in legs:
        if leg.context["runner.os"] != "Linux":
            continue
        job = jobs[leg.job]
        if _carries(job.get("continue-on-error"), leg) is not False:
            problems.append(f"the leg {leg.check} carries continue-on-error for the whole job")
        for step in job.get("steps", []):
            if _runs(step, leg) is not False and _carries(step.get("continue-on-error"), leg) is not False:
                problems.append(f"the leg {leg.check} carries continue-on-error on {_name(step)}")
    for job_id in WINDOWS_RUNS:
        check = f"{job_id} ({WINDOWS})"
        windows = _leg(legs, check, WINDOWS)
        if windows is None:
            problems.append(f"no leg on {WINDOWS} reports the check {check}")
            continue
        job = jobs[job_id]
        own = [leg for leg in legs if leg.job == job_id]
        if any(_carries(job.get("continue-on-error"), leg) is not False for leg in own):
            problems.append(f"the job {job_id} carries continue-on-error for the whole job, its checkout and install steps too")
        steps = job.get("steps", [])
        for step in steps:
            if _is_setup(step) and any(_carries(step.get("continue-on-error"), leg) is not False for leg in own):
                problems.append(f"the step {_name(step)} of the job {job_id} carries continue-on-error")
        tests = _checks(job, windows)
        for step in tests:
            if _carries(step.get("continue-on-error"), windows) is not True:
                problems.append(f"the test step {_name(step)} of the leg {check} does not carry continue-on-error: true")
        last = steps[-1] if steps else {}
        if not _is_warning(last) or _runs(last, windows) is False:
            problems.append(f"the job {job_id} has no last step that prints a warning on its Windows leg")
            continue
        quiet = {f"steps.{step['id']}.outcome".lower(): "success" for step in tests if step.get("id")}
        for step in tests:
            if not step.get("id"):
                problems.append(f"the test step {_name(step)} of the job {job_id} has no id, so no step reads its outcome")
                continue
            failed = {**quiet, f"steps.{step['id']}.outcome".lower(): "failure"}
            if _runs(last, windows, failed) is not True:
                problems.append(f"the warning of the job {job_id} does not print when {_command(step)} fails")
            if _command(step) not in _command(last):
                problems.append(f"the warning of the job {job_id} does not name {_command(step)}")
        if _runs(last, windows, quiet) is not False:
            problems.append(f"the warning of the job {job_id} prints when no test step failed")
    return problems


def _step(workflow: dict, job: str, run: str) -> dict:
    return next(step for step in workflow["jobs"][job]["steps"] if _command(step) == run)


def _uses(workflow: dict, job: str, prefix: str) -> dict:
    return next(step for step in workflow["jobs"][job]["steps"] if str(step.get("uses", "")).startswith(prefix))


def _insert_before_last(workflow: dict, job: str, step: dict) -> None:
    steps = workflow["jobs"][job]["steps"]
    steps.insert(len(steps) - 1, step)


def _move_last_before(workflow: dict, job: str, run: str) -> None:
    steps = workflow["jobs"][job]["steps"]
    last = steps.pop()
    steps.insert(steps.index(_step(workflow, job, run)), last)


class WorkflowSeed(NamedTuple):
    change: Callable[[dict, dict], None]
    expected: tuple[str, ...]


ON_WINDOWS = "${{ matrix.os == 'windows-latest' }}"

RUN_SEEDS = {
    "seeded-the-windows-python-leg-running-the-python-tests": WorkflowSeed(
        lambda w, s: _step(w, "python", "npm run test:native-windows").update(run=SUITE),
        (
            "the leg python (windows-latest) does not run npm run test:native-windows",
            "the leg python (windows-latest) also runs npm run test:python",
        ),
    ),
    "seeded-another-python-test-on-the-windows-leg": WorkflowSeed(
        lambda w, s: _insert_before_last(
            w, "python", {"name": "More tests", "if": "runner.os == 'Windows'", "run": "uv run --with pytest==9.1.1 pytest test/"}
        ),
        ("the leg python (windows-latest) also runs uv run --with pytest==9.1.1 pytest test/",),
    ),
    "seeded-the-refusal-module-beside-another": WorkflowSeed(
        lambda w, s: s.update({NATIVE_WINDOWS_SCRIPT: s[NATIVE_WINDOWS_SCRIPT] + " test/test-quality-workflow.py"}),
        ("npm run test:native-windows runs test/test-native-windows.py, test/test-quality-workflow.py, not",),
    ),
    "seeded-the-refusal-script-running-no-pytest": WorkflowSeed(
        lambda w, s: s.update({NATIVE_WINDOWS_SCRIPT: "uv run --script test/test-native-windows.py"}),
        ("npm run test:native-windows runs no pytest",),
    ),
    "seeded-the-refusal-script-running-a-second-command": WorkflowSeed(
        lambda w, s: s.update({NATIVE_WINDOWS_SCRIPT: s[NATIVE_WINDOWS_SCRIPT] + " && npm run test:python"}),
        ("npm run test:native-windows runs a second command",),
    ),
    "seeded-the-windows-validate-leg-without-the-cli-tests": WorkflowSeed(
        lambda w, s: _step(w, "validate", "npm run test:cli").update({"if": "runner.os == 'Linux'"}),
        ("the leg validate (windows-latest) does not run npm run test:cli",),
    ),
    "seeded-another-check-on-the-windows-validate-leg": WorkflowSeed(
        lambda w, s: _step(w, "validate", "npm run validate:skills").pop("if"),
        ("the leg validate (windows-latest) also runs npm run validate:skills",),
    ),
    "seeded-the-windows-validate-leg-renamed": WorkflowSeed(
        lambda w, s: w["jobs"]["validate"]["strategy"]["matrix"].update(os=[LINUX, "windows-2025"]),
        ("no leg on windows-latest reports the check validate (windows-latest)",),
    ),
    "seeded-the-python-job-renamed": WorkflowSeed(
        lambda w, s: w["jobs"]["python"].update(name="python tests"),
        (
            "no leg on windows-latest reports the check python (windows-latest)",
            "no leg on ubuntu-latest reports the check python (ubuntu-latest)",
        ),
    ),
    "seeded-the-linux-python-leg-without-the-python-tests": WorkflowSeed(
        lambda w, s: _step(w, "python", SUITE).update({"if": "runner.os == 'Windows'"}),
        ("the leg python (ubuntu-latest) does not run npm run test:python",),
    ),
    "seeded-a-linux-leg-skipping-a-check": WorkflowSeed(
        lambda w, s: _step(w, "validate", "npm run validate:refs").update({"if": "runner.os == 'macOS'"}),
        ("the leg validate (ubuntu-latest) skips Validate file references",),
    ),
    "seeded-a-linux-job-moved-to-windows": WorkflowSeed(
        lambda w, s: w["jobs"]["eslint"].update({"runs-on": WINDOWS}),
        ("the leg eslint runs on windows-latest",),
    ),
    "seeded-a-linux-job-moved-to-macos": WorkflowSeed(
        lambda w, s: w["jobs"]["eslint"].update({"runs-on": MACOS}),
        ("the leg eslint runs on macos-latest",),
    ),
    "seeded-a-python-leg-on-macos-beside-its-linux-one": WorkflowSeed(
        lambda w, s: w["jobs"]["python312"]["strategy"]["matrix"].update(os=[LINUX, MACOS]),
        ("the leg python 3.12 (macos-latest) runs on macos-latest",),
    ),
    "seeded-the-macos-job-moved-to-windows": WorkflowSeed(
        lambda w, s: w["jobs"][MACOS_JOB].update({"runs-on": WINDOWS}),
        ("the leg macos runs on windows-latest",),
    ),
    "seeded-the-macos-job-renamed": WorkflowSeed(
        lambda w, s: w["jobs"][MACOS_JOB].update(name="macos tests"),
        ("the leg macos tests runs on macos-latest",),
    ),
}

REPORT_SEEDS = {
    "seeded-the-python-job-without-its-windows-leg": WorkflowSeed(
        lambda w, s: w["jobs"]["python"]["strategy"]["matrix"].update(os=[LINUX]),
        ("no leg on windows-latest reports the check python (windows-latest)",),
    ),
    "seeded-a-windows-test-step-without-the-setting": WorkflowSeed(
        lambda w, s: _step(w, "validate", "npm run test:cli").pop("continue-on-error"),
        ("the test step Test CLI integration of the leg validate (windows-latest) does not carry continue-on-error: true",),
    ),
    "seeded-the-windows-python-test-step-without-the-setting": WorkflowSeed(
        lambda w, s: _step(w, "python", "npm run test:native-windows").pop("continue-on-error"),
        ("of the leg python (windows-latest) does not carry continue-on-error: true",),
    ),
    "seeded-a-linux-test-step-with-the-setting": WorkflowSeed(
        lambda w, s: _step(w, "python", SUITE).update({"continue-on-error": True}),
        ("the leg python (ubuntu-latest) carries continue-on-error on Run Python tests",),
    ),
    "seeded-a-test-step-of-both-legs-with-the-setting-on-both": WorkflowSeed(
        lambda w, s: _step(w, "validate", "npm run test:install").update({"continue-on-error": True}),
        ("the leg validate (ubuntu-latest) carries continue-on-error on Test installation components",),
    ),
    "seeded-a-linux-job-with-the-setting": WorkflowSeed(
        lambda w, s: w["jobs"]["eslint"].update({"continue-on-error": True}),
        ("the leg eslint carries continue-on-error for the whole job",),
    ),
    "seeded-the-whole-windows-job-with-the-setting": WorkflowSeed(
        lambda w, s: w["jobs"]["validate"].update({"continue-on-error": ON_WINDOWS}),
        ("the job validate carries continue-on-error for the whole job",),
    ),
    "seeded-a-checkout-with-the-setting": WorkflowSeed(
        lambda w, s: _uses(w, "python", CHECKOUT).update({"continue-on-error": ON_WINDOWS}),
        ("the step Checkout of the job python carries continue-on-error",),
    ),
    "seeded-an-install-step-with-the-setting": WorkflowSeed(
        lambda w, s: _step(w, "validate", INSTALL).update({"continue-on-error": ON_WINDOWS}),
        ("the step Install dependencies of the job validate carries continue-on-error",),
    ),
    "seeded-no-warning-step": WorkflowSeed(
        lambda w, s: w["jobs"]["validate"]["steps"].pop(),
        ("the job validate has no last step that prints a warning on its Windows leg",),
    ),
    "seeded-a-warning-step-that-is-not-last": WorkflowSeed(
        lambda w, s: _move_last_before(w, "python", "npm run test:native-windows"),
        ("the job python has no last step that prints a warning on its Windows leg",),
    ),
    "seeded-a-warning-step-that-skips-the-windows-leg": WorkflowSeed(
        lambda w, s: w["jobs"]["python"]["steps"][-1].update(
            {"if": "runner.os == 'Linux' && steps.test-native-windows.outcome == 'failure'"}
        ),
        ("the job python has no last step that prints a warning on its Windows leg",),
    ),
    "seeded-a-warning-not-printed-when-the-cli-tests-fail": WorkflowSeed(
        lambda w, s: w["jobs"]["validate"]["steps"][-1].update(
            {"if": "runner.os == 'Windows' && steps.test-install.outcome == 'failure'"}
        ),
        ("the warning of the job validate does not print when npm run test:cli fails",),
    ),
    "seeded-a-warning-that-does-not-name-the-cli-tests": WorkflowSeed(
        lambda w, s: w["jobs"]["validate"]["steps"][-1].update(
            run=_command(w["jobs"]["validate"]["steps"][-1]).replace("npm run test:cli", "a test step")
        ),
        ("the warning of the job validate does not name npm run test:cli",),
    ),
    "seeded-a-warning-printed-when-nothing-failed": WorkflowSeed(
        lambda w, s: w["jobs"]["python"]["steps"][-1].update({"if": "runner.os == 'Windows'"}),
        ("the warning of the job python prints when no test step failed",),
    ),
    "seeded-a-test-step-without-an-id": WorkflowSeed(
        lambda w, s: _step(w, "validate", "npm run test:install").pop("id"),
        ("the test step Test installation components of the job validate has no id",),
    ),
}


def _seeded_problems(seed: WorkflowSeed, check: Callable[[dict, dict], list[str]], tmp_path: Path) -> list[str]:
    """`check` on a copy of quality.yaml and of package.json's scripts, each
    with `seed`'s change, written to a temporary folder and read back."""
    workflow = yaml.safe_load(QUALITY.read_text(encoding="utf-8"))
    scripts = json.loads(PACKAGE.read_text(encoding="utf-8"))["scripts"]
    seed.change(workflow, scripts)
    written = tmp_path / "quality.yaml"
    written.write_text(yaml.safe_dump(workflow, sort_keys=False), encoding="utf-8")
    package = tmp_path / "package.json"
    package.write_text(json.dumps({"scripts": scripts}), encoding="utf-8")
    return check(
        yaml.safe_load(written.read_text(encoding="utf-8")),
        json.loads(package.read_text(encoding="utf-8"))["scripts"],
    )


@pytest.mark.parametrize("seed", [None, *RUN_SEEDS], ids=["quality-workflow", *RUN_SEEDS])
def test_windows_legs_run_installer_and_refusal_only(seed, tmp_path):
    if seed is None:
        workflow = yaml.safe_load(QUALITY.read_text(encoding="utf-8"))
        scripts = json.loads(PACKAGE.read_text(encoding="utf-8"))["scripts"]
        assert windows_leg_run_problems(workflow, scripts) == []
        return
    problems = _seeded_problems(RUN_SEEDS[seed], windows_leg_run_problems, tmp_path)
    for expected in RUN_SEEDS[seed].expected:
        assert any(expected in problem for problem in problems), problems


@pytest.mark.parametrize("seed", [None, *REPORT_SEEDS], ids=["quality-workflow", *REPORT_SEEDS])
def test_windows_legs_report_only(seed, tmp_path):
    if seed is None:
        assert windows_leg_report_problems(yaml.safe_load(QUALITY.read_text(encoding="utf-8"))) == []
        return
    problems = _seeded_problems(REPORT_SEEDS[seed], lambda workflow, scripts: windows_leg_report_problems(workflow), tmp_path)
    for expected in REPORT_SEEDS[seed].expected:
        assert any(expected in problem for problem in problems), problems


# --- The macOS job -----------------------------------------------------------

KERNEL_TESTS = "skills/ultracode-goal/scripts/tests"
PROCESS_WALK_MODULE = f"{KERNEL_TESTS}/test_process_walk.py"
CLAIM_CHECK_MODULE = f"{KERNEL_TESTS}/test_claim_check.py"
# What a test that needs a file system that ignores letter case says when it skips itself.
IGNORED_CASE_SKIP = "needs a case-insensitive filesystem"
SKIP_REASONS = "-rs"
# The variables pytest takes options and plugins from.
PYTEST_ENV = {"PYTEST_ADDOPTS", "PYTEST_PLUGINS"}


def _pytest_selection(step: dict) -> list[str]:
    """The files and test ids a step hands pytest; none for a step that runs no pytest."""
    words = shlex.split(_command(step))
    return [word for word in words[words.index("pytest") + 1 :] if not word.startswith("-")] if "pytest" in words else []


def _pinned_pytest(command: str) -> str | None:
    """The `pytest==<version>` a uv command line asks for."""
    return next((word for word in shlex.split(command) if word.startswith("pytest==")), None)


def _ignored_case_tests() -> list[str]:
    """The ids of test_claim_check.py's tests that skip themselves where letter case counts."""
    source = (REPO_ROOT / CLAIM_CHECK_MODULE).read_text(encoding="utf-8")
    lines = source.splitlines()
    tests = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
    return [
        f"{CLAIM_CHECK_MODULE}::{test.name}"
        for test in tests
        if IGNORED_CASE_SKIP in "\n".join(lines[test.lineno - 1 : test.end_lineno])
    ]


def _process_walk_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    if [PROCESS_WALK_MODULE] in [_pytest_selection(step) for step in _checks(job, leg)]:
        return []
    return [f"no test step of the macOS job runs {PROCESS_WALK_MODULE}"]


def _claim_check_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    found = [selection for selection in map(_pytest_selection, _checks(job, leg)) if CLAIM_CHECK_MODULE in " ".join(selection)]
    if [sorted(selection) for selection in found] == [sorted(_ignored_case_tests())]:
        return []
    return [f"the macOS job runs {found}, not by id the tests of {CLAIM_CHECK_MODULE} that need a file system ignoring case"]


def _macos_pytest_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    """Each check the job runs is one of the two pytest runs, on the suite's pytest, printing why a test was skipped."""
    problems = []
    pinned = _pinned_pytest(scripts["test:python"])
    for step in _checks(job, leg):
        if not any(word.startswith((PROCESS_WALK_MODULE, CLAIM_CHECK_MODULE)) for word in _pytest_selection(step)):
            problems.append(f"the macOS job also runs {_command(step).splitlines()[0]}")
            continue
        if _pinned_pytest(_command(step)) != pinned:
            problems.append(f"the test step {_name(step)} does not run {pinned}")
        if SKIP_REASONS not in shlex.split(_command(step)):
            problems.append(f"the test step {_name(step)} prints no skip reason")
    return problems


def _macos_held_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    """What can keep the job, or a test of its steps, from running while the check stays green."""
    problems = [f"the macOS job carries {key}, which can keep it from running" for key in ("if", "needs") if key in job]
    tests = _checks(job, leg)
    for where, env in [("the macOS job", job.get("env")), *((f"the test step {_name(step)}", step.get("env")) for step in tests)]:
        problems += [f"{where} hands pytest {name} in its env" for name in env or {} if name.upper() in PYTEST_ENV]
    for step in tests:
        words = shlex.split(_command(step))
        options = [word for word in words[words.index("pytest") + 1 :] if word.startswith("-")] if "pytest" in words else []
        problems += [f"the test step {_name(step)} hands pytest {word}" for word in options if word != SKIP_REASONS]
        if _runs(step, leg) is UNKNOWN:
            problems.append(f"the test step {_name(step)} has an if this check cannot read")
    return problems


def _macos_python_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    """The job's checkout and setup-uv steps are the python job's, but for the minor, which is one of the range."""
    problems = []
    for prefix, action in ((CHECKOUT, "checkout"), (SETUP_UV, "setup-uv")):
        if step_of(job, prefix) != step_of(python, prefix):
            problems.append(f"the macOS job's {action} step is not the python job's")
    minor = (_uses({"jobs": {MACOS_JOB: job}}, MACOS_JOB, SETUP_UV).get("with") or {}).get("python-version")
    if minor not in MINORS:
        problems.append(f"the macOS job runs {minor}, outside the range")
    return problems


def _macos_setting_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    bare = [_name(step) for step in _checks(job, leg) if step.get("continue-on-error") is not True]
    return [f"the test step {name} of the macOS job does not carry continue-on-error: true" for name in bare]


def _macos_setup_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    problems = []
    if _carries(job.get("continue-on-error"), leg) is not False:
        problems.append("the macOS job carries continue-on-error for the whole job, its checkout and install steps too")
    setup = [step for step in job.get("steps", []) if _is_setup(step)]
    for step in setup:
        if _carries(step.get("continue-on-error"), leg) is not False:
            problems.append(f"the step {_name(step)} of the macOS job carries continue-on-error")
    for prefix in (CHECKOUT, SETUP_UV):
        if not any(str(step.get("uses", "")).startswith(prefix) for step in setup):
            problems.append(f"the macOS job has no {prefix[:-1]} step")
    return problems


def _printed_warnings(step: dict, leg: WorkflowLeg, outcomes: dict[str, str]) -> tuple[int, list[str]]:
    """The exit status of a warning step and the warnings it prints, its script run in bash as a runner starts it,
    when the steps before it ended with `outcomes`; none where its `if:` keeps it from running."""
    if _runs(step, leg, outcomes) is not True:
        return 0, []
    context = {**leg.context, **outcomes}
    given = {name: str(_Expression(str(value), context)._or()) for name, value in (step.get("env") or {}).items()}
    done = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", _command(step)],
        env={"PATH": os.environ["PATH"], **given},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return done.returncode, [line for line in done.stdout.splitlines() if line.startswith(WARNING)]


def _macos_warning_problems(job: dict, leg: WorkflowLeg, python: dict, scripts: dict) -> list[str]:
    tests, last = _checks(job, leg), job["steps"][-1]
    if not _is_warning(last):
        return ["the macOS job's last step prints no warning"]
    unread = [_name(step) for step in tests if not step.get("id")]
    if unread:
        return [f"the test step {name} of the macOS job has no id, so no step reads its outcome" for name in unread]
    problems = []
    for outcomes in itertools.product(("success", "failure"), repeat=len(tests)):
        ended = {f"steps.{step['id']}.outcome".lower(): outcome for step, outcome in zip(tests, outcomes)}
        failed = [_name(step) for step, outcome in zip(tests, outcomes) if outcome == "failure"]
        status, warnings = _printed_warnings(last, leg, ended)
        if status != 0:
            problems.append(f"the macOS job's warning step exits {status} when {failed} failed")
        if len(warnings) != len(failed) or not all(name in warning for name, warning in zip(failed, warnings)):
            problems.append(f"when {failed} failed, the macOS job warns {warnings}")
    return problems


MACOS_RUNS = {
    "the-process-walk-tests": _process_walk_problems,
    "the-claim-check-tests-by-id": _claim_check_problems,
    "the-suites-pytest-with-skip-reasons": _macos_pytest_problems,
    "the-python-jobs-checkout-and-setup": _macos_python_problems,
    "nothing-holds-a-test-back": _macos_held_problems,
}
MACOS_REPORTS = {
    "each-test-step-carries-the-setting": _macos_setting_problems,
    "the-last-step-warns-of-what-failed": _macos_warning_problems,
    "the-checkout-and-install-steps-carry-no-setting": _macos_setup_problems,
}


def macos_job_problems(rule: Callable[..., list[str]], workflow: dict, scripts: dict) -> list[str]:
    """What one rule of the macOS job finds, or that no leg on macOS reports its check."""
    leg = _leg(workflow_legs(workflow), MACOS_JOB, MACOS)
    if leg is None:
        return [f"no leg on {MACOS} reports the check {MACOS_JOB}"]
    job = workflow["jobs"][leg.job]
    # A job's steps see the workflow's `env` too.
    job = {**job, "env": {**(workflow.get("env") or {}), **(job.get("env") or {})}}
    return rule(job, leg, workflow["jobs"]["python"], scripts)


def _macos_step(workflow: dict, module: str) -> dict:
    """The macOS job's test step that runs tests of `module`."""
    return next(step for step in workflow["jobs"][MACOS_JOB]["steps"] if module in _command(step))


def _rewritten(step: dict, old: str, new: str) -> None:
    assert old in step["run"]
    step["run"] = step["run"].replace(old, new)


class MacosSeed(NamedTuple):
    rule: str
    change: Callable[[dict, dict], None]
    expected: str


MACOS_RUN_SEEDS = {
    "seeded-no-macos-job": MacosSeed(
        "the-process-walk-tests",
        lambda w, s: w["jobs"].pop(MACOS_JOB),
        "no leg on macos-latest reports the check macos",
    ),
    "seeded-the-macos-job-on-linux": MacosSeed(
        "the-process-walk-tests",
        lambda w, s: w["jobs"][MACOS_JOB].update({"runs-on": LINUX}),
        "no leg on macos-latest reports the check macos",
    ),
    "seeded-the-process-walk-step-skipped-on-macos": MacosSeed(
        "the-process-walk-tests",
        lambda w, s: _macos_step(w, PROCESS_WALK_MODULE).update({"if": "runner.os == 'Linux'"}),
        "no test step of the macOS job runs skills/ultracode-goal/scripts/tests/test_process_walk.py",
    ),
    "seeded-one-test-of-the-process-walk-alone": MacosSeed(
        "the-process-walk-tests",
        lambda w, s: _rewritten(
            _macos_step(w, PROCESS_WALK_MODULE), PROCESS_WALK_MODULE, f"{PROCESS_WALK_MODULE}::test_pid_reuse_reads_gone"
        ),
        "no test step of the macOS job runs skills/ultracode-goal/scripts/tests/test_process_walk.py",
    ),
    "seeded-one-claim-check-test-left-out": MacosSeed(
        "the-claim-check-tests-by-id",
        lambda w, s: _rewritten(_macos_step(w, CLAIM_CHECK_MODULE), _ignored_case_tests()[-1], ""),
        "not by id the tests of skills/ultracode-goal/scripts/tests/test_claim_check.py",
    ),
    "seeded-the-whole-claim-check-module": MacosSeed(
        "the-claim-check-tests-by-id",
        lambda w, s: _macos_step(w, CLAIM_CHECK_MODULE).update(run=f"uv run --with pytest==9.1.1 pytest -rs {CLAIM_CHECK_MODULE}"),
        "not by id the tests of skills/ultracode-goal/scripts/tests/test_claim_check.py",
    ),
    "seeded-another-pytest": MacosSeed(
        "the-suites-pytest-with-skip-reasons",
        lambda w, s: s.update({"test:python": s["test:python"].replace("pytest==", "pytest==99.")}),
        "does not run pytest==99.",
    ),
    "seeded-a-test-step-hiding-its-skips": MacosSeed(
        "the-suites-pytest-with-skip-reasons",
        lambda w, s: _rewritten(_macos_step(w, CLAIM_CHECK_MODULE), " -rs", ""),
        "prints no skip reason",
    ),
    "seeded-a-further-check": MacosSeed(
        "the-suites-pytest-with-skip-reasons",
        lambda w, s: _insert_before_last(w, MACOS_JOB, {"name": "More tests", "run": SUITE}),
        "the macOS job also runs npm run test:python",
    ),
    "seeded-a-minor-past-the-range": MacosSeed(
        "the-python-jobs-checkout-and-setup",
        lambda w, s: _set_version(w, MACOS_JOB, "3.16"),
        "the macOS job runs 3.16, outside the range",
    ),
    "seeded-another-setup-uv": MacosSeed(
        "the-python-jobs-checkout-and-setup",
        lambda w, s: _uses(w, MACOS_JOB, SETUP_UV)["with"].pop("cache-dependency-glob"),
        "the macOS job's setup-uv step is not the python job's",
    ),
    "seeded-another-checkout": MacosSeed(
        "the-python-jobs-checkout-and-setup",
        lambda w, s: _uses(w, MACOS_JOB, CHECKOUT).update({"with": {"fetch-depth": 0}}),
        "the macOS job's checkout step is not the python job's",
    ),
    "seeded-a-job-with-an-if": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: w["jobs"][MACOS_JOB].update({"if": "github.event_name == 'schedule'"}),
        "the macOS job carries if,",
    ),
    "seeded-a-job-that-waits-on-another": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: w["jobs"][MACOS_JOB].update(needs=["python"]),
        "the macOS job carries needs,",
    ),
    "seeded-a-job-env-that-only-collects": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: w["jobs"][MACOS_JOB].update(env={"PYTEST_ADDOPTS": "--collect-only"}),
        "the macOS job hands pytest PYTEST_ADDOPTS in its env",
    ),
    "seeded-a-workflow-env-that-only-collects": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: w.update(env={"PYTEST_ADDOPTS": "--collect-only"}),
        "the macOS job hands pytest PYTEST_ADDOPTS in its env",
    ),
    "seeded-a-step-env-that-only-collects": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: _macos_step(w, PROCESS_WALK_MODULE).update(env={"PYTEST_ADDOPTS": "--collect-only"}),
        "the test step Test the process walk hands pytest PYTEST_ADDOPTS in its env",
    ),
    "seeded-a-step-that-only-collects": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: _rewritten(_macos_step(w, PROCESS_WALK_MODULE), " -rs", " -rs --collect-only"),
        "the test step Test the process walk hands pytest --collect-only",
    ),
    "seeded-a-step-that-deselects-a-test": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: _rewritten(
            _macos_step(w, CLAIM_CHECK_MODULE), " -rs", f" -rs --deselect={_ignored_case_tests()[-1]}"
        ),
        "the test step Test the claim check where letter case is ignored hands pytest --deselect=",
    ),
    "seeded-a-step-with-an-if-that-cannot-be-read": MacosSeed(
        "nothing-holds-a-test-back",
        lambda w, s: _macos_step(w, PROCESS_WALK_MODULE).update({"if": "vars.RUN_THE_WALK == 'yes'"}),
        "the test step Test the process walk has an if this check cannot read",
    ),
}

MACOS_REPORT_SEEDS = {
    "seeded-the-process-walk-step-without-the-setting": MacosSeed(
        "each-test-step-carries-the-setting",
        lambda w, s: _macos_step(w, PROCESS_WALK_MODULE).pop("continue-on-error"),
        "does not carry continue-on-error: true",
    ),
    "seeded-the-claim-check-step-without-the-setting": MacosSeed(
        "each-test-step-carries-the-setting",
        lambda w, s: _macos_step(w, CLAIM_CHECK_MODULE).pop("continue-on-error"),
        "does not carry continue-on-error: true",
    ),
    "seeded-a-checkout-with-the-setting": MacosSeed(
        "the-checkout-and-install-steps-carry-no-setting",
        lambda w, s: _uses(w, MACOS_JOB, CHECKOUT).update({"continue-on-error": True}),
        "the step Checkout of the macOS job carries continue-on-error",
    ),
    "seeded-an-install-step-with-the-setting": MacosSeed(
        "the-checkout-and-install-steps-carry-no-setting",
        lambda w, s: _uses(w, MACOS_JOB, SETUP_UV).update({"continue-on-error": True}),
        "the step Install uv of the macOS job carries continue-on-error",
    ),
    "seeded-the-whole-job-with-the-setting": MacosSeed(
        "the-checkout-and-install-steps-carry-no-setting",
        lambda w, s: w["jobs"][MACOS_JOB].update({"continue-on-error": True}),
        "the macOS job carries continue-on-error for the whole job",
    ),
    "seeded-no-install-step": MacosSeed(
        "the-checkout-and-install-steps-carry-no-setting",
        lambda w, s: w["jobs"][MACOS_JOB]["steps"].remove(_uses(w, MACOS_JOB, SETUP_UV)),
        "the macOS job has no astral-sh/setup-uv step",
    ),
    "seeded-no-warning-step": MacosSeed(
        "the-last-step-warns-of-what-failed",
        lambda w, s: w["jobs"][MACOS_JOB]["steps"].pop(),
        "the macOS job's last step prints no warning",
    ),
    "seeded-a-warning-that-reads-one-test-step-only": MacosSeed(
        "the-last-step-warns-of-what-failed",
        lambda w, s: w["jobs"][MACOS_JOB]["steps"][-1].update(
            {"if": f"steps.{_macos_step(w, PROCESS_WALK_MODULE)['id']}.outcome == 'failure'"}
        ),
        "failed, the macOS job warns []",
    ),
    "seeded-a-warning-that-names-no-step": MacosSeed(
        "the-last-step-warns-of-what-failed",
        lambda w, s: _rewritten(
            w["jobs"][MACOS_JOB]["steps"][-1], _name(_macos_step(w, CLAIM_CHECK_MODULE)), "A test step"
        ),
        "failed, the macOS job warns ['::warning",
    ),
    "seeded-a-warning-printed-when-nothing-failed": MacosSeed(
        "the-last-step-warns-of-what-failed",
        lambda w, s: w["jobs"][MACOS_JOB]["steps"][-1].update({"if": "always()", "run": 'echo "::warning::a test step failed"'}),
        "when [] failed, the macOS job warns ['::warning",
    ),
    "seeded-a-warning-step-that-fails": MacosSeed(
        "the-last-step-warns-of-what-failed",
        lambda w, s: w["jobs"][MACOS_JOB]["steps"][-1].update(run=_command(w["jobs"][MACOS_JOB]["steps"][-1]) + "\nexit 3"),
        "the macOS job's warning step exits 3",
    ),
    "seeded-a-test-step-without-an-id": MacosSeed(
        "the-last-step-warns-of-what-failed",
        lambda w, s: _macos_step(w, PROCESS_WALK_MODULE).pop("id"),
        "of the macOS job has no id",
    ),
}


def _check_macos_case(case: str, rules: dict, seeds: dict[str, MacosSeed], tmp_path: Path) -> None:
    """One rule on quality.yaml, where it finds nothing, or a seed's rule on the seed's copy, where it reports it."""
    if case in rules:
        workflow = yaml.safe_load(QUALITY.read_text(encoding="utf-8"))
        scripts = json.loads(PACKAGE.read_text(encoding="utf-8"))["scripts"]
        assert macos_job_problems(rules[case], workflow, scripts) == []
        return
    seed = seeds[case]
    change = WorkflowSeed(seed.change, (seed.expected,))
    problems = _seeded_problems(change, lambda workflow, scripts: macos_job_problems(rules[seed.rule], workflow, scripts), tmp_path)
    assert any(seed.expected in problem for problem in problems), problems


@pytest.mark.parametrize("case", [*MACOS_RUNS, *MACOS_RUN_SEEDS])
def test_macos_job_runs_process_walk(case, tmp_path):
    _check_macos_case(case, MACOS_RUNS, MACOS_RUN_SEEDS, tmp_path)


@pytest.mark.parametrize("case", [*MACOS_REPORTS, *MACOS_REPORT_SEEDS])
def test_macos_job_reports_only(case, tmp_path):
    _check_macos_case(case, MACOS_REPORTS, MACOS_REPORT_SEEDS, tmp_path)
