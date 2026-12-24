"""Prose-contract tests for the nested ucg-resolve SKILL.md.

`/ucg-resolve` is the decide-surface: it enumerates pending decisions from on-disk
artifacts alone, walks them once, records answers to `.decisions.json`, applies what a
`close` resolves, and hands control back to the EXISTING resume. These tests pin the
three structural properties that make that loop closeable:

  - enumeration names all three artifact sources, and the id is minted line-free so an
    answer survives a re-scan that moved the finding (+ twin: the id recipe must not be
    the raw `source` field, which carries a `:line` suffix);
  - `close` clears and `defer` does not, with a strictly two-valued action enum
    (+ twin: the defer disposition must not be a clear in disguise);
  - the handoff reuses the shipped resume rule rather than authoring a second one
    (+ twin: no alternative re-entry point, and no rebuild of the re-assert set).

Cross-file assertions locate the resume rule by CONTENT in `references/execute.md` and
the parent `SKILL.md`, never by hardcoded line number. Stdlib + pytest only.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _SKILL_ROOT.parent / "ucg-resolve" / "SKILL.md"
_PARENT_SKILL = _SKILL_ROOT / "SKILL.md"
_EXECUTE = _SKILL_ROOT / "references" / "execute.md"

# Candidate values for the `action` enum. Only `close` and `defer` may appear quoted.
_ACTION_VOCAB = {"close", "defer", "skip", "ignore", "reopen", "wontfix", "dismiss", "postpone"}

_REENTRY_RE = re.compile(
    r"re-enter Execute at the first story whose last[^.;()]*?verdict is not advance",
    re.IGNORECASE,
)


def _text() -> str:
    return _SKILL.read_text(encoding="utf-8")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", _norm(text))


def _section(text: str, heading: str) -> str:
    """Body of a `## <heading>` section, up to the next `## `."""
    m = re.search(
        r"^## " + re.escape(heading) + r".*?(?=^## |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    assert m is not None, f"section {heading!r} not found"
    return m.group(0)


def _canonical_reentry(text: str) -> str:
    """The re-entry rule, normalized so the three files' wordings are comparable.

    `execute.md` says 'last logged gate verdict', the parent SKILL says 'last verdict';
    dropping that one qualifier is the only permitted difference.
    """
    m = _REENTRY_RE.search(_norm(text))
    assert m is not None, "re-entry rule not found"
    return m.group(0).lower().replace("logged gate ", "")


# --- enumeration + line-free id -------------------------------------------


def test_enumerates_three_sources_and_mints_line_free_ids():
    text = _text()

    # (1) the typed escalation sidecar
    assert "escalation-<story_id>.json" in text, "must name the typed escalation sidecar"

    # (2) the single preflight RED sidecar, with its bound shape
    assert ".preflight-reds.json" in text, "must name the RED sidecar by its literal path"
    assert re.search(r'\{"reds":\s*\[', text), "must pin the `{\"reds\": [...]}` shape"

    # ONE file: no second and no per-story RED sidecar path anywhere in the file.
    reds_paths = set(re.findall(r"[\w.\-<>]*reds[\w.\-<>]*\.json", text))
    assert reds_paths == {".preflight-reds.json"}, (
        "exactly one RED sidecar path may be named, got %s" % sorted(reds_paths)
    )

    # (3) the ledger's `decision:` rows, scoped to the source column and still-open rows
    assert "`decision:` rows" in text, "must name the ledger's `decision:` rows"
    assert re.search(r"`source` column[^.]{0,40}`decision`", text), (
        "the ledger rows must be scoped by the `source` column reading `decision`"
    )
    assert re.search(r"`status`[^.]{0,40}`open`", text), "only still-open ledger rows are pending"

    # the id recipe: kind + artifact path, line numbers EXCLUDED
    assert re.search(r"`kind`[^.]{0,120}(path|artifact)", text), (
        "the id must be derived from `kind` plus the source-artifact path"
    )
    assert re.search(r"line numbers?\s+\*{0,2}excluded", text, re.IGNORECASE), (
        "the id recipe must state that line numbers are EXCLUDED"
    )
    # and the point of it: a re-detected RED inherits its id
    assert re.search(r"inherits its existing id", text, re.IGNORECASE), (
        "must state that a re-detected RED inherits its existing id"
    )


def test_id_recipe_rejects_the_raw_source_field():
    """Twin: the mutation mints the id from the subagent's raw `source` field, which the
    preflight contract defines as `<artifact path:line>` — a line-bearing id."""
    text = _text()

    # The `:line` suffix is named as the thing stripped.
    assert "`:line`" in text, "the `:line` suffix must be named"
    assert re.search(r"`:line`[^.]{0,60}strip|strip[^.]{0,60}`:line`", text, re.IGNORECASE), (
        "the `:line` suffix must be named as the thing stripped before minting"
    )

    # No sentence may instruct minting from `source` without negating it.
    offenders = [
        s
        for s in _sentences(text)
        if re.search(r"mint", s, re.IGNORECASE)
        and re.search(r"source", s, re.IGNORECASE)
        and not re.search(r"\bnever\b|\bnot\b|strip|exclud", s, re.IGNORECASE)
    ]
    assert offenders == [], (
        "the id must not be minted from the raw `source` field: %s" % offenders
    )


# --- close clears, defer records; the enum is two-valued --------------------


def _disposition(action: str) -> str:
    section = _section(_text(), "3.")
    m = re.search(
        r"- \*\*`" + action + r"`\*\*.*?(?=\n- \*\*`|\n\n)",
        section,
        re.DOTALL,
    )
    assert m is not None, f"`{action}` disposition bullet not found"
    return m.group(0)


def test_close_clears_defer_records_only_enum_is_two_valued():
    text = _text()

    # the sidecar path and its three per-entry keys are pinned
    assert ".decisions.json" in text, "must pin the `.decisions.json` path"
    for key in ("id", "answer", "action"):
        assert f'"{key}"' in text, f"the recorded entry must carry the {key!r} key"
    assert '"close|defer"' in text, "the action enum must be pinned in the recorded shape"

    # the two dispositions are distinct: close clears, defer does not
    close, defer = _disposition("close"), _disposition("defer")
    assert re.search(r"\bclear", close, re.IGNORECASE), "the `close` disposition must clear"
    assert re.search(r"without clearing|clears nothing", defer, re.IGNORECASE), (
        "the `defer` disposition must record without clearing"
    )

    # entry-level removal, never deleting the whole RED sidecar
    assert re.search(r"entry-level removal", close, re.IGNORECASE), (
        "clearing the RED sidecar must be entry-level removal"
    )
    assert re.search(r"never deleting the file", close, re.IGNORECASE), (
        "clearing must not delete the whole RED sidecar"
    )

    # the enum is EXACTLY two-valued: no stray third verb appears quoted anywhere.
    quoted = {m.group(1) for m in re.finditer(r'[`"]([a-z][a-z-]*)[`"]', text)}
    assert quoted & _ACTION_VOCAB == {"close", "defer"}, (
        "the action enum must be exactly {close, defer}, found %s"
        % sorted(quoted & _ACTION_VOCAB)
    )


def test_defer_disposition_is_not_a_clear():
    """Twin: the mutation makes `defer` also clear the sidecar, collapsing the enum to
    one behavior with two names and silently discarding an unanswered blocker."""
    defer = _disposition("defer")

    # An explicit negated-clear phrase is present ...
    assert re.search(r"without clearing|clears nothing", defer, re.IGNORECASE), (
        "the `defer` disposition must carry a negated clear"
    )
    # ... and once those negated phrases are removed, NO clear verb survives. Scanning a
    # window around each occurrence would false-pass on an unrelated nearby "not"; this
    # keys on the negating construction itself.
    residue = re.sub(
        r"without clearing\s+\w+|clears nothing|never clear\w*|does not clear\w*",
        "",
        defer,
        flags=re.IGNORECASE,
    )
    assert not re.search(r"clear\w*", residue, re.IGNORECASE), (
        "unnegated clear verb in the `defer` disposition: %r" % residue
    )

    # and the defer bullet states the item stays pending
    assert re.search(r"stays pending|still blocks|stays exactly where it is", defer, re.IGNORECASE), (
        "a deferred item must remain pending"
    )


# --- handoff reuses the existing resume ------------------------------------


def _handoff() -> str:
    return _section(_text(), "4.")


def test_handoff_reuses_the_existing_resume_rule():
    handoff = _handoff()

    assert re.search(r"defines no resume of its own", handoff, re.IGNORECASE), (
        "the handoff must state that this skill defines no resume of its own"
    )
    assert _REENTRY_RE.search(_norm(handoff)), "the handoff must carry the re-entry rule"
    assert "advanced stories are not re-run" in _norm(handoff).lower(), (
        "the handoff must state that advanced stories are not re-run"
    )
    assert re.search(r"already lives in|not restated", handoff, re.IGNORECASE), (
        "the handoff must refer to the existing rule, not author a new one"
    )

    # CROSS-FILE EQUALITY: the same rule, located by content in all three files.
    phrases = {
        _canonical_reentry(handoff),
        _canonical_reentry(_EXECUTE.read_text(encoding="utf-8")),
        _canonical_reentry(_PARENT_SKILL.read_text(encoding="utf-8")),
    }
    assert len(phrases) == 1, (
        "the re-entry wording diverged across the three files: %s" % sorted(phrases)
    )
    for source in (_EXECUTE, _PARENT_SKILL):
        assert "advanced stories are not re-run" in _norm(
            source.read_text(encoding="utf-8")
        ).lower(), f"{source.name} must carry the not-re-run clause this handoff reuses"


def test_handoff_does_not_author_a_second_resume_rule():
    """Twin: the mutation re-enters at the FIRST story of the Epic (or at the story the
    decision names), re-running stories that already advanced."""
    handoff = _handoff()

    # any alternative re-entry point named must be negated
    for candidate in ("first story of the Epic", "story the answered decision"):
        for sentence in _sentences(handoff):
            if candidate.lower() in sentence.lower():
                assert re.search(r"\bnot\b|\bnever\b|\bno other\b", sentence, re.IGNORECASE), (
                    "alternative re-entry point named without negation: %r" % sentence
                )
    assert re.search(r"no other re-entry point", handoff, re.IGNORECASE), (
        "the handoff must rule out any other re-entry point"
    )

    # the re-assert set is named, and is re-asserted rather than rebuilt
    for item in ("branch", "hooks", "allowlist", "baseline marker"):
        assert item in handoff, f"the re-assert set must name the {item}"
    assert re.search(r"re-assert", handoff, re.IGNORECASE), "the set is re-asserted"
    # Every `rebuild` must be IMMEDIATELY negated — a nearby unrelated "not" must not
    # launder a real rebuild instruction.
    for m in re.finditer(r"rebuild\w*", handoff, re.IGNORECASE):
        prefix = handoff[max(0, m.start() - 24) : m.start()]
        assert re.search(r"(never|not|rather than)\s*(—\s*)?$", prefix, re.IGNORECASE), (
            "the handoff must not instruct rebuilding: %r"
            % handoff[max(0, m.start() - 40) : m.end() + 20]
        )
    assert re.search(r"re-read, never regenerated", handoff, re.IGNORECASE), (
        "the baseline marker is re-read, never regenerated"
    )


# --- an earlier answer is never dropped (#189) -----------------------------
#
# Measured on a real project: 4 of 47 `.decisions.json` entries held
# multi-sentence rulings with no `action` key, written by an earlier version of
# this surface. A scoped pass that deferred them replaced each entry, as the
# read-modify-write rule said, and each ruling was gone; only the entry count
# (47 + 51 answers) showed it. An entry with no `action` is neither closed nor
# deferred, so the pass must offer it again, show what it held, carry every
# replaced answer forward, and say which entries it replaced.


_NO_ACTION_PENDING = (
    "An entry with no `action`, or with an `action` that is neither `close` nor `defer`, is pending as well "
    "while an item this pass enumerated carries its `id`."
)
_SHOW_EARLIER = (
    "When an item you present already has an entry, show its `answer`, and each earlier answer its `history` "
    "holds (section 3), beside the decision needed."
)
_CARRY_LEAD = "**A replacement never drops an earlier answer.**"
_CARRY_RULE = (
    "copy the replaced entry's `history` list as it stands, then append the replaced entry itself, with every "
    "field but `id` and `history` copied verbatim"
)
_CARRY_DUPLICATES = "carry each forward, in file order, and write one entry in their place"
# Every reader but the gate's re-read of rulings (#222), which reads `answer`
# and `history` to take the latest ruling for each line or AC.
_READERS_IGNORE = "Every reader of the file but one keys on `id` and `action` alone"
_REPORT_REPLACED = (
    "Name every entry this pass replaced, by `id`, with the earlier answer it carried into `history`"
)


def _history_checks() -> dict:
    return {
        "an entry with no action is pending, and presented again": lambda t: (
            _NO_ACTION_PENDING in _norm(_section(t, "2."))
            and "Present it again, as you present a deferred one." in _norm(_section(t, "2."))
        ),
        "the pass shows the earlier answers when it presents an item": lambda t: (
            _SHOW_EARLIER in _norm(_section(t, "2."))
        ),
        "the recorded shape carries history": lambda t: '"history": [' in _section(t, "3."),
        "a replacement carries the replaced entry forward": lambda t: (
            _CARRY_LEAD in _section(t, "3.") and _CARRY_RULE in _norm(_section(t, "3."))
        ),
        "every entry for the id is carried forward": lambda t: _CARRY_DUPLICATES in _norm(_section(t, "3.")),
        "the readers ignore history": lambda t: _READERS_IGNORE in _norm(_section(t, "3.")),
        "the summary names every replaced entry": lambda t: _REPORT_REPLACED in _norm(_section(t, "4.")),
    }


def _history_failures(text: str) -> list[str]:
    return [name for name, check in _history_checks().items() if not check(text)]


def test_no_replacement_drops_an_earlier_answer():
    assert _history_failures(_text()) == []


def _mutate(text: str, old: str, new: str) -> str:
    """`text` with its one `old` replaced, whatever whitespace (a line wrap
    included) stands where `old` has a space."""
    pattern = re.compile(r"\s+".join(map(re.escape, old.split(" "))))
    assert len(pattern.findall(text)) == 1, old
    return pattern.sub(lambda _: new, text, count=1)


def test_the_history_pin_reds_on_the_rule_that_replaced_an_entry_whole():
    """Twin: section 3 as it read before, a new answer replacing the entry and
    nothing carried forward, with no history in the shape."""
    text = _text()
    section = _section(text, "3.")
    start = section.index(_CARRY_LEAD)
    old = text.replace(section, section[:start] + section[section.index("**If an existing", start) :])
    old = old.replace(',\n                "history": [', "]}]}\n#", 1)
    failures = _history_failures(old)
    assert {
        "the recorded shape carries history",
        "a replacement carries the replaced entry forward",
        "every entry for the id is carried forward",
        "the readers ignore history",
    } <= set(failures), failures


def test_the_history_pin_reds_without_each_rule():
    """Twin: each sentence cut on its own reds its check, and only that one."""
    text = _text()
    cuts = {
        "an entry with no action is pending, and presented again": _NO_ACTION_PENDING,
        "the pass shows the earlier answers when it presents an item": _SHOW_EARLIER,
        "every entry for the id is carried forward": _CARRY_DUPLICATES,
        "the readers ignore history": _READERS_IGNORE,
        "the summary names every replaced entry": _REPORT_REPLACED,
    }
    for name, sentence in cuts.items():
        assert _history_failures(_mutate(text, sentence, "")) == [name], name


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"_resolve_{name}", _SKILL_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _shape(**fields) -> dict:
    """One entry of the documented `.decisions.json` shape, as section 3's fence
    gives it, with `fields` set over its placeholders."""
    fence = re.search(r"```json\n(\{\"decisions\".*?)\n```", _section(_text(), "3."), re.DOTALL)
    assert fence is not None, "section 3 must show the recorded shape"
    entry = json.loads(fence.group(1))["decisions"][0]
    return {**entry, **fields}


def test_the_readers_read_the_documented_shape_with_history(tmp_path):
    """Every reader of `.decisions.json` keys on `id` and `action` alone: a
    `close` carrying `history` (and a key no reader knows) is still read as a
    close of its id, which closes an escalation and drops no RED, and an entry
    with no `action` closes nothing, so its question is still pending."""
    red_ids, preflight_check = _load_script("red_ids"), _load_script("preflight_check")
    impl = tmp_path / "impl"
    impl.mkdir()
    sidecar = {
        "source": "impl/coupled-7-1.md",
        "kind": "coupled-stories",
        "decision_needed": "Move AC 7 (a) from 7-1 to 7-2 as measured, or re-plan the rows.",
        "evidence": "AC 7 (a): the handler it needs lands only in 7-2's build.",
    }
    (impl / "escalation-7-1.json").write_text(json.dumps(sidecar), encoding="utf-8")
    sidecar_id = red_ids.mint_id(sidecar["kind"], sidecar["source"], sidecar["decision_needed"])
    red_id = red_ids.mint_id("undecided-product", "docs/prd.md:14", "Which retention period applies?")
    earlier = {"answer": "Ninety days, as legal ruled on 2026-10-01. Revisit after the audit.", "note": "kept"}
    decisions = impl / ".decisions.json"

    closed = [
        _shape(id=sidecar_id, answer="Move AC 7 (a) as proposed.", action="close", history=[earlier], extra=1),
        _shape(id=red_id, answer="Ninety days.", action="close", history=[earlier]),
    ]
    decisions.write_text(json.dumps({"decisions": closed}), encoding="utf-8")
    assert red_ids.closed_ids(decisions) == {sidecar_id, red_id}
    assert preflight_check._escalation_of(impl, "7-1", tmp_path)["state"] == "closed"

    pending = [{k: v for k, v in entry.items() if k != "action"} for entry in closed]
    decisions.write_text(json.dumps({"decisions": pending}), encoding="utf-8")
    assert red_ids.closed_ids(decisions) == set()
    assert preflight_check._escalation_of(impl, "7-1", tmp_path)["state"] == "open"


# --- an entry no enumerated item carries is listed apart, never asked (#209) --
#
# Section 2 called every entry that is not a `close` pending, and said its
# question still blocks, whether or not any source still carries its id. What
# blocks is a source: preflight blocks on the reds of `.preflight-reds.json`,
# the resume on an open `escalation-<story_id>.json`, and both read only the
# `close` entries of `.decisions.json`. So an entry is pending only while an
# item the pass enumerated carries its id, under every spelling the resume
# reads a close of a sidecar by; one no item carries is orphaned, listed apart
# with its answers and never asked; and when a source could not be read in
# full, nothing is called orphaned.
#
# Review loop 1: `.preflight-reds.json` is one project-wide file each
# preflight replaces, so after another Epic's preflight a RED this Epic
# deferred reads orphaned while this Epic's next preflight blocks on it again.
# The pass never says an orphan blocks nothing: the orphan paragraph and the
# summary say a later preflight can raise it again and block on it, and a pass
# that found only orphans is not called a non-decision stop.

_DEFER_SCOPE = (
    "Present it again while an item this pass enumerated carries its `id`, and replace its entry in place "
    "when the operator decides it"
)
_STAYS_OPEN = "preflight drops none of their ids, so that item's question stays open."
_OLD_STILL_BLOCK = "so their questions still block"
_CARRIES_LEAD = "**An item carries an entry's `id` only on an exact match, as written.**"
_SIDECAR_SPELLINGS = (
    "one more for each spelling of the sidecar file's own path the resume reads a close by (`_sidecar_ids` in "
    "`{ucg-root}/scripts/preflight_check.py`): its path relative to `{project-root}`, its absolute path, that "
    "absolute path with its folder's symlinks resolved, and the resolved path relative to `{project-root}`, "
    "each written with forward slashes and, on Windows, with backslashes too."
)
_RECOGNIZE_ONLY = (
    "Mint them only to recognize an entry already recorded, never to key an answer: an entry keyed by any of "
    "them belongs to that sidecar's item."
)
_SECTION1_PATH = (
    "never key an answer by an id minted from that path: section 2 mints those ids only to recognize an entry "
    "already recorded."
)
_ORPHAN_LEAD = "**An entry no enumerated item carries is orphaned, not pending.**"
_ORPHAN_UNHELD = (
    "That is an entry whose `action` is anything but `close` and whose `id` no item of this pass carries: none "
    "of the three sources holds its question at this pass, so there is no item to present it with."
)
_ORPHAN_LISTED = (
    "List the orphaned entries after the pending items, apart from them, each with its `id`, its `answer` and "
    "each earlier answer its `history` holds, and ask nothing about them; the record keeps each one as it stands."
)
_ORPHAN_CAN_RETURN = "Say beside that list that a later preflight can raise an orphaned entry again and block on it."
_REGISTRY_REPLACED = (
    "`.preflight-reds.json` is one project-wide file that each preflight replaces, so it holds only the REDs of "
    "the last preflight, from whichever Epic ran it: a RED one Epic's preflight raised can be gone from it after "
    "another Epic's preflight, while that first Epic's next preflight can raise it again."
)
_ORPHAN_AGAIN = (
    "An orphaned entry whose `id` a later RED, sidecar or ledger row carries is pending again at that pass, "
    "which asks it."
)
_FAIL_CLOSED_LEAD = "**When a source could not be read in full, call nothing orphaned.**"
_FAIL_CLOSED_PENDING = (
    "In that case present every entry that is not a `close` as pending, with its `id`, its `answer` and its "
    "`history`, since an id that source would carry cannot be ruled out."
)
_SUMMARY_ORPHANS = (
    "List the orphaned entries apart from both, by `id`, and say that a later preflight can raise any of them "
    "again and block on it, and that the pass after that preflight asks it."
)
_ONLY_ORPHANS_NOT_EMPTY = (
    "A pass that found only orphaned entries is not an empty enumeration, so do not say the run stopped for a "
    "non-decision reason: the run can have stopped on a RED that another Epic's preflight has since dropped "
    "from `.preflight-reds.json`, and its next preflight raises that RED again."
)
_ONLY_ORPHANS_HAND_BACK = (
    "Such a pass closed nothing, so point at the read-only `/ucg-status`, as for an empty enumeration, and hand "
    "back only when the operator asks for the resume."
)


def _orphan_checks() -> dict:
    def s1(t: str) -> str:
        return _norm(_section(t, "1."))

    def s2(t: str) -> str:
        return _norm(_section(t, "2."))

    def s4(t: str) -> str:
        return _norm(_section(t, "4."))

    return {
        "a deferred entry is presented again while an item carries its id": lambda t: _DEFER_SCOPE in s2(t),
        "an action-less entry is pending while an item carries its id": lambda t: _NO_ACTION_PENDING in s2(t),
        "its question stays open, and no claim that it still blocks": lambda t: (
            _STAYS_OPEN in s2(t) and _OLD_STILL_BLOCK not in s2(t)
        ),
        "an item carries an id on an exact match": lambda t: _CARRIES_LEAD in s2(t),
        "a sidecar carries every path spelling the resume reads a close by": lambda t: _SIDECAR_SPELLINGS in s2(t),
        "the path ids are minted only to recognize an entry": lambda t: _RECOGNIZE_ONLY in s2(t),
        "section 1 keys no answer by a path id": lambda t: _SECTION1_PATH in s1(t),
        "an entry no item carries is orphaned": lambda t: _ORPHAN_LEAD in s2(t),
        "no source holds an orphaned entry's question at this pass": lambda t: _ORPHAN_UNHELD in s2(t),
        "orphaned entries are listed apart and not asked": lambda t: _ORPHAN_LISTED in s2(t),
        "a later preflight can raise an orphaned entry again and block on it": lambda t: (
            _ORPHAN_CAN_RETURN in s2(t)
        ),
        "the RED list is project-wide and each preflight replaces it": lambda t: _REGISTRY_REPLACED in s2(t),
        "an orphaned entry an item carries again is pending again and asked": lambda t: _ORPHAN_AGAIN in s2(t),
        "nothing is orphaned when a source could not be read": lambda t: (
            _FAIL_CLOSED_LEAD in s2(t) and _FAIL_CLOSED_PENDING in s2(t)
        ),
        "the summary lists orphaned entries apart and says they can come back": lambda t: (
            _SUMMARY_ORPHANS in s4(t)
        ),
        "only orphaned entries is not called a non-decision stop": lambda t: _ONLY_ORPHANS_NOT_EMPTY in s4(t),
        "a pass of only orphaned entries hands back only when asked": lambda t: _ONLY_ORPHANS_HAND_BACK in s4(t),
    }


def _orphan_failures(text: str) -> list[str]:
    return [name for name, check in _orphan_checks().items() if not check(text)]


def test_an_entry_no_item_carries_is_listed_apart_and_never_asked():
    assert _orphan_failures(_text()) == []


# (the check the old wording reds, the new wording, the old wording)
_RESTORE_OLD = [
    (
        "a deferred entry is presented again while an item carries its id",
        "Present it again while an item this pass enumerated carries its `id`, and",
        "Present it again, and",
    ),
    (
        "an action-less entry is pending while an item carries its id",
        "is pending as well while an item this pass enumerated carries its `id`. An earlier",
        "is pending as well. An earlier",
    ),
    (
        "its question stays open, and no claim that it still blocks",
        "so that item's question stays open.",
        "so their questions still block.",
    ),
    ("section 1 keys no answer by a path id", _SECTION1_PATH, "never mint a new id from that path."),
]


def _cut_paragraph(text: str, lead: str) -> str:
    start = text.index(lead)
    return text[:start] + text[text.index("\n\n", start) + 2 :]


def _before_209(text: str) -> str:
    """`text` rebuilt as sections 1, 2 and 4 read before #209."""
    for _name, new, old in _RESTORE_OLD:
        text = _mutate(text, new, old)
    for lead in (_CARRIES_LEAD, _ORPHAN_LEAD, _FAIL_CLOSED_LEAD):
        text = _cut_paragraph(text, lead)
    for sentence in (_SUMMARY_ORPHANS, _ONLY_ORPHANS_NOT_EMPTY, _ONLY_ORPHANS_HAND_BACK):
        text = _mutate(text, " " + sentence, "")
    return text


