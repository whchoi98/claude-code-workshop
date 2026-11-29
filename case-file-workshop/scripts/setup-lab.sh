#!/usr/bin/env bash
# 실습 서버 한 대를 Case File 캡스톤 상태로 만든다. 여러 번 실행해도 된다.
#   bash scripts/setup-lab.sh
# 참가자가 랩 가이드의 준비 1번에서 직접 실행한다. 진행자가 미리 실행해 두어도 된다.
# 하는 일: 플러그인 마켓플레이스와 작업 폴더를 홈에 복사하고 엑셀을 읽는 Python 라이브러리를 설치하고
#          excel-desk 플러그인을 설치하고 대시보드 화면을 켠다.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KIT_HOME="${KIT_HOME:-$HOME/desk-kit}"
LAB_HOME="${LAB_HOME:-$HOME/case-lab}"
KIT="$KIT_HOME/plugins/excel-desk/kit/desk.py"

stop() {
  echo
  echo "[중단] $1"
  echo "       이 화면을 그대로 두고 진행자를 불러 주세요."
  exit 1
}

have_libs() { python3 -c "import openpyxl" 2>/dev/null; }
pip_install() { python3 -m pip install --user --quiet "$@" openpyxl >/dev/null 2>&1; }

# pip 이 없는 서버에서만 쓴다. 관리자 권한을 암호 없이 쓸 수 있을 때만 시스템 패키지로 pip 을 넣는다.
system_pip() {
  local sudo=""
  [ "$(id -u)" -eq 0 ] || sudo="sudo -n"
  if command -v dnf >/dev/null 2>&1; then
    $sudo dnf install -y -q python3-pip
  elif command -v apt-get >/dev/null 2>&1; then
    $sudo apt-get update -qq && $sudo apt-get install -y -qq python3-pip
  else
    return 1
  fi
}

command -v python3 >/dev/null 2>&1 || stop "python3 이 없습니다."

echo "[1/5] 플러그인 마켓플레이스를 $KIT_HOME 에 둡니다"
rm -rf "$KIT_HOME"
mkdir -p "$(dirname "$KIT_HOME")"
cp -r "$HERE/marketplace" "$KIT_HOME"
find "$KIT_HOME" -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null || true

echo "[2/5] 작업 폴더를 $LAB_HOME 에 둡니다 (이미 만든 대시보드와 결과는 그대로 둡니다)"
mkdir -p "$LAB_HOME"
cp -r "$HERE/workspace/.claude" "$HERE/workspace/CLAUDE.md" "$HERE/workspace/data" "$LAB_HOME/"

echo "[3/5] Python 라이브러리를 확인합니다"
if ! have_libs; then
  echo "  openpyxl 을 설치합니다"
  if ! python3 -m pip --version >/dev/null 2>&1; then
    echo "  pip 이 없어 먼저 설치합니다"
    python3 -m ensurepip --user >/dev/null 2>&1 || system_pip >/dev/null 2>&1 || true
  fi
  # 둘째 시도는 배포판이 pip 설치를 막아 둔 서버(Ubuntu 23.04 이후 등)에서 내 홈에만 설치하는 방법이다.
  pip_install || pip_install --break-system-packages || true
fi
have_libs || stop "Python 라이브러리 openpyxl 을 설치하지 못했습니다."
python3 "$KIT" doctor

echo "[4/5] 도구가 샘플 엑셀을 읽는지 확인합니다"
TRY="$(mktemp -d)"
( cd "$TRY" && DESK_NO_SERVE=1 python3 "$KIT" init >/dev/null \
  && DESK_NO_SERVE=1 python3 desk.py start "$LAB_HOME/data/cs-tickets.xlsx" | grep "자료를 올렸습니다" ) \
  || stop "도구가 샘플 엑셀을 읽지 못했습니다."
rm -rf "$TRY"
( cd "$LAB_HOME" && python3 "$KIT" init >/dev/null )
mkdir -p "$LAB_HOME/out/samples"
cp "$LAB_HOME"/data/*.xlsx "$LAB_HOME/out/samples/"
BOARD="$( cd "$LAB_HOME" && python3 desk.py serve 2>/dev/null || true )"
[ -n "$BOARD" ] || BOARD="대시보드: Claude Code에서 엑셀을 열면 주소를 알려 줍니다."

echo "[5/5] excel-desk 플러그인을 설치합니다"
if command -v claude >/dev/null 2>&1; then
  claude plugin marketplace remove desk-kit >/dev/null 2>&1 || true
  if claude plugin marketplace add "$KIT_HOME" >/dev/null 2>&1 && claude plugin install excel-desk@desk-kit >/dev/null 2>&1; then
    echo "  excel-desk 플러그인을 설치했습니다"
  else
    echo "  [안내] 플러그인을 자동으로 설치하지 못했습니다. 아래 두 줄을 차례로 실행하세요."
    echo "    claude plugin marketplace add $KIT_HOME"
    echo "    claude plugin install excel-desk@desk-kit"
  fi
else
  stop "claude 명령을 찾지 못했습니다. Claude Code가 설치돼 있는지 확인이 필요합니다."
fi

echo
echo "준비가 끝났습니다. 랩 가이드의 다음 단계로 넘어가세요."
echo "  작업 폴더:  $LAB_HOME   (cd $LAB_HOME && claude)"
echo "  $BOARD"
