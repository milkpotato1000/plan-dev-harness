# P013 기존 설치 읽기 전용 점검

P012 설치 소스는 83ac12511e92435e32eefafc581cce2eacff839f (0.2.7)이다. 세 프로젝트의 기존 plan/dev에 대해 Git 상태, 역할 ref, upstream, 공통 Git 디렉터리, 설치 manifest와 로컬 바인딩, hook, guard, 큐와 표준 installer preview를 조회했다. 대상 경로와 식별자는 로컬에만 보관한다.

| 대상 | plan/dev 미커밋 경로 수 | 배치 | 기존 guard와 큐 |
| --- | --- | --- | --- |
| 1 | 10 / 2 | 두 역할이 linked worktree | 모두 성공 |
| 2 | 4 / 0 | 두 역할이 linked worktree | 모두 성공 |
| 3 | 0 / 0 | plan이 기본 Git worktree | 모두 성공 |

여섯 역할 모두 upstream이 있었고 큐의 진행 중 작업·중지·OPEN 수는 각각 0이었다. 설치 manifest와 개인 바인딩은 없었다. 현장 지침과 workflow가 별도로 관리되고 있으며 세 installer preview 모두 기존 contract_guard.py에서 충돌을 보고했다. 대상 3은 plan_cards.py도 배포 소스와 다르다.

공통 이름은 plan의 기존 사용자 질문에서 받는다. 적용 전 각 대상의 기존 로컬 지침, 미커밋 변경, 원본 ref·upstream·worktree 경로를 재대조하고 기존 guard에 필요한 개인 역할 변경을 통합한다. 두 linked worktree의 복구는 원래 경로로의 역방향 Git worktree move와 원래 브랜치명·upstream 복원으로 준비한다. 기본 Git worktree가 plan인 대상은 common-dir을 포함한 이동 및 git worktree repair가 별도로 필요하다. 역할 실행 중에는 이동을 보류한다. 이번 점검 시점에는 이관·설치·새 ref 생성·원격 쓰기를 수행하지 않았다.
