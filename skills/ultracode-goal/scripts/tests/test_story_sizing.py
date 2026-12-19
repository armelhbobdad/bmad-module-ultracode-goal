#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for scripts/story_sizing.py.

The centre of gravity is the substring bug the module exists to retire: a
hand-rolled parser improvised for the claim map on a real run reported two false
double-claims by matching the `1` inside `REQ-1`. Every id here is compared as a
whole token, so that confusion is unrepresentable rather than merely unlikely --
and `test_req_1_does_not_collide_with_bare_1` is the fixture that pins it.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "story_sizing.py"


def _load():
    spec = importlib.util.spec_from_file_location("story_sizing", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load()


def _run(*argv: str) -> tuple[int, dict | None]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *argv], capture_output=True, text=True
    )
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, None


# ---------------------------------------------------------------------------
# The bug this module retires.


def test_req_1_does_not_collide_with_bare_1() -> None:
    """`REQ-1`, `AC-1` and `1` are three distinct ids, not one seen three times.

    The improvised parser matched `1` as a substring of `REQ-1` and reported two
    false double-claims. Token equality makes that impossible.
    """
    result = mod.reconcile(
        ["AC-1", "REQ-1", "1"],
        {"7-1a": ["AC-1"], "7-1b": ["REQ-1"], "7-1c": ["1"]},
    )

    assert result["double_claimed"] == []
    assert result["unclaimed"] == []
    assert result["exactly_once"] is True
    assert result["claims"] == {"AC-1": ["7-1a"], "REQ-1": ["7-1b"], "1": ["7-1c"]}


def test_substring_matching_would_have_failed_this_fixture() -> None:
    """Twin: the rejected implementation, shown failing the fixture above.

    Without this the test above could pass for any reason at all; this pins that
    it passes BECAUSE the match is by equality.
    """
    parent = ["AC-1", "REQ-1", "1"]
    children = {"7-1a": ["AC-1"], "7-1b": ["REQ-1"], "7-1c": ["1"]}

    substring_claims = {
        ac: [row for row, claimed in children.items() if any(ac in c for c in claimed)]
        for ac in parent
    }

    assert len(substring_claims["1"]) == 3, (
        "the substring reading sees bare `1` inside AC-1 and REQ-1 too, which is "
        "exactly the two false double-claims observed on the real run"
    )
    assert mod.reconcile(parent, children)["double_claimed"] == []


# ---------------------------------------------------------------------------
# Reconciliation.


def test_unclaimed_and_double_claimed_are_both_reported() -> None:
    result = mod.reconcile(["AC-1", "AC-2", "AC-3"], {"a": ["AC-1", "AC-2"], "b": ["AC-2"]})

    assert result["unclaimed"] == ["AC-3"]
    assert result["double_claimed"] == ["AC-2"]
    assert result["exactly_once"] is False


def test_a_child_claiming_an_ac_the_parent_does_not_own_is_unknown_not_ignored() -> None:
    """Silently dropping it would read as a clean split over a fabricated AC."""
    result = mod.reconcile(["AC-1"], {"a": ["AC-1"], "b": ["AC-9"]})

    assert result["unknown_claims"] == {"b": ["AC-9"]}
    assert result["exactly_once"] is False


def test_one_child_claiming_the_same_ac_twice_is_not_a_double_claim() -> None:
    """Two children is a double claim; one child repeating itself is a typo."""
    result = mod.reconcile(["AC-1", "AC-2"], {"a": ["AC-1", "AC-1"], "b": ["AC-2"]})

    assert result["double_claimed"] == []
    assert result["claims"]["AC-1"] == ["a"]
    assert result["exactly_once"] is True


def test_duplicate_ids_in_the_parent_list_are_reported() -> None:
    """A parent list that already repeats an id cannot be claimed exactly once."""
    result = mod.reconcile(["AC-1", "AC-1"], {"a": ["AC-1"]})

    assert result["parent_ac_duplicates"] == ["AC-1"]
    assert result["exactly_once"] is False


