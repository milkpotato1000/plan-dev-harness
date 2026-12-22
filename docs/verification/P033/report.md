# P033 v0.2.16 배포 결과

공개 main 및 annotated v0.2.16 태그 대상은 `7b1b30ee4e6a50b5856739655fbc99e899601b8c`이다. [정식 GitHub Release](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.16) · [설치 및 업데이트 안내](../../releases/v0.2.16.md)

| 조건 | 검증 결과 |
| --- | --- |
| C1 | 후보 전체 회귀 150개 통과, 건너뜀 0개. 계약 guard, 양쪽 manifest, 85개 패키지 파일과 안내 링크 확인. 격리 마켓플레이스 업데이트 후 기존 작업·중지·위임 보존 확인. |
| C2 | 기존 main에서 정상 fast-forward. 원격 main, 태그 객체와 peeled SHA, draft 및 prerelease 값을 대조했다. |
| C3 | 실제 macOS Claude Code와 Codex CLI에서 GitHub 자격 증명을 분리해 공개 기본 브랜치로 신규 설치하고, 발행 전 설치한 공개 0.2.15에서도 업데이트했다. 양쪽 활성 목록·버전, 후보와 캐시 파일 일치, worker 및 인터뷰 명령을 확인했다. |

첫 회귀 실행에서는 일부 fixture에서 모듈 경로와 임시 파일 영향으로 실패했다. 최종 검사는 동일 후보의 깨끗한 clone에서 assets/scripts를 PYTHONPATH에 지정하고 자식 프로세스를 포함해 바이트코드 생성을 끈 뒤 모듈별로 실행했다. 설치·업데이트 검증은 모델 작업 실행과 별도다. Codex 작업 완료와 시험용 plan 수신함, Claude 비대화형 쓰기 거부, 실제 plan 알림의 미검증 범위는 [P032 기록](../P032/report.md)과 같다.
