# 프로젝트별 plan → dev 자동 인계 선택

개발판 0.2.10의 검토 SHA는 `25e114c21a954a8f2cf858d9b0f2f2dbc1bf722a`, 최종 소스는 `46b4b024f6ad1335f2a347a6f73ebaa3af06600b`다.

| 조건 | 확인 결과 |
| --- | --- |
| C1 | 새 개인 pair에서 허용·나중·비대화형 미지정, 미리보기·취소·반복 적용·철회를 검사했다. 별도 0.2.9 기존 프로젝트에 수동 설치한 최신 스킬로 실제 터미널 선택을 한 번 받고 재실행 시 0회임을 확인했다. 기존 프로젝트 파일과 두 HEAD는 그대로였다. 기존 수동 참조는 보존했다. |
| C2 | 독립 Git worktree와 격리된 역할 등록을 사용했다. 새 프로세스에서 참조나 수신자 ID 입력 없이 공식 전송용 패킷을 준비했고, Codex와 Claude 각각 정확한 dev 및 SHA를 검사했다. fixture dev가 패킷의 SHA를 통합·채택했다. 철회 직후 이미 준비된 Codex 큐 요청, 아직 발송하지 않은 이벤트, 다른 쌍·clone·역방향·결정 범위를 검사했다. 전송 직전 양쪽 큐에서 중지·OPEN을 확인한다. 실제 사람 소유 채팅에는 발송하지 않았다. |
| C3 | Claude 및 Codex CLI로 각각 격리 Git 카탈로그를 설치·업데이트하고 실제 플러그인 캐시에서 bootstrap으로 위임을 설정한 뒤 상태를 읽었다. 두 manifest는 0.2.10이고 스킬 64개 파일은 원본과 일치했다. 최종 전체 회귀 125개 통과. |

첫 통합 시험은 plan의 큐만으로 dev의 미커밋 중지를 탐지하지 못했다. 이를 수정해 사전 검사와 Codex 큐 발송이 같은 양쪽 역할 검사를 사용하도록 했다. Claude relay는 전송 도구 실행 직전에 같은 사전 검사를 다시 한다. 일반 native host는 실제 발송 직전에 최신 스크립트로 패킷을 다시 확인한다.

사용자는 프로젝트 적용 시 `--plan-to-dev allow` 또는 `--plan-to-dev later`를 지정할 수 있다. 기존 쌍에서는 설치한 최신 스킬의 `python3 scripts/handoff_grant.py --repo PLAN_PATH status`로 상태를 보고 마지막 인자를 `allow` 또는 `revoke`로 바꿔 설정한다. 구버전 프로젝트에서는 최신 스킬 디렉터리에 있는 스크립트를 사용한다. [사용 안내](../../../references/first-session.md#plan에서-dev로-검토한-p-전달)

[회귀 결과](regression.json) · [기존 설치 터미널 시험](existing-install.json) · [패키지 해시](package.json). 공개 정식 버전은 v0.2.9다.
