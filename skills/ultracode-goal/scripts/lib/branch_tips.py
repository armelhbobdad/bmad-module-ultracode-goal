#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Where a segment's tip record says each branch stood, and where git has it: what a story start judges the branches from.

A shared kernel module, not a command: scripts import it as
``from lib import branch_tips``.

- ``tips_on_record`` is the one reading of the tip record's entries with the
  operator's tip rulings: where each ref stood, and which incidents are open;
- ``tip_refs`` and ``list_tips`` say which refs are read, and what git has
  there; ``remote_in_use`` which remote's copies are among them;
- ``branch_check`` is the check of the branch checked out, and
  ``segment_open`` the entry that opens a tip record.

`preflight_check.py` judges the moves by it at each story start and opens the
record at a segment launch; `resolve_write.py` writes the operator's tip
ruling by it. Stdlib only.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import NamedTuple

from lib import ids, launch_steps, pin_common, record_io, ucg_records
from lib.git_call import git_call
from lib.launch_steps import LOCAL_BRANCH, REMOTE_TRACKING

# How many seconds a call of git may take, a read of the code host among them.
GIT_SECONDS = 30
# The check that raises the REDs of a branch that moved with nothing to explain it, by its name among the manifest's `checks` and in the REDs of a story-start entry.
TIPS_CHECK = "branch_tips"
# A commit's id as git lists it, of either length. No other text is handed to git as one.
_WHOLE_COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# The name of a branch a script of UCG's own moved. Git gives no branch a name with a character left out here, and would
# read some of them as a pattern.
_BRANCH_NAME = re.compile(r"[^\x00-\x20\x7f~^:?*\[\\\ud800-\udfff]+")
# Under which a step holds the entry a close must come after whatever its Epic, beside those it holds by an Epic's id.
ANY_EPIC = ""
# What makes two incidents one: the ref, the two commits, and the entry or the ruling that gave the first of them.
_INCIDENT_KEY = ("ref", "from", "to", "from_sha256")


