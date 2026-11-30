# CI scanner dependency locks

Follow-up to issue #117 on base `d3f42fcc4bed264e72b340294e0cb6bbd3986726`.
The owner authorized continued issue repair, passing Actions and reviewed PR integration on
1 December 2026 (Australia/Brisbane). This includes publication of this bounded candidate
(G1); qualification and protected merge are still required.

## Cause and correction

The root and preserved Archive security workflows pinned Bandit 1.9.4 and Zizmor 1.30.0
without pinning artifact digests or Bandit's transitive dependencies. Both now install
from wheel-only hash locks into fresh virtual environments. Pip dependency resolution
remains enabled: an unlisted or changed transitive dependency fails hash checking.
`pip check` verifies the installed closure. The locks target the workflows' existing
CPython 3.15.2 / Linux x86_64 platform; they do not claim arbitrary-platform support.

Bandit's Linux closure is Bandit 1.9.4, PyYAML 6.0.4, stevedore 5.10.0, rich 15.0.0,
markdown-it-py 4.3.0, Pygments 2.21.0 and mdurl 0.1.2. Windows-only colorama and
unrequested extras do not apply to these Linux jobs. Zizmor declares no Python
dependencies. Primary release metadata for each package supplies the selected
filename, size and SHA-256 below. The hosted install must verify the actual wheel bytes.

- [bandit 1.9.4](https://pypi.org/pypi/bandit/1.9.4/json): `bandit-1.9.4-py3-none-any.whl`, 134741 bytes, SHA-256 `f89ffa663767f5a0585ea075f01020207e966a9c0f2b9ef56a57c7963a3f6f8e`.
- [PyYAML 6.0.4](https://pypi.org/pypi/pyyaml/6.0.4/json): `pyyaml-6.0.4-cp315-cp315-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl`, 833052 bytes, SHA-256 `c57e40928738c4a202852759f9e1ee2c7063429a9469ee1ac15651bbf7d69963`.
- [stevedore 5.10.0](https://pypi.org/pypi/stevedore/5.10.0/json): `stevedore-5.10.0-py3-none-any.whl`, 56789 bytes, SHA-256 `47c48dc09e75933106c1bba0a7690eef3b5acecdb807df6d47cc40b2532fa927`.
- [rich 15.0.0](https://pypi.org/pypi/rich/15.0.0/json): `rich-15.0.0-py3-none-any.whl`, 310654 bytes, SHA-256 `33bd4ef74232fb73fe9279a257718407f169c09b78a87ad3d296f548e27de0bb`.
- [markdown-it-py 4.3.0](https://pypi.org/pypi/markdown-it-py/4.3.0/json): `markdown_it_py-4.3.0-py3-none-any.whl`, 96951 bytes, SHA-256 `7aa1511a46c39138de78d9eba92ce47e63124d8003fc98b3a351909e04239efa`.
- [Pygments 2.21.0](https://pypi.org/pypi/pygments/2.21.0/json): `pygments-2.21.0-py3-none-any.whl`, 1250147 bytes, SHA-256 `2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9`.
- [mdurl 0.1.2](https://pypi.org/pypi/mdurl/0.1.2/json): `mdurl-0.1.2-py3-none-any.whl`, 9979 bytes, SHA-256 `84008a41e51615a49fc9966191ff91509e3c40b939176e643fd50a5c2196b8f8`.
- [zizmor 1.30.0](https://pypi.org/pypi/zizmor/1.30.0/json): `zizmor-1.30.0-py3-none-manylinux_2_28_x86_64.whl`, 9441765 bytes, SHA-256 `9c08a7c34b33ed6f9a3a3d28fcf8c64e3e078c53c51bc9ce05c32ec3ba7feae9`.

## Acceptance and remaining gates

The shared standard-library control harness runs the installed tools on temporary
synthetic files. Bandit must detect only B307 (exit 1) in the positive case and report
no analysis errors or findings (exit 0) in the negative case. Zizmor must detect only
template-injection (exit 14) and produce no negative findings (exit 0), with offline
audits and configuration loading disabled for those controls. Its upstream
[v1.30.0 exit-code contract](https://github.com/zizmorcore/zizmor/blob/v1.30.0/docs/usage.md#exit-codes)
distinguishes finding status from parse/tool failures; SARIF mode is not used as a
finding exit gate.

Existing actual-source scan commands, thresholds, baselines, source coverage,
job names, permissions, offline policy and CodeQL/online Zizmor SARIF are unchanged.
No vulnerability or alert is dismissed. Local syntax/metadata checks do not qualify
installed native wheels. Require exact-head Python 3.15.2 hosted installs, both controls
and actual source scans, all applicable checks, independent review and receiving-main
rescan before marking issue #117's hash-install items complete.

The ClusterFuzzLite image-digest work is separate. No unverified digest is adopted here.
Rollback is a reviewed revert of this commit, not a reduction in hash enforcement.