# ---------------------------------------------------------------------------
# Sizing.


_CEILING = 24


@pytest.mark.parametrize(
    "acs",
    [
        pytest.param(_CEILING // 2, id="half-the-ceiling"),
        pytest.param(_CEILING // 2 + 1, id="past-half-the-ceiling"),
        pytest.param(_CEILING, id="the-ceiling"),
        pytest.param(3 * _CEILING, id="three-times-the-ceiling"),
        pytest.param(4 * _CEILING + 1, id="past-four-times-the-ceiling"),
    ],
)
def test_turn_ratio_retired(acs: int) -> None:
    """Turns are recorded and bound no story, so the criteria count against the
    turn ceiling judges none. A story whose criteria reach half the ceiling, or
    pass it, gets what a story of one criterion gets: its counts, their ratio,
    and no verdict. Nothing else in the output differs, and nothing is said
    beside it."""
    outputs = []
    for count in (1, acs):
        proc = subprocess.run(
            [
                sys.executable, str(SCRIPT), "--parent-acs", " ".join(str(n) for n in range(1, count + 1)),
                "--tasks", "5", "--turn-ceiling", str(_CEILING),
            ],
            capture_output=True, text=True,
        )
        assert proc.returncode == 0 and proc.stderr == "", proc.stderr
        outputs.append(json.loads(proc.stdout))
    small, large = outputs
    assert (large["ac_count"], large["ratio"]) == (acs, round(acs / _CEILING, 4))
    assert {key for key in {**small, **large} if small.get(key, "absent") != large.get(key, "absent")} == {"ac_count", "ratio"}
    assert large["implausible"] is None
    assert [key for key, value in large.items() if isinstance(value, bool)] == ["reconciled"], large


def test_a_split_parent_past_the_ceiling_gets_no_verdict() -> None:
    """The reconciling call sizes the parent too, and judges it as little: only
    its claim map says yes or no."""
    count = 4 * _CEILING + 1
    half = count // 2
    ids = [str(n) for n in range(1, count + 1)]
    split = ("--child", f"61-1a={','.join(ids[:half])}", "--child", f"61-1b={','.join(ids[half:])}")
    code, sized = _run("--parent-acs", " ".join(ids), *split, "--turn-ceiling", str(_CEILING))

    assert code == 0
    assert (sized["ac_count"], sized["ratio"], sized["implausible"]) == (count, round(count / _CEILING, 4), None)
    assert {key for key, value in sized.items() if isinstance(value, bool)} == {"reconciled", "exactly_once"}


def test_tasks_are_reported_and_enter_no_ratio() -> None:
    """A task list is how the author sliced the work, and it lists steps every
    row pays (read the skills, run the gates)."""
    sized = mod.size(9, 7, 25)

    assert sized["task_count"] == 7
    assert sized["ratio"] == 0.36
    assert "load" not in sized


def test_the_ratio_is_criteria_over_the_ceiling() -> None:
    assert mod.size(13, 9, 25)["ratio"] == 0.52


def test_an_absent_ceiling_leaves_no_ratio() -> None:
    sized = mod.size(8, 8, None)

    assert sized["implausible"] is None
    assert sized["ratio"] is None
    assert sized["ac_count"] == 8
    assert sized["task_count"] == 8


# ---------------------------------------------------------------------------
# CLI contract.


def test_cli_exits_1_on_a_failing_reconciliation_but_still_emits_json() -> None:
    """A failing claim map is a result to read, not a crash."""
    code, payload = _run("--parent-acs", "AC-1,AC-2", "--child", "a=AC-1")

    assert code == 1
    assert payload is not None
    assert payload["unclaimed"] == ["AC-2"]


def test_cli_exits_0_on_a_clean_reconciliation() -> None:
    code, payload = _run("--parent-acs", "AC-1", "--child", "a=AC-1")

    assert code == 0
    assert payload is not None and payload["exactly_once"] is True


def test_sizing_alone_does_not_claim_a_reconciliation_it_never_ran() -> None:
    """The pre-decomposition call has no children, so it reports none checked."""
    code, payload = _run("--parent-acs", "AC-1,AC-2", "--tasks", "3", "--turn-ceiling", "25")

    assert code == 0
    assert payload is not None
    assert payload["reconciled"] is False
    assert "exactly_once" not in payload


def test_the_sizing_call_reads_the_criteria_and_reports_the_tasks() -> None:
    """The call execute.md runs before a split, on a row of 9 criteria and 7
    tasks that was driven whole in 6 turns."""
    acs = ",".join("AC-%d" % n for n in range(1, 10))
    code, payload = _run("--parent-acs", acs, "--tasks", "7", "--turn-ceiling", "25")

    assert code == 0
    assert payload is not None
    assert payload["implausible"] is None
    assert payload["ratio"] == 0.36
    assert payload["task_count"] == 7
    assert "load" not in payload


EXECUTE = SCRIPT.parents[1] / "references" / "execute.md"


def _execute_sizing_call() -> list[str]:
    """The sizing call execute.md shows for before the split, its placeholders
    filled: argv after the script path."""
    text = " ".join(EXECUTE.read_text(encoding="utf-8").split())
    start = text.index("Before the split, call it with")
    call = text[text.index("`<start path> -I -S -B {skill-root}/scripts/story_sizing.py", start) + 1 :]
    call = call[: call.index("`")]
    filled = (
        call.replace("'<the row's ACs>'", "AC-1,AC-2,AC-3")
        .replace("<n>", "4")
        .replace("{workflow.max_turns_per_story}", "25")
    )
    argv = filled.split()
    assert argv[:6] == ["<start", "path>", "-I", "-S", "-B", "{skill-root}/scripts/story_sizing.py"], argv
    return argv[6:]


def test_the_sizing_call_execute_md_shows_runs_the_sizing_half() -> None:
    """execute.md showed only the reconciling call and said to drop `--child`
    for the sizing call; that call kept `--parent` and `--record`, which need a
    child, and exited 2. The sizing call it shows now is one the script runs."""
    argv = _execute_sizing_call()
    assert not {"--child", "--parent", "--record"} & set(argv), argv
    code, payload = _run(*argv)
    assert code == 0
    assert payload is not None
    assert payload["reconciled"] is False
    assert payload["ac_count"] == 3


def test_the_reconciling_call_without_its_children_is_a_usage_error(tmp_path: Path) -> None:
    """Twin: the reconciling call execute.md shows, with its `--child` rows
    dropped as the old sentence said, is refused (exit 2, no JSON)."""
    code, payload = _run(
        "--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "AC-1,AC-2", "--tasks", "4", "--turn-ceiling", "25"
    )
    assert code == 2
    assert payload is None
    assert "Called without `--child` before the split it does the sizing half only" not in EXECUTE.read_text(
        encoding="utf-8"
    )


def test_malformed_id_is_a_usage_error_not_a_dropped_token() -> None:
    """A dropped typo would surface as an AC nobody claimed: a false failure."""
    code, payload = _run("--parent-acs", "AC-1, oops!", "--child", "a=AC-1")

    assert code == 2
    assert payload is None


def test_child_without_an_equals_is_a_usage_error() -> None:
    code, _ = _run("--parent-acs", "AC-1", "--child", "a AC-1")

    assert code == 2


# ---------------------------------------------------------------------------
# The split record gate_eval.py --rollup reads a decomposed parent through.


def test_a_reconciled_split_writes_its_record(tmp_path: Path) -> None:
    code, payload = _run(
        "--parent", "7-1-the-login", "--record", str(tmp_path),
        "--parent-acs", "1 2 3", "--child", "7-1b=3", "--child", "7-1a=1,2",
    )

    record = tmp_path / ".split-7-1-the-login.json"
    assert code == 0
    assert payload is not None and payload["record"] == str(record)
    assert json.loads(record.read_text(encoding="utf-8")) == {
        "parent": "7-1-the-login",
        "children": ["7-1b", "7-1a"],
        "parent_acs": ["1", "2", "3"],
        "claims": {"7-1b": ["3"], "7-1a": ["1", "2"]},
    }, "the children keep the order given, which is the order of their rows"


def test_a_failing_split_writes_no_record_and_keeps_an_earlier_one(tmp_path: Path) -> None:
    """A record is evidence the claim map reconciled, so a failing run never
    writes one, and never overwrites the one a reconciling run left."""
    record = tmp_path / ".split-7-1.json"
    code, payload = _run("--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1 2", "--child", "7-1a=1")
    assert code == 1
    assert payload is not None and payload["record"] is None
    assert not record.exists()

    assert _run("--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1", "--child", "7-1a=1")[0] == 0
    before = record.read_text(encoding="utf-8")
    assert _run("--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1 2", "--child", "7-1a=1")[0] == 1
    assert record.read_text(encoding="utf-8") == before


def test_a_new_reconciled_split_replaces_the_record(tmp_path: Path) -> None:
    assert _run("--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1 2", "--child", "7-1a=1,2")[0] == 0
    assert _run(
        "--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1 2",
        "--child", "7-1a=1", "--child", "7-1b=2",
    )[0] == 0
    record = json.loads((tmp_path / ".split-7-1.json").read_text(encoding="utf-8"))
    assert record["children"] == ["7-1a", "7-1b"]


def test_without_the_record_flags_the_output_is_unchanged() -> None:
    code, payload = _run("--parent-acs", "1", "--child", "7-1a=1")
    assert code == 0
    assert payload is not None and "record" not in payload


@pytest.mark.parametrize(
    "argv",
    [
        ("--parent", "7-1", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--record", "{dir}", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", "7-1", "--record", "{dir}", "--parent-acs", "1"),
        ("--parent", "7-1", "--record", "{dir}", "--parent-acs", "1", "--child", "7-1=1"),
        ("--parent", "  ", "--record", "{dir}", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", "../7-1", "--record", "{dir}", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", "..\\7-1", "--record", "{dir}", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", " 7-1a ", "--record", "{dir}", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", "7-1", "--record", "{dir}/missing", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", "7-1", "--record", "{dir}/a-file", "--parent-acs", "1", "--child", "7-1a=1"),
        ("--parent", "7-1", "--record", "{dir}", "--parent-acs", "", "--child", "7-1a=AC-1"),
        ("--parent", "7-1", "--record", "{dir}", "--parent-acs", "1", "--child", "7-1a=1", "--child", "7-1b="),
    ],
    ids=[
        "parent-alone", "record-alone", "no-child", "parent-is-a-child", "blank-parent",
        "parent-path", "parent-backslash-path", "padded-parent-is-a-child", "missing-dir",
        "record-is-a-file", "no-parent-acs", "child-claims-nothing",
    ],
)
def test_a_record_it_cannot_write_is_a_usage_error(tmp_path: Path, argv: tuple[str, ...]) -> None:
    """Refused before anything is computed, with the cause named, rather than
    left to fail at the write."""
    (tmp_path / "a-file").write_text("x\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *(a.replace("{dir}", str(tmp_path)) for a in argv)],
        capture_output=True, text=True,
    )

    assert proc.returncode == 2
    assert proc.stdout == ""
    assert proc.stderr.startswith("usage error: "), proc.stderr
    assert not list(tmp_path.glob(".split-*"))


def test_a_padded_parent_names_the_record_by_its_key(tmp_path: Path) -> None:
    code, payload = _run("--parent", " 7-1 ", "--record", str(tmp_path), "--parent-acs", "1", "--child", "7-1a=1")

    assert code == 0
    record = json.loads((tmp_path / ".split-7-1.json").read_text(encoding="utf-8"))
    assert record["parent"] == "7-1"


def test_a_child_given_twice_is_a_usage_error() -> None:
    """Merging two --child flags for one row kept the last claims and dropped
    the rest, so a double claim or an unknown id in the dropped ones left the
    check, and the split record written on it."""
    code, payload = _run(
        "--parent-acs", "AC-1,AC-2", "--child", "7-1a=AC-1,AC-2,AC-9", "--child", "7-1b=AC-2", "--child", "7-1a=AC-1",
    )

    assert code == 2
    assert payload is None


def test_a_record_that_cannot_be_written_is_exit_2_not_a_traceback(tmp_path: Path) -> None:
    (tmp_path / ".split-7-1.json").mkdir()
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1", "--child", "7-1a=1"],
        capture_output=True, text=True,
    )

    assert proc.returncode == 2
    assert proc.stdout == ""
    assert "cannot write the split record" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not (tmp_path / ".split-7-1.json.tmp").exists(), "the staged copy is cleaned up"


def test_a_failed_rewrite_leaves_the_earlier_record_whole(tmp_path: Path) -> None:
    """The record is written beside itself and moved into place, so a write
    that fails cannot leave a truncated record the roll-up then refuses."""
    record = tmp_path / ".split-7-1.json"
    assert _run("--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1 2", "--child", "7-1a=1,2")[0] == 0
    before = record.read_text(encoding="utf-8")
    (tmp_path / ".split-7-1.json.tmp").mkdir()

    code, payload = _run(
        "--parent", "7-1", "--record", str(tmp_path), "--parent-acs", "1 2", "--child", "7-1a=1", "--child", "7-1b=2",
    )

    assert code == 2
    assert payload is None
    assert record.read_text(encoding="utf-8") == before


# ---------------------------------------------------------------------------
# The one writer of a split record.

_SKILLS = SCRIPT.parents[2]
# The calls that write or place a file: by their name alone, and, for a name a string or a list has too, by the module
# they are called on.
_WRITES = {"write_text", "write_bytes", "writelines", "write", "dump", "copyfile", "copy2", "symlink_to", "hardlink_to"}
_MODULE_WRITES = {"os": {"write", "replace", "rename", "link", "symlink"}, "shutil": {"copy", "move"}, "record_io": {"append", "replace"}}
_SPLIT_NAME = ".split-"


def _literals(node: ast.AST) -> list[str]:
    """The text of every string under `node`, the docstrings left out."""
    documented = {
        id(owner.body[0].value)
        for owner in ast.walk(node)
        if isinstance(owner, (ast.Module, ast.FunctionDef, ast.ClassDef)) and owner.body and isinstance(owner.body[0], ast.Expr)
    }
    return [found.value for found in ast.walk(node) if isinstance(found, ast.Constant) and isinstance(found.value, str) and id(found) not in documented]


def _opens_to_write(call: ast.Call) -> bool:
    given = [*call.args[1:], *(word.value for word in call.keywords if word.arg == "mode")]
    return any(isinstance(mode, ast.Constant) and isinstance(mode.value, str) and set(mode.value) & set("wax+") for mode in given)


def _writes(node: ast.AST, writers: set[str]) -> bool:
    """Whether `node` holds a call that writes a file, itself or through a function of `writers`."""
    for call in ast.walk(node):
        if not isinstance(call, ast.Call):
            continue
        func = call.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        owner = getattr(func.value, "id", "") if isinstance(func, ast.Attribute) else ""
        if name in writers or name in _WRITES or name in _MODULE_WRITES.get(owner, ()) or (name == "open" and _opens_to_write(call)):
            return True
    return False


def _calls(node: ast.AST) -> set[str]:
    """The name of every function `node` calls, a module's or an object's among them."""
    return {getattr(call.func, "attr", getattr(call.func, "id", "")) for call in ast.walk(node) if isinstance(call, ast.Call)}


def _name_givers(trees: list[ast.Module]) -> set[str]:
    """Each function of `trees` that gives the name or the path of a split record: one whose `return` holds it, or
    calls another such function."""
    returns = {
        (node.name, returned) for tree in trees for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
        for returned in ast.walk(node) if isinstance(returned, ast.Return) and returned.value is not None
    }
    givers: set[str] = set()
    while True:
        more = {name for name, returned in returns if _SPLIT_NAME in "".join(_literals(returned)) or _calls(returned) & givers} - givers
        if not more:
            return givers
        givers |= more


def _split_writers(skills: Path) -> list[str]:
    """Each script of the skills under `skills`, its tests left out, with a function that names a split record, itself
    or through a function of any script that gives the name, and writes a file, itself or through a function of its
    own."""
    found = []
    paths = [path for path in sorted(skills.glob("*/scripts/**/*.py")) if "tests" not in path.relative_to(skills).parts]
    trees = {path.relative_to(skills): ast.parse(path.read_text(encoding="utf-8")) for path in paths}
    givers = _name_givers(list(trees.values()))
    for relative, tree in trees.items():
        functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
        writers: set[str] = set()
        while True:
            more = {node.name for node in functions if _writes(node, writers)} - writers
            if not more:
                break
            writers |= more
        own = [statement for statement in tree.body if not isinstance(statement, (ast.FunctionDef, ast.ClassDef))]
        blocks = [*functions, ast.Module(body=own, type_ignores=[])]
        named = [node for node in blocks if any(_SPLIT_NAME in text for text in _literals(node)) or _calls(node) & givers]
        if any(_writes(node, writers) for node in named):
            found.append(relative.as_posix())
    return found


_SOLE_WRITER = "ultracode-goal/scripts/story_sizing.py"
# Each seeded writer: the script it stands in, and its source, put after what the script holds.
_SPLIT_SEEDS = {
    "seeded-the-gate-script-writing-one": (
        "ultracode-goal/scripts/gate_eval.py",
        "def _sample_split(folder, key):\n    (folder / f'.split-{key}.json').write_text('{}', encoding='utf-8')\n",
    ),
    "seeded-the-stop-hook-writing-one-through-its-own-writer": (
        "ultracode-goal/scripts/hooks/budget_stop.py",
        "def _sample_split(folder, key):\n    _write_text(folder / ('.split-%s.json' % key), '{}')\n",
    ),
    "seeded-a-new-script-opening-one-to-write": (
        "ucg-status/scripts/sample_split.py",
        "import sys\n\nwith open('.split-' + sys.argv[1] + '.json', 'w', encoding='utf-8') as handle:\n    handle.write('{}')\n",
    ),
    "seeded-a-script-writing-one-its-helper-names": (
        "ultracode-goal/scripts/gate_trail.py",
        "def _sample_name(key):\n    return f'.split-{key}.json'\n\n\n"
        "def _sample_split(folder, key):\n    (folder / _sample_name(key)).write_text('{}', encoding='utf-8')\n",
    ),
    "seeded-a-script-moving-one-into-place": (
        "ultracode-goal/scripts/gate_trail.py",
        "import os as _sample_os\nimport os\n\ndef _sample_split(staged, key):\n    os.replace(staged, f'.split-{key}.json')\n",
    ),
}


@pytest.mark.parametrize("case", ["the-skills", *_SPLIT_SEEDS])
def test_sole_split_writer(case, tmp_path: Path) -> None:
    """No script but this one writes a split record, the ones that read it
    among them."""
    if case == "the-skills":
        readers = [name for name in ("gate_eval.py", "gate_trail.py") if _SPLIT_NAME in SCRIPT.with_name(name).read_text(encoding="utf-8")]
        assert readers == ["gate_eval.py", "gate_trail.py"], "the readers the check tells from a writer"
        assert _split_writers(_SKILLS) == [_SOLE_WRITER]
        return
    script, added = _SPLIT_SEEDS[case]
    skills = tmp_path / "skills"
    for skill in sorted(_SKILLS.iterdir()):
        if (skill / "scripts").is_dir():
            shutil.copytree(skill / "scripts", skills / skill.name / "scripts", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    assert _split_writers(skills) == [_SOLE_WRITER]
    path = skills / script
    path.parent.mkdir(parents=True, exist_ok=True)
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(before + "\n\n" + added, encoding="utf-8")
    assert _split_writers(skills) == sorted([_SOLE_WRITER, script])
