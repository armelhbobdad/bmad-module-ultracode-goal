---
created: "2026-11-27 22:11"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# uv python install linking a launcher into ~/.local/bin despite UV_PYTHON_INSTALL_DIR

On 2026-11-27, `UV_PYTHON_INSTALL_DIR=<a scratch folder> uv python install 3.15` (uv 0.12.15) put the interpreter under the scratch folder as asked and also created the symlink `~/.local/bin/python3.15`, pointing into that folder. uv's own output shows it: ` + cpython-3.15.0rc2-linux-x86_64-gnu (python3.15)`, where the name in parentheses is the launcher it linked. The variable moves the install directory only, not the directory of the executables. A session that must leave the user's home untouched has to remove that link afterwards, after checking with `readlink` that it points into its own folder; left alone, it becomes a dangling `python3.15` on `PATH` once the scratch folder is cleared. To run tests on the fetched interpreter, pass its full path as `UV_PYTHON` (`UV_PYTHON=<scratch folder>/cpython-3.15-linux-x86_64-gnu/bin/python3.15 uv run ...`), which needs no launcher.