def checked_out(project_root: Path) -> str | None:
    """The branch checked out in `project_root`, `HEAD` where none is; None where git does not say."""
    try:
        done = git_call(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(project_root) if project_root else None,
            write=False,
            text=True,
            timeout=GIT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None if done.returncode == 0 else None


class TipRef(NamedTuple):
    """A ref a story start reads: the plain name of its branch; the remote it is the copy of, None for the local branch;
    and whether that branch is a protected one, which an Epic branch is not."""

    branch: str
    remote: str | None
    protected: bool

    @property
    def ref(self) -> str:
        return f"{LOCAL_BRANCH}{self.branch}" if self.remote is None else f"{REMOTE_TRACKING}{self.remote}/{self.branch}"

    @property
    def key(self) -> str:
        """The name a story-start entry holds its commit under: a local branch's plain one, else the ref's full one."""
        return self.branch if self.remote is None else self.ref


class Step(NamedTuple):
    """A move of a ref from the commit `base` to the commit `to`, each None where there is none: the `source` that gave
    `base`, an entry of the tip record or a ruling; `since`, the entries a close of the branch's Epic must come after to
    explain the move, None where no entry gave a commit for the ref: under the id of an Epic the latest start of one of its
    stories, and under ANY_EPIC the latest entry of a creation or a remediation commit, else the segment-open entry where
    that one gave a commit; and `recreated`, whether an entry shows that the branch was deleted and created again between
    the two."""

    base: str | None
    to: str | None
    source: dict | None
    since: dict[str | None, dict] | None
    recreated: bool = False


class Stand(NamedTuple):
    """Where the tip record says a ref stood (tip_stands): `base`, the last commit an entry or a ruling gave for it, which
    the next step is judged from, None where none did or a ruling accepted that it is gone; its `source` and its `since`,
    as a step holds them; `seen`, what the latest story start that judged it found there; `given`, whether an entry ever
    gave a commit for it; `there`, whether the record last shows it there; and `later`, the steps to `base` that no start
    has judged, which the entries of the moves UCG's own scripts made since the latest start that did left, None where
    there is no such entry since."""

    base: str | None = None
    source: dict | None = None
    since: dict[str | None, dict] | None = None
    seen: str | None = None
    given: bool = False
    there: bool = False
    later: tuple[Step, ...] | None = None


class Remote(NamedTuple):
    """The remote the segment's record names: its name, and the address git gave for that name by then, None where the entry
    that names it holds none."""

    name: str
    address: str | None


def _is_commit(held) -> bool:
    return isinstance(held, str) and _WHOLE_COMMIT_ID.fullmatch(held) is not None


def is_incident(held) -> bool:
    """Whether `held` is an incident as the check writes one: its words and its ref texts, its commits and its sha256
    texts or null."""
    words = ("kind", "branch", "ref", "why")
    return (
        isinstance(held, dict)
        and {*words, *_INCIDENT_KEY} <= set(held)
        and all(isinstance(held[key], str) for key in words)
        and all(isinstance(held[key], (str, type(None))) for key in _INCIDENT_KEY)
    )


def identity(incident: dict) -> tuple:
    return tuple(incident[key] for key in _INCIDENT_KEY)


def tip_reds(entry: dict) -> list | None:
    """What the REDs of the story-start entry `entry` hold of the check of the branch tips: an incident for each move, and
    the whole check where something could not be told. None where its REDs do not read as UCG writes them."""
    reds = entry.get("reds")
    if not isinstance(reds, list) or not all(isinstance(red, dict) for red in reds):
        return None
    return [red.get("inputs") for red in reds if red.get("check") == TIPS_CHECK]


def tip_incidents(entries: list[dict]) -> list[dict]:
    """The integrity incidents of `entries`, entries of a segment's tip record, each once, in the order the story starts
    first recorded them: the one count of them. The starts that tell of one move, the later ones that carry it and one
    that judged the record before another wrote to it, hold one incident (_INCIDENT_KEY)."""
    found: dict[tuple, dict] = {}
    for entry in entries:
        if entry.get("entry") == ucg_records.STORY_START_ENTRY:
            for incident in filter(is_incident, tip_reds(entry) or []):
                found.setdefault(identity(incident), incident)
    return list(found.values())


def _is_tip_ruling(record: dict, segment: str) -> bool:
    """Whether `record`, of the log of the tip rulings, is one of `segment` in the shape resolve_write.py writes."""
    tips, incidents = record.get("tips"), record.get("incidents")
    return (
        record.get("entry") == launch_steps.TIP_RULING
        and record.get("segment") == segment
        and isinstance(tips, dict)
        and all(tip is None or _is_commit(tip) for tip in tips.values())
        and isinstance(incidents, list)
        and all(map(is_incident, incidents))
    )


def _tip_rulings(common_dir: Path, segment: str, way_out: str) -> list[dict]:
    """The tip rulings of `segment` that count, in order: each one a step-log entry of its own segment and its own commits
    names (launch_steps.attested), in the shape the step writes. Any other accepts nothing, and stops nothing. Raises, naming
    the file, where the log of the rulings or the step log does not read, a pipe in the place of either among them; `way_out`
    is that of a log of the rulings the system refuses to read (ucg_records._counted_log)."""
    path = ucg_records.record_path("tip-rulings", common_dir)
    rulings = ucg_records._counted_log(path, ucg_records.TIP_SCHEMA, way_out=way_out)
    launch_steps.refuse_special_file(ucg_records.record_path("step-log", common_dir))
    ours = [ruling for ruling in rulings if _is_tip_ruling(ruling, segment)]
    return launch_steps.attested(common_dir, path, ours, lambda ruling: {key: ruling[key] for key in ("segment", "tips")})


def named_branches(opened: dict | None) -> tuple[str | None, list[str]]:
    """The Epic branch and the protected branches the entry `opened` (launch_steps.opening_entry) names; None and none where
    there is no such entry."""
    if opened is None:
        return None, []
    name = opened["epic_branch"].get("name")
    return name if isinstance(name, str) else None, list(opened["protected_branches"])


def judged_tips(entry: dict) -> dict:
    """The commits the story-start entry `entry` gives a later start to judge from, by the name it holds each under. None
    of an entry whose REDs or whose tips do not read, or in which the check of the tips says that something could not be
    told: that start did not judge every branch, and what it left out would pass unjudged."""
    held, tips = tip_reds(entry), entry.get("tips")
    return tips if held is not None and all(map(is_incident, held)) and isinstance(tips, dict) else {}


def own_move(entry: dict, protected: list[str]) -> tuple[str, str | None, str] | None:
    """The branch, the commit it left and the one it came to, as `entry` holds them where a script of UCG's own wrote it of
    a move it made: the creation of an Epic branch, which left none, or a remediation commit. None of any other entry, and
    of one of these in a shape no script writes, which so explains nothing, gives no commit and stops nothing: a name or a
    commit that is missing or is none, or a branch among `protected`, no move of which an entry explains."""
    created, old = entry.get("epic_branch"), None
    if entry.get("entry") == ucg_records.BRANCH_CREATION_ENTRY and isinstance(created, dict):
        branch, new = created.get("name"), created.get("tip")
    elif entry.get("entry") == ucg_records.REMEDIATION_ENTRY and _is_commit(entry.get("old_tip")):
        branch, old, new = entry.get("branch"), entry["old_tip"], entry.get("new_tip")
    else:
        return None
    named = isinstance(branch, str) and _BRANCH_NAME.fullmatch(branch) and branch not in protected
    return (branch, old, new) if named and _is_commit(new) else None


def tip_stands(entries: list[dict], rulings: list[dict]) -> tuple[dict[str, Stand], list[dict]]:
    """Where each ref stood, by its full name, over `entries`, the whole tip record of a segment in its order, each of
    `rulings` (_tip_rulings) right after the entry it was given at; and the incidents still open, those no ruling names.
    The latest entry that gives a commit for a ref gives the one its next step is judged from: the segment-open entry, a
    story start that judged every branch or first told of a move of that ref, the creation of an Epic branch or a
    remediation commit. An entry's null gives none.

    The entry of a move UCG's own script made leaves a step for the next start to judge: for a remediation commit the one to
    where that move begins, and for a creation, where the record last shows the branch there, the one to where it was
    created. A ruling closes an incident only where it says at which commit it accepts that ref. It accepts what the latest
    start that judged the ref found, so it takes back nothing an entry after that start says; and it changes none of the
    entries a close must come after (Step). A start of a story takes its Epic up again: a close of that Epic must come after
    it, whether or not that start could judge, and gave a commit."""
    stands: dict[str, Stand] = {}
    known, closed = set(), set()
    opened = launch_steps.opening_entry(entries)
    _epic, protected = named_branches(opened)

    def judged(ref: str, tip, source: dict | None = None) -> None:
        # A start that found the ref at `tip` judged every step before, and gives the commit to judge from where it is a `source`.
        seen = tip if _is_commit(tip) else None
        held = stands.get(ref, Stand())._replace(seen=seen, there=seen is not None, later=None)
        if seen is not None and source is not None:
            # The segment-open entry counts for whichever Epic the branch is of. A start counts for the Epic of its story
            # alone, and is added below.
            since = {ANY_EPIC: source} if source is opened else held.since or {}
            held = held._replace(base=seen, source=source, since=since, given=True)
        stands[ref] = held

    def moved(branch: str, old: str | None, new: str, source: dict) -> None:
        ref, created = f"{LOCAL_BRANCH}{branch}", old is None
        held = stands.get(ref, Stand())
        # A creation of a branch the record last shows gone, or never told of, leaves nothing to judge.
        left = held.there if created else held.given
        step = Step(held.base, new if created else old, held.source, held.since, recreated=created)
        later = (*(held.later or ()), *((step,) if left else ()))
        stands[ref] = held._replace(base=new, source=source, since={ANY_EPIC: source}, given=True, there=True, later=later)

    def accepted(ref: str, tip: str | None, ruling: dict) -> None:
        held = stands.get(ref, Stand())
        if held.later is None:
            stands[ref] = held._replace(base=tip, source=ruling)
            return
        # The first step since then begins at the commit the ruling accepts, but for one that begins at a creation: that entry
        # says where the branch then stood, whatever was accepted of the one before it.
        first = held.later[0] if held.later else None
        if first is not None and first.base != tip and (first.source or {}).get("entry") != ucg_records.BRANCH_CREATION_ENTRY:
            stands[ref] = held._replace(later=(first._replace(base=tip, source=ruling), *held.later[1:]))

    for entry in entries:
        if entry is opened:
            for ref, tip in launch_steps.opened_tips(entry).items():
                judged(ref, tip, entry)
        elif entry.get("entry") == ucg_records.STORY_START_ENTRY:
            for incident in tip_incidents([entry]):
                if identity(incident) not in known and isinstance(entry.get("tips"), dict):
                    # It judged this ref, which is judged from here, even where it could not judge another.
                    judged(incident["ref"], entry["tips"].get(incident["ref"].removeprefix(LOCAL_BRANCH)), entry)
                known.add(identity(incident))
            for key, tip in judged_tips(entry).items():
                judged(launch_steps.ref_of(key), tip, entry)
            if epic := ids.epic_id_of(str(entry.get("story"))):
                again = {ref: {**held.since, epic: entry} for ref, held in stands.items() if held.since is not None}
                stands.update({ref: stands[ref]._replace(since=since) for ref, since in again.items()})
        elif move := own_move(entry, protected):
            moved(*move, entry)
        sha256 = pin_common.entry_hash(entry) if rulings else None
        for ruling in rulings:
            if ruling.get("after_sha256") == sha256:
                for ref, tip in ruling["tips"].items():
                    accepted(ref, tip, ruling)
                closed.update(identity(incident) for incident in ruling["incidents"] if incident["ref"] in ruling["tips"])
    return stands, [incident for incident in tip_incidents(entries) if identity(incident) not in closed]


def tips_on_record(
    common_dir: Path, segment: str, entries: list[dict], way_out: str = ucg_records.READABLE_WAY_OUT
) -> tuple[dict[str, Stand], list[dict]]:
    """tip_stands over `entries`, the tip record of `segment`, with its rulings, which are read only where the record holds
    an incident: with none there is nothing a ruling could have accepted. The check and the step of the ruling both ask
    here, so that neither reads the record in a way of its own. Raises as _tip_rulings does."""
    return tip_stands(entries, _tip_rulings(common_dir, segment, way_out) if tip_incidents(entries) else [])


def names_the_remote(common_dir: Path, segment: str) -> dict:
    """The latest entry of the record of `segment` that names a remote or says that there was none, the launch's or a pin
    break's; an empty one where none does."""
    entries = pin_common.segment_entries(common_dir, segment) or ()
    return next((entry for entry in reversed(entries) if isinstance(entry.get("remote_name", 0), (str, type(None)))), {})


def remote_in_use(common_dir: Path, segment: str) -> Remote | None:
    """The remote the record of `segment` names last (names_the_remote), its name and its address both from that entry; None
    where that one found none, or where no entry names one. An address that is the name itself is none: git gives the name
    back for a remote that has no address."""
    named = names_the_remote(common_dir, segment)
    if named.get("remote_name") is None:
        return None
    name, address = named["remote_name"], named.get("remote_get_url")
    return Remote(name, address if isinstance(address, str) and address != name else None)


def tip_refs(epic: str | None, protected, remote: str | None, others=()) -> dict[str, TipRef]:
    """The refs a story start reads, by the name an entry holds each under: of the Epic branch `epic`, of the branches
    `protected` and of `others`, further Epic branches, the local ref and the copy of `remote`. A name that is protected and
    another too is protected. The moves of each are judged, whatever is checked out."""
    branches = {} if epic is None else {epic: False}
    branches.update({name: True for name in protected})
    for name in others:
        branches.setdefault(name, False)
    places = (None,) if remote is None else (None, remote)
    refs = [TipRef(branch, place, kept) for branch, kept in branches.items() for place in places]
    return {ref.key: ref for ref in refs}


def list_tips(project_root: Path, refs: dict[str, TipRef]) -> tuple[dict[str, str | None] | None, dict[str, str]]:
    """The commit each of `refs` points at, by its key, None for one that is not there, all from one listing; and by the same
    key what git says of one it could not read: it leaves out a ref whose file is damaged, with a warning, and ends well, so
    the listing alone is that of a ref that is gone. No listing at all where git fails or does not end in time, which a ref
    that is gone never looks like."""
    words = ["git", "for-each-ref", "--format=%(refname) %(objectname)", *(ref.ref for ref in refs.values())]
    try:
        done = git_call(words, cwd=str(project_root), write=False, text=True, timeout=GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired, ValueError):  # a name no command line can hold, or a listing that is no UTF-8
        return None, {}
    if done.returncode != 0:
        return None, {}
    # git lists the refs below a name it is given too, so each is looked up by the whole of its name.
    held = dict(line.rsplit(" ", 1) for line in done.stdout.strip().split("\n") if line)
    said = {word.strip("'\"`,;:."): line.strip() for line in done.stderr.splitlines() for word in line.split()}
    return {key: held.get(ref.ref) for key, ref in refs.items()}, {key: said[ref.ref] for key, ref in refs.items() if ref.ref in said}


def read_tips(project_root: Path, refs: dict[str, TipRef]) -> dict[str, str | None] | None:
    """The listing of list_tips alone."""
    return list_tips(project_root, refs)[0]


def branch_check(
    project_root: Path, epic_branch_prefix: str, protected: tuple[str, ...], story: str | None = None
) -> dict:
    """The check of the branch checked out: an Epic branch, under `epic_branch_prefix` and none of `protected`, and for a
    call that names a `story` whose key names its Epic, the branch of that very Epic, which `expected` holds."""
    branch = checked_out(project_root)
    epic = None if story is None else ids.epic_id_of(story)
    own = None if epic is None else f"{epic_branch_prefix}{epic}"
    ok = bool(branch) and branch.startswith(epic_branch_prefix) and branch not in protected and own in (None, branch)
    return {
        "current": branch,
        "expected_prefix": epic_branch_prefix,
        "expected": own,
        "protected": list(protected),
        "ok": ok,
    }


def segment_open(segment: str, epic_branch: str, protected, refs: dict[str, TipRef], tips: dict) -> dict:
    """The segment-open entry of the tip record of `segment`, as its launch writes it and a tip ruling that writes the record
    anew: the commits of `tips`, by the keys of `refs`, of the Epic branch and of every branch of `protected`, and, by the
    full name of the ref, those of the remote's copies among `refs`."""
    return {
        "schema": ucg_records.TIP_SCHEMA,
        "entry": ucg_records.SEGMENT_OPEN_ENTRY,
        "segment": segment,
        "opened_at": record_io.utc_time(),
        "epic_branch": {"name": epic_branch, "tip": tips[epic_branch]},
        "protected_branches": {name: tips[name] for name in protected},
        "remote_tracking": {key: tips[key] for key, ref in refs.items() if ref.remote is not None},
    }
