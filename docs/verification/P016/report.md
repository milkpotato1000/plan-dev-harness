# 0.2.7 정식 발행

검토 SHA a27ace6d15e0c6e3acde5c89ad4cd0db05d888df. 후보는 기준 999992449bc038d057ff38a41ff93ce214ab9031에서 README, CHANGELOG, 회사 Claude 설치 안내와 릴리스 노트만 변경했다. 배포 구현과 테스트는 P015 검증 소스 e9fff85e023027e41daf330a3c4ace8f4f0fb9bd와 일치한다. 신규 커밋의 패치에서 대상 프로젝트 식별자와 사용자 홈 절대경로를 검사했다.

| 검증 | 결과 |
| --- | --- |
| 후보 | dev 기준 정확 커밋 guard, 전체 회귀 117개, 설치형 59개 파일 바이트 대조, preview/apply/KEEP·변경 파일 충돌 보존 통과 |
| 공개 main과 annotated tag | 둘 다 014fd31cc9a20e71336e7132efeb9066a78f4745. 이전 main에서 fast-forward, 두 ref 원자적 push, worktree hook 유지 |
| GitHub Release | draft=false, prerelease=false |
| 공개 설치 | 인증 없는 새 태그 clone에서 동일 설치 해시, 개인 workspace 생성·역할별 터미널 안내 시험 통과 |

[정식 릴리스](https://github.com/milkpotato1000/plan-dev-harness/releases/tag/v0.2.7) · [회사 Claude 설치 안내](https://github.com/milkpotato1000/plan-dev-harness/blob/v0.2.7/docs/claude-code-install.md)

P013은 이 공개 SHA의 설치본을 현장 규칙과 통합한다. [대상별 결과](../P013/rollout-0.2.7.md)에 기존 경로에 설치한 범위와 개인 폴더 이관 상태를 기록한다. 시험 플랫폼은 macOS이며 회사 로그인과 다른 운영체제는 시험하지 않았다.
