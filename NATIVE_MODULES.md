# The modules your own tests need, and `tiny-cli` does not

`tiny-cli` is a single file with zero third-party dependencies. That is the
product. It is also the reason a normal `pip install` of this project is not
the right way to get the CLI builder — published in isolation, `tiny-cli`
installs `tiny_cli.py` and *nothing else*, because there is nothing else.

This note is for anyone (or any agent) who tried:

```bash
python -m pytest test_tiny_cli.py
# ModuleNotFoundError: No module named 'pytest'
```

## What is in the package vs. what is in the repo

| Thing | Ships when published | Needed to use the library | Needed to run the repo's tests |
| --- | --- | --- | --- |
| `tiny_cli.py` | yes | yes | yes |
| `tests` / `test_*.py` | no | no | yes |
| `pytest` | no | no | **yes** |
| `llms.txt`, `reports/` | no | no | no |

A published wheel carrying only `tiny_cli.py` is not a broken package — it is
the smallest possible package that does what it says. The tests live in the
repository because they are part of the repository's claim, not part of the
library's runtime.

## The two honest installs

Use the library inside your project:

```bash
pip install git+https://github.com/hussain-alsaibai/tiny-cli.git
```

Run this repository's own test suite (which needs the repo, not the wheel):

```bash
git clone https://github.com/hussain-alsaibai/tiny-cli.git
cd tiny-cli
python -m venv .venv && . .venv/bin/activate
pip install pytest
python -m pytest -q
```

There is no `pip install tiny-cli[test]` and there will not be a `[test]`
extra here, because an extra is metadata on the published distribution and the
published distribution is deliberately the single file.

## Why `tests` is not shipped

Shipping tests inside a wheel exists so that downstream packagers can run them
against their own interpreter. It also doubles the install, adds a `pytest`
dependency for everyone, and — the part that matters here — makes the install
size claim on the README false. The rule we follow: **a package ships exactly
what its README describes, and its README describes exactly what it ships.**

If you need the suite, you want the repository. The clone is one command.

## The name is not ours on PyPI

`tiny-cli` on PyPI is an unrelated CLI (0.1.0). The install line above uses the
GitHub URL for that reason, and `install_claim.py` in the repository fails the
build if a README or `llms.txt` ever suggests otherwise.
