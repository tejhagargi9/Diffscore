# Releasing Diffscore to PyPI

Releases are published by GitHub Actions (`.github/workflows/publish.yml`) using
PyPI **Trusted Publishing**: no PyPI password or token is stored anywhere.

## One-time setup (about 10 minutes)

1. Create an account at <https://pypi.org/account/register/> and turn on two-factor auth.
2. On PyPI go to **Your account → Publishing → Add a new pending publisher** and enter:

   | Field | Value |
   | --- | --- |
   | PyPI project name | `diffscore` |
   | Owner | `tejhagargi9` |
   | Repository name | `Diffscore` |
   | Workflow name | `publish.yml` |
   | Environment name | `pypi` |

   "Pending" means the project is created on the first successful upload; this
   reserves nothing until then, so publish soon after.
3. On GitHub: **Settings → Environments → New environment → `pypi`**. Optionally
   add yourself as a required reviewer, so every release waits for your click.

## Each release

1. Bump the version in **both** `pyproject.toml` and `src/diffscore/__init__.py`
   (e.g. `0.1.0` → `0.1.1`), merge to `main`.
2. On GitHub: **Releases → Draft a new release**, tag `v0.1.1` (must match the
   version, the workflow checks), target `main`, write notes, **Publish release**.
3. Watch **Actions → publish**. It builds, installs the wheel into a clean
   environment, runs `diffscore init` + `validate` as a smoke test, then uploads.
4. Check it: `pip install --upgrade diffscore && diffscore version` on another machine.

A version can be uploaded only once. If something is wrong, fix it and release
the next patch version; you can "yank" a bad one on PyPI so new installs skip it.

## Before the first release, by hand

```bash
uv build
uvx twine check dist/*          # what PyPI's renderer will think of the README
```
