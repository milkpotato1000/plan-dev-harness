# Public v0.2.8 verification

Main and annotated v0.2.8 resolve to 2aaa48289aba6baeddb74b7013d9595d9578c98b. [Formal GitHub Release](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.8).

119 regression tests passed. Candidate preview, apply, repeat and conflict preservation passed. With empty client configuration and GitHub credentials disabled, Claude Code 2.1.333 installed the public marketplace, discovered the namespaced skill and ran its bootstrap preview. All 59 cached files matched the public tag. A public update reported latest version 0.2.8. P017 separately exercised an actual two-version upgrade in an isolated Git marketplace.

Install with `claude plugin marketplace add milkpotato1000/plan-dev-harness` and `claude plugin install plan-dev-harness@plan-dev-tools`. Invoke `/plan-dev-harness:plan-dev-harness`. Update with `claude plugin marketplace update plan-dev-tools` followed by `claude plugin update plan-dev-harness@plan-dev-tools`. Organization policies may control external marketplace access.
