# 개인 plan·dev 원격 푸시

plan에서 “원격 푸시해놔줘”라고 하면 현재 대화에서 승인한 P와 개인 쌍, 프로젝트 원격을 확인한다. 기본 범위는 두 역할이다. “plan만” 또는 “dev만”은 그 역할 하나를 지정한다. 각 writer는 자신이 작성한 범위의 변경만 경로별로 검토·커밋한다. 사용자의 다른 변경이나 비공개 파일이 섞이면 그대로 보존하고 어떤 파일 또는 커밋이 판단을 기다리는지 보고한다.

plan 역할 폴더에서 다음처럼 실제 P와 요청 키를 기록한다. 같은 요청은 동일 키를 재사용한다.

```sh
git harness pair_push request P901-push-1 --scope both --remote origin --reference 'P901 원격 푸시 사용자 요청'
git harness pair_push inspect P901-push-1
git harness pair_push publish P901-push-1 --review <검토한-출력의-review>
```

각 역할에서 inspect가 제시한 전체 커밋의 diff를 `git show <SHA>`로 검토한다. 최초 푸시에는 공유된 base 이후의 개인 초기 설정도 포함된다. 요청 외 작업이 있으면 publish를 보류한다. 검토값은 목표 커밋, 기존 원격 ref, 목적지와 요청 범위에 연결된다.

plan은 dev가 포함된 요청을 기존 검토 인계의 다음 작업에 키와 함께 넣어 연결된 dev에 전달한다. ‘나중에’ 모드에서는 이번 명시 요청에 대한 P028 건별 전송을 사용한다. plan은 전송 후 기획으로 복귀한다. dev는 진행 중인 P를 보존하고 요청한 P의 검증·커밋을 마친 다음 **dev 역할 경로**에서 같은 inspect와 publish를 실행한다. 오프라인이면 요청은 로컬에 남는다. 기존 전달 이벤트의 키를 사용해 중복 발송을 피한다. plan도 dev도 추가 사용자 푸시 승인을 받을 필요가 없다.

`git harness pair_push status P901-push-1`은 각 역할의 pending·sending·verified, 목표 SHA와 실제 원격 SHA를 표시한다. dev는 기존 결과 보고에 이를 첨부한다. 부분 실패는 미완료 역할에서 다시 inspect하고 검토한다. verified 역할은 같은 키로 새로운 작업을 보내지 않는다. 공동 브랜치 등 기존 명시적 푸시 위임은 해당 프로젝트의 절차를 계속 사용한다.
