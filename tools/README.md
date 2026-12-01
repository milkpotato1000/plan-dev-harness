# Claude marketplace packaging

The repository's VERSION file is the release version. After changing it or the manual skill payload, run `python3 -B tools/package_marketplace.py --write`, review the generated changes under `plugins/plan-dev-harness`, and commit them. Remove obsolete generated files after reviewing the reported names. The marketplace entry has a stable identifier and inherits the plugin version from the generated plugin manifest.

Run `python3 -B tools/package_marketplace.py` to verify the package, then `python3 -m unittest discover -s tests -p test_marketplace.py -v`. The installation test uses the Claude CLI, an isolated configuration directory and a local Git remote. Release the tested commit through the project's normal reviewed main, tag and release process.

Codex reads the Git catalog at `.agents/plugins/marketplace.json`. The package generator writes the Codex and Claude plugin manifests and verifies their shared skill payload. Run the Codex and Claude marketplace tests after changing either manifest.
