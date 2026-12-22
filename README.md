# plan-dev-harness

**Codex와 Claude Code에서 함께 사용하는 설치형 기획·개발 하네스.**
Git worktree로 plan/dev를 분리하고, 준비된 P카드와 정확한 계획 커밋을 기준으로 개발합니다.
새 요구 접수부터 검증 증거·완료 처리까지 파일로 남겨 도구를 바꿔도 같은 작업을 이어갈 수 있습니다.

Python 표준 라이브러리 + Git만 사용합니다. 계정 토큰, API 키, MCP 서버, 유료 모델 호출이 설치에 필요하지 않습니다.
정식 배포는 **0.2.16 / MIT**, 배포일은 **2026-12-22 (Asia/Seoul)**.
[정식 릴리스 v0.2.16](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.16)과
[회사 Claude Code 설치 안내](docs/claude-code-install.md)를 제공합니다. Python **3.9 이상**, Git **2.31 이상**, POSIX shell 환경을 대상으로 합니다.
macOS에서 실제 검증했습니다. Linux/WSL 사용 절차는 같지만 이 릴리스에서 직접 검증하지 않았고,
네이티브 Windows 지원은 확인하지 않았습니다. 모델이 모든 규칙을 준수한다고 보장하는 도구는 아닙니다.

승인 작업을 연속 처리하려면 전용 dev worktree에서 worker를 먼저 시작하세요. plan은 사용자 판단을 한 번에 한 가지씩 확인합니다. [worker 시작 조건과 호스트별 검증 범위](docs/releases/v0.2.16.md)

## Claude Code에 설치하기

터미널에서 공개 마켓플레이스를 등록하고 플러그인을 설치하세요. GitHub 계정 없이 사용할 수 있습니다. 이 절차는 Claude Code 2.1.333, Python 3.9 이상, Git 2.31 이상을 기준으로 검증했습니다.

```sh
claude plugin marketplace add milkpotato1000/plan-dev-harness
claude plugin install plan-dev-harness@plan-dev-tools
```

프로젝트에서 새 Claude Code 세션을 열어 다음과 같이 요청하세요.

```text
/plan-dev-harness:plan-dev-harness
이 프로젝트의 plan/dev 설정을 미리 보여줘.
```

업데이트할 때는 다음 두 명령을 실행하고 새 세션을 여세요.

```sh
claude plugin marketplace update plan-dev-tools
claude plugin update plan-dev-harness@plan-dev-tools
```

자동 업데이트를 원하면 Claude Code의 `/plugin` → **Marketplaces** → **plan-dev-tools**에서 auto-update를 켜세요. 외부 카탈로그의 기본값은 꺼짐입니다. [수동 스킬에서 전환하거나 프로젝트 runtime을 업그레이드하는 방법](docs/claude-code-install.md)

## 공동 저장소에서 개인 plan/dev 사용하기

동료는 clone 후 평소처럼 feature 브랜치에서 작업하고 팀 통합 브랜치로 PR을 엽니다.
개인 하네스를 원하는 사람은 0.2.16이 설치된 clone에서 다음 명령으로 이름을 입력하고 경로와 브랜치를 확인합니다.

```sh
python3 -B scripts/personal_workspace.py --repo "$PWD"
python3 -B scripts/personal_workspace.py --repo "$PWD" --personal-name mina --apply
```

적용 직후에는 실제 경로에서 Claude 또는 Codex를 시작할 명령을 표시합니다. 확인 불가로 표시되면 해당 경로의 기존 터미널부터 확인하세요.

기본 위치는 checkout 옆의 `personal/mina/plan`과 `personal/mina/dev`입니다. [사용자 지정 브랜치와 기존 설치 연결 안내](assets/docs/process/personal-workspace.md)

```mermaid
flowchart LR
    R[사용자 요구] --> P[plan: P카드와 준비 검토]
    P --> A[dev: 계획 커밋 통합·정확한 채택]
    A --> D[구현·검증·실패 보존]
    D --> E[커밋된 증거와 완료]
    D --> N[새 요구 접수]
    N --> P
```

## 0.2.3: 결과 검토와 필요한 질문은 plan에서