def test_the_orphan_pins_red_on_the_text_before_209():
    """Twin: the pass as it read before, every entry that is not a `close`
    pending and its question said to still block, reds every check."""
    old = _before_209(_text())
    assert (
        "is pending as well. An earlier version of this surface wrote some entries that way, and preflight drops "
        "none of their ids, so their questions still block. Present it again, as you present a deferred one."
    ) in _norm(old)
    assert (
        "the operator sees what the record held before this pass. **Hand back only when the pass closed at least "
        "one item"
    ) in _norm(old)
    assert "`/ucg-status`, and hand nothing back.\n\nOtherwise hand back" in old
    assert "orphan" not in old.lower()
    assert _orphan_failures(old) == list(_orphan_checks())


@pytest.mark.parametrize("name,new,old", _RESTORE_OLD, ids=["defer", "no-action", "stays-open", "section-1"])
def test_each_old_sentence_restored_reds_its_pin(name, new, old):
    assert name in _orphan_failures(_mutate(_text(), new, old))


# The orphan rules as the attempt dropped in review loop 1 worded them: an
# orphan said to block nothing, with no word that a later preflight can raise
# it again, and an only-orphans pass counted as an empty enumeration, which
# says the run stopped for a non-decision reason.
_SAID_TO_BLOCK_NOTHING = [
    (
        _ORPHAN_UNHELD,
        "That is an entry whose `action` is anything but `close` and whose `id` no item of this pass carries: "
        "no scan raises it and no resume stops on it, so it blocks nothing.",
    ),
    (" " + _ORPHAN_CAN_RETURN, ""),
    (" " + _REGISTRY_REPLACED, ""),
    (_ORPHAN_AGAIN, "An orphaned entry whose `id` a later RED, sidecar or ledger row carries is pending again at that pass."),
    (_SUMMARY_ORPHANS, "List the orphaned entries apart from both, by `id`, and say that none of them blocks."),
    (
        _ONLY_ORPHANS_NOT_EMPTY + " " + _ONLY_ORPHANS_HAND_BACK,
        "An enumeration that found only orphaned entries is an empty one.",
    ),
]


