# 정식 배포 v0.2.6

- 검토 cc47e40bcd7a2f93cd610a9816937348a85aa747, 기준 c69e9ed510f5ea194a2ddc64ca094b273a2a0b3a, 발행 f3177e23e24224770caaa3b33a891b119f8992bf.
- 이전 main 3ede2e81f53be8252b585a57064f225fb711ccea에서 fast-forward했다. 주석 태그와 main을 원자적으로 push한 뒤 정식 Release를 게시했다. main의 worktree-local hook은 .githooks이다.
- 후보와 기준의 전체 변경은 README, CHANGELOG, 회사 설치 안내, 릴리스 노트 네 파일이다. P011 검증 소스 cb5b529d082c204325b0222f02c5b24a1cf5f275와 scripts/assets/tests, VERSION, SKILL.md가 일치했다. 0.2.7 개인 부트스트랩은 dev에 있다.
- 정확 후보의 dev 계약 검사, 전체 113개 회귀, Claude 설치 파일 54개의 바이트 대조와 preview/apply/KEEP·충돌 보존·독립 CLI 실행을 확인했다. 네 문서의 로컬 링크 30개가 모두 존재했다.
- 인증 없는 Git 원격 refs와 새 태그 clone에서 같은 SHA, 버전, 설치 결과와 payload hash를 재확인했다. 익명 REST API는 요청 한도에 도달해 Release의 draft/prerelease 속성은 GitHub CLI로 확인했다.
- macOS CLI로 검증했다. 실제 회사 로그인, 다른 플랫폼, P009의 busy 수신 시점과 P010 전체 재접속은 미검증이다.

[정식 Release](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.6) · [고정 소스](https://github.com/milkpotato1000/plan-dev-harness/tree/v0.2.6) · [회사 설치 안내](https://github.com/milkpotato1000/plan-dev-harness/blob/v0.2.6/docs/claude-code-install.md)
