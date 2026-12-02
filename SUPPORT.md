# Support

Aegis Workbench is maintained on a best-effort basis by volunteers.

## First run and command help

Follow the [installation guide](README.md#install). From a clean source checkout, use Python 3.15.2 or a qualified later 3.15 patch; `python` below must select that interpreter. Run these commands from the repository root and keep writable data outside the checkout:

```sh
python --version
python -I -B workbench.py verify
python -I -B workbench.py --data-root ../aegis-support-data doctor
python -I -B workbench.py --help
python -I -B workbench.py serve --help
python -I -B workbench.py console --help
```

Check that `verify` reports `"ok": true` before continuing. If it reports `checkout_changes`, inspect local edits and untracked files; preserve unpublished work.

For a first run with fictional data, use the [calendar import and console example](README.md#usage). It needs no live account connection. Keep the printed loopback URL private and stop the server with Ctrl-C.

Request help for a module through the parent launcher:

```sh
python -I -B workbench.py --data-root ../aegis-support-data run archive -- --help
python -I -B workbench.py --data-root ../aegis-support-data run knowledge -- --help
python -I -B workbench.py --data-root ../aegis-support-data run motion -- --help
python -I -B workbench.py --data-root ../aegis-support-data run forge -- --help
```

See the [operating guide](docs/WORKBENCH_GUIDE.md), [terminal console actions](docs/R8_ACCEPTANCE.md#run-console-actions-from-the-terminal) and [Archive CLI guide](modules/aegisarchive/docs/CLI.md) for task-specific commands and capability limits.

## Where to ask

- **Usage questions and how-to**: open a GitHub Discussion if enabled, otherwise use the [Bug report template](.github/ISSUE_TEMPLATE/bug_report.md) with the title prefix `[QUESTION]`.
- **Bugs**: use the [Bug report template](.github/ISSUE_TEMPLATE/bug_report.md). Include your OS, Python version (`python --version`), affected module and a small redacted error excerpt. Include browser and version for console issues.
- **Improvement ideas**: use the [Improvement proposal template](.github/ISSUE_TEMPLATE/improvement_proposal.yml) and describe the affected workflow.
- **Security vulnerabilities**: do **not** open a public issue. Follow the [security policy](SECURITY.md).

Review diagnostic excerpts before sharing. Remove credentials, private URLs (including the console startup URL), identifiers, and captured source content. For Archive-specific failures, see the [Archive diagnostic workflow](modules/aegisarchive/docs/DIAGNOSTIC_WORKFLOW.md); its commands assume the Archive module directory.

## What to include

1. What you expected, what happened, and the smallest set of steps that reproduces it, preferably with synthetic inputs.
2. The exact command or button used, the checkout revision, and relevant help output from the commands above.
3. Whether the first-run example works. For capture issues, confirm that you are authorised to archive the target site; we do not help circumvent access controls or rate limits.

## Out of support scope

- Archiving sites you are not permitted to crawl.
- Disabling or weakening the politeness engine.
- Running outside the Python version range declared in [suite.json](suite.json).
- Third-party tools bundled by downstream distributions.

Response times are not guaranteed. Pull requests that follow [CONTRIBUTING.md](CONTRIBUTING.md) are the fastest route to a fix.
