# Codex marketplace installation and upgrade

Source `2bbf4ead5e868d7d0d78075e75637558890e69f4` supplies the Codex catalog and plugin manifest on dev. The released main and v0.2.8 still provide the Python skill installer and Claude marketplace.

- C1 passed on macOS with Codex CLI 0.160.1. A fresh Codex configuration installed the Git catalog and plugin. The official app-server skills/list operation returned the namespaced skill at the actual installed cache path. The cached bootstrap ran its read-only target inspection. The same checks passed using public HTTPS origin/dev without GitHub credentials. See [public check](public.json).
- C2 passed with distinct versions 0.0.1 and 0.2.9 in an isolated Git catalog. After marketplace upgrade, the catalog version, enabled plugin version, discovered skill path and cached bytes all matched the newer source, before running any second plugin add. The fixture compared the manual skill, project files, explicit pause and dev HEAD before and after. See [integration test](../../../tests/test_codex_marketplace.py).
- C3 passed for CLI instructions and Claude regression. Two Claude marketplace tests passed with Claude Code 2.1.333. The Claude catalog, Claude plugin manifest and 62 skill files remained byte-identical to P019. P019's 121-test regression preceded the new Codex packaging. P020 ran the new Codex integration test and both Claude packaging tests. Desktop graphical installation was not exercised. [Install, invoke and update](../../../README.md#codex-마켓플레이스-개발판).

Development publication uses the existing dev branch. No P020 public release or main promotion was performed.
