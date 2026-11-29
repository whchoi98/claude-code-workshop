# -*- coding: utf-8 -*-
"""대시보드 화면을 브라우저로 볼 수 있게 작은 서버를 뒤에서 띄운다."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request


def _listening(port):
    probe = socket.socket()
    probe.settimeout(0.4)
    try:
        return probe.connect_ex(("127.0.0.1", port)) == 0
    finally:
        probe.close()


def _served_root(port):
    """그 포트에서 excel-desk 대시보드가 떠 있으면 그 대시보드의 폴더를, 아니면 None 을 돌려준다."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/state.json" % port, timeout=1.5) as reply:
            state = json.loads(reply.read().decode("utf-8"))
            return state.get("root") if state.get("app") == "excel-desk" else None
    except Exception:
        return None


def _hint(port, wanted):
    text = u"대시보드: 브라우저에서 code-server 주소 끝에 /proxy/%d/ 를 붙여 여세요. 내 컴퓨터에서 직접 실행했다면 http://127.0.0.1:%d/ 입니다." % (port, port)
    if port != wanted:
        text += u" (%d번은 다른 화면이 쓰고 있어 %d번으로 열었습니다)" % (wanted, port)
    return text


def serve(out_dir, port):
    """서버를 뒤에서 띄운다. 이 폴더의 대시보드가 이미 떠 있으면 그대로 둔다. (성공 여부, 안내 문장)을 돌려준다.
    그 포트를 다른 폴더의 대시보드나 다른 프로그램이 쓰고 있으면 다음 번호를 차례로 본다."""
    root = os.path.abspath(out_dir)
    for candidate in range(port, port + 10):
        if _listening(candidate):
            if _served_root(candidate) == root:
                return True, _hint(candidate, port)
            continue
        log = open(os.path.join(out_dir, ".server.log"), "a")
        subprocess.Popen(
            [sys.executable, "-m", "http.server", str(candidate), "--bind", "127.0.0.1", "--directory", out_dir],
            stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True,
        )
        for _ in range(20):
            time.sleep(0.15)
            if _listening(candidate):
                return True, _hint(candidate, port)
        return False, u"대시보드 서버를 켜지 못했습니다. %s 를 확인하세요." % os.path.join(out_dir, ".server.log")
    return False, u"%d번부터 %d번까지 포트를 모두 다른 프로그램이 쓰고 있습니다. 진행자에게 알려 주세요." % (port, port + 9)
