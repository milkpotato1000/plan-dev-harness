# Dev 결과 보고와 plan 수신함

최초 프로젝트 구성 시 `--dev-to-plan allow` 또는 `--dev-to-plan later`를 사용한다. plan→dev는 별도 선택이다. 기존 연결은 역할 worktree에서 `python3 scripts/handoff_grant.py --direction dev-to-plan status`로 확인한다. 마지막 인자로 `allow`, `later`, `revoke`를 사용할 수 있다. 기존 명시 참조는 허용 시 재사용한다.

P 카드 완료 커밋만으로도 기준별 근거 파일 해시를 담은 수신 항목이 생긴다. 같은 커밋에 별도 결과 문서가 있으면 그 문서를 사용한다. Dev는 완료 보고서를 `docs/feedback/dev/reviews/P001-check.md`처럼 P 번호와 공통 키로 작성한다. 필요하면 본문에 `Request-Key: P001-check`, `Verification-Scope: CLI`를 한 줄씩 넣는다. 검증한 artifact 경로와 버전·해시, 실패·미검증 범위, 필요한 판단을 쓴다. 결정 요청은 기존 workflow_control decision으로 작성한다. Git 커밋 후 plan의 수신함에서 읽을 수 있다. 근거가 바뀌면 같은 키로 정정 내용을 커밋한다.

Dev는 커밋 후 받은 version으로 `python3 scripts/result_inbox.py transport VERSION --host claude`를 실행한다. Codex는 `--host codex --host-observation FILE`로 공식 호스트 조회를 제공한다. 공식 Codex CLI가 queue를 제공할 때는 같은 명령에 `--enqueue`를 붙일 수 있다. 기존 Codex dev 세션이 최신 공식 조회 파일을 `HARNESS_CODEX_RESULT_OBSERVATION`으로 지정하면 커밋 후 이 경로를 자동 실행한다. queue 접수와 실제 수신은 구분한다. 현재 위임과 수신자가 일치하면 반환된 native action을 기존 호스트에서 한 번 실행한다. 그 결과를 같은 명령에 `--outcome sent`, `failed` 또는 `unknown`으로 기록한다. 수신함 가용, 발송 및 사람의 검토는 별도 기록이다. 세션이 닫혀 있거나 발송이 불명인 경우 다음 plan 턴이 커밋에서 회수한다.

Plan은 매 턴 `python3 scripts/result_inbox.py list`로 미처리 버전을 조회한다. `status KEY`는 이력, `evidence KEY`는 커밋된 근거 본문을 반환한다. `process KEY VERSION MODE --note TEXT`로 처리한다.

| MODE | plan에서 할 일 |
| --- | --- |
| defer | 현재 주제와 무관한 완료를 대화 경계까지 보류한다. |
| notify / include | 대화 경계에서 일괄 안내하거나 현재 답변에 반영한다. 새 기록인 경우만 알린다. |
| review-existing / reuse | 같은 키의 기존 Markdown 원장을 읽고 관찰·근거를 기록하거나, 동일 범위에 적용할 답과 출처를 기록한다. |
| ask / answer | 기존 원장의 답과 범위를 먼저 확인한다. 새 질문만 기록하고 한 번 묻는다. 실제 답변과 출처를 남긴다. |
| reply | 조회한 상태나 검증 근거에 따라 위임 범위 안에서 회신을 남긴다. |

Plan은 원장을 커밋한다. Dev는 `replies KEY`로 커밋된 답을 확인한다. 구현 변경은 기존 plan 결정과 정확 커밋 채택 절차를 따른다. 관련 결정에 의존하는 작업만 보류한다. 기본 동작은 단일 plan writer가 담당한다. 큰 증거는 지원되는 호스트의 읽기 전용 검토자에게 위임할 수 있다. 사용자 질문과 최종 판단은 plan이 맡는다.

기존 프로젝트가 post-commit hook을 소유하면 설치기는 그 파일을 보존한다. Dev는 결과 커밋 후 `python3 scripts/result_inbox.py after-commit`으로 알림 버전을 확인한다. Plan은 커밋에서 그대로 회수한다.
