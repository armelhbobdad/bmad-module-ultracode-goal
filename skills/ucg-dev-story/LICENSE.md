# License

This skill is adapted from the `bmad-dev-story` workflow of BMAD Method 6.12.4
(<https://github.com/bmad-code-org/BMAD-METHOD>, `src/bmm-skills/v6-shims/bmad-dev-story`), which BMAD
deprecated in favour of `bmad-build` and removes at v7. UltraCode Goal ships this copy under its
own name so its runs keep the story-file contract without the deprecated shim installed.

The changes from upstream are limited to: the skill name and description, with the shim lifecycle
metadata removed; this attribution and the notice below; a fallback for loading config when
`_bmad/scripts/resolve_config.py` is absent; the customization resolver called without
`--project-root`, which BMAD Method 6.10's resolver does not accept, with a fallback for
`on_complete` when the call fails; every call to a BMAD resolver run with `uv run --no-project`,
so that in a Python project uv never sets up the project's own environment (a `.venv` and a
`uv.lock`) for a resolver with no script header (BMAD Method 6.10's have none); the removed
deprecation notice; references to the create-story workflow renamed to `ucg-create-story`, and the
steps that offered the nonexistent `validate-create-story` replaced by a check against the
`ucg-create-story` checklist; a decomposed-child input (the "Decomposed Child" section, the
description, a note in the checklist, and its routes in steps 1, 3, 4, 5 and 8 to 10), under which
the skill implements only the parent acceptance criteria a child row claims, takes a re-loop's
findings as an input, writes no story file, checks its definition of done against those criteria
and moves only the child's sprint-status row; a review-findings input (the "Review Findings" section
and its routes in steps 1, 3, 5, 8 and 9), under which a story with a file works through a re-loop's
findings and gaps too; an action in step 9 that lists the defects found in an earlier story's code;
a clause on four checklist items and a note under the
definition-of-done list on a declared gate still red; a declared-gates input (the "Declared Gates" section
and its action in step 9), under which the skill also runs, before it sets a story to review, the
quality gates a run names, and fixes a red one where it can; and em dashes replaced by other punctuation. The workflow steps are otherwise unchanged.

UltraCode Goal's own changes are under its license (the `LICENSE` file at the repository root).
The upstream work is distributed under the following license:

MIT License

Copyright (c) 2025 BMad Code, LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

BMad, BMad Method and BMad Core are trademarks of BMad Code, LLC. Their use here does not
grant any rights to use the trademarks for any other purpose.
