# 개인 plan/dev 설정

팀 checkout에서는 기존 지침을 따라 feature 브랜치에서 작업하고 팀의 통합 브랜치로 PR을 연다. 원격 기본 브랜치가 dev여도 동일하다. 개인 하네스가 필요하면 각 사용자는 독립 clone 하나를 사용한다. 먼저 기준 커밋에 프로젝트용 0.2.7 도구가 설치되어 있어야 한다.

1. checkout에서 `python3 -B scripts/personal_workspace.py --repo "$PWD"`를 실행하고 개인 브랜치에 사용할 이름(예: mina)을 입력한다. 에이전트도 이 값을 한 번 물어본다. 자동화에서는 `--personal-name mina`를 사용한다.
2. 출력된 기준 SHA, 전체 경로, refs, upstream, hooks를 검토한다. 기본 경로는 checkout 옆의 `personal/mina/{plan,dev}`, 브랜치는 `personal/mina/{plan,dev}`다. 작업공간을 지정하려면 `--workspace DIR`, 다른 ref를 쓰려면 `--base-ref REF --plan-branch NAME --dev-branch NAME`을 사용한다.
3. 검토한 인자와 이름에 `--apply`를 붙여 실행한다. 개인 폴더 아래에 두 worktree가 생성된다. 이후 이름을 생략해도 같은 매핑은 KEEP이다. 로컬·원격 ref 충돌 또는 custom hook이 발견되면 출력된 원인을 해결한 뒤 다시 preview한다.
4. 각 역할은 해당 worktree에서 시작한다. 상속된 작업 기록은 개인 기준점의 `.harness/history/`와 원래 커밋에서 조회할 수 있다. 팀 공통 중지는 팀 역할 ref의 마지막 로컬 관측 커밋을 따른다. 팀 ref의 갱신은 기존 fetch 절차를 따른다.

기존 사용자 지정 설치에서는 원래 installer 옵션으로 업그레이드를 먼저 검토하고, 기존 두 역할 checkout이 모두 있을 때 `--connect-existing --personal-name NAME`으로 경로와 브랜치를 확인한다. 동일 인자로 적용하면 기존 작업과 hook 설정을 보존한다. 연결 전에는 기존 실제 위임의 현재 범위를 확인한다.

역할 경로는 Git common-dir의 개인 설정에 저장된다. 실제 사용자 위임이 있으면 해당 clone에서만 `git config --local harness.personalPlanToDevReference '사용자 지시 참조'` 또는 `harness.personalDevToPlanReference`를 설정하고 해당 방향 전달에 같은 참조를 사용한다. 개인 브랜치 push 위임은 별도로 `harness.personalPushReference`에 기록한다. 다른 사용자의 기록을 복사하지 않는다. 세션 연결은 기존 configure_sessions 절차로 실제 역할과 상대를 확인한다. 팀의 브랜치 보호와 서버 검사는 계속 적용된다.

## 터미널 시작 안내

설정 적용 직후와 개인 설정 재실행 시 각 역할의 실제 경로와 터미널 명령을 확인한다.
`--host claude` 또는 `--host codex`로 사용 도구를 지정할 수 있다. 일반 셸은 두 명령을 보여준다.
관찰할 수 없는 역할은 해당 경로의 기존 터미널을 먼저 확인하고 없을 때만 연다. 중지나 writer 충돌이 표시되면 기존 상태를 확인한다.

호스트가 공식 도구로 관찰한 결과를 제공하는 경우 `--host-observation FILE`로 읽을 수 있다.
기존 host/source/observed_at/sessions 형식에 정확한 절대 경로의 `worktrees` 객체(plan, dev)를 포함한다. 그 두 경로에서 해당 호스트의 전체 세션을 확인한 경우에만 `complete`를 true로 기록한다. 목록을 볼 수 없거나 일부만 보이면 생략한다. 시작 안내는 읽기 전용이며 세션을 자동으로 열지 않는다.

양방향 연결은 개인 설정 적용 시 `--connection connect|later`로 선택한다. 기존 방향별 옵션은 `--plan-to-dev allow` 또는 `--plan-to-dev later`로 선택한다. 이미 구성한 쌍에서는 `python3 scripts/handoff_grant.py --repo PLAN_PATH status`로 상태를 확인하고 마지막 인자를 `allow` 또는 `revoke`로 바꿔 설정한다. Git config의 참조만 수동 복사해 쌍의 위임을 만들 수 없다.