def _said_to_block_nothing(text: str) -> str:
    for new, old in _SAID_TO_BLOCK_NOTHING:
        text = _mutate(text, new, old)
    return text


def test_the_orphan_pins_red_on_an_orphan_said_to_block_nothing():
    """Twin: the wording review loop 1 dropped reds each check of the
    renegotiated decision, and only those."""
    assert set(_orphan_failures(_said_to_block_nothing(_text()))) == {
        "no source holds an orphaned entry's question at this pass",
        "a later preflight can raise an orphaned entry again and block on it",
        "the RED list is project-wide and each preflight replaces it",
        "an orphaned entry an item carries again is pending again and asked",
        "the summary lists orphaned entries apart and says they can come back",
        "only orphaned entries is not called a non-decision stop",
        "a pass of only orphaned entries hands back only when asked",
    }


def test_the_orphan_pins_red_without_each_rule():
    """Twin: each sentence cut on its own reds its check, and only that one."""
    text = _text()
    cuts = [
        ("a deferred entry is presented again while an item carries its id", _DEFER_SCOPE),
        ("an action-less entry is pending while an item carries its id", _NO_ACTION_PENDING),
        ("its question stays open, and no claim that it still blocks", _STAYS_OPEN),
        ("an item carries an id on an exact match", _CARRIES_LEAD),
        ("a sidecar carries every path spelling the resume reads a close by", _SIDECAR_SPELLINGS),
        ("the path ids are minted only to recognize an entry", _RECOGNIZE_ONLY),
        ("section 1 keys no answer by a path id", _SECTION1_PATH),
        ("an entry no item carries is orphaned", _ORPHAN_LEAD),
        ("no source holds an orphaned entry's question at this pass", _ORPHAN_UNHELD),
        ("orphaned entries are listed apart and not asked", _ORPHAN_LISTED),
        ("a later preflight can raise an orphaned entry again and block on it", _ORPHAN_CAN_RETURN),
        ("the RED list is project-wide and each preflight replaces it", _REGISTRY_REPLACED),
        ("an orphaned entry an item carries again is pending again and asked", _ORPHAN_AGAIN),
        ("nothing is orphaned when a source could not be read", _FAIL_CLOSED_LEAD),
        ("nothing is orphaned when a source could not be read", _FAIL_CLOSED_PENDING),
        ("the summary lists orphaned entries apart and says they can come back", _SUMMARY_ORPHANS),
        ("only orphaned entries is not called a non-decision stop", _ONLY_ORPHANS_NOT_EMPTY),
        ("a pass of only orphaned entries hands back only when asked", _ONLY_ORPHANS_HAND_BACK),
    ]
    assert {name for name, _ in cuts} == set(_orphan_checks())
    for name, sentence in cuts:
        assert _orphan_failures(_mutate(text, sentence, "")) == [name], name


def _orphan_blocking_claims(text: str) -> list[str]:
    return [
        s
        for s in _sentences(text)
        if "orphan" in s.lower() and re.search(r"re-blocks?\b|still blocks?\b|blocks the run|is blocking", s, re.I)
    ]


def test_no_sentence_calls_an_orphaned_entry_blocking():
    assert _orphan_blocking_claims(_text()) == []


def test_the_blocking_scan_reds_on_an_orphan_said_to_re_block():
    """Twin: the summary says the orphaned entries re-block, as it says of the
    pending ones."""
    mutant = _mutate(
        _text(), _SUMMARY_ORPHANS, "List the orphaned entries apart from both, by `id`, and say that they re-block."
    )
    assert len(_orphan_blocking_claims(mutant)) == 1


def _blocks_nothing_claims(text: str) -> list[str]:
    """Sentences of sections 2 and 4 that say something blocks nothing."""
    pattern = r"\bblocks? nothing\b|\bnone of them blocks?\b|\bnever blocks?\b|\bcan(?:not| never) block\b"
    return [
        s for s in _sentences(_section(text, "2.") + _section(text, "4.")) if re.search(pattern, s, re.I)
    ]


def _only_orphans_called_empty(text: str) -> list[str]:
    """Sentences of section 4 that count an only-orphans pass as an empty
    enumeration, or as a non-decision stop, without negating it."""
    return [
        s
        for s in _sentences(_section(text, "4."))
        if "only orphaned" in s
        and re.search(r"\bempty\b|non-decision", s)
        and not re.search(r"\bnot\b|\bnever\b", s)
    ]


def test_no_sentence_says_an_orphan_blocks_nothing_or_calls_an_only_orphans_pass_empty():
    text = _text()
    assert _blocks_nothing_claims(text) == []
    assert _only_orphans_called_empty(text) == []


