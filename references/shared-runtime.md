# 한 clone에서 하네스 업데이트하기

프로젝트에서 하네스 구성을 요청하고 경로 미리보기에서 대상 clone을 확인한다. 현재 폴더를 고를 때는 설치된 스킬의 `scripts/bootstrap_workspace.py --target current --directory <경로> --confirm-path <경로> --apply`를 사용한다. 독립된 새 clone은 각각 구성을 한 번 진행한다. 기존 split 배치는 역할 폴더들을 담은 프로젝트 폴더를 선택한다.

연결 후 각 worktree에서 `git harness doctor`로 실행 버전, 실제 경로, 배포 출처와 해당 checkout의 과거 설치 버전을 확인한다. 예를 들어 `git harness work_queue --owner all --brief`는 현재 worktree의 큐를 읽는다. split 루트에서는 `./harness plan` 또는 `./harness dev`로 역할을 확인한다. 공통 runtime 사용 권한과 역할별 작업 승인은 독립적이다.

구성에 사용한 Claude 또는 Codex 마켓플레이스에서 플러그인을 업데이트하면 다음 정상 호출이 설치 캐시를 확인하고 검증한 버전으로 전환한다. 실행 중인 명령과 그 하위 검사는 시작 시점 버전을 끝까지 쓴다. 열린 호스트 대화의 스킬 안내는 호스트가 다시 로드할 때 갱신될 수 있다. 수동 설치형은 새 스킬 패키지의 `scripts/shared_runtime.py --repo <경로> configure`를 clone에서 한 번 실행한다.

0.2.13 이하에서 복사한 Python 파일은 공통 진입점이 생기기 전 코드다. 기존 clone에서 위 구성 요청을 한 번 진행한 후 `git harness <명령>`을 사용한다. 예전 파일을 Python으로 직접 호출하면 checkout의 옛 코드가 실행된다. doctor의 `legacy_direct_commands`에서 해당 파일을 확인할 수 있다. 새 설치의 관리 스크립트와 관리 Git 훅은 같은 공통 실행본을 사용한다. custom 훅은 프로젝트가 계속 실행한다.

같은 버전에서 배포 파일이 달라지거나 관리 파일이 현장에서 바뀌면 해당 명령이 충돌을 보고한다. 변형된 경로와 기존 정책을 검토하고 신뢰하는 패키지로 다시 구성한다. 준비 중 실패한 업데이트는 기존 활성 버전을 보존하며 이전 패키지를 다시 호출해도 자동 강등되지 않는다.