Dev는 구현·검증을 자율 진행하고 완료마다 확인/다음 진행 질문을 하지 않습니다. 검토할 결과나
필요한 결정은 공통 request key, 정확한 artifact commit/version/hash와 확인 범위를 담은 패킷으로
plan에 인계합니다. Plan은 파일·뷰를 실제 도구로 먼저 검토하고, 기존 답변을 재사용하며 실제
사용자 판단만 한 번 묻습니다. 결정은 plan 커밋과 dev의 정확한 채택을 거쳐 반영합니다.

같은 범위의 대기/답변은 새 전송이나 재접속으로 다시 질문하지 않습니다. UI 확인은 내용 승인이
아니며 실질 변경에는 재검토가 필요합니다. 선택적 검토는 독립 승인 작업을 막지 않고 필수 사람
확인과 critical OPEN·중지는 별도로 유지합니다. 사용자가 dev에서 코드를 보거나 직접 묻는 것은
가능합니다. [검토 프로토콜](references/user-review.md)과 [기록 양식](assets/docs/process/user-review-template.md)을 따르세요.

이 패치는 문서 프로토콜과 생성 진입점입니다. Transport 중복 억제가 의미적 질문 중복까지
자동 해결하거나 모든 host UI를 막는다고 주장하지 않습니다. Dev→plan 전달은 실제 프로젝트의
인간 위임이 필요하고 설치 자체는 권한을 만들지 않습니다. 플랫폼 필수 승인/권한 차단을 우회하지 않습니다.
P006의 SENT 후 응답 종료와 busy 역할의 안전한 경계는 그대로 적용됩니다.

## 0.2.2: 비동기 인계와 병렬 기획

Plan은 검토한 정확 커밋을 승인된 dev에 전달하고 실제 SENT를 기록·커밋·push한 뒤 응답을 끝냅니다.
ACK·채택·구현 완료를 기다리지 않으므로 사용자는 plan에서 다음 기획을 계속할 수 있습니다.
ACK는 이후 자연스러운 기획/상태 조회에서 실제 수신을 관찰했을 때만 기록합니다.
Dev는 현재 P와 실패·작업을 보존하고 안전한 완료/checkpoint·commit 경계에서 새 정확 계획을
채택한 뒤 준비·우선순위·의존성·중지/결정 조건으로 다음 P를 선택합니다. 각 P의 검토·채택 순서는 유지됩니다.