def test_the_scans_red_on_the_wording_review_loop_1_dropped():
    """Twin: the orphan said to block nothing, the summary saying none of them
    blocks, and the only-orphans pass called an empty enumeration."""
    mutant = _said_to_block_nothing(_text())
    assert len(_blocks_nothing_claims(mutant)) == 2
    assert len(_only_orphans_called_empty(mutant)) == 1


# Review loop 2: section 1 said the one RED file holds every still-pending
# preflight RED, while section 2 says, as `red_ids.apply` does, that it holds
# only the REDs of the last preflight, from whichever Epic ran it. And a pass
# that found only orphaned entries was told not to call the run a non-decision
# stop, but unlike the empty case it pointed the operator nowhere: it now
# points at the read-only `/ucg-status` too, and still hands back only when
# the operator asks for the resume.

_SECTION1_LAST_PREFLIGHT = (
    "**One** file holds the REDs the last preflight left pending, from whichever Epic ran it (section 2 says what "
    "that means for an entry no RED carries). There is no second RED sidecar and no per-story one: a per-story "
    "or per-run RED file would carry an id that changed between scans, and an id that changes cannot carry an "
    "answer forward."
)
_SECTION1_OLD_ONE_FILE = "**One** file holds every still-pending preflight RED."
_ONLY_ORPHANS_STATUS = "point at the read-only `/ucg-status`, as for an empty enumeration,"
_EMPTY_STATUS = "say so, point at the read-only `/ucg-status`, and hand nothing back."


def _section1_says_last_preflight(text: str) -> bool:
    s1 = _norm(_section(text, "1."))
    return _SECTION1_LAST_PREFLIGHT in s1 and "still-pending preflight RED" not in s1


def test_section_1_says_the_red_file_holds_the_last_preflight():
    assert _section1_says_last_preflight(_text())


def test_the_section_1_pin_reds_on_every_still_pending_red():
    """Twin: section 1 as it read before, the one file holding every
    still-pending preflight RED."""
    old = _mutate(
        _text(),
        "**One** file holds the REDs the last preflight left pending, from whichever Epic ran it (section 2 says "
        "what that means for an entry no RED carries).",
        _SECTION1_OLD_ONE_FILE,
    )
    assert _SECTION1_OLD_ONE_FILE in _norm(_section(old, "1."))
    assert not _section1_says_last_preflight(old)


def _only_orphans_points_at_status(text: str) -> bool:
    """Section 4's hand-back sentence for a pass of only orphaned entries
    points at `/ucg-status`, not just the empty case's sentence."""
    return any(
        s.startswith("Such a pass closed nothing") and _ONLY_ORPHANS_STATUS in s
        for s in _sentences(_section(text, "4."))
    )


def test_a_pass_of_only_orphans_points_at_ucg_status():
    assert _only_orphans_points_at_status(_text())


def test_the_status_pin_reds_on_the_hand_back_without_the_pointer():
    """Twin: the hand-back sentence without the pointer, while the empty
    case still points at `/ucg-status`."""
    old = _mutate(
        _text(),
        _ONLY_ORPHANS_HAND_BACK,
        "Such a pass closed nothing, so it hands back only when the operator asks for the resume.",
    )
    assert _EMPTY_STATUS in _norm(_section(old, "4."))
    assert not _only_orphans_points_at_status(old)


def test_no_reader_reads_an_orphaned_entry(tmp_path, monkeypatch):
    """No reader that blocks reads an orphaned entry. With the orphaned entries
    in `.decisions.json` or without them, preflight's override keeps the same
    reds, the same ids read as closed, and the resume reads the same sidecar
    state. The entries an item carries are the RED's id and the sidecar's ids,
    so the pass can tell the two apart by an exact compare."""
    import ucg_git

    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    common_dir = ucg_git.init(tmp_path / "repository") / ".git"
    red_ids, preflight_check = _load_script("red_ids"), _load_script("preflight_check")
    impl = tmp_path / "impl"
    impl.mkdir()
    scan = [
        {
            "source": "docs/prd.md:14",
            "kind": "undecided-product",
            "decision_needed": "Which retention period applies?",
            "evidence": "The PRD names none.",
        }
    ]
    sidecar = {
        "source": "impl/coupled-7-1.md",
        "kind": "coupled-stories",
        "decision_needed": "Move AC 7 (a) from 7-1 to 7-2 as measured, or re-plan the rows.",
        "evidence": "AC 7 (a): the handler it needs lands only in 7-2's build.",
    }
    sidecar_path = impl / "escalation-7-1.json"
    sidecar_path.write_text(json.dumps(sidecar), encoding="utf-8")
    red_id = red_ids.mint_id(scan[0]["kind"], scan[0]["source"], scan[0]["decision_needed"])
    sidecar_id = red_ids.mint_id(sidecar["kind"], sidecar["source"], sidecar["decision_needed"])
    pending = [
        _shape(id=red_id, answer="Ask legal first.", action="defer"),
        {"id": sidecar_id, "answer": "Wait for 7-2's build, as ruled on 2026-10-01."},
    ]
    gone_red = red_ids.mint_id("undecided-product", "docs/prd.md", "Which region hosts the data?")
    gone_sidecar = red_ids.mint_id("budget-overrun", "impl/7-0.md", "Re-scope 7-0 or grant a fresh budget.")
    orphaned = [
        {"id": gone_red, "answer": "EU only, as legal ruled."},
        _shape(id=gone_sidecar, answer="Parked until the audit.", action="defer"),
        {"id": "undecided-product:docs/prd.md", "answer": "Keyed before ids had a digest.", "action": "later"},
    ]
    decisions = impl / ".decisions.json"

    def readers() -> tuple:
        return (
            red_ids.apply(scan, impl, common_dir=common_dir),
            red_ids.closed_ids(decisions),
            preflight_check._escalation_of(impl, "7-1", tmp_path),
        )

    decisions.write_text(json.dumps({"decisions": pending}), encoding="utf-8")
    without = readers()
    decisions.write_text(json.dumps({"decisions": pending + orphaned}), encoding="utf-8")
    assert readers() == without
    assert [red["id"] for red in without[0]["reds"]] == [red_id]
    assert without[1] == set()
    assert without[2]["state"] == "open"

    carried = {red["id"] for red in without[0]["reds"]} | set(
        preflight_check._sidecar_ids(dict(sidecar), sidecar_path, tmp_path)
    )
    assert {entry["id"] for entry in pending} <= carried
    assert not {entry["id"] for entry in orphaned} & carried


def test_a_later_preflight_raises_an_orphaned_red_again(tmp_path, monkeypatch):
    """`.preflight-reds.json` is one project-wide file each preflight replaces.
    Epic B's preflight raises a RED and the operator defers it. Epic A's
    preflight then writes the file from its own scan, so no RED carries B's
    entry and the next pass reads it orphaned. B's next preflight raises that
    RED again under the same id, the defer suppresses nothing, and the hard
    gate blocks on it: the pass after that preflight carries the entry's id
    and asks it."""
    import ucg_git

    # red_ids.py finds the repository from the working folder, as in the call preflight.md makes.
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    monkeypatch.chdir(ucg_git.init(tmp_path / "repository"))
    red_ids = _load_script("red_ids")
    impl = tmp_path / "impl"
    impl.mkdir()
    red_b = {
        "source": "docs/epic-b-prd.md:14",
        "kind": "undecided-product",
        "decision_needed": "Which retention period applies?",
        "evidence": "The PRD names none.",
    }
    red_a = {
        "source": "docs/epic-a-prd.md:9",
        "kind": "undecided-product",
        "decision_needed": "Which region hosts the data?",
        "evidence": "The PRD names none.",
    }

    def preflight(*reds: dict) -> set:
        """One preflight's step 3, as preflight.md runs it: the scan through
        the id layer, which writes the registry. The ids of its `reds`."""
        scan = tmp_path / "scan.json"
        scan.write_text(json.dumps({"reds": list(reds)}), encoding="utf-8")
        assert red_ids.main(["--scan", str(scan), "--impl-artifacts", str(impl)]) == 0
        registry = json.loads((impl / ".preflight-reds.json").read_text(encoding="utf-8"))
        return {red["id"] for red in registry["reds"]}

    b_id = red_ids.mint_id(red_b["kind"], red_b["source"], red_b["decision_needed"])
    assert preflight(red_b) == {b_id}
    (impl / ".decisions.json").write_text(
        json.dumps({"decisions": [_shape(id=b_id, answer="Ask legal first.", action="defer")]}),
        encoding="utf-8",
    )
    assert b_id not in preflight(red_a), "Epic A's preflight replaced the registry, so B's entry reads orphaned"
    assert preflight(red_b) == {b_id}, "B's next preflight raises the orphaned RED again and blocks on it"


def test_the_path_spellings_are_the_ones_the_resume_reads(tmp_path):
    """The spellings section 2 lists for a sidecar's own path are the ones
    `_sidecar_ids` mints from, so an entry keyed by any of them is carried by
    the live sidecar, never orphaned. The resolved one counts too: a `close`
    keyed by it closes the sidecar at the resume."""
    red_ids, preflight_check = _load_script("red_ids"), _load_script("preflight_check")
    root = tmp_path.resolve()
    real = root / "_bmad-output" / "implementation-artifacts"
    real.mkdir(parents=True)
    link = root / "artifacts-link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this platform cannot make a directory symlink here")
    sidecar = {
        "source": "docs/stories/7-1.md:40",
        "kind": "coupled-stories",
        "decision_needed": "Move AC 7 (a) from 7-1 to 7-2 as measured, or re-plan the rows.",
        "evidence": "AC 7 (a): the handler it needs lands only in 7-2's build.",
    }
    (real / "escalation-7-1.json").write_text(json.dumps(sidecar), encoding="utf-8")
    path = link / "escalation-7-1.json"
    resolved = path.parent.resolve() / path.name
    assert resolved == real / path.name

    # As section 2 lists them: relative to the project root, absolute, absolute
    # with the folder's symlinks resolved, and that resolved path made relative.
    spellings = [path.relative_to(root), path, resolved, resolved.relative_to(root)]
    mint = red_ids.mint_id
    expected = {mint(sidecar["kind"], sidecar["source"], sidecar["decision_needed"])} | {
        mint(sidecar["kind"], written, sidecar["decision_needed"])
        for spelling in spellings
        for written in (spelling.as_posix(), str(spelling))
    }
    assert set(preflight_check._sidecar_ids(dict(sidecar), path, root)) == expected

    closed = mint(sidecar["kind"], resolved.relative_to(root).as_posix(), sidecar["decision_needed"])
    (real / ".decisions.json").write_text(
        json.dumps({"decisions": [_shape(id=closed, answer="Move AC 7 (a) as proposed.", action="close")]}),
        encoding="utf-8",
    )
    assert preflight_check._escalation_of(link, "7-1", root)["state"] == "closed"


# --- the escalation an unread coverage matrix takes (#250) --------------------------

_UNREAD_OPENING = "The operator-evidence check could not read trace's coverage matrix"
_UNREAD_HEAD = f'One that opens with "{_UNREAD_OPENING}"'


