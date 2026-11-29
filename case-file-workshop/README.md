# Case File 캡스톤 자료

비개발 직군을 위한 Claude Code 워크숍 캡스톤(140분) 자료다. 참가자는 가상 이커머스 회사 다온마켓의 엑셀 여섯 개에서 8월에 무슨 일이 있었는지 찾는다. 말로 요청할 때마다 HTML 대시보드에 패널이 늘어나고 그 화면을 눌러 범위를 좁힌다. 끝에는 조사 순서를 내 Skill로 저장하고 플러그인으로 묶어 가져간다. 앞선 실습 자료에 기대지 않고 이 폴더만으로 진행한다.

## 구성

| 경로 | 내용 |
|---|---|
| `marketplace/` | 플러그인 마켓플레이스. `plugins/excel-desk`에 Skill 여덟 개, 조사원(subagent) 둘, 도구(`kit/`)가 있다 |
| `workspace/` | 참가자 작업 폴더 틀. 권한 설정, 안내 문서, 샘플 엑셀 여섯 개(`data/`), 검산용 표본 |
| `lab/` | 참가자용 랩 가이드(`ClaudeCode_Day2_CaseFile_HandsOnLab.html`). 기존 핸즈온 랩과 같은 디자인이며 `assets/`를 같은 폴더에 둔다 |
| `docs/facilitator-runbook.md` | 진행자 운영안: 진행표, 사전 준비, 미션별 정답과 요령, 확인 범위 |
| `answers/` | 진행자용 정답. 용어집 전체와 심어 둔 사건(`answer-key.json`), 랩 가이드에 적은 숫자의 근거(`facts.json`) |
| `scripts/setup-lab.sh` | 실습 서버 한 대를 캡스톤 상태로 만드는 스크립트. 참가자가 랩 가이드 준비 1번에서 직접 실행한다 |
| `scripts/make-data.py` | 샘플 엑셀과 정답을 만드는 스크립트. seed를 고정해 다시 실행해도 같은 자료가 나온다 |
| `scripts/build-charts/` | 차트 묶음(`kit/ztd-charts.js`)과 차트 목록(`kit/charts.json`)을 다시 만드는 빌드. ztd-charts나 React 버전을 바꿀 때만 쓴다 |
| `scripts/add-lab-to-workshop.py` | 랩 가이드를 기존 핸즈온 랩(`../ccw-hands-on-lab/`)의 캡스톤 M8로 넣는 스크립트. 여러 번 실행해도 된다 |

## 빠르게 돌려 보기

```bash
git clone -q --depth 1 https://github.com/whchoi98/claude-code-workshop ~/claude-code-workshop
bash ~/claude-code-workshop/case-file-workshop/scripts/setup-lab.sh
cd ~/case-lab && claude
```

참가자가 랩 가이드의 준비 단계에서 실행하는 명령과 같다. 이미 이 저장소를 받아 둔 곳에서는 첫 줄을 건너뛰고 `bash scripts/setup-lab.sh`를 실행한다. 스크립트는 마켓플레이스를 `~/desk-kit`에, 작업 폴더를 `~/case-lab`에 두고 `openpyxl`과 excel-desk 플러그인을 설치한 뒤 대시보드 화면을 켠다.

Claude Code 안에서 `/excel-desk:open data/cs-tickets.xlsx`를 실행한다. 대시보드는 브라우저에서 code-server 주소 끝에 `/proxy/8000/`을 붙여 연다. 8000번을 다른 프로그램이 쓰고 있으면 도구가 다음 번호로 열고 그 주소를 알려 준다.

## 설계 원칙

- Claude는 표기를 묶는 판단과 패널 정의만 한다. 숫자는 `kit/desk.py`가 엑셀에서 계산하고 화면은 `kit/engine.html`이 그린다.
- 대시보드는 HTML 한 파일이고 인터넷이 없어도 열린다. 막대, 선의 점, 칸, 차트의 항목을 누르면 모든 패널이 그 조건으로 좁혀지고 아래에 원본 줄이 나온다.
- 숫자 카드, 막대, 선, 히트맵은 `kit/engine.html`이 직접 그린다. 파이, 생키, 타임라인 같은 차트 47종은 [ztd-charts](https://github.com/Junhan2/ztd-charts) 0.13.1(MIT)로 그린다. React와 함께 파일 하나(`kit/ztd-charts.js`)로 묶어 저장소에 넣어 두었으므로 실습 서버에 Node가 없어도 된다.
- 패널은 하나에 파일 하나다. 조사원 여러 명이 동시에 패널을 넣어도 서로 덮어쓰지 않는다.
- 검산을 통과하지 못한 자료는 내보낼 수 없다. 검산은 월별 건수가 요약 시트와 같은지, 미분류 표기가 없는지, 표본 정답과 맞는지를 본다.
- 플러그인에는 사건 내용이 들어 있지 않다. 파일 경로와 열 이름만 받으므로 다른 엑셀에도 쓸 수 있다.

## 샘플 엑셀

모두 `scripts/make-data.py`가 만든 지어낸 자료다. 회사 이름 다온마켓도 실습용으로 지은 이름이다. 직원은 사번만, 주문과 문의는 번호만 있고 이름과 연락처는 없다. 사건은 하나이고 파일마다 한 조각씩 들어 있다. 전체 줄거리와 함정 단서는 `docs/facilitator-runbook.md`에 있다.

자료를 바꾸면 랩 가이드의 숫자와 체크포인트, 예시 화면(`lab/assets/day2-lab/`)도 함께 바꾼다.

## 기존 핸즈온 랩에 넣기

랩 가이드의 원본은 `lab/ClaudeCode_Day2_CaseFile_HandsOnLab.html`이다. `scripts/add-lab-to-workshop.py`가 이 원본에 기존 랩의 사이드바와 상단 바를 입혀 `ccw-hands-on-lab/`에 쓰고 모든 랩 페이지 사이드바의 「캡스톤 · 프로젝트 선택」 묶음(M8 Case File)과 포털의 Capstone Missions(MISSION 8)에 항목을 넣는다. M7을 넣는 스크립트(`../plugins-skills-workshop/scripts/add-lab-to-workshop.py`)를 먼저 실행해 순서를 맞춘다. 내용을 고칠 때는 `lab/`의 원본을 고친 뒤 스크립트를 다시 실행한다.
