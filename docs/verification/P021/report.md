# v0.2.9 공개 배포 검증

공개 main과 annotated v0.2.9의 대상은 `6268cffe17ef99695d1dd82445c20024dd826b45`이다. 기존 v0.2.8은 `2aaa48289aba6baeddb74b7013d9595d9578c98b`이다. [정식 GitHub Release](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.9)

- 기준 태그 이후 51개 변경 파일을 대조했다. 두 manifest의 버전, 패키지와 소스 62개 파일의 일치, 설치 문서 링크, 개인 경로·키 패턴 검사를 확인했다. 정확 후보 전체 테스트 122개와 dev 대상 계약 검사를 통과했다.
- main과 새 태그를 동일 후보에 고정해 일반 atomic push했고 GitHub에서 정식 공개 속성을 확인했다. 원격 main과 태그가 가리키는 커밋을 공개 조회로 재확인했다.
- 자격 증명이 없는 별도 초기 설정에서 Claude Code 2.1.333과 Codex CLI 0.160.1이 공개 기본 브랜치에서 설치됐다. 양쪽 캐시의 버전·내용·스킬 발견과 CLI 실행을 확인했다. 새 설치의 업데이트 명령도 실행했다.
- 배포 전에 설치한 공개 Claude v0.2.8에서 v0.2.9로 업데이트한 뒤 실제 캐시의 CLI를 실행했다. 기존 Codex dev 카탈로그는 플러그인·카탈로그 등록 제거 후 기본 브랜치로 재설치해 정확 SHA를 확인했다. Codex의 서로 다른 두 버전 캐시 갱신은 격리 Git 시험이다. 공개 Codex 카탈로그의 첫 정식 버전은 0.2.9다.

[Claude·Codex 설치 및 업데이트 명령](../../releases/v0.2.9.md). 실제 확인은 macOS CLI와 Codex app-server 기반이다. Desktop GUI 및 회사 계정별 정책은 미검증이다.
