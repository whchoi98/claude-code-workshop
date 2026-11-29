---
name: start
description: 새 폴더에서 엑셀 조사를 시작할 수 있게 준비한다. 도구를 짧게 부르는 desk.py와 작업 폴더(data, desk, out)를 만든다. 플러그인을 설치한 뒤 새 폴더에서 처음 한 번 실행한다. "이 폴더 준비해 줘", "엑셀 조사 시작 준비" 같은 요청에 쓴다.
---

# 새 폴더 준비

1. 준비한다.
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/../../kit/desk.py" init
   ```
2. 엑셀을 읽을 수 있는지 확인한다.
   ```bash
   python3 desk.py doctor
   ```
   `openpyxl 없음`이 나오면 사용자에게 `python3 -m pip install --user openpyxl`을 터미널에서 실행해 달라고 안내한다.
3. 사용자에게 알린다. 엑셀을 `data/` 폴더에 두고 엑셀 살펴보기(`open` Skill)부터 시작하면 된다는 것, 회사 자료를 쓸 때는 회사의 자료 정책을 먼저 확인하라는 것을 적는다.

명령은 적힌 모양 그대로 하나씩 실행한다.