def _close_bullet(text: str) -> str:
    close = re.search(r"- \*\*`close`\*\*.*?(?=\n- \*\*`|\n\n)", text, re.DOTALL)
    return _norm(close.group(0)) if close else ""


def _closes_the_unread_matrix_escalation(close: str) -> bool:
    """It lists no AC, so the evidence rule has nothing to wait on: the first one
    at a commit closes at once and its re-gate runs trace again, the gate having
    moved that cycle's trace files aside; a later one at the same commit waits
    for the operator's written word that trace's matrix can be read there, with
    whatever the sidecar's `evidence` names fixed, never the matrix path alone,
    since the refusal may be a missing summary or report."""
    if _UNREAD_HEAD not in close:
        return False
    sentence = close[close.index(_UNREAD_HEAD) :].split(". ")[0]
    marker = "**That close also writes the story's re-gate marker"
    return bool(
        "lists no AC and waits on no record" in sentence
        and "closes at once when it is the story's first such escalation at that commit" in sentence
        and "the re-gate it owes runs trace again, since the gate moved that cycle's trace files aside" in sentence
        and "when it says one came before at that commit, it closes only once the operator confirms in writing"
        in sentence
        and "with what its `evidence` names fixed" in sentence
        and "tempCoverageMatrixPath" not in sentence
        and sentence.endswith("until then record `defer`")
        and marker in close
        and close.index(_UNREAD_HEAD) < close.index(marker)
    )


def test_close_closes_the_unread_matrix_escalation_like_a_refused_re_trace():
    assert _closes_the_unread_matrix_escalation(_close_bullet(_text()))
    # Cross-file: the phrase is the one gate.md's escalation opens with.
    gate = _norm((_SKILL_ROOT / "references" / "gate.md").read_text(encoding="utf-8"))
    assert f'`decision_needed` opens with "{_UNREAD_OPENING}"' in gate


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param(_UNREAD_HEAD, "One that says the matrix was unread", id="unkeyed"),
        pytest.param(" lists no AC and waits on no record:", "", id="waits-for-records"),
        pytest.param(
            "closes at once when it is the story's first such escalation at that commit",
            "closes only on the operator's written word", id="first-one-waits",
        ),
        pytest.param(
            "it closes only once the operator confirms in writing that trace can leave a coverage matrix",
            "it closes at once too, as trace can leave a coverage matrix", id="repeats-close-unread",
        ),
        pytest.param(
            "with what its `evidence` names fixed",
            "its report naming it by an absolute `tempCoverageMatrixPath`", id="repeat-keys-on-the-path-alone",
        ),
        pytest.param(", since the gate moved that cycle's trace files aside", "", id="re-trace-unexplained"),
    ],
)
def test_the_unread_matrix_close_pin_rejects_a_mutant(old, new):
    close = _close_bullet(_text())
    assert close.count(old) == 1
    assert not _closes_the_unread_matrix_escalation(close.replace(old, new))


# --- the run ends first, one script writes, and the resume is a new launch ----

_KERNEL_CALL = "<start path> -I -S -B {ucg-root}/scripts/"
_END_HEADING = "First step: end the run in its own window"
_WRITE_HEADING = "A step whose answer `resolve_write.py` records"


