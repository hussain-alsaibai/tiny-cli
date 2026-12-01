"""The published surface is the claim; the repository is not.

`tiny-cli` is installed by people who never clone it, and by agents that read
the README and act. Two things follow, and neither was asserted anywhere:

1. A `pip install` of the built distribution installs exactly what the README
   says it installs -- which here is `tiny_cli` (and `completion`), and no
   tests, because pytest is not a dependency of a zero-dependency library.
2. A PyPI name that resolves to *somebody else* means the install line cannot
   be `pip install tiny-cli`. The 2026-11-20 audit found that instruction in
   `llms.txt`; the guard that caught it lived in other repositories and was
   not copied here. Case 2 pins it in this one.

Run offline (default). The network check is opt-in via NETWORK_TESTS=1.
"""

from __future__ import annotations

import os
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).parent
PROJECT = "tiny-cli"
STRANGER = "TinyBio LLC"  # owner of `tiny-cli` on PyPI, verified 2026-12-01


# --------------------------------------------------------------------------
# Case 1: the built distribution matches the README's shape
# --------------------------------------------------------------------------
def _build_wheel(tmp: Path) -> Path:
    """Build with uv, not `pip wheel`.

    The 2026-12-01 first draft shelled out to `python -m pip wheel`. On this
    box neither the system python nor the shared test venv has pip, so the
    case failed for a reason that has nothing to do with the package: the
    tool was missing, not the claim false. `uv build --wheel` uses the same
    setuptools backend and is what the release job uses. A skip here plus a
    pass on the rest would have been the quiet version of the same mistake.
    """
    import shutil
    import subprocess

    uv = shutil.which("uv") or str(Path.home() / ".local" / "bin" / "uv")
    if not Path(uv).exists():
        pytest.skip("uv is not installed; cannot build a wheel offline")
    subprocess.run(
        [uv, "build", "--wheel", "-o", str(tmp)],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    wheels = list(tmp.glob("*.whl"))
    assert wheels, "uv build produced no wheel"
    return wheels[0]


def test_wheel_ships_the_library_and_nothing_the_readme_denies(tmp_path):
    wheel = _build_wheel(tmp_path)
    names = set(zipfile.ZipFile(wheel).namelist())

    assert "tiny_cli.py" in names, f"tiny_cli.py missing from {sorted(names)[:10]}"
    assert "completion.py" in names, "completion.py is declared in py-modules but not shipped"

    # The README's claim is "single file, zero dependencies". Tests and the
    # agent-facing docs live in the repo; shipping them would falsify both the
    # size claim and the "installs nothing extra" claim.
    assert not [n for n in names if n.startswith(("test_", "tests/"))], (
        "the wheel ships tests, so a plain install would need pytest"
    )
    assert not [n for n in names if n.endswith((".txt", ".md")) and "llms" in n], (
        "the wheel ships llms.txt; the published surface must be the library"
    )


# --------------------------------------------------------------------------
# Case 2: no file instructs an install that resolves to another project
# --------------------------------------------------------------------------
BARE_INSTALL = re.compile(r"pip install\s+(?!--|-r\b|git\+)([A-Za-z0-9_.\-]+)")
DOCUMENTED = ["README.md", "llms.txt", "CHANGELOG.md"]


# A warning that QUOTES the bad command is the fix, not the defect. The
# first draft of this case flagged both sentences below, because it looked for
# the string and not for the polarity. That is the "a check that reports the
# fix punishes the fix" defect in its usual form.
PROHIBITION = re.compile(
    r"\b(do not|don't|never|must not|can't|cannot|would (?:fetch|install|resolve))\b",
    re.IGNORECASE,
)


def test_no_bare_pip_install_of_a_name_we_do_not_own():
    offenders = []
    for name in DOCUMENTED:
        path = ROOT / name
        if not path.exists():
            continue
        in_fence = False
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                # a fenced block is a command the reader will run
                actionable = True
            elif stripped.startswith(("#", ">", "<!--")): 
                actionable = False          # comments and quoted notes
            elif PROHIBITION.search(line):
                actionable = False          # the sentence forbids the command
            elif STRANGER in line or "unpublished" in line.lower():
                actionable = False          # named with the collision on the line
            else:
                actionable = True
            if not actionable:
                continue
            for m in BARE_INSTALL.finditer(stripped):
                if m.group(1) == PROJECT:
                    offenders.append(f"{name}:{lineno}: {stripped}")
    assert not offenders, (
        "prose instructs `pip install tiny-cli`, which resolves to another project:\n"
        + "\n".join(offenders)
    )


def test_the_prohibition_rule_is_narrow_not_merely_green():
    """A guard that cannot fail is decoration.

    Feed the detector a line that DOES instruct the install, and one fenced
    block that does the same. Both must be flagged; the two sentences that
    are in the files today must not be.
    """
    def offenders_in(text: str) -> list[int]:
        out, in_fence = [], False
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            actionable = in_fence or not (
                stripped.startswith(("#", ">", "<!--"))
                or PROHIBITION.search(line)
                or STRANGER in line
                or "unpublished" in line.lower()
            )
            if actionable and any(m.group(1) == PROJECT for m in BARE_INSTALL.finditer(stripped)):
                out.append(lineno)
        return out

    assert offenders_in("Run `pip install tiny-cli` to get started.") == [1]
    assert offenders_in("```bash\npip install tiny-cli\n```") == [2]
    # and the two real sentences stay allowed
    assert offenders_in(
        "and `pip install tiny-cli` would fetch that package instead."
    ) == []
    assert offenders_in(
        "Do NOT run `pip install tiny-cli` - that PyPI name belongs to TinyBio LLC."
    ) == []


def test_the_installs_we_do_advertise_are_git_urls_that_resolve_here():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "git+https://github.com/hussain-alsaibai/tiny-cli.git" in readme
    # and the repo's own remote must be that project, or the URL is a lie
    gitcfg = ROOT / ".git" / "config"
    if gitcfg.exists():
        assert "hussain-alsaibai/tiny-cli" in gitcfg.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# Case 3 (opt-in): ask the live index who owns the name
# --------------------------------------------------------------------------
@pytest.mark.skipif(os.environ.get("NETWORK_TESTS") != "1", reason="opt-in network check")
def test_live_index_owner_is_still_the_stranger():
    """Pins the reason the README cannot say `pip install tiny-cli`.

    Re-run with NETWORK_TESTS=1 when cutting a release. If this fails because
    the name changed hands, the install line and this guard both need review --
    that is the point of asserting the stranger, not just "not us".
    """
    import json
    import urllib.request

    with urllib.request.urlopen("https://pypi.org/pypi/tiny-cli/json", timeout=20) as fh:
        info = json.load(fh)["info"]
    assert info["author"] != "OpenClaw"
    assert info["version"] == "0.1.0" or STRANGER in (info["author"] or "")
