# 승인 큐 실행

기존 worker가 연결되어 있으면 기존 인계를 사용한다. plan과 dev의 등록 및 양방향 위임을 확인한다. 별도 dev 창 없이 실행하려면 해당 dev worktree를 단독으로 사용할 때만 그 경로에서 `git harness approved_worker serve --host codex --exclusive-dev` 또는 `--host claude`로 프로세스를 시작한다. 실행 중인 Codex 대화가 그 경로를 사용하는지는 시작자가 확인한다. 이 프로세스는 현재 사용자의 CLI 인증과 권한을 사용한다. Ctrl-C로 종료할 수 있다.

plan은 검토한 WORK_READY 이벤트를 커밋하고 그 worktree에서 `git harness approved_worker submit <이벤트 ID>`로 등록한 뒤 기획에 복귀한다. 이 경로로 등록한 작업은 다른 worker에 동시에 보내지 않는다. 작업자는 큐 우선순위와 중지 상태를 확인하며 대기 중 모델 호출을 하지 않는다. 계획 변경·중지·승인 철회가 발생하면 실행 전 다시 확인한다. 상태는 `git harness approved_worker status`, 결과·질문은 원래 plan에서 `git harness result_inbox list`와 `git harness result_inbox interview`로 확인한다. unknown은 실행 중단 또는 불충분한 완료 증거를 뜻한다. dev 작업과 증거를 대조하기 전 재실행하지 않는다.

dev의 질문은 P 번호로 시작하는 안정적인 키와 영향 범위를 사용한다. plan은 한 가지 질문을 기록한 뒤 실제 답을 같은 버전에 기록·커밋한다. 답변 원장 파일을 가리키는 DECISION_READY를 정확한 답변 커밋으로 생성해 커밋한다. 대기 중인 worker는 그 답을 채택하고 해당 질문만 해결한 뒤 다시 큐를 평가한다. 계정에서 사용 가능한 모델은 `--model`로 지정할 수 있다. `status`는 해당 clone에서 원래 plan이 읽을 수 있는 결과와 차단 상태를 표시한다.