이 패치는 지침·배포 진입점을 갱신하며 자동 전송기·daemon·감시를 추가하지 않습니다.
실제 병렬 진행은 독립 세션에서 수행합니다. 연결이 없으면 인계 대기이며 plan이 구현을 대신하지 않습니다. 순차 모드는 사용자가 별도 명시 선택해야 합니다.
중지·OPEN 결정은 인계나 버전 갱신으로 풀리지 않습니다. [비동기 운영 규칙](assets/instructions/agent-workflow.md#asynchronous-handoff-and-parallel-planning)을 따르세요.
소스/개인 설치 스킬과 기존 프로젝트의 managed 설치 버전은 별개입니다. 기존 프로젝트는 검토된
지침 통합 또는 같은 옵션의 preview/upgrade가 필요하며 패키지 갱신만으로 자동 업그레이드되지 않습니다.

## 0.2.1: 새 세션과 문서 반영

새 세션은 프로젝트 파일에서 역할·채택·진척·중지를 복원합니다. 역할이 지정되지 않은
실질 변경도 적합한 P카드 준비 → dev의 정확한 채택 → 구현 순서로 진행합니다.
plan 채팅은 기획·검토·인계를 담당하고, README·사용 안내·릴리스 노트는 dev가 작성합니다.
명시적인 기획 초안은 plan에서 끝낼 수 있고, 단순 질문에는 새 P카드가 필요 없습니다.

문서 작업은 파일·저장소·목표 브랜치를 기록합니다. plan에 푸시한 상태, dev가 채택한 상태,
dev에 푸시한 상태, GitHub 기본 브랜치에 보이는 상태를 각각 보고합니다. 기본 브랜치
반영은 별도 main 승격 권한이 필요합니다. [새 세션 규칙](assets/instructions/agent-workflow.md#fresh-sessions-and-document-delivery)을 참고하세요.

이 패치는 지침과 배포 진입점을 보강합니다. plan 검사기는 임의 구현을 금지하는 파일
허용 목록이 아니므로 잘못된 plan 커밋이 검사에 통과할 수 있습니다. 정책 검토와 CLI
시험은 실제 새 모델 세션의 준수를 보장하지 않습니다. 기존 프로젝트와 개인 스킬도
자동 갱신되지 않습니다. [업그레이드 절차](references/usage.md)를 따라 preview, 사용자
확장 보존, 정확한 채택을 수행하고, Git 밖의 outer AGENTS.md도 검토해 반영하세요.
개인 스킬은 실제 로드 경로를 확인해 백업 후 검증한 새 사본으로 전환합니다.
같은 세션이 이미 읽은 지침까지 자동 교체됐다고 가정하지 말고 새 세션에서 재확인하세요.
위 0.2.1·0.2.2 변경은 v0.2.3에 함께 배포됐습니다. 중간 버전별 GitHub Release를 발행했다는 뜻은 아닙니다.

## 회사 Claude Code에 v0.2.16 설치

수동 설치에서는 같은 SKILL.md와 Python CLI를 고정 태그에서 복사합니다.
공개 소스를 고정 태그로 내려받아 개인 스킬 위치에 설치합니다. 아래 clone 목적지는 없어야 합니다.

```sh
mkdir -p "$HOME/tools"
git clone --branch v0.2.16 --single-branch \
  https://github.com/milkpotato1000/plan-dev-harness.git \
  "$HOME/tools/plan-dev-harness-v0.2.16"
cd "$HOME/tools/plan-dev-harness-v0.2.16"
python3 scripts/install_skill.py --agent claude
# 미리보기의 목적지를 확인한 뒤 적용
python3 scripts/install_skill.py --agent claude --apply
cat "$HOME/.claude/skills/plan-dev-harness/VERSION"
```

`0.2.16`을 확인한 뒤 새 Claude Code 세션에서 `/plan-dev-harness`를 사용합니다.
기존 설치와 같으면 `KEEP`, 다르면 기존 파일을 보존하고 거절합니다. `install_skill.py`에는
`--upgrade`가 없습니다. [프로젝트 범위 설치·충돌 처리·확인 방법](docs/claude-code-install.md)을 따르세요.
공개 소스 다운로드와 이 설치에는 별도 GitHub 토큰이나 MCP 연결이 필요하지 않습니다.
Claude Code 계정·회사 네트워크 및 조직의 스킬 허용 정책은 별개이며 실제 회사 로그인은 검증하지 않았습니다.

## 빠른 시작: 새 프로젝트

```sh
git clone --branch v0.2.16 --single-branch https://github.com/milkpotato1000/plan-dev-harness.git plan-dev-harness-v0.2.16
cd plan-dev-harness-v0.2.16
mkdir -p "$HOME/projects"
python3 scripts/bootstrap_workspace.py --parent "$HOME/projects" --name demo
# 출력 경로를 확인한 뒤 적용 (parent는 먼저 존재해야 합니다)
python3 scripts/bootstrap_workspace.py --parent "$HOME/projects" --name demo --apply
```

설정된 Git 이름/이메일을 사용합니다. 없으면 명령이 중단되며
`--author-name 'Your Name' --author-email 'you@example.com'`으로 새 저장소에만 지정할 수 있습니다.
기존 global identity나 hook 설정은 바꾸지 않습니다. 기존 목적지 또는 상위 Git 저장소 안에는 생성하지 않습니다.

```text
demo/                       # 두 도구에서 여는 단일 workspace, Git 저장소 아님
  AGENTS.md                 # 공통 역할/경로 안내
  CLAUDE.md                 # @AGENTS.md
  demo_main/                # 초기 인프라 기준선; 실제 Git 디렉터리
  demo_plan/                # 기획/계약/P카드, linked worktree
  demo_dev/                 # 채택한 구현/검증, linked worktree
```

생성기는 인프라 초기 커밋 → plan/dev worktree → dev의 정확한 계획 채택 → 로컬 Git 훅 활성화까지 수행합니다.
제품 큐는 비워 두며 원격 저장소·push·채팅·제품 구현을 자동 생성하지 않습니다.
처음부터 존재하는 폴더는 덮어쓰지 않습니다. 실패 시 부분 생성물도 삭제하지 않고 남깁니다.

## Codex / Claude Code 스킬 설치 (선택)

저장소 하네스는 스킬 없이도 동작합니다. 에이전트에게 재사용 가능한 설치 절차를 제공하려면:

```sh
# 미리보기; 적용할 때 같은 명령에 --apply 추가
python3 scripts/install_skill.py --agent codex
python3 scripts/install_skill.py --agent claude
```

| 도구 | 개인 스킬 위치 | 프로젝트 규칙 |
| --- | --- | --- |
| Codex | `~/.agents/skills/plan-dev-harness/` | `AGENTS.md` |
| Claude Code | `~/.claude/skills/plan-dev-harness/` | `CLAUDE.md`에서 `@AGENTS.md` |

프로젝트 한정 설치는 `--skills-dir "/absolute/project/.agents/skills"` 또는
`--skills-dir "/absolute/project/.claude/skills"`로 지정합니다. 스크립트·템플릿까지 독립 복사하므로
원본 배포 저장소를 옮겨도 설치된 스킬은 실행할 수 있습니다. 기존의 다른 버전/수정된 스킬은 보존하고 중단합니다.
Codex에서는 [공개 마켓플레이스](#codex-마켓플레이스) 또는 위 Python 스킬 설치를 사용할 수 있습니다.

Codex에서는 `$plan-dev-harness`, Claude Code에서는 `/plan-dev-harness`로 요청할 수 있습니다.
새 세션에서 스킬/프로젝트 규칙을 읽었는지 확인하세요. 도구별 권한·sandbox·조직 정책은 별도로 적용됩니다.

## 기존 프로젝트에 설치

활성 writer와 기존 hook을 확인한 뒤 **plan worktree**에서 설치합니다.
기존 instruction 파일이 다르면 먼저 읽고 병합합니다. 설치기는 자동 덮어쓰기하지 않습니다.

```sh
python3 scripts/install_harness.py --repo /absolute/project_plan \
  --plan-branch plan --dev-branch dev --release-branch main \
  --protect docs/planning --protect docs/architecture --agent both
# 검토 후 같은 명령에 --apply 추가
```

`--agent both`는 공통 AGENTS.md·CLAUDE.md·workflow를 설치합니다. 이미 관리 중인 지침이 있다면
`--agent none`으로 코어를 설치하고 [공통 규칙](assets/instructions/agent-workflow.md)을 수동 병합하세요.
기존 Git hooksPath나 hook과 충돌하면 기존 시스템을 보존하고 통합 여부를 먼저 결정합니다.
보호할 실제 계약 경로만 `--protect`로 지정하세요. `.harness` 전체를 보호하면 dev의 채택 파일까지
막으므로 거부합니다. 설치 명령은 파일만 쓰며 커밋·Git 설정·worktree·채택·승격을 하지 않습니다.

[설치 후 통합/채택/활성화](references/usage.md)를 수행해야 dev 보호가 활성화됩니다.
모든 참여 worktree에 스크립트가 있어야 하고, 별도 clone에는 hook 설치를 다시 해야 합니다.

## 일상 사용

- plan: “다음 작업 기획해줘.” — 계약·검증·완료 조건을 준비해 P카드를 등록합니다.
- dev: “다음 큐 진행해줘.” — 준비되고 선행이 충족된 채택 범위만 개발합니다.
- dev 새 기능 요청: 접수 기록 → plan 검토 → P카드 준비 → 정확한 채택 후 구현합니다.
- 완료: 실패 기록을 보존하면서 각 체크의 최신 PASS와 커밋된 증거를 남깁니다.
- main 승격·push·외부 메시지는 프로젝트별 사용자 권한을 따릅니다.

```sh
# 해당 worktree에서
python3 scripts/work_queue.py --owner all
python3 scripts/contract_guard.py check
python3 scripts/plan_intake.py list
```

plan은 dev의 커밋된 진척을 조회합니다. 조회는 fetch/merge/실행하지 않습니다.
원격 동기화는 사용자의 프로젝트 권한 안에서 별도로 수행하세요.
Codex plan ↔ Claude Code dev 또는 반대 조합도 같은 Git 계약을 사용합니다.
한 worktree에는 한 writer만 사용하고 채팅 간 자동 메시지 전송은 가정하지 않습니다.

## 결정 대기 · 사용자 중지 · 인계

| 상황 | 처리 |
| --- | --- |
| 다음에 만들 새 기능 | intake로 접수. 관계없는 기존 승인 작업은 계속 |
| 현재 작업에 필요한 판단 미정 | 결정 요청. plan이 영향 범위를 정하고 관련 작업/의존 작업 차단 |
| 영향 범위를 아직 모름 | 안전한 범위가 확인될 때까지 dev 전체 선택 중지 |
| 사용자가 중지 요청 | 기본 양쪽 역할 중지. 명시적으로 현재 역할만 멈출 수도 있음 |
| 결정이 해결됨 | 결정 plan을 채택한 뒤 해결 기록. 사용자 중지는 별도로 유지 |
| 다른 세션에 인계 | 커밋 문서를 연결하고 전달 대기/전달 확인/수신 확인을 구분 |

```sh
# 현재 plan/dev worktree에서 실제 사용자 요청을 근거로 기록
python3 scripts/workflow_control.py pause --request '사용자 중지 요청 참조'
python3 scripts/workflow_control.py resume --request '사용자 명시적 재개 요청 참조'
python3 scripts/work_queue.py --owner all --json
```

[결정 요청·분류·해결·인계 명령](assets/docs/process/workflow-controls.md)을 확인하세요.
기존 Markdown OPEN/RESOLVED와 PAUSED/ACTIVE 기록도 읽습니다. 범위 없는 과거 기록은 전체 차단으로
해석합니다. 잘못된 기록/축약 SHA를 무시하거나 자동 수정하지 않습니다. 일반 intake와 함께 사용합니다.
큐는 상대의 커밋된 기록을 읽으며 자동 fetch/메시지 전송/프로세스 강제 중단은 하지 않습니다.

Asana·서비스별 버전 승인·호스트 메시징은 [선택 확장 계약](assets/docs/process/optional-adapters.md)으로
분리합니다. 이 릴리스에 외부 서비스 연결기나 자동 플러그인 로더가 구현됐다는 뜻은 아닙니다.

## 업그레이드와 복구

1. 새 배포 버전의 변경 이력과 diff를 확인합니다.
2. plan에서 기존과 동일 옵션 + `--upgrade`로 미리봅니다.
3. `.harness/installation.json`의 이전 hash와 일치하는 관리 파일만 `--apply`로 교체합니다.
4. 검토·커밋 후 dev 통합·정확한 재채택·회귀를 수행합니다.

v0.1.0 manifest가 있는 설치는 동일 옵션으로 v0.2.0 업그레이드를 미리볼 수 있습니다.
추가 스크립트/문서는 설치하지만 기존 checkpoint·요청·인계 기록과 사용자 추가 post 훅은 보존합니다.
새 plan 소유 경로(`docs/planning/decision-scopes`, plan checkpoint/인계)가 보호 목록에 추가됩니다.
업그레이드 뒤 기존 기록이 새 검사에 실패하면 실제 근거를 검토해 수정하며 우회용 삭제는 하지 않습니다.
사용자 수정 파일, 다른 옵션/브랜치 구성, manifest 없는 옛 설치는 자동 업그레이드하지 않습니다.
이 경우 템플릿과 기존 파일을 비교해 수동 병합합니다. 기존 P카드·로그·요청·채택 기록은 설치 대상이 아닙니다.
스킬 업그레이드는 기존 스킬을 별도 위치에 보존하고 새 버전을 검토해 설치합니다. 무차별 삭제/강제 덮어쓰기는 없습니다.
이전 커밋으로 돌아갈 때도 현재 작업을 버리지 말고 plan에서 필요한 변경을 검토해 revert한 뒤 dev에 전달합니다.

## 검증과 한계

```sh
python3 -m unittest discover -s tests -v
```

실제 임시 Git 저장소에서 보호된 계약 수정 거부, P카드 완료 증거, 정확한 SHA 채택,
변경 요청 불변성, 원격 dev 진척 조회, 설치/업그레이드 충돌, 두 에이전트 스킬 배치,
새 workspace 및 기존 workspace 이동을 검사합니다. [v0.2.0 검증 기록](docs/verification-v0.2.0.md) · [v0.1.0 기록](docs/verification.md)과
[호환성](docs/compatibility.md)을 확인하세요. 자동 에이전트가 실제 제품 기능을 구현하는 모델 E2E 테스트와는 다릅니다.

Git 훅은 우회 가능한 로컬 검사입니다. 대화의 의미나 모든 코드 diff를 자동 분류하지 않으며,
보안 경계·원격 브랜치 보호·완전한 작업 범위 증명을 대신하지 않습니다. CI/PR 강제는 선택 사항입니다.

- [워크플로 명령](references/usage.md)
- [P카드/큐](assets/docs/process/work-queue.md)
- [새 요구 접수](assets/docs/process/plan-intake.md)
- [레거시 폴더 이동](references/workspace-layout.md)
- [변경 이력](CHANGELOG.md)

## 승인된 직접 인계와 설치본 전환

[직접 인계 절차](references/direct-handoff.md)는 인간의 현재 지시/범위가 일치하는 기존 위임과
실제 호스트 도구가 있으면 수신자를 확인하고 커밋된 계획을 직접 전달하도록 안내합니다.
초기 채팅 생성이나 다른 에이전트의 메시지만으로 발송 권한을 만들지 않습니다.
전송 성공(SENT)을 커밋·push한 뒤 plan은 응답을 종료합니다. 실제 응답 확인(ACK)은 이후 자연스러운 조회에서만 기록하며, 정확한 채택과 완료는 각각 별도 근거를 남깁니다.
권한/도구 부재·대상 불명·전송 불명은 파일 인계와 상태 확인으로 처리하며 중지는 유지합니다.

소스 assets 변경과 프로젝트 설치 갱신, 개인 스킬 활성화는 별개입니다.
[설치·전환 안내와 기존 기능](references/usage.md)을 확인하세요. 프로젝트의 --upgrade와 달리
install_skill.py에는 --upgrade가 없습니다. Codex 기본 ~/.agents/skills와 구형 ~/.codex/skills를
구분하고, 기존 설치를 보존한 새 목적지 검증 후 실제 로드 경로를 확인합니다.

인간이 해당 프로젝트의 plan→dev 전달·착수를 위임한 경우 plan은 검토된 READY 계획의 정확 SHA를
확인된 기존 dev에 직접 전달하고, dev는 기존 작업·실패를 보존해 통합·정확 채택·커밋·guard/큐
확인 후 승인 범위를 시작합니다. 설치 자체는 위임이 아니며 초기화는 읽기 전용 대기를 유지합니다.

## 독립 plan/dev worker

0.2.16에는 독립 plan/dev 세션과 읽기 전용 worker 진단이 포함됩니다.
[독립 Claude worker 설정](references/claude-workers.md)을 읽고 프로젝트 로컬 preview 후 설치하세요.
Plan은 실행 승인을 기록하고 독립 dev에 전달한 뒤 다음 기획으로 돌아갑니다. Dev는 정확 SHA를
내부 수신·적용해 순차 실행하며 사용자에게 채택 문장을 다시 요구하지 않습니다. 연결이 없거나
보류된 경우 plan이 구현을 대신하지 않습니다.

```sh
python3 scripts/worker_doctor.py --repo "/absolute/workspace/project_dev" --json
```

진단은 읽기 전용이며 unbound/unknown 결과가 정상일 수 있습니다. 실제 host 도구와 역할·writer·위임
확인이 필요합니다. CLI 목록만으로 메시지 전달이나 병렬 성공을 주장하지 않습니다.

## 역할별 세션 등록과 재연결

프로젝트별 역할 설정,
공식 시작 hook을 통한 로컬 세션 등록, 상대 발견·보수적인 재연결이 추가됩니다.
[설정 절차와 host별 한계](assets/docs/process/session-registration.md)를 확인하세요.

Runtime 설치·정확 통합 이후 먼저 미리봅니다.

```sh
python3 scripts/configure_sessions.py --plan /absolute/project_plan --dev /absolute/project_dev --role-reference "기존 사용자의 명시 역할 지정"
```

승인된 프로젝트에서만 `--apply`로 적용합니다. 이후 역할 폴더에서 일반 `claude`/`codex`를
시작하면 실제 ID를 hook이 받으므로 사람이 ID를 복사하지 않습니다. 등록은 작업 시작·승인·
중지 해제가 아닙니다. Host trust와 실제 두 세션의 전달·재연결 검증은 별도입니다.
Codex CLI 0.160.1에는 문서화된 JSON inventory와 queue resume이 없어 확인할 수 없는
재연결은 대기로 남깁니다. 기존 P009 fixture와 개인 설치는 이 소스 변경으로 갱신되지 않습니다.

## Codex에서 기존 Claude 세션으로 인계하기

등록한 두 역할과 커밋된 PENDING 인계가 있는 프로젝트에서 실행합니다.
전달 전용 Python 가상환경에 `claude-agent-sdk==0.2.189`를 설치하고 평소 사용하는
Claude CLI로 로그인합니다. 인계 문서의 실제 승인 근거를 지정합니다.

```sh
python scripts/claude_relay.py --repo . --event docs/progress/handoffs/plan/EVENT.json --authority-reference '검토 문서와 사용자 승인 위치'
```

중계는 모델을 한 번 실행하며 예산은 0.50 USD, 제한 시간은 60초입니다.
중복 키와 불명확한 결과는 수신 기록을 검토해야 합니다. 수신 세션의 hold 또는
refuse 정책이 적용됩니다. macOS의 Claude Code 2.1.332와 Claude Agent SDK 0.2.189에서 기존 plan의 수신, 후속 dev 인계와 정확한 채택·완료를 확인했습니다. P009의 작업 중 후속 수신 시점과 P010의 전체 재접속 및 Codex 두 세션 전달은 미검증입니다.

새 프로젝트와 기존 빈 폴더 설정 예시, 첫 plan 대화와 dev 세션 연결 방법은 [설치 대상 선택](references/first-session.md)을 참조하세요.

## Codex 마켓플레이스

Codex CLI 0.160.1에서 공개 기본 브랜치의 카탈로그를 등록하고 설치합니다.

```sh
codex plugin marketplace add https://github.com/milkpotato1000/plan-dev-harness.git
codex plugin add plan-dev-harness@plan-dev-tools
codex plugin list --marketplace plan-dev-tools --json
```

Codex에서 `$plan-dev-harness:plan-dev-harness`를 선택하고 프로젝트 설치를 요청하세요. 기존 수동 설치를 사용하는 경우 사용자 수정본을 보관하고 플러그인의 전체 호출 이름을 선택하세요. 수동 스킬은 기존 경로에서 계속 사용할 수 있습니다.

```sh
codex plugin marketplace upgrade plan-dev-tools
codex plugin list --marketplace plan-dev-tools --json
```

CLI 0.160.1에서는 Git 카탈로그를 갱신할 때 이미 설치한 플러그인의 버전 변경도 캐시에 반영됐습니다. 목록의 설치 버전과 활성 상태를 확인하세요. 실제 설치·갱신과 스킬 발견은 CLI 및 app-server에서 검증했습니다. Desktop 화면에서 설치하거나 갱신하는 과정은 이번 검증 범위 밖입니다.

### Codex 개발 브랜치에서 정식 채널로 전환

이전에 이 카탈로그를 `--ref dev`로 등록한 경우, 설치된 플러그인과 기존 카탈로그 등록을 제거하고 기본 브랜치에서 다시 설치하세요. 캐시에 직접 수정한 파일이 있으면 먼저 별도 경로에 보관하세요.

```sh
codex plugin remove plan-dev-harness@plan-dev-tools
codex plugin marketplace remove plan-dev-tools
codex plugin marketplace add https://github.com/milkpotato1000/plan-dev-harness.git
codex plugin add plan-dev-harness@plan-dev-tools
```

0.2.16에서는 프로젝트 설정 시 검토된 P의 plan → dev 자동 전달을 선택하고 나중에 조회·철회할 수 있습니다. [위임 설정과 인계 명령](references/first-session.md#plan에서-dev로-검토한-p-전달)

0.2.16에서는 신규 개인 프로젝트 루트에서 plan/dev 역할을 선택하고, 배포 요청 시 검토·완료된 P만 main에 반영할 수 있습니다. [루트 진입 및 선별 배포](assets/docs/process/selective-deployment.md)

프로젝트별 dev 결과 자동 보고와 plan 수신함은 [설정 및 검토 명령](references/result-inbox.md)을 참고하세요.

v0.2.16는 plan과 dev 연결을 한 번에 선택하고, 나중에를 선택한 역할 쌍에서도 개별 전달과 결과 확인을 지원합니다. [연결 및 건별 명령](references/connection.md)

### 프로젝트 업데이트

프로젝트 구성을 한 번 마치면 main, plan, dev 및 feature worktree에서 `git harness doctor`로 실제 실행 버전을 확인할 수 있습니다. 연결된 마켓플레이스의 업데이트는 다음 호출에서 적용됩니다. [설정 방법과 기존 설치 전환](references/shared-runtime.md)
