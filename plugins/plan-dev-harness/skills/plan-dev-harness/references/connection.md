# Plan과 dev 연결

역할 경로가 확정되면 한 번 선택한다. **연결하기**는 이 역할 쌍에서 검토된 P의 전달과 완료·결정 보고를 함께 허용한다. **나중에**는 기존 방향별 허용을 유지하고 미연결 방향에서 건별로 처리한다. 설치 적용 인자는 `--connection connect` 또는 `--connection later`다. 미리보기·비대화형 미지정에서는 연결을 만들지 않는다.

Plan worktree에서 다음 명령으로 현재 방향별 선택을 확인한다.
```sh
python3 scripts/role_connection.py status
python3 scripts/role_connection.py connect
python3 scripts/role_connection.py disconnect
```
마지막 두 명령은 해당 사용자 선택이 있을 때 실행한다. 연결 해제는 양쪽 자동 통신과 대기 중인 승인을 철회한다. 한 방향만 바꾸는 기존 handoff_grant.py 명령도 사용할 수 있다.

### 건별 전달

Plan이 검토한 P의 PENDING 이벤트에 `python3 scripts/role_connection.py send EVENT offer`를 실행한다. 반환된 `ask`가 참일 때만 “이 작업을 dev에 전달할까요?”라고 묻는다. 승인하면 `send EVENT approve --key KEY --host codex --host-observation FILE`로 정확 버전과 공식 수신자를 확인한다. Codex CLI가 queue를 지원하면 같은 명령에 `--enqueue`를 붙여 실제 큐에 한 번 전달한다. queued는 큐 접수를 뜻한다. Claude는 `--host claude`를 사용한다. 반환된 native action을 현재 호스트에서 한 번 실행하고 실제 도구 결과로 SENT를 기록한다. 발송 결과가 불명이면 기존 시도를 확인한다. 거절·보류는 `send EVENT decline --key KEY`로 기록한다. 사용자가 그 정확한 작업을 직접 보내 달라고 요청했다면 `approve --direct`를 사용할 수 있다.

### 건별 확인

현재 논의에서 확인할 P가 있으면 `python3 scripts/role_connection.py read P001 offer`로 제안 여부를 확인한다. 결과가 도착했다고 미리 알리지 않는다. `ask`가 참이면 “dev 내용을 확인해 볼까요?”라고 묻는다. `read P001 approve --key KEY`는 해당 버전의 커밋된 보고만 반환한다. `read P001 decline --key KEY`는 같은 자료의 재질문을 억제한다. 사용자가 직접 P001 확인을 요청하면 `read P001 approve --direct`로 읽고 요약한다. 관련 자료가 없으면 그 사실을 답한다. 다른 P의 변경은 같은 질문을 되살리지 않는다.

연결한 경우 기존 session_handoff와 result_inbox를 사용한다. 관련 결과는 현재 기획에 반영하고 무관한 결과는 대화 경계까지 보류한다. 사용자의 새 판단만 한 번 묻는다. 기존 작업 승인, 중지, push·배포 조건은 각 작업의 계약을 따른다.
