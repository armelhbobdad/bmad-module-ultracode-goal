#!/usr/bin/env python3
"""quality.yaml: the legs that run the Python tests.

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

`python_leg_problems` reads a parsed workflow and returns one line per
problem. The test runs it on quality.yaml and on copies of it written to a
temporary folder, each with one problem seeded, on which it must report that
problem.

Needs PyYAML (`npm run test:python` provides it).
"""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Callable, NamedTuple

import pytest
import yaml

REPO_ROOT = Path(__file__).parent.parent
QUALITY = REPO_ROOT / ".github" / "workflows" / "quality.yaml"

MINORS = ("3.11", "3.12", "3.13", "3.14", "3.15")
MINIMUM = MINORS[0]
SUITE = "npm run test:python"
CHECKOUT = "actions/checkout@"
SETUP_UV = "astral-sh/setup-uv@"
LINUX = "ubuntu-latest"
WINDOWS = "windows-latest"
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
