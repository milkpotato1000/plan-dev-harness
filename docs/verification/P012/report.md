# P012 개인 하네스 검증

검토한 plan은 `4feaaff4308416776485b362422ea1766cee9cb0`, 구현한 0.2.7 개발 소스는 `83ac12511e92435e32eefafc581cce2eacff839f`다. macOS의 독립 임시 디렉터리에서 표준 Git CLI와 설치된 Python 진입점을 실행했다.

| 조건 | 관찰 결과 |
| --- | --- |
| C1 일반 협업 | 원격 기본 브랜치가 dev이고 plan에 준비된 P001이 있는 상태에서 두 번째 clone의 큐는 비었다. feature commit과 push 후 PR에 해당하는 세 점 diff에 팀 파일 하나만 표시됐다. bare 원격의 update hook이 보호된 dev에 대한 직접 push를 거부했다. |
| C2 생성과 복구 | preview 후 폴더가 없었다. 유효한 apply는 두 worktree만 만들었다. 경로 링크, 유효하지 않은 이름, 대소문자 충돌, 원격에만 있는 ref, 미커밋 파일, custom hook에서 거부됐다. 첫 worktree 생성 후 잘못된 Git 날짜로 커밋을 실패시키자 전체 로컬 refs가 원래 값과 일치했고 새 디렉터리가 정리됐다. |
| C3 두 사용자 | A와 B가 각각 P001을 채택했다. B의 새 큐는 비어 있었고 B가 자체 P001을 채택한 뒤에만 다음 dev 작업으로 표시됐다. B의 역할 중지, OPEN 및 양방향 인계 기록은 A에 나타나지 않았다. B에서 A의 위임 참조로 두 방향을 준비하면 거부됐다. B의 개인 push에는 별도 로컬 참조가 필요했다. 다른 clone의 dev를 세션 상대로 지정하면 거부됐고 같은 쌍의 명시적 설정은 적용됐다. A의 팀 공통 중지를 fetch하자 B 큐에 나타났다. |
| C4 설치와 기존 설정 | 현재 소스의 fresh 설치와 실제 0.2.6 소스의 사용자 지정 design/build 설치를 시험했다. 업그레이드 preview는 manifest를 보존했다. apply 후 재실행에 UPDATE가 없었고 기존 worktree·hook과 사용자 파일이 보존됐다. |
| C5 첫 입력과 재실행 | 설치된 CLI의 PTY에서 이름을 한 번 입력해 두 경로와 브랜치를 확인했다. 자동화 인자와 명시적 사용자 지정 브랜치로 각각 적용했고, 이름 없이 재실행하면 plan/dev 모두 KEEP이었다. 비대화형 입력 누락은 변경 전에 종료됐다. |

재현 명령은 `python3 -m unittest discover -s tests -p test_personal_workspace.py -v`다. 전체 회귀 결과는 같은 디렉터리의 regression.txt에 기록한다. 협업 시험은 로컬 bare 원격에서 수행했다. GitHub 호스팅 PR 화면, 회사 계정 및 다른 운영체제는 이번 시험 범위 밖이다. 개인 위임은 프로젝트 소유자의 서버 측 브랜치 보호와 별개로 로컬 하네스가 확인한다.