def _commands(text: str) -> list[str]:
    """The first line of each fenced block of `text`, in order."""
    return [block.split("\n", 1)[0] for block in re.findall(r"^```[a-z]*\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)]


def _headings(text: str) -> list[str]:
    return re.findall(r"^## (.+)$", text, re.MULTILINE)


# What the first step says, and why a pass that left a sentence out would take an answer beneath an open run.
_END_FIRST = {
    "before-any-answer": (
        "In a run's own window, the session that launched a run, the first step is the run-end call, made before any "
        "pending decision is read and before any answer is asked for, taken or recorded:"
    ),
    "where-it-cannot-tell": (
        "Where this session has no open run the call changes nothing and exits 0, so make it wherever you cannot tell "
        "whether this window is a run's own."
    ),
    "the-way-out-it-prints": (
        "It prints one JSON object: show the operator its `way_out` line as printed, and do not follow it at the "
        "hand-back, whose resume is a new launch (section 4)."
    ),
    "a-call-that-fails": (
        "When it is refused or exits non-zero, make it once more, a refusal under `G-kernel-form-04` waited out first; "
        "when that fails too, take no answer in a run's own window: show the operator what the call printed, and ask "
        "for the pass in a new Claude Code session."
    ),
}


def _end_first_problems(text: str) -> list[str]:
    """How `text` differs from a skill whose first step ends the run: that step's place, its command, its words."""
    headings, problems = _headings(text), []
    if _END_HEADING not in headings or headings.index(_END_HEADING) > headings.index("On Activation"):
        problems.append("the step does not come first")
    if _commands(text)[:1] != [f"{_KERNEL_CALL}run_launch.py --end"]:
        problems.append("the first command is not the run-end call")
    problems += [name for name, sentence in _END_FIRST.items() if sentence not in _norm(text)]
    return problems


def _without_first_step(text: str) -> str:
    section = _section(text, _END_HEADING)
    return text.replace(section, "")


@pytest.mark.parametrize("case", ["the-skill", "seeded-the-step-after-the-answers", "seeded-no-such-step", "seeded-another-command"])
def test_ends_run_first(case):
    text = _text()
    if case == "the-skill":
        assert _end_first_problems(text) == []
        # The option stands in the script the command names, and the skill makes the call nowhere else.
        assert '"--end"' in (_SKILL_ROOT / "scripts" / "run_launch.py").read_text(encoding="utf-8")
        assert text.count("run_launch.py --end") == 1
        return
    section = _section(text, _END_HEADING)
    seeded = {
        "seeded-the-step-after-the-answers": _without_first_step(text) + "\n" + section,
        "seeded-no-such-step": _without_first_step(text),
        "seeded-another-command": text.replace("run_launch.py --end", "run_launch.py --epic 61"),
    }[case]
    assert _end_first_problems(seeded) != []


# What the skill says of a call of the writer, one parameter each.
_WRITES_THROUGH = {
    "the-kernel-form": "Make the call only in the kernel start form, never in the first-launch form Conventions gives,",
    "an-interactive-session": "and only from an interactive session, the one the operator answers in:",
    "no-subagent": "never through a subagent,",
    "no-headless-call": "never through a headless call (`claude -p`),",
    "no-keys-to-a-pane": "and never by keys sent to a terminal pane.",
    "the-answer-as-given": (
        "Write the operator's answer word for word, with the Write tool, to `.resolve-answer.txt` in the run's own folder, "
        "or in `{workflow.implementation_artifacts}` where there is no run folder. Where a refused call left that file there, "
        "read it first, then write the new answer over it: the Write tool refuses a file this session has not read."
    ),
    "the-answer-by-its-file-alone": (
        "The answer reaches the script in that file alone, never on its standard input and never as an argument: the guard "
        "lets through no kernel call that holds a redirection, a pipe, a heredoc or a line break."
    ),
    "the-file-after-the-call": (
        "Exit 0 prints the step-log entry: log it to the decision log and delete the answer file."
    ),
    "a-piece-the-call-found-in-the-log": (
        "Where it exits 0 with a line on stderr that says that the bytes after the step log's last whole entry decide "
        "nothing, show the operator that line too: a decision they added there by hand is not on record."
    ),
    "a-call-that-fails": (
        "Any other exit recorded no decision, unless the line on stderr says that the entry was written: show the operator "
        "that line, keep the answer file, and make the same call again once what it names is cleared."
    ),
    "a-call-that-fails-with-its-entry-written": (
        "Where the line says the entry was written, the entry stands in the step log: never make that call again, which would "
        "record the decision twice."
    ),
    "the-eight-steps-that-have-a-kind": (
        "Each step this script records names its kind, and eight have a kind so far, the pin break, the boundary declaration, "
        "the broken-state ruling, the tip ruling, a preflight RED's close, the grant of more rounds, the amendment close and "
        "the planning-change close below: the answers of the pending decisions go where section 3 says."
    ),
    "from-inside-the-checkout": "Make it from inside the project's checkout.",
    "what-the-guard-refuses": (
        "On a repository a launch pinned, UCG's guard refuses this call from an agent and from a headless run's session: an "
        "attended session answers then, and makes the call itself."
    ),
    "the-way-out-in-the-middle-of-a-story": (
        "It refuses it too while this session's own run is in the middle of a story: make the call of the first step above, "
        "which ends the run and puts the story's outcome on record, then this one again, or answer from a new Claude Code "
        "session."
    ),
}


def _writer_calls(skills: Path, changed: dict | None = None) -> list[tuple[str, str]]:
    """Each line of the shipped skill texts that makes a call of the writer, by its file: one that gives it an option, or
    starts it. `changed` gives other text for a file."""
    found = []
    for path in sorted(skills.rglob("*.md")):
        name = path.relative_to(skills).as_posix()
        if "/tests/" in name or "/assets/" in name:
            continue
        text = (changed or {}).get(name) or path.read_text(encoding="utf-8")
        for line in text.splitlines():
            if re.search(r"resolve_write\.py['\"]?\s+-|(?:uv run|python[\d.]*|-B)\s+\S*resolve_write\.py", line):
                found.append((name, line.strip()))
    return found


# The one call that records an answer, and the one that lists the pending limit stops and records nothing.
_THE_WRITER_CALL = [
    ("ucg-resolve/SKILL.md", f"{_KERNEL_CALL}resolve_write.py --kind <the step's kind> --answer-file <that file>"),
    ("ucg-resolve/SKILL.md", f"{_KERNEL_CALL}resolve_write.py --pending-limit-stops"),
]


@pytest.mark.parametrize(
    "case",
    [
        *_WRITES_THROUGH,
        "one-call-in-the-shipped-text",
        "the-answer-file-with-a-run-folder",
        "the-answer-file-with-no-run-folder",
        "seeded-a-call-in-the-first-launch-form",
        "seeded-a-call-in-a-stage-file",
    ],
)
def test_writes_only_through_kernel_form(case, request, tmp_path):
    if case in _WRITES_THROUGH:
        assert _WRITES_THROUGH[case] in _norm(_section(_text(), _WRITE_HEADING))
        # The words of the call stand there once, so no second passage gives another way to it.
        assert len(re.findall(r"\bsubagent\b|claude -p|terminal pane", _section(_text(), _WRITE_HEADING))) == 3
        return
    skills = _SKILL_ROOT.parent
    if case == "one-call-in-the-shipped-text":
        assert _writer_calls(skills) == _THE_WRITER_CALL and _THE_WRITER_CALL[0][1] in _commands(_text())
        return
    if case.startswith("seeded-"):
        added = f"\n{_KERNEL_CALL}resolve_write.py --kind sample-step --answer-file sample.txt\n"
        name = "ultracode-goal/references/execute.md"
        if case == "seeded-a-call-in-the-first-launch-form":
            added, name = "\nuv run {ucg-root}/scripts/resolve_write.py --kind sample-step\n", "ucg-resolve/SKILL.md"
        seeded = {name: (skills / name).read_text(encoding="utf-8") + added}
        assert _writer_calls(skills, seeded) not in ([], _THE_WRITER_CALL)
        return
    # The place the skill names holds the answer the script reads, and the guard lets the Write tool make it.
    from test_resolve_write import _Pinned, _entries, _log, _with_steps

    section = _section(_text(), _WRITE_HEADING)
    [file] = set(re.findall(r"`(\.resolve-[\w.-]+)`", section))
    pinned = _Pinned(request.getfixturevalue("launch_repository"), tmp_path, _with_steps(tmp_path))
    output = pinned.repo / "_bmad-output"
    folder = output / "ultracode-goal" / "sample-run"
    if case == "the-answer-file-with-no-run-folder":
        assert "{workflow.implementation_artifacts}" in section
        folder = output / "implementation-artifacts"
    answer = folder / file
    written = {"tool_name": "Write", "tool_input": {"file_path": str(answer), "content": "sample-keep\n"}}
    assert pinned.launched(pinned.guard([], **written)).done.stdout == ""
    folder.mkdir(parents=True)
    answer.write_text("sample-keep\n", encoding="utf-8")
    call = [str(pinned.script.with_name("resolve_write.py")), "--kind", "sample-step", "--answer-file", str(answer)]
    pinned.launched(pinned.call(call))
    assert [entry["answer"] for entry in _entries(_log(pinned))] == ["sample-keep\n"]
    assert (output / "ultracode-goal").exists() is (case == "the-answer-file-with-a-run-folder")


# The resume rule, a sentence a branch: where the sentence stands, and the whole of it. `execute.md`'s resume rule routes
# every resume into Execute, the hand-back of a pass that ended the run among them.
_RULE = "execute.md"
_RESUME = {
    "every-resume-runs-the-check": (_RULE, "**Every resume routed into Execute runs preflight's normal-mode check first.**"),
    "by-the-step-1-command": (
        _RULE,
        "A `drive_epic.py` spawn, a re-invocation after a step-log entry written from another session, and the hand-back of a "
        "`/ucg-resolve` pass that ended the run in its own window all do: by the command `references/preflight.md`'s step 1 "
        "gives, with no command of its own, so that every key that command passes in `--workflow-values` reaches the check, and "
        "by that one call alone, with no other step of Stage 2 beside it.",
    ),
    "before-the-first-assert-armed-call-and-the-fresh-one": (
        _RULE,
        "The check comes before the resume's first `--assert-armed` call, the owed-evidence one below included, and after such "
        "a pass before the fresh call the decision-pending paragraph makes, so that a boundary declaration, a pin-break ruling "
        "or a broken-state ruling no launch has consumed gets its re-pin from the check that consumes it.",
    ),
    "routes-on-the-exit-and-the-key": (_RULE, "Then route on the check's exit and its `launch` key."),
    "launches-where-no-blocker-holds-an-owed-launch": (
        _RULE,
        "Where the check exits 0 and its `launch` key is absent, holds a `segment` or names no blocker under `waits_on`, run "
        "`run_launch.py --end`, which ends a run of this session still open and changes nothing where there is none, right "
        "after it `run_launch.py` as the branch step of `references/preflight.md` calls it, and then the re-assertion sweep.",
    ),
    "goes-on-after-the-run-end-call": (
        _RULE,
        "The resume goes on from `--end` to `run_launch.py`: it does not follow the way out that call prints.",
    ),
    "a-held-launch-or-a-check-that-exits-1": (
        _RULE,
        "Where the key names a blocker under `waits_on`, or the check exits 1, make no launch through `run_launch.py` and stop "
        "the run, with nothing of the launch written.",
    ),
    "a-held-launch-the-sweep-routes": (
        _RULE,
        "Where the key names `story_skills` or `cc_version` there, alone or beside others, run the `--assert-armed` sweep for "
        "the story about to be driven before that stop, with `--no-start`, since no story starts: each of those reasons takes "
        "the route the sweep paragraph gives it (its escalation route, or `decision-pending` where that story's sidecar is "
        "already open), and the run stops there.",
    ),
    "a-held-launch-the-sweep-does-not-name": (
        _RULE,
        "Where that sweep names neither (a version `claude --version` cannot give holds the launch and fails nothing in the "
        "sweep), the run stops all the same.",
    ),
    "a-decision-pending-route-that-waits": (
        _RULE,
        "Attended, the `decision-pending` route waits, and its fresh `--assert-armed` call comes only after the check has run "
        "again and routed the resume by this rule.",
    ),
    "a-check-call-refused-or-one-that-exits-otherwise": (
        _RULE,
        "Where the permission layer refuses the check call, whose launch writes `.claude/settings.local.json`, or the check "
        "exits with a code other than 0 or 1 (2 is a call it could not read: put its words right and make it once more), stop "
        "the run as where it exits 1, the refusal or the check's message in the place of a blocker, with no escalation written; "
        "the way back from a refusal is an attended resume.",
    ),
    "a-launch-script-that-exits-1": (
        _RULE,
        "Where `run_launch.py`, or the `--end` call before it, exits 1, and exits 1 again when made once more as the branch "
        "step's last bullet says, stop the run before any story start.",
    ),
    "an-attended-stop-ends-the-run": (
        _RULE,
        "At each of these stops but one that a route of the sweep paragraph ends, which ends as that route does, log the "
        "blockers or the script's message to `.decision-log.md`, remove the recall latch with `mem_recall.py unlatch`, and then "
        "make the run-end call, `run_launch.py --end`, attended and headless, as \"End the run before the STOP\" in "
        "`references/preflight.md` says and by its rules: it changes nothing when no run is open, an attended operator is shown "
        "its `way_out` line, and a call that fails twice holds up neither the stop nor the emit.",
    ),
    "a-headless-stop-ends-the-run-before-the-envelope": (
        _RULE,
        "Headless, emit the `blocked` envelope only after that call, through `scripts/headless_envelope.py`, its `reason` naming "
        "the first of those blockers or the script's message, as step 4's blocked exit does.",
    ),
    "the-verdict-is-no-gate": (
        _RULE,
        "The check's verdict is otherwise context, never a gate: where no launch is owed its blockers stop nothing, the Stage-2 "
        "formalize gate is not re-run, nothing is purged, and the resume puts no question on the permission mode, which stays "
        "step 4's.",
    ),
    "the-parent-skill": (
        "SKILL.md",
        "A resume routed into Execute runs preflight's normal-mode check and then, where that check's `launch` key allows it, "
        "`run_launch.py`, as `references/execute.md`'s resume rule routes them, before the re-assertion sweep.",
    ),
    "the-hand-back": (
        "ucg-resolve",
        "After a pass that ended the run in its own window, that resume is a new launch, and no step of this skill continues a "
        "story under the ended run: where the hand-back goes into Execute, `{ucg-root}/references/execute.md`'s resume rule runs "
        "preflight's normal-mode check, then `run_launch.py`, then the re-assertion sweep.",
    ),
    "the-troubleshooting-page": (
        "troubleshooting.md",
        "Before that, the resume runs preflight's check and makes the launch it owes; the Epic branch, hooks, and allowlist are "
        "then **re-asserted, not rebuilt**, before continuing.",
    ),
    "the-troubleshooting-pages-stops": (
        "troubleshooting.md",
        "Three cases stop instead. When something holds the launch the resume owes (a missing story skill, say), or the check "
        "exits 1, the run stops with nothing of the launch written. When `run_launch.py` exits 1, the run stops before any story "
        "start. The decision log names the blocker or the message: clear it, then resume. And when the story it would re-enter "
        "still has an open escalation",
    ),
    "how-it-works": (
        "how-it-works.md",
        "Before that re-assertion the resume runs preflight's check and makes the launch it owes: it stops with nothing of the "
        "launch written where that launch is held or the check exits 1, and before any story start where `run_launch.py` exits 1.",
    ),
    "getting-started": (
        "getting-started.md",
        "From then on, a session that resumes the Epic routes into Execute, makes the launch it owes and otherwise only re-checks "
        "the hooks, so `-H` and `drive_epic.py` can take over. Such a session stops with nothing of the launch written where that "
        "launch is held or preflight's check exits 1, and before any story start where `run_launch.py` exits 1.",
    ),
}
_ORDERS = [
    "the-order-in-the-rule",
    "the-order-in-the-parent-skill",
    "nothing-else-places-a-launch",
    "the-words-the-scripts-print",
    "seeded-scripts-that-print-other-words",
]
# What each page says of a resume or a run that writes no hook entry on a pinned repository: only one that owes no launch
# writes none, since a launch arms the hooks.
_OWES_NONE = "that owes no launch writes no hook entry"
_ARMS_NOTHING = {
    "SECURITY.md": [f"a resume {_OWES_NONE}"],
    "docs/architecture.md": [f"a run {_OWES_NONE}"],
    "docs/getting-started.md": [f"a resume {_OWES_NONE}"],
    "docs/troubleshooting.md": [f"a resume {_OWES_NONE}"] * 2,
}


def _on_hook_entries() -> dict[str, list[str]]:
    """What each shipped page says of a resume or a run that writes no hook entry, by the page's path."""
    root = _SKILL_ROOT.parents[1]
    skills = [page for page in (root / "skills").rglob("*.md") if "tests" not in page.parts]
    found = {}
    for page in [root / "README.md", root / "SECURITY.md", *(root / "docs").glob("*.md"), *skills]:
        said = re.findall(r"\ba (?:resume|run)\b[^.:;]*? writes no hook entry", _norm(page.read_text(encoding="utf-8")))
        if said:
            found[page.relative_to(root).as_posix()] = said
    return found
# An act of the rule, by the words a sentence of `execute.md` names one with.
_LAUNCH_ACTS = re.compile(r"run_launch\.py|normal-mode check|run-end call|`launch` key|\bwaits_on\b|launch it owes|(?:make|makes|holds) (?:no|that) launch")
# What the hooks route says of the rule: the one sentence beside the rule that names such an act, what a hooks reason
# meets where the launch is held, and the one that leaves the rule's check standing.
_BESIDE_THE_RULE = (
    "A guard item without `\"onFailure\": \"block\"` is the one every run armed by UCG 3.x or earlier carries, so the first resume "
    "after an update re-arms through the launch it owes, which the resume rule makes before the sweep above where the check lets "
    "it (where the check holds that launch, the resume rule stops the run and this paragraph re-merges nothing), and the sweep "
    "then does not meet this reason, unless a reason that is the operator's to fix (a skills failure, or a Claude Code below the "
    "minimum) stands beside it: the paragraph above takes the escalation route first, and the resume after the operator's fix "
    "re-arms through the launch it owes, where the check lets it.",
    "Run none of preflight's checks, remediation or launch gate beyond the check the resume rule runs first, and rebuild "
    "nothing else:",
)


def _resume_places() -> dict[str, str]:
    """The text of each place the rule stands in: the resume rule's own paragraph, the parent skill's Resume paragraph,
    the hand-back, and the pages."""
    docs = _SKILL_ROOT.parents[1] / "docs"
    [rule] = [line for line in _EXECUTE.read_text(encoding="utf-8").splitlines() if line.startswith("**On resume,")]
    [parent] = [line for line in _PARENT_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("**Resume.**")]
    pages = {name: (docs / name).read_text(encoding="utf-8") for name in ("troubleshooting.md", "how-it-works.md", "getting-started.md")}
    return {name: _norm(text) for name, text in {_RULE: rule, "SKILL.md": parent, "ucg-resolve": _handoff(), **pages}.items()}


@pytest.mark.parametrize("branch", [*_RESUME, *_ORDERS, "the-pages-on-a-pinned-repository"])
def test_resume_is_relaunch(branch):
    if branch == "the-pages-on-a-pinned-repository":
        assert _on_hook_entries() == _ARMS_NOTHING
        return
    places = _resume_places()
    rule = [sentence for place, sentence in _RESUME.values() if place == _RULE]
    if branch in _RESUME:
        place, sentence = _RESUME[branch]
        assert places[place].count(sentence) == 1
    elif branch == "the-order-in-the-rule":
        # The rule stands whole between the paragraph's lead and its first passage that makes an `--assert-armed` call.
        lead, owed = "baseline marker before continuing**.", "Before the next story's step 0, also check whether the last advanced story's"
        assert " ".join([lead, *rule, owed]) in places[_RULE]
        assert "`--assert-armed`" not in places[_RULE].split(rule[0])[0]
    elif branch == "the-order-in-the-parent-skill":
        # Right after the re-entry rule, and before the route of a run that never reached Execute.
        named = _RESUME["the-parent-skill"][1]
        assert f"`references/execute.md` says what counts as open). {named} If instead it blocked at Stage 1" in places["SKILL.md"]
    elif branch == "nothing-else-places-a-launch":
        text = _norm(_EXECUTE.read_text(encoding="utf-8"))
        assert [text.count(sentence) for sentence in _BESIDE_THE_RULE] == [1, 1]
        left = text.replace(_BESIDE_THE_RULE[0], "")
        for sentence in rule:
            left = left.replace(sentence, "")
        assert [sentence for sentence in _sentences(left) if _LAUNCH_ACTS.search(sentence)] == []
    else:
        check, launch = ((_SKILL_ROOT / "scripts" / name).read_text(encoding="utf-8") for name in ("preflight_check.py", "run_launch.py"))
        lost = ["waits_on", "way_out"] if branch.startswith("seeded") else []
        for word in lost:
            check, launch = (source.replace(f'"{word}"', '"sample_word"') for source in (check, launch))
        named = {check: ("waits_on", "segment", "story_skills", "cc_version", "--no-start"), launch: ("--end", "way_out")}
        assert [word for source, words in named.items() for word in words if f'"{word}"' not in source] == lost
        # The command the rule names stands in preflight's step 1, and the rule spells none of its own.
        preflight = (_SKILL_ROOT / "references" / "preflight.md").read_text(encoding="utf-8")
        step = _section(preflight, "1. Run the mechanical check")
        assert "preflight_check.py --project-root" in _commands(step)[0] and "--workflow-values" in _commands(step)[0]
        assert "preflight_check.py" not in " ".join(rule) and "**End the run before the STOP**" in preflight


# --- a preflight RED's close goes through its step, and one closed in `.decisions.json` alone is asked again --------
_RED_CLOSE_HEADING = "### A preflight RED's close: `red-close`"
_RED_CLOSE_FORM = "```\nred: <the RED's id>\n<the operator's answer>\n```"
_RED_CLOSE_STEP = (
    "make the call above with the kind `red-close`",
    "`red_ids.py --from-sidecar`",
    "`pin-mismatch`, `hook-silencer`, `unexplained-tip-move` or `lost-tip-record`",
    "restoring the input, a re-pin, a tip ruling or a readable code host",
    "On a repository no segment launch has pinned, UCG's guard writes no handoff slot for this call",
)
_ASKED_AGAIN = (
    "A preflight RED is pending while `.preflight-reds.json` carries it, whatever `.decisions.json` holds for its `id`, "
    "a `close` an earlier release recorded there included"
)
_RAISED_AGAIN = "a RED closed in `.decisions.json` alone is raised again, and this pass asks it again"
_THROUGH_THE_STEP = "For a preflight RED, record the close through the RED-close step above (`red-close`)"
# What the skill said while preflight read a RED's close in `.decisions.json`.
_RED_CLOSES_IN_DECISIONS = (
    "drops only the ids whose `action` is `close`",
    "the `close` entries preflight reads to keep resolved REDs suppressed",
    "the rule preflight already applies to the same file",
    "the REDs those `close` entries were suppressing",
    "For a preflight RED, record the entry and then re-apply",
)


def _red_close_step(text: str) -> str:
    """The skill's subsection of the RED-close step, up to the next heading; empty where it has none."""
    m = re.search(r"^" + re.escape(_RED_CLOSE_HEADING) + r"\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def _red_close_problems(text: str) -> list[str]:
    """What the skill fails to say of a preflight RED's close, by the name of each check."""
    step = _red_close_step(text)
    checks = {
        "the step": bool(step) and _RED_CLOSE_FORM in step and all(words in _norm(step) for words in _RED_CLOSE_STEP),
        "a RED closed in decisions alone is asked again": _ASKED_AGAIN in _norm(_section(text, "2."))
        and _RAISED_AGAIN in _norm(_section(text, "2.")),
        "a RED's close goes through the step": _THROUGH_THE_STEP in _norm(_disposition_in(text, "close")),
        "no RED close read from decisions": not any(words in _norm(text) for words in _RED_CLOSES_IN_DECISIONS),
    }
    return [name for name, holds in checks.items() if not holds]


def _disposition_in(text: str, action: str) -> str:
    m = re.search(r"- \*\*`" + action + r"`\*\*.*?(?=\n- \*\*`|\n\n)", _section(text, "3."), re.DOTALL)
    return m.group(0) if m else ""


_RED_CLOSE_SEEDS = {
    "seeded-a-pass-that-skips-a-red-closed-in-decisions": (_ASKED_AGAIN, "", "a RED closed in decisions alone is asked again"),
    "seeded-a-red-close-recorded-in-decisions": (
        _THROUGH_THE_STEP, "For a preflight RED, record the entry and then re-apply", "a RED's close goes through the step"
    ),
    "seeded-a-step-with-no-re-apply": ("`red_ids.py --from-sidecar`", "the id layer", "the step"),
}


@pytest.mark.parametrize("case", ["the-skill", "a-red-closed-in-decisions-alone-fires-again", *_RED_CLOSE_SEEDS])
def test_a_red_closed_in_decisions_alone_is_offered_again(case, tmp_path, monkeypatch):
    text = _text()
    if case == "the-skill":
        assert _red_close_problems(text) == []
        return
    if case == "a-red-closed-in-decisions-alone-fires-again":
        # A close an earlier release recorded in `.decisions.json` drops the RED from no scan, so preflight raises it again.
        import ucg_git

        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
        monkeypatch.chdir(ucg_git.init(tmp_path / "repository"))
        red_ids = _load_script("red_ids")
        impl = tmp_path / "impl"
        impl.mkdir()
        red = {"source": "docs/prd.md:14", "kind": "undecided-product", "decision_needed": "Which retention period applies?",
               "evidence": "The PRD names none."}
        red_id = red_ids.mint_id(red["kind"], red["source"], red["decision_needed"])
        (impl / ".decisions.json").write_text(
            json.dumps({"decisions": [_shape(id=red_id, answer="Ninety days.", action="close")]}), encoding="utf-8"
        )
        out = red_ids.apply([red], impl)
        assert [held["id"] for held in out["reds"]] == [red_id] and out["resolved"] == []
        return
    old, new, failed = _RED_CLOSE_SEEDS[case]
    seeded = _mutate(text, old, new)
    assert failed in _red_close_problems(seeded)


# --- the pending limit stops, their grant, and the two closes that restart a story's count ---------------------------
_LISTING_CALL = f"{_KERNEL_CALL}resolve_write.py --pending-limit-stops"
_AMENDMENT_LEAD = "**Closing an `ac-amendment-needed` escalation needs the amended AC in the story file.**"
_PLANNING_LEAD = "**Closing a `planning-change-needed` escalation needs the planning change made.**"


def _step_of(text: str, kind: str) -> str:
    """The skill's subsection of the step of the kind `kind`, up to the next heading, normalized; empty where it has none."""
    m = re.search(r"^### [^\n]*`" + re.escape(kind) + r"`[^\n]*\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    return _norm(m.group(1)) if m else ""


def _rule_of(text: str, lead: str) -> str:
    """The rule of the `close` disposition that opens with `lead`, up to the next rule or the bullet's end."""
    close = _norm(_disposition_in(text, "close"))
    return lead + close.split(lead, 1)[1].split(" **Closing ", 1)[0] if lead in close else ""


# Each part of the pass, one parameter each: where the skill says it, and the sentences that say it there.
_LIMIT_PARTS = {
    "a-stop-and-the-sidecar-that-holds-its-sha256-shown-once": (
        lambda text: _norm(_section(text, "1.")),
        (
            _LISTING_CALL,
            "Each stop it prints is a pending item, with a sidecar or without one: offer the operator the grant for it, the "
            "step above (`failed-round-grant`).",
            "A stop and the story's sidecar whose `decision_needed` holds that stop's `stop_sha256` are one item: show it once, "
            "as that stop, beside what the sidecar holds.",
            "A stop with no such sidecar is an item of its own, and its grant has no sidecar to close.",
        ),
    ),
    "a-limit-sidecar-with-no-pending-stop-shown-as-any-other": (
        lambda text: _norm(_section(text, "1.")),
        (
            "A sidecar of the kind `failed-round-limit` whose `decision_needed` holds the `stop_sha256` of no stop it prints is "
            "an item like any other sidecar, and no grant is offered for it.",
        ),
    ),
    "the-grant-closes-the-stops-sidecar-once-its-entry-is-written": (
        lambda text: _step_of(text, "failed-round-grant"),
        (
            "Once the call has written the grant's entry, and only then, close the sidecar the stop was shown with, where it has "
            "one: record its `close` in `.decisions.json` under the sidecar's own `id`, which the id layer prints from the "
            "sidecar's own fields (section 1), then delete that sidecar.",
            "Where the call wrote no entry, do neither.",
        ),
    ),
    "the-amendment-close-writes-its-entry-first": (
        lambda text: _rule_of(text, _AMENDMENT_LEAD),
        (
            "That close writes its step-log entry first, by the step above (`ac-amendment-close`): once the entry is written, "
            "and only then, record the close in `.decisions.json` and delete the sidecar.",
        ),
    ),
    "the-planning-change-close-writes-its-entry-first": (
        lambda text: _rule_of(text, _PLANNING_LEAD),
        (
            "The change its `decision_needed` proposes is the operator's own to make, through `bmad-correct-course` run attended "
            "or by hand, before the close: until it is made, record `defer`.",
            "That close writes its step-log entry first, by the step above (`planning-change-close`): once the entry is written, "
            "and only then, record the close in `.decisions.json` and delete the sidecar.",
        ),
    ),
}


def _unsaid(text: str, part: str) -> list[str]:
    """The sentences of `part` the skill does not say where that part is told."""
    where, sentences = _LIMIT_PARTS[part]
    told = where(text)
    return [sentence for sentence in sentences if sentence not in told]


# What the pass says of a decision that is not one of the enumerated items, or waits elsewhere, one parameter each: where
# the skill says it, the sentence, and the words of a wrong copy of it.
_PASS_PARTS = {
    "a-limit-stop-with-no-sidecar-shown-by-the-listing-alone": (
        lambda text: _norm(_section(text, "1.")),
        "gets that from the read-only `/ucg-status`, but for a limit stop with no sidecar, which only the listing below shows;",
        "gets that from the read-only `/ucg-status`;",
    ),
    "a-limit-stop-left-pending-blocks-at-the-story-s-next-start": (
        lambda text: _norm(_section(text, "4.")),
        "that anything still pending blocks the run again: at the next preflight, or, for a limit stop, at the story's next start.",
        "that anything still pending re-blocks at the next preflight.",
    ),
    "a-ruling-of-the-pass-counts-as-a-closed-item": (
        lambda text: _norm(_section(text, "4.")),
        "A pin-break ruling, a boundary declaration or a broken-state ruling this pass recorded counts as a closed item, "
        "whatever the enumeration held: hand back, since the resume's preflight check consumes it, and never say of such a pass "
        "that the run stopped for a non-decision reason.",
        "",
    ),
    "the-pin-an-earlier-release-s-amendment-close-waits-for": (
        lambda text: _step_of(text, "ac-amendment-close"),
        "can be closed only once a segment launch has pinned the repository. That pin comes from resuming the run: the resume's "
        "preflight check launches and pins, then the resume stops at `decision-pending`, and this close can be made.",
        "can be closed only once a segment launch has pinned the repository.",
    ),
    "the-earlier-entry-of-a-closed-red": (
        lambda text: _norm(_disposition_in(text, "close")),
        "Where the RED already has an entry in `.decisions.json`, a `defer` say, replace that entry in place with one whose "
        "`action` is `close` and whose `history` carries the earlier answers: no reader honours it for a RED, and no later pass "
        "lists it.",
        "",
    ),
    "a-red-s-close-takes-effect-in-the-step-log-alone": (
        lambda text: _norm(_disposition_in(text, "close")),
        "never as a `.decisions.json` entry: it takes effect only through the step log.",
        "never as a `.decisions.json` entry.",
    ),
    "a-pin-break-asked-for-while-one-waits": (
        lambda text: _step_of(text, "pin-break-ruling"),
        "or that the step log holds a pin-break ruling no launch has consumed, do not make the same call again:",
        "do not make the same call again:",
    ),
    "a-second-broken-state-ruling-by-hand": (
        lambda text: _step_of(text, "broken-state-ruling"),
        "No second ruling is appended by hand after a launch of the first one stopped part-way: the next launch takes the last "
        "ruling, and records the old pin-history copies as they stand by then, not as the first ruling found them.",
        "",
    ),
}
# The order of a close that writes a step-log entry stands in the grant's step and in the two rules above, and nowhere
# else in the words an earlier text said it again in.
_ORDER_AGAIN = re.compile(r"the step log first|first act of the `close`|while the sidecar is still open|record no `close` and delete no sidecar")
_ORDER_BACK = ("escalation, stand in both.", "escalation, stand in both, the step log first.")


@pytest.mark.parametrize("copy", ["shipped", "seeded"])
@pytest.mark.parametrize("case", [*_PASS_PARTS, "the-order-of-a-close-said-once"])
def test_what_the_pass_says_beside_its_items(case, copy):
    text = _text()
    if case not in _PASS_PARTS:
        if copy == "seeded":
            text = _mutate(text, *_ORDER_BACK)
        assert (_ORDER_AGAIN.findall(_norm(text)) == []) is (copy == "shipped")
        return
    where, said, wrong = _PASS_PARTS[case]
    if copy == "seeded":
        text = _mutate(text, said, wrong)
    assert (where(text).count(said) == 1) is (copy == "shipped")


# One clause of a part changed at a time: the part, the clause, and what is put in its place.
_ONCE, _ALIKE, _GRANT_CLOSES, _AMENDED, _PLANNED = _LIMIT_PARTS
_LIMIT_MUTANTS = {
    "seeded-a-listing-made-by-hand": (_ONCE, "resolve_write.py --pending-limit-stops", "status_render.py --pending-limit-stops"),
    "seeded-no-grant-offered": (_ONCE, "offer the operator the grant for it", "show the operator the line of it"),
    "seeded-a-stop-without-a-sidecar-left-out": (_ONCE, "with a sidecar or without one", "where it has a sidecar"),
    "seeded-a-stop-and-its-sidecar-shown-twice": (_ONCE, "are one item: show it once", "are two items: show each"),
    "seeded-a-stop-matched-by-its-story": (_ONCE, "holds that stop's `stop_sha256` are one item", "names that story are one item"),
    "seeded-a-lone-limit-sidecar-dropped": (_ALIKE, "is an item like any other sidecar", "is no item of this pass"),
    "seeded-a-lone-limit-sidecar-granted": (_ALIKE, "and no grant is offered for it", "and a grant is offered for it"),
    "seeded-the-sidecar-closed-before-the-grant": (_GRANT_CLOSES, "Once the call has written the grant's entry, and only then,", "Before the call,"),
    "seeded-the-sidecar-closed-under-the-stops-sha256": (_GRANT_CLOSES, "under the sidecar's own `id`", "under the stop's `stop_sha256`"),
    "seeded-the-sidecar-left-on-disk": (_GRANT_CLOSES, "then delete that sidecar", "and leave that sidecar"),
    "seeded-the-sidecar-closed-after-a-refused-grant": (_GRANT_CLOSES, "Where the call wrote no entry, do neither.", "Where the call wrote no entry, do both."),
    "seeded-an-amendment-closed-with-its-entry-last": (_AMENDED, "writes its step-log entry first, by the step above (`ac-amendment-close`)", "writes its step-log entry last"),
    "seeded-an-amendment-closed-whatever-the-call-did": (
        _AMENDED, "(`ac-amendment-close`): once the entry is written, and only then,", "(`ac-amendment-close`): whether or not the entry is written,"
    ),
    "seeded-a-planning-change-closed-with-its-entry-last": (
        _PLANNED, "writes its step-log entry first, by the step above (`planning-change-close`)", "writes its step-log entry last"
    ),
    "seeded-a-planning-change-closed-whatever-the-call-did": (
        _PLANNED, "(`planning-change-close`): once the entry is written, and only then,", "(`planning-change-close`): whether or not the entry is written,"
    ),
    "seeded-a-planning-change-made-by-the-pass": (_PLANNED, "is the operator's own to make", "is this pass's to make"),
    "seeded-a-planning-change-closed-before-it-is-made": (_PLANNED, "until it is made, record `defer`", "until it is made, record `close`"),
}
# A part tried for real: the listing against the sidecar the stop asks for, and each close in the order the skill gives.
_LIMIT_TRIED = {
    "the-listed-sha256-stands-in-its-own-stops-sidecar-alone": None,
    "a-grant-then-its-sidecar-closed-lets-the-story-go-on": "failed-round-grant",
    "an-amendment-close-then-its-sidecar-closed-lets-the-story-go-on": "ac-amendment-close",
    "a-planning-change-close-then-its-sidecar-closed-lets-the-story-go-on": "planning-change-close",
    "a-close-recorded-before-its-entry-loses-the-entry": "ac-amendment-close",
}


@pytest.mark.parametrize("case", [*_LIMIT_PARTS, *_LIMIT_MUTANTS, *_LIMIT_TRIED])
def test_limit_stops_and_closes(case, request, tmp_path):
    text = _text()
    if case in _LIMIT_PARTS:
        assert _unsaid(text, case) == []
        return
    if case in _LIMIT_MUTANTS:
        part, old, new = _LIMIT_MUTANTS[case]
        assert _unsaid(text, part) == [] and _unsaid(_mutate(text, old, new), part) != []
        return
    from test_resolve_write import _CLOSED_BY, _Limited, _entries, _log, _write

    kind = _LIMIT_TRIED[case]
    pinned = _Limited(request.getfixturevalue("launch_repository"), tmp_path)
    preflight_check = _load_script("preflight_check")
    path = pinned.impl / "escalation-61-1-sample-story.json"

    def state() -> str | None:
        found = preflight_check._escalation_of(pinned.impl, "61-1-sample-story", pinned.repo)
        return found and found["state"]

    stop = pinned.at_the_limit()
    # The stop's sidecar copies the line its start printed.
    sidecar = pinned.sidecar(_CLOSED_BY.get(kind, "failed-round-limit"), decision=stop.said.strip())
    [item] = pinned.listed()
    if kind is None:
        assert item["stop_sha256"] in sidecar["decision_needed"]
        pinned.launched(_write(pinned, f"story: {item['story']}\nstop: {item['stop_sha256']}\nSample.\n", kind="failed-round-grant"))
        path.unlink()
        pinned.started()
        pinned.at_the_limit()
        # The stop after the grant is another one: the sidecar of the first holds nothing of it.
        [later] = pinned.listed()
        assert later["stop_sha256"] not in sidecar["decision_needed"]
        return
    # The answer in the form the skill gives, filled from the listing.
    raw = re.search(r"^### [^\n]*`" + kind + r"`[^\n]*\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    assert raw is not None, "the skill has no subsection of that step"
    [form] = re.findall(r"^```\n(story:.*?)^```$", raw.group(1), re.MULTILINE | re.DOTALL)
    filled = {"<story key>": item["story"], "<the stop's sha256>": item["stop_sha256"], "<the operator's answer>": "Sample answer."}
    answer = re.sub(r"<[^>]+>", lambda found: filled[found.group()], form)
    assert state() == "open"
    if case.startswith("a-close-recorded"):
        pinned.closed_in_decisions(sidecar)
        done = pinned.session(_write(pinned, answer, kind=kind)).done
        assert done.returncode == 1 and "is closed already" in done.stderr and _entries(_log(pinned)) == [], done.stderr
        return
    pinned.launched(_write(pinned, answer, kind=kind))
    [entry] = _entries(_log(pinned))
    assert (entry["entry"], entry["story"], entry["answer"]) == (kind, "61-1-sample-story", answer) and state() == "open"
    # The id layer prints the id the close is recorded under, and the resume then reads the escalation as closed.
    words = [str(pinned.script.with_name("red_ids.py")), "--mint-one", *(" ".join(sidecar[name].split()) for name in ("kind", "source", "decision_needed"))]
    minted = pinned.launched(pinned.call(words)).done.stdout.strip()
    assert pinned.closed_in_decisions(sidecar) == minted and state() == "closed"
    path.unlink()
    assert state() is None
    after = pinned.started()
    assert (after.entry["failed_rounds"]["count"], after.entry["failed_round_stop"]) == (0, None)
