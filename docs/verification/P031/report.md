# v0.2.15 정식 배포

공개 main과 annotated 태그의 대상은 `762780e28a83ba053e0afe68c0f1a08abf878f93`이다. 이전 공개판 v0.2.11에서 fast-forward했다. [GitHub Release](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.15)

| 조건 | 실제 검증 |
| --- | --- |
| C1 | 정확 후보에서 전체 147개 회귀 검사와 채택 guard를 통과했다. 패키지 파일 83개, 두 manifest, 안내 링크를 검사했다. 기존 0.2.11 프로젝트의 위임, 미커밋 작업, 적용 중인 중지, 채택된 맞춤 훅과 세 checkout을 보존하면서 실행 버전을 전환했다. |
| C2 | main과 annotated 태그를 일반 atomic push한 뒤 GitHub 정식 릴리스를 발행했다. 원격 main·태그 객체·peeled SHA와 draft/prerelease 상태는 release.json에 있다. |
| C3 | 개인 설정과 GitHub 자격 증명을 분리한 환경에서 실제 Claude와 Codex CLI로 공개 기본 브랜치를 각각 새로 설치했다. 다운로드된 스킬과 태그 후보의 파일 바이트, 활성 runtime, 역할 경로와 배포 미리보기를 확인했다. 발행 전 설치한 두 공개 v0.2.11 플러그인을 v0.2.15로 업데이트하고 기존 fixture의 위임과 worktree 상태를 확인했다. |

기존 split 설치에서는 clone 단위 구성을 한 번 수행한 후 `git harness doctor`를 사용한다. 옛 checkout의 Python 사본 직접 실행은 해당 checkout의 코드를 사용한다. 초기 보존 시험에서 dev에 미채택 보호 훅을 추가했을 때 guard가 실행을 차단했다. 이후 plan에서 훅을 채택한 정상 기존 설치로 구성해 보존을 검증했다. 이번 공개 검증은 macOS CLI와 격리 프로젝트에 한정되며, 실제 회사 원격 푸시와 사람 간 실시간 채팅·GUI는 시험 범위 밖이다. [설치 및 업데이트 명령](../../releases/v0.2.15.md)
