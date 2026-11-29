# excel-desk

엑셀 대장을 정리하고 눌러서 좁혀 보는 HTML 대시보드를 만들고 결과를 검산하는 Claude Code 플러그인이다.

| Skill | 하는 일 |
|---|---|
| `/excel-desk:open <엑셀>` | 엑셀을 살펴보고 대시보드 첫 화면을 만든다 |
| `/excel-desk:tidy` | 표기가 제각각인 열을 표준 표기로 묶어 정리본과 용어집을 만든다 |
| `/excel-desk:panel` | 대시보드에 숫자 카드, 막대, 선, 히트맵 패널을 넣는다 |
| `/excel-desk:chart` | 파이, 생키, 타임라인 같은 차트 47종 가운데 하나를 패널로 넣는다 |
| `/excel-desk:check` | 요약 시트, 미분류 표기, 표본 정답으로 검산한다 |
| `/excel-desk:export` | 검산을 통과한 대시보드를 HTML 파일 하나로 내보낸다 |
| `/excel-desk:pack` | 내 Skill, 조사원, 용어집, 도구를 플러그인으로 묶는다 |
| `/excel-desk:start` | 새 폴더에서 쓸 수 있게 준비한다 |

조사원(subagent)은 둘이다. `analyst`(분석 담당)는 질문 하나를 맡아 숫자로 답을 찾고 패널 하나를 넣는다. `checker`(검산 담당)는 숫자와 설명을 다른 방법으로 다시 확인한다.

## 구조

- `kit/desk.py`: 엑셀 읽기, 정리, 집계, 패널, 검산, 내보내기, 묶기를 하는 명령줄 도구. Python 3.9 이상과 `openpyxl`이 필요하다.
- `kit/engine.html`: 대시보드 화면. 숫자 카드, 막대, 선, 히트맵은 이 파일이 직접 그린다. 막대, 선의 점, 칸, 차트의 항목을 누르면 모든 패널이 그 조건으로 좁혀진다.
- `kit/ztd-charts.js`: 차트 47종을 그리는 묶음. [ztd-charts](https://github.com/Junhan2/ztd-charts)와 React를 파일 하나로 묶은 것이라 서버에 Node가 없어도, 인터넷이 없어도 그려진다. 차트 패널이 있을 때만 화면이 불러오고 내보낸 대시보드에는 파일 안에 함께 들어간다. 라이선스는 `kit/ZTD-CHARTS-NOTICE.md`에 있다.
- `kit/charts.json`: 차트 47종의 이름, 자리, 옵션 목록. `desk.py`가 차트 명령을 받을 때 읽는다.
- `kit/gallery.html`: 차트 47종을 예시 자료로 보여 주는 화면. 대시보드 오른쪽 위의 「차트 47종」 단추로 연다.
- 모델은 표기를 묶고 패널을 정의하는 일만 한다. 숫자는 `desk.py`가 엑셀에서 계산하고 화면은 `engine.html`이 그린다.
- 작업 폴더의 `desk/`에 자료, 패널, 용어집, 검산 결과가 파일로 남고 `out/`에 화면과 내려받을 파일이 생긴다.

## 직접 써 보기

```bash
python3 kit/desk.py init                      # 지금 폴더에 desk.py 와 작업 폴더를 만든다
python3 desk.py start data/<엑셀>.xlsx         # 살펴보고 첫 화면을 만든다
python3 desk.py charts                        # 차트 47종 목록
python3 desk.py --help                        # 명령 전체
```
