# P026 기존 프로젝트 루트 적용 결과

공개 v0.2.11 기준 커밋은 `752b06f871c92d17dfa92c8ce55b7c3bc9295382`이다. P013 현장 기록, Git common-dir, 작업 디렉터리와 하네스 정책을 대조했다. 확인한 9개 저장소 중 3개 운영 프로젝트와 하네스 개발 workspace에 적용했다. 나머지는 시험 환경 1곳 및 보관·임시 사본 4곳이다.

각 프로젝트의 실제 루트에서 `./harness plan`, `./harness dev`, `./harness deploy`를 사용할 수 있다. Claude와 Codex의 프로젝트 전용 스킬 및 새 진입점은 공개 태그에서 설치했다. 기존 분리 worktree를 그대로 사용하는 호환 경로다. 사용자별 이름과 물리적 개인 폴더 이관은 기존 P013 결정을 기다린다.

| 대상 | 기존 배치 | 양쪽 스킬과 역할 조회 | 배포 미리보기 |
| --- | --- | --- | --- |
| 1 | split with release checkout | 각 69개 파일, 두 역할 경로·브랜치 확인 | release remote unconfigured |
| 2 | split with release checkout | 각 69개 파일, 두 역할 경로·브랜치 확인 | release remote unconfigured |
| 3 | plan primary without release checkout | 각 69개 파일, 두 역할 경로·브랜치 확인 | held because workflow check exceeded its 5-second deadline |
| 4 | split with release checkout | 각 69개 파일, 두 역할 경로·브랜치 확인 | held because workflow check exceeded its 5-second deadline |

제품 원격에 대한 쓰기는 격리 Git 원격에서 시험했다. 각 현장에서는 배포 미리보기와 기존 큐·계약 검사 상태를 기록했다. 결과 JSON의 guard·queue는 종료 코드이며 0이 통과를 뜻한다. 대상 1·2의 유일한 원격에는 plan/dev가 있고 배포용 원격 설정과 main은 없다. 대상 3의 origin에도 main이 없고 조회 시점의 plan/dev는 로컬 추적 ref와 달랐다. 실제 제품 배포를 요청할 때 목적지와 기준점을 확정해야 한다. 현장 큐가 미리보기의 5초 제한을 넘긴 곳은 큐 실행 시간과 권한을 점검한 뒤 보호 검사를 다시 실행한다.

역할별 HEAD, index·작업 파일과 미추적 파일의 내용, ref, upstream 분기, 로컬 Git 설정·hooks 및 큐 상태를 적용 전후 대조했다. 역할별 checkout 안의 기존 runtime과 현장 guard는 보존했다. 호스트 목록은 조회 시점의 관찰이며 미표시 세션까지 부재로 확정할 수 없다. 역할 경로·브랜치 확인과 writer 확인 상태를 따로 기록했다. controls_unknown이면 시작 전 큐 확인을 마쳐야 한다. 실제 세션 시작·재접속은 이번 현장 검증 범위 밖이다.

각 루트의 기존 안내와 설치 디렉터리는 로컬 복구 경로에 백업했다. 복구 시 적용 후 편집 유무를 먼저 확인하고, 공개 태그와 일치하는 새 스킬과 생성한 진입점·추가 안내만 원복한다. 복구 기록과 현장 식별 정보는 이 컴퓨터에 보관한다.
