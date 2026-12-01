# v0.2.10 공개 배포 검증

공개 main과 annotated v0.2.10의 대상은 `451f548f6f91895776b4598afe5c1f3db24aab60`이다. 기존 v0.2.9은 `6268cffe17ef99695d1dd82445c20024dd826b45`이다. [정식 GitHub Release](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.10)

- 기준 태그 이후 69개 변경 파일을 대조했다. 두 manifest의 버전, 패키지와 소스 64개 파일의 일치, 설치 문서 링크, 개인 경로·키 패턴 검사를 확인했다. 정확 후보 전체 테스트 125개와 dev 대상 계약 검사를 통과했다.
- main과 새 태그를 동일 후보에 고정해 일반 atomic push했고 GitHub에서 정식 공개 속성을 확인했다. 원격 main과 태그가 가리키는 커밋을 공개 조회로 재확인했다.
- 자격 증명이 없는 별도 초기 설정에서 Claude Code 2.1.333과 Codex CLI 0.160.1이 공개 기본 브랜치에서 설치됐다. 양쪽 캐시의 버전·내용·스킬 발견과 CLI 실행을 확인했다. 새 설치의 업데이트 명령도 실행했다.
- 배포 전에 공개 기본 브랜치에서 설치한 Claude 및 Codex v0.2.9를 각각 v0.2.10으로 업데이트했다. 두 업데이트 캐시에서 기존 fixture의 위임을 허용·조회·철회하고 기존 수동 참조, 두 worktree의 HEAD와 작업 상태가 유지됨을 확인했다. 새로 설치한 두 캐시에서도 별도 fixture에서 허용 후 철회를 확인했다. 실제 사용자 채팅 전송은 미시험이다.

[Claude·Codex 설치 및 업데이트 명령](../../releases/v0.2.10.md). 실제 확인은 macOS CLI와 Codex app-server 기반이다. Desktop GUI 및 회사 계정별 정책은 미검증이다.
