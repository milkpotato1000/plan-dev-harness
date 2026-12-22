# 0.2.16 — 2026-12-22

승인 작업을 순차 처리하는 worker와 plan의 건별 질문·답변 적용을 추가했습니다. [사용 조건과 검증 범위](docs/releases/v0.2.16.md)

# 0.2.15 — 2026-12-03

역할 연결과 결과 수신함, clone 단위 공통 runtime, 개인 plan·dev 브랜치의 요청별 푸시를 추가했습니다. [변경 사항과 기존 설치 업데이트](docs/releases/v0.2.15.md)

# 0.2.11 — 2026-12-01

같은 루트에서 독립 plan/dev 세션에 진입하고 검토·완료된 변경을 선별해 main에 배포할 수 있습니다. [릴리스 노트](docs/releases/v0.2.11.md)

# 0.2.10 — 2026-12-01

프로젝트 설정에서 검토된 P의 plan → dev 전달을 선택하고, 기존 역할 쌍에서도 위임을 조회하거나 철회할 수 있습니다. [릴리스 노트](docs/releases/v0.2.10.md)

# 0.2.9 — 2026-12-01

Claude Code와 Codex에서 같은 공개 Git 카탈로그의 하네스를 설치하고 갱신할 수 있습니다. 새 프로젝트 또는 기존 폴더를 선택하면 개인 plan/dev 경로를 미리 보여줍니다. [설치 및 업데이트](docs/releases/v0.2.9.md)

# 0.2.8 — 2026-12-01

Claude Code 사용자가 공개 마켓플레이스에서 `plan-dev-harness@plan-dev-tools`를 설치하고 업데이트할 수 있습니다. 플러그인과 수동 설치는 같은 하네스 스킬을 제공합니다. [설치 안내](README.md#claude-code에-설치하기)

# 0.2.7 — 2026-11-30

개인별 plan/dev 브랜치와 worktree를 기존 clone에 선택적으로 구성할 수 있습니다. 참여 정보와 위임 참조는 clone 로컬에 저장됩니다. 터미널에서 설정을 마치면 각 역할의 경로와 실행 명령을 확인할 수 있습니다.

# Changelog

## 0.2.6 — 2026-11-30

This release includes independent plan/dev workers, project-local lifecycle registration and an optional Claude Agent SDK relay for committed handoffs. On macOS, Claude Code 2.1.332 with SDK 0.2.189 delivered work through an existing plan session to an existing dev session. The company installation guide pins v0.2.6. See [verification and limits](docs/releases/v0.2.6.md).

## 0.2.3 — 2026-11-24

Cumulative formal release since v0.1.0. The 0.2.0, 0.2.1 and 0.2.2 development
milestones below were not separate formal GitHub Releases. Date uses Asia/Seoul;
GitHub records its own actual publication timestamp.

### Result review (0.2.3)

- Route result review and necessary human questions through plan using a shared scoped request key.
- Preserve pending questions and verifiable human answers across roles, artifact versions and resumed sessions.
- Add the review packet/ledger template to standalone installs, upgrades and bootstrap output.
- Keep optional review, required human criteria and critical OPEN decisions distinct.

### Asynchronous handoff (0.2.2)

- Finish plan handoffs after actual SENT is committed/pushed; observe ACK on a later natural request.
- Preserve busy dev work and adopt reviewed exact handoffs at safe commit boundaries.
- Carry asynchronous rules through both host packages, prompts, bootstrap and upgrade output.
- Retain runtime/schema, pauses, decisions, permissions and single-writer boundaries.

### Fresh sessions and document delivery (0.2.1)

- Reconstruct assigned roles, adoption, progress and scoped stops from project files.
- Route material work through prepared P cards and exact dev adoption; keep product documentation on dev.
- Distinguish plan push, dev adoption/push and visibility on the default branch.
- Preserve existing project extensions and separate source, installed runtime and personal skill versions.

### Decisions and explicit stops (0.2.0)

- Add plan-owned decision impact classification and dependency-aware queue blocking.
- Preserve legacy OPEN/RESOLVED and PAUSED/ACTIVE records; unresolved scope fails closed.
- Add explicit pause/resume records, role-scoped stops, and plan/dev history guards.
- Add committed handoff events with deduplication and evidence-backed delivery states.
- Keep generic intake independent of workflow stops; expose additive queue JSON fields.
- Fix default queue owner selection to retain the actual configured worktree role.
- Upgrade an unmodified v0.1.0 installation while retaining custom post hooks and records.
- Document optional adapter boundaries without external service side effects.

### Distribution and verification

- Publish a fixed v0.2.3 tag, main payload and formal release with a company Claude Code installation guide.
- Document personal/project SKILL + CLI installation, preview/apply/KEEP and conflict preservation.
- Preserve P002 actual two-session evidence and its explicit historical-fixture reconstruction limits.
- No marketplace plugin, automatic message transport, company account access or existing-install auto-update is added.

## 0.1.0 — 2026-10-29

- Publish generic Git/Python harness with configurable plan/dev/release branches.
- Add Codex/Claude shared instructions and safe standalone skill installers.
- Bootstrap an absent nested workspace with initial adoption and local hooks.
- Include dev requirement capture, immutable request hashes and plan-owned triage.
- Preview installs/upgrades; refuse modified files, symlinks and competing hook systems.
- Preserve P-card failures and require evidence for completion.
- Accept ISO Z timestamps on Python3.9 without relying on newer datetime parsing.
- Retain optional legacy worktree migration and real Git integration tests.
