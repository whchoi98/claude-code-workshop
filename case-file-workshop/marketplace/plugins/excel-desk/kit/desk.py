#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""excel-desk 명령줄 도구. 엑셀 대장을 읽어 정리하고 눌러서 좁혀 보는 대시보드를 만든다.

  python3 desk.py start <엑셀>                 살펴보고 첫 화면을 만든다
  python3 desk.py look <엑셀> [--sheet 시트]   시트와 열을 살펴본다
  python3 desk.py values <엑셀> --col 열       한 열에 적힌 표기와 건수를 본다
  python3 desk.py sheet <엑셀> --sheet 시트    요약표나 표준 목록 같은 작은 시트를 표 그대로 본다
  python3 desk.py load <엑셀> [--col 열 --glossary 용어집.csv]   자료를 올린다(용어집을 주면 정리본)
  python3 desk.py pivot <자료> --rows 열 [--cols 열] [--measure 계산] [--where 조건]   숫자를 표로 본다
  python3 desk.py rows <자료> [--where 조건] [--cols 열,열]   줄을 그대로 본다(700줄까지)
  python3 desk.py panel <자료> <패널 이름> --type bar ...   대시보드에 패널을 넣거나 고친다
  python3 desk.py chart <자료> <패널 이름> --type sankey ...   차트 47종 가운데 하나를 패널로 넣거나 고친다
  python3 desk.py charts [종류]                차트 47종의 목록을 보거나 한 종류를 자세히 본다
  python3 desk.py panel-rm <자료> <패널 이름>  패널을 뺀다
  python3 desk.py pin "찾은 것 한 줄"          단서를 화면 위에 고정한다
  python3 desk.py cost "미션 이름" 0.42        조사 비용(달러)을 적는다
  python3 desk.py check <자료> [--summary-sheet 시트 --count-col 열] [--sample 표본.csv]   검산한다
  python3 desk.py export                       대시보드를 한 파일로 내보낸다(검산을 통과해야 한다)
  python3 desk.py recipe                       지금 대시보드를 다시 만드는 명령 목록을 본다
  python3 desk.py pack --name 이름 --skill 내-skill   내 Skill 과 조사원을 플러그인으로 묶는다
  python3 desk.py status | serve | init | doctor

계산(--measure): count(건수), sum:열, avg:열, rate:열=값(그 값인 줄의 비율)
날짜 열이 있으면 월별, 주별, 일별 이라는 이름으로 묶을 수 있다. 주별은 그 주 월요일 날짜다.
조건(--where): 열=값, 열!=값, 열>=값, 열<=값. 여러 번 쓰면 모두 만족하는 줄만 남는다.
"""
import argparse
import csv
import datetime
import glob
import io
import json
import math
import os
import re
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import site_server  # noqa: E402

DESK = "desk"
OUT = "out"
UNMAPPED = u"미분류"
DERIVED = (u"월별", u"주별", u"일별")
TYPES = ("number", "bar", "line", "heat")
CHART_LIB = "ztd-charts.js"
GALLERY = "charts.html"
DATE_RE = re.compile(r"^\s*(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})\s*일?\s*$")
OPS = ("!=", ">=", "<=", "=")


class Stop(Exception):
    """사용자에게 그대로 보여 줄 중단 사유."""


def say(text=u""):
    sys.stdout.write(text + "\n")


def num(value):
    if isinstance(value, float) and value != int(value):
        return u"{:,.1f}".format(value)
    return u"{:,}".format(int(value))


def now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def read_json(path, default=None):
    try:
        with io.open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (IOError, OSError, ValueError):
        return default


def write_json(path, value):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    temp = path + ".tmp"
    with io.open(temp, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False))
    os.replace(temp, path)


# ---------------------------------------------------------------- 엑셀 읽기

def need_openpyxl():
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        raise Stop(u"엑셀을 읽으려면 openpyxl 이 필요합니다. 다음을 실행하세요: python3 -m pip install --user openpyxl")


def parse_date(value):
    """날짜 칸이나 날짜처럼 적힌 글자를 2026-08-11 모양으로 바꾼다. 날짜가 아니면 None."""
    if isinstance(value, datetime.datetime):
        return value.date().isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, str):
        found = DATE_RE.match(value)
        if found:
            try:
                return datetime.date(int(found.group(1)), int(found.group(2)), int(found.group(3))).isoformat()
            except ValueError:
                return None
    return None


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def open_book(path):
    need_openpyxl()
    import openpyxl

    if not os.path.isfile(path):
        raise Stop(u"%s 파일이 없습니다. 경로를 확인하세요." % path)
    try:
        return openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as error:  # 손상된 파일, 엑셀이 아닌 파일
        raise Stop(u"%s 를 엑셀 파일로 읽지 못했습니다(%s)." % (path, error.__class__.__name__))


def sheet_rows(book, name):
    rows = [list(row) for row in book[name].iter_rows(values_only=True)]
    while rows and all(cell is None for cell in rows[-1]):
        rows.pop()
    return rows


def find_header(rows):
    """글자 칸이 가장 많은 줄을 머리글로 본다. 제목 줄이나 빈 줄이 위에 있어도 찾는다."""
    best, best_count = 0, -1
    for index, row in enumerate(rows[:15]):
        count = sum(1 for cell in row if isinstance(cell, str) and cell.strip())
        if count > best_count:
            best, best_count = index, count
    return best


def read_table(book, name):
    rows = sheet_rows(book, name)
    if not rows:
        return {"sheet": name, "header_row": 0, "columns": [], "rows": []}
    top = find_header(rows)
    keep = [index for index, cell in enumerate(rows[top]) if cell is not None and str(cell).strip()]
    columns = [str(rows[top][index]).strip() for index in keep]
    body = []
    for row in rows[top + 1:]:
        row = row + [None] * (len(rows[top]) - len(row))
        picked = [row[index] for index in keep]
        if any(cell is not None and str(cell).strip() for cell in picked):
            body.append(picked)
    return {"sheet": name, "header_row": top + 1, "columns": columns, "rows": body}


def column_kind(values):
    filled = [value for value in values if value is not None and str(value).strip() != ""]
    if not filled:
        return "text"
    dates = sum(1 for value in filled if parse_date(value))
    if dates >= 0.6 * len(filled):
        return "date"
    if sum(1 for value in filled if is_number(value)) >= 0.9 * len(filled):
        return "number"
    return "text"


def squash(text):
    return re.sub(r"[\s/·_\-]+", "", text).lower()


def hand_typed(table):
    """손으로 입력한 분류로 보이는 열(표기가 여러 가지이고 띄어쓰기만 다른 쌍이 있는 열)의 이름들."""
    found = []
    for index, name in enumerate(table["columns"]):
        texts = [str(row[index]).strip() for row in table["rows"] if isinstance(row[index], str) and row[index].strip()]
        unique = set(texts)
        if 4 <= len(unique) <= 120 and len(unique) < 0.5 * len(texts) and len(set(squash(value) for value in unique)) < len(unique):
            found.append(name)
    return found


def main_sheet(book):
    """대장으로 보이는 시트. 손으로 입력한 분류 열이 있는 시트를 먼저, 그다음 줄이 많은 시트를 고른다."""
    best, best_score = None, None
    for name in book.sheetnames:
        table = read_table(book, name)
        if len(table["columns"]) < 3:
            continue
        score = (1 if hand_typed(table) else 0, len(table["rows"]))
        if best_score is None or score > best_score:
            best, best_score = name, score
    if best is None:
        raise Stop(u"표로 읽을 수 있는 시트를 찾지 못했습니다.")
    return best


def pick_sheet(book, wanted):
    if wanted:
        if wanted not in book.sheetnames:
            raise Stop(u"「%s」 시트가 없습니다. 있는 시트: %s" % (wanted, ", ".join(book.sheetnames)))
        return wanted
    return main_sheet(book)


def describe(table):
    """열마다 종류, 고유값, 예시, 살펴볼 점을 정리한다."""
    notes, lines = [], []
    for index, name in enumerate(table["columns"]):
        values = [row[index] for row in table["rows"]]
        filled = [value for value in values if value is not None and str(value).strip() != ""]
        kind = column_kind(values)
        if kind == "date":
            parsed = [parse_date(value) for value in filled]
            good = sorted(value for value in parsed if value)
            texts = [value for value in filled if isinstance(value, str) and parse_date(value)]
            extra = u""
            if texts and len(texts) < len(good):
                extra = u"  (글자로 적힌 날짜 %s개, 예: %s)" % (num(len(texts)), texts[0])
                notes.append(u"「%s」 열의 날짜 표기가 두 가지입니다. 날짜 칸 %s개, 글자로 적힌 날짜 %s개. 올릴 때 한 가지로 맞춥니다."
                             % (name, num(len(good) - len(texts)), num(len(texts))))
            missing = len(values) - len(good)
            if missing:
                notes.append(u"「%s」 열에 날짜가 없는 줄이 %s개 있습니다. 소계나 빈 줄로 보이며 올릴 때 뺍니다." % (name, num(missing)))
            lines.append(u"  %-14s 날짜  %s ~ %s%s" % (name, good[0], good[-1], extra))
        elif kind == "number":
            numbers = [value for value in filled if is_number(value)]
            lines.append(u"  %-14s 숫자  %s ~ %s, 평균 %s" % (name, num(min(numbers)), num(max(numbers)),
                                                          num(round(sum(numbers) / float(len(numbers)), 1))))
        else:
            texts = [str(value).strip() for value in filled]
            unique = sorted(set(texts))
            groups = {}
            for value in unique:
                groups.setdefault(squash(value), []).append(value)
            twins = [group for group in groups.values() if len(group) > 1]
            mark = u""
            if 4 <= len(unique) <= 120 and len(unique) < 0.5 * len(texts):
                if twins:
                    mark = u"  ← 손으로 입력한 분류로 보임. 비슷한 표기가 섞여 있음 (예: %s)" % u" / ".join(twins[0][:3])
                    notes.append(u"「%s」 열은 표기가 %d가지입니다. 띄어쓰기만 다른 표기가 %d쌍 있고 뜻이 같은 다른 말도 있을 수 있습니다. "
                                 u"values 명령으로 전체 표기를 확인하세요." % (name, len(unique), len(twins)))
                elif len(unique) > 12:
                    mark = u"  ← 표기가 많음. 손으로 입력한 분류일 수 있음"
            sample = u", ".join(unique[:3]) if len(unique) > 3 else u", ".join(unique)
            lines.append(u"  %-14s 글자  고유값 %s  예: %s%s" % (name, num(len(unique)), sample, mark))
    return lines, notes


def cmd_look(args):
    book = open_book(args.file)
    say(u"파일: %s" % args.file)
    parts = []
    for name in book.sheetnames:
        table = read_table(book, name)
        parts.append(u"%s(%s줄, %d열)" % (name, num(len(table["rows"])), len(table["columns"])))
    say(u"시트 %d개: %s" % (len(book.sheetnames), u", ".join(parts)))
    name = pick_sheet(book, args.sheet)
    table = read_table(book, name)
    say(u"")
    say(u"살펴본 시트: %s  (머리글은 %d번째 줄, 자료 %s줄)" % (name, table["header_row"], num(len(table["rows"]))))
    lines, notes = describe(table)
    say(u"열:")
    for line in lines:
        say(line)
    if notes:
        say(u"살펴볼 점:")
        for note in notes:
            say(u"  - " + note)
    return 0


def cmd_values(args):
    book = open_book(args.file)
    table = read_table(book, pick_sheet(book, args.sheet))
    col = args.col or args.col_word
    if not col:
        raise Stop(u"--col 로 볼 열을 알려 주세요. 있는 열: %s" % u", ".join(table["columns"]))
    if col not in table["columns"]:
        raise Stop(u"「%s」 열이 없습니다. 있는 열: %s" % (col, u", ".join(table["columns"])))
    index = table["columns"].index(col)
    counts = {}
    for row in table["rows"]:
        if row[index] is not None and str(row[index]).strip():
            key = str(row[index]).strip()
            counts[key] = counts.get(key, 0) + 1
    ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    say(u"「%s」 시트 「%s」 열: 표기 %d가지, %s줄" % (table["sheet"], col, len(ordered), num(sum(counts.values()))))
    say(u"| 표기 | 건수 |")
    say(u"|---|---:|")
    for value, count in ordered[:300]:
        say(u"| %s | %s |" % (value, num(count)))
    if len(ordered) > 300:
        say(u"(표기가 많아 300가지만 보였습니다)")
    return 0


def cmd_sheet(args):
    """작은 시트를 표 그대로 보여 준다. 요약 시트나 표준 분류 시트를 볼 때 쓴다."""
    book = open_book(args.file)
    if not args.sheet:
        raise Stop(u"--sheet 로 볼 시트를 알려 주세요. 있는 시트: %s" % u", ".join(book.sheetnames))
    table = read_table(book, pick_sheet(book, args.sheet))
    rows = table["rows"][:60]
    say(u"「%s」 시트, %s줄%s" % (table["sheet"], num(len(table["rows"])), u" 가운데 60줄" if len(table["rows"]) > 60 else u""))
    say(u"| %s |" % u" | ".join(table["columns"]))
    say(u"|%s" % (u"---|" * len(table["columns"])))
    for row in rows:
        cells = []
        for value in row:
            if value is None:
                cells.append(u"")
            elif parse_date(value) and not isinstance(value, str):
                cells.append(parse_date(value))
            elif is_number(value):
                cells.append(num(value))
            else:
                cells.append(str(value))
        say(u"| %s |" % u" | ".join(cells))
    if len(table["rows"]) > 60:
        say(u"(큰 시트는 look 과 pivot 으로 보세요)")
    return 0


# ---------------------------------------------------------------- 자료(dataset)

def dataset_path(name):
    return os.path.join(DESK, "datasets", name + ".json")


def load_dataset(name):
    data = read_json(dataset_path(name))
    if data is None:
        have = [os.path.splitext(os.path.basename(path))[0] for path in glob.glob(os.path.join(DESK, "datasets", "*.json"))]
        raise Stop(u"「%s」 자료가 없습니다. %s" % (name, u"올린 자료: " + u", ".join(sorted(have)) if have
                                             else u"먼저 start 나 load 로 엑셀을 올리세요."))
    return data


def read_glossary(path):
    if not os.path.isfile(path):
        raise Stop(u"용어집 %s 파일이 없습니다." % path)
    pairs = {}
    with io.open(path, encoding="utf-8-sig", newline="") as handle:
        for index, row in enumerate(csv.reader(handle)):
            cells = [cell.strip() for cell in row]
            if len(cells) < 2 or not cells[0] or not cells[1]:
                continue
            if index == 0 and (u"표준" in cells[1] or cells[1].lower() == "standard"):
                continue
            pairs[cells[0]] = cells[1]
    if not pairs:
        raise Stop(u"용어집 %s 에서 읽은 줄이 없습니다. 한 줄에 「원래 표기,표준 표기」를 적습니다." % path)
    return pairs


def safe_name(text):
    name = re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", text).strip("-")
    if not name:
        raise Stop(u"이름에 쓸 수 있는 글자가 없습니다. 한글, 영문, 숫자, - 를 쓰세요.")
    return name


def build_dataset(args):
    book = open_book(args.file)
    sheet = pick_sheet(book, args.sheet)
    table = read_table(book, sheet)
    columns = table["columns"]
    kinds = [column_kind([row[index] for row in table["rows"]]) for index in range(len(columns))]
    date_col = args.date
    if date_col and date_col not in columns:
        raise Stop(u"날짜 열 「%s」 이 없습니다. 있는 열: %s" % (date_col, u", ".join(columns)))
    if not date_col:
        dates = [name for name, kind in zip(columns, kinds) if kind == "date"]
        date_col = dates[0] if dates else None
    if date_col:
        kinds[columns.index(date_col)] = "date"

    rows, skipped = [], 0
    for row in table["rows"]:
        clean = []
        for value, kind in zip(row, kinds):
            if kind == "date":
                clean.append(parse_date(value))
            elif kind == "number":
                clean.append(value if is_number(value) else None)
            else:
                clean.append(None if value is None or str(value).strip() == "" else str(value).strip())
        if date_col and clean[columns.index(date_col)] is None:
            skipped += 1
            continue
        rows.append(clean)

    tidy = None
    if args.glossary:
        if not args.col:
            raise Stop(u"용어집을 쓰려면 --col 로 정리할 열을 알려 주세요.")
        if args.col not in columns:
            raise Stop(u"정리할 열 「%s」 이 없습니다. 있는 열: %s" % (args.col, u", ".join(columns)))
        pairs = read_glossary(args.glossary)
        standards = set(pairs.values())
        at = columns.index(args.col)
        raw_name = args.col + u"(원본)"
        columns = columns[:at + 1] + [raw_name] + columns[at + 1:]
        kinds = kinds[:at + 1] + ["text"] + kinds[at + 1:]
        missing = {}
        for row in rows:
            raw = row[at]
            if raw is None:
                standard = None
            elif raw in pairs:
                standard = pairs[raw]
            elif raw in standards:
                standard = raw
            else:
                standard = UNMAPPED
                missing[raw] = missing.get(raw, 0) + 1
            row[at:at + 1] = [standard, raw]
        tidy = {"col": args.col, "raw": raw_name, "glossary": args.glossary, "terms": len(pairs),
                "standards": sorted(standards), "unmapped": sum(missing.values()),
                "unmapped_values": sorted(missing.items(), key=lambda pair: -pair[1])}

    name = safe_name(args.name or os.path.splitext(os.path.basename(args.file))[0])
    return {
        "name": name, "title": args.title or sheet, "file": args.file, "sheet": sheet, "date": date_col, "tidy": tidy,
        "columns": [{"name": column, "kind": kind} for column, kind in zip(columns, kinds)],
        "rows": rows, "skipped": skipped, "loaded": now(),
    }


def write_clean_book(data):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    book = Workbook()
    sheet = book.active
    sheet.title = u"정리본"
    names = [column["name"] for column in data["columns"]]
    sheet.append(names)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    date_at = [index for index, column in enumerate(data["columns"]) if column["kind"] == "date"]
    for row in data["rows"]:
        line = list(row)
        for index in date_at:
            if line[index]:
                line[index] = datetime.date(*[int(part) for part in line[index].split("-")])
        sheet.append(line)
    for index in date_at:
        for cell in list(sheet.columns)[index][1:]:
            cell.number_format = "yyyy-mm-dd"
    sheet.freeze_panes = "A2"
    terms = book.create_sheet(u"용어집")
    terms.append([u"원래 표기", u"표준 표기"])
    for raw, standard in sorted(read_glossary(data["tidy"]["glossary"]).items(), key=lambda pair: (pair[1], pair[0])):
        terms.append([raw, standard])
    path = os.path.join(OUT, u"%s-정리본.xlsx" % data["name"])
    os.makedirs(OUT, exist_ok=True)
    book.save(path)
    return path


def keep_sample(path):
    """올린 엑셀을 화면에서 내려받을 수 있게 out/samples 에 둔다."""
    folder = os.path.join(OUT, "samples")
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, os.path.basename(path))
    try:
        if os.path.abspath(path) != os.path.abspath(target):
            shutil.copyfile(path, target)
    except (IOError, OSError):
        pass


def report_load(data):
    say(u"[완료] 「%s」 자료를 올렸습니다: %s 시트 %s, %s줄, %d열" % (
        data["name"], data["file"], data["sheet"], num(len(data["rows"])), len(data["columns"])))
    if data["skipped"]:
        say(u"  날짜가 없는 줄 %s개는 뺐습니다(소계나 빈 줄로 보입니다)." % num(data["skipped"]))
    tidy = data["tidy"]
    if tidy:
        say(u"  「%s」 열을 용어집 %s 로 정리했습니다. 표준 표기 %d가지, 원래 표기는 「%s」 열에 남겼습니다." % (
            tidy["col"], tidy["glossary"], len(tidy["standards"]), tidy["raw"]))
        if tidy["unmapped"]:
            say(u"  [안내] 용어집에 없는 표기 %d가지, %s줄이 「%s」로 남았습니다:" % (
                len(tidy["unmapped_values"]), num(tidy["unmapped"]), UNMAPPED))
            for raw, count in tidy["unmapped_values"][:15]:
                say(u"    - %s (%s줄)" % (raw, num(count)))
            say(u"  용어집에 이 표기를 더한 뒤 같은 명령을 다시 실행하세요.")
        else:
            say(u"  용어집에 없는 표기는 없습니다.")


def cmd_load(args):
    data = build_dataset(args)
    write_json(dataset_path(data["name"]), data)
    keep_sample(args.file)
    report_load(data)
    if data["tidy"]:
        say(u"  정리본 엑셀: %s" % write_clean_book(data))
    publish()
    return 0


def cmd_start(args):
    cmd_look(args)
    say(u"")
    data = build_dataset(args)
    write_json(dataset_path(data["name"]), data)
    keep_sample(args.file)
    report_load(data)
    name = data["name"]
    for path in glob.glob(os.path.join(DESK, "panels", name + "--start-*.json")):
        os.remove(path)
    made = [put_panel(data, "start-1", {"type": "number", "title": u"전체 건수", "measure": "count"})]
    numbers = [column["name"] for column in data["columns"] if column["kind"] == "number"]
    flags = []
    for index, column in enumerate(data["columns"]):
        seen = set(row[index] for row in data["rows"] if row[index] is not None)
        if column["kind"] == "text" and seen and seen <= set([u"Y", u"N"]):
            flags.append(column["name"])
    for order, column in enumerate(numbers[:2], start=2):
        made.append(put_panel(data, "start-%d" % order, {"type": "number", "title": u"평균 " + column, "measure": "avg:" + column}))
    if flags:
        made.append(put_panel(data, "start-4", {"type": "number", "title": flags[0] + u" Y 비율",
                                                "measure": "rate:%s=Y" % flags[0]}))
    if data["date"]:
        made.append(put_panel(data, "start-5", {"type": "line", "title": u"월별 건수", "x": u"월별", "measure": "count",
                                                "size": "m"}))
        if flags:
            made.append(put_panel(data, "start-6", {"type": "line", "title": u"월별 %s Y 비율" % flags[0], "x": u"월별",
                                                    "measure": "rate:%s=Y" % flags[0], "size": "m"}))
    say(u"  첫 화면 패널 %d개를 넣었습니다: %s" % (len(made), u", ".join(made)))
    publish()
    return 0


# ---------------------------------------------------------------- 계산

def column_names(data):
    return [column["name"] for column in data["columns"]]


def known_columns(data):
    names = column_names(data)
    return names + [name for name in DERIVED if data["date"] and name not in names]


def getter(data, name):
    """줄에서 그 열의 값을 꺼내는 함수. 월별, 주별, 일별은 날짜 열에서 만든다."""
    names = column_names(data)
    if name in names:
        at = names.index(name)
        return lambda row: row[at]
    if name in DERIVED and data["date"]:
        at = names.index(data["date"])
        if name == u"월별":
            return lambda row: row[at][:7] if row[at] else None
        if name == u"일별":
            return lambda row: row[at]

        def week(row):
            if not row[at]:
                return None
            day = datetime.date(*[int(part) for part in row[at].split("-")])
            return (day - datetime.timedelta(days=day.weekday())).isoformat()

        return week
    raise Stop(u"「%s」 열이 없습니다. 쓸 수 있는 열: %s" % (name, u", ".join(known_columns(data))))


def parse_measure(data, text):
    text = text or "count"
    if text == "count":
        return {"kind": "count", "label": u"건수"}
    kind, _sep, rest = text.partition(":")
    if kind in ("sum", "avg") and rest:
        column = [c for c in data["columns"] if c["name"] == rest]
        if not column:
            raise Stop(u"계산에 쓸 「%s」 열이 없습니다. 쓸 수 있는 열: %s" % (rest, u", ".join(column_names(data))))
        if column[0]["kind"] != "number":
            raise Stop(u"「%s」 열은 숫자가 아니라서 더하거나 평균을 낼 수 없습니다." % rest)
        return {"kind": kind, "col": rest, "label": (u"합계 " if kind == "sum" else u"평균 ") + rest}
    if kind == "rate" and "=" in rest:
        column, value = rest.split("=", 1)
        getter(data, column)
        return {"kind": "rate", "col": column, "value": value, "label": u"%s=%s 비율(%%)" % (column, value)}
    raise Stop(u"계산 「%s」 을 알 수 없습니다. count, sum:열, avg:열, rate:열=값 가운데 하나를 쓰세요." % text)


def parse_where(data, items):
    out = []
    for item in items or []:
        for op in OPS:
            if op in item:
                column, value = item.split(op, 1)
                column, value = column.strip(), value.strip()
                getter(data, column)
                out.append({"col": column, "op": op, "value": value})
                break
        else:
            raise Stop(u"조건 「%s」 을 알 수 없습니다. 열=값, 열!=값, 열>=값, 열<=값 모양으로 쓰세요." % item)
    return out


def passes(data, where):
    tests = []
    for cond in where:
        get, op, want = getter(data, cond["col"]), cond["op"], cond["value"]

        def test(row, get=get, op=op, want=want):
            have = get(row)
            if have is None:
                return op == "!="
            text = str(have)
            if is_number(have):
                try:
                    left, right = float(have), float(want)
                    return {"=": left == right, "!=": left != right, ">=": left >= right, "<=": left <= right}[op]
                except ValueError:
                    pass
            return {"=": text == want, "!=": text != want, ">=": text >= want, "<=": text <= want}[op]

        tests.append(test)
    return lambda row: all(test(row) for test in tests)


def tenth(value):
    """10을 곱한 값을 소수 첫째 자리로 반올림한다. 화면(engine.html)의 Math.round 와 같게 5는 올린다."""
    return math.floor(value + 0.5) / 10.0


def measure_of(data, measure, rows):
    """화면의 agg 와 같은 순서로 계산해 도구가 말한 숫자와 화면의 숫자가 끝자리까지 같게 한다."""
    if measure["kind"] == "count":
        return len(rows)
    get = getter(data, measure["col"])
    if measure["kind"] == "rate":
        if not rows:
            return None
        return tenth(1000.0 * sum(1 for row in rows if str(get(row)) == measure["value"]) / len(rows))
    values = [get(row) for row in rows if is_number(get(row))]
    total = 0
    for value in values:
        total += value
    if measure["kind"] == "sum":
        return tenth(total * 10)
    return tenth(10 * total / len(values)) if values else None


def cmd_pivot(args):
    data = load_dataset(args.name)
    measure = parse_measure(data, args.measure)
    keep = passes(data, parse_where(data, args.where))
    rows = [row for row in data["rows"] if keep(row)]
    row_col = args.rows
    if args.raw and data["tidy"] and row_col == data["tidy"]["col"]:
        row_col = data["tidy"]["raw"]
    get_row = getter(data, row_col)
    groups = {}
    for row in rows:
        groups.setdefault(get_row(row), []).append(row)
    by_time = row_col in DERIVED
    keys = sorted(groups, key=lambda key: (key is None, key if by_time else -len(groups[key]), str(key)))
    if not by_time and measure["kind"] != "count":
        keys = sorted(groups, key=lambda key: -(measure_of(data, measure, groups[key]) or 0))
    shown = keys[:args.top]
    say(u"자료 「%s」, %s줄 (조건: %s), 계산: %s" % (
        data["name"], num(len(rows)), u", ".join(args.where) if args.where else u"없음", measure["label"]))
    if args.cols:
        get_col = getter(data, args.cols)
        col_keys = {}
        for row in rows:
            col_keys[get_col(row)] = col_keys.get(get_col(row), 0) + 1
        cols = sorted(col_keys, key=lambda key: (key is None, key if args.cols in DERIVED else -col_keys[key], str(key)))[:14]
        say(u"| %s \\ %s | %s | 전체 |" % (row_col, args.cols, u" | ".join(str(key) for key in cols)))
        say(u"|---|%s---:|" % (u"---:|" * len(cols)))
        for key in shown:
            cells = [measure_of(data, measure, [row for row in groups[key] if get_col(row) == col]) for col in cols]
            say(u"| %s | %s | %s |" % (key, u" | ".join(u"-" if cell is None else num(cell) for cell in cells),
                                      num(measure_of(data, measure, groups[key]) or 0)))
    else:
        say(u"| %s | %s |" % (row_col, measure["label"]))
        say(u"|---|---:|")
        for key in shown:
            value = measure_of(data, measure, groups[key])
            say(u"| %s | %s |" % (key, u"-" if value is None else num(value)))
        total = measure_of(data, measure, rows)
        say(u"| 전체 | %s |" % (u"-" if total is None else num(total)))
    if len(keys) > len(shown):
        say(u"(%d가지 가운데 위 %d가지만 보였습니다. --top 으로 늘릴 수 있습니다)" % (len(keys), len(shown)))
    return 0


def cmd_rows(args):
    """줄을 그대로 보여 준다. 집계한 표보다 길어서 꼭 필요할 때만 쓴다."""
    data = load_dataset(args.name)
    keep = passes(data, parse_where(data, args.where))
    names = [name.strip() for name in args.cols.split(",")] if args.cols else column_names(data)
    gets = [getter(data, name) for name in names]
    rows = [row for row in data["rows"] if keep(row)]
    shown = rows[:min(args.limit, 700)]
    say(u"자료 「%s」, 조건에 맞는 %s줄 가운데 %s줄" % (data["name"], num(len(rows)), num(len(shown))))
    say(u",".join(names))
    for row in shown:
        say(u",".join(u"" if get(row) is None else str(get(row)) for get in gets))
    if len(rows) > len(shown):
        say(u"(줄이 많아 %s줄만 보였습니다. 건수와 합계는 pivot 으로 확인하세요)" % num(len(shown)))
    return 0


# ---------------------------------------------------------------- 패널

def panel_path(dataset, panel_id):
    return os.path.join(DESK, "panels", "%s--%s.json" % (dataset, panel_id))


def put_panel(data, panel_id, spec):
    kind = spec.get("type")
    if kind not in TYPES:
        raise Stop(u"패널 종류 「%s」 을 알 수 없습니다. number(숫자 카드), bar(막대), line(선), heat(히트맵) 가운데 하나를 쓰세요. "
                   u"그 밖의 차트 47종은 python3 desk.py chart 로 넣습니다." % kind)
    need = {"number": [], "bar": ["group"], "line": ["x"], "heat": ["rows", "cols"]}[kind]
    for field in need:
        if not spec.get(field):
            raise Stop(u"%s 패널에는 --%s 이 필요합니다." % (kind, field))
    for field in ("group", "x", "series", "rows", "cols"):
        if spec.get(field):
            getter(data, spec[field])
    if kind == "line" and spec["x"] not in DERIVED:
        raise Stop(u"선 패널의 --x 는 월별, 주별, 일별 가운데 하나여야 합니다. 날짜 열이 없는 자료에는 선 패널을 쓸 수 없습니다.")
    measure = parse_measure(data, spec.get("measure"))
    where = parse_where(data, spec.get("where"))
    if not spec.get("title"):
        raise Stop(u"패널에는 --title 이 필요합니다.")
    old = read_json(panel_path(data["name"], panel_id), {})
    panel = {
        "id": panel_id, "dataset": data["name"], "type": kind, "title": spec["title"],
        "group": spec.get("group"), "x": spec.get("x"), "series": spec.get("series"), "rows": spec.get("rows"),
        "cols": spec.get("cols"), "measure": measure, "measure_text": spec.get("measure") or "count", "where": where,
        "where_text": spec.get("where") or [], "top": spec.get("top") or (12 if kind == "bar" else 6),
        "note": spec.get("note"), "by": spec.get("by"), "size": spec.get("size") or {"number": "s", "bar": "m", "line": "m", "heat": "l"}[kind],
        "made": old.get("made") or datetime.datetime.now().isoformat(), "changed": now(),
    }
    write_json(panel_path(data["name"], panel_id), panel)
    return panel_id


def cmd_panel(args):
    data = load_dataset(args.name)
    panel_id = safe_name(args.id)
    spec = {key: getattr(args, key) for key in ("type", "title", "group", "x", "series", "rows", "cols", "measure", "where",
                                               "top", "note", "by", "size")}
    existed = os.path.isfile(panel_path(data["name"], panel_id))
    put_panel(data, panel_id, spec)
    say(u"[완료] 「%s」 패널을 %s: %s" % (panel_id, u"고쳤습니다" if existed else u"넣었습니다", spec["title"]))
    publish()
    return 0


def cmd_panel_rm(args):
    path = panel_path(args.name, safe_name(args.id))
    if not os.path.isfile(path):
        raise Stop(u"「%s」 패널이 없습니다. status 로 패널 이름을 확인하세요." % args.id)
    os.remove(path)
    say(u"[완료] 「%s」 패널을 뺐습니다." % args.id)
    publish()
    return 0


def all_panels():
    panels = []
    for path in sorted(glob.glob(os.path.join(DESK, "panels", "*.json"))):
        panel = read_json(path)
        if panel:
            panels.append(panel)
    panels.sort(key=lambda panel: panel.get("made", ""))
    return panels


# ---------------------------------------------------------------- 차트(ztd-charts 47종)

BLANK = u"(빈 칸)"
OTHER = u"기타"
MELT_LABEL, MELT_VALUE = u"항목", u"값"
RAW_LIMIT = 5000
ORDERED_LIMIT = 400
CHART_TOP = 12
# 이름과 값 한 쌍을 받는 종류. 묶는 열 없이 계산만 여러 개 주면 계산마다 한 줄로 만든다.
LABEL_VALUE = ("pie", "donut", "funnel", "waffle", "pareto", "radialBar", "lollipop", "segmented", "waterfall")
# 두 기준이 만나는 칸을 모두 채워야 하는 종류. 줄이 없는 칸은 건수와 합계를 0으로 둔다.
GRID = ("line", "area", "stream", "bar", "skyline", "horizon", "heatmap", "bump", "slope", "radar", "cohort", "barRace",
        "sparkTable", "marimekko")
# 줄을 그대로 받는 종류.
RAW_FIRST = ("beeswarm", "ridgeline", "box", "histogram", "candlestick", "timeline")
# 한 줄 전체를 쓰는 편이 읽기 좋은 종류.
WIDE_PANELS = ("sankey", "calendar", "timeline", "horizon", "cohort", "sparkTable", "candlestick", "network", "tree",
               "parallel", "heatmap", "stream", "skyline", "barRace", "bump")
RAW_HINT = {
    "beeswarm": u"첫 숫자 열=value, 첫 글자 열=group",
    "ridgeline": u"첫 글자 열=group, 첫 숫자 열=value",
    "box": u"첫 글자 열=group, 첫 숫자 열=value",
    "histogram": u"첫 숫자 열=value, 글자 열이 있으면 group",
    "candlestick": u"날짜 열=x, 숫자 열 넷이 차례로 open, high, low, close, 다섯째 숫자 열=volume",
    "timeline": u"적은 순서대로 label, start, end, status",
}
_CATALOG = []


def catalog():
    if not _CATALOG:
        book = read_json(os.path.join(HERE, "charts.json"))
        if not book or not book.get("charts"):
            raise Stop(u"차트 목록(charts.json)을 찾지 못했습니다. excel-desk 플러그인을 다시 설치하세요.")
        _CATALOG.append(book)
    return _CATALOG[0]


def chart_def(kind):
    """종류 이름으로 차트 정의를 찾는다. 다른 이름(violin, 생키 …)과 한국어 이름도 받는다."""
    book = catalog()
    wanted = (kind or u"").strip()
    names = {}
    for one in book["charts"]:
        names[one["type"].lower()] = one
        names[one["name"]] = one
    for alias, target in book["aliases"].items():
        names.setdefault(alias.lower(), names[target.lower()])
    firsts = {}
    for one in book["charts"]:
        firsts.setdefault(one["name"].split(u" ")[0], []).append(one)
    for word, found in firsts.items():
        if len(found) == 1:
            names.setdefault(word, found[0])
    if wanted in names:
        return names[wanted]
    if wanted.lower() in names:
        return names[wanted.lower()]
    import difflib

    close = difflib.get_close_matches(wanted.lower(), [one["type"].lower() for one in book["charts"]], n=3, cutoff=0.5)
    hint = u" 비슷한 이름: %s." % u", ".join(names[name]["type"] for name in close) if close else u""
    raise Stop(u"차트 종류 「%s」 을 알 수 없습니다.%s 전체 목록은 python3 desk.py charts 로 봅니다." % (kind, hint))


def field_name(name):
    """표의 필드 이름. 점은 차트가 경로로 읽으므로 밑줄로 바꾼다."""
    return str(name).replace(".", "_")


def key_text(value):
    if value is None:
        return BLANK
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


def split_names(text):
    return [part.strip() for part in (text or u"").split(",") if part.strip()]


def column_kind_of(data, name):
    if name in DERIVED:
        return "date"
    for column in data["columns"]:
        if column["name"] == name:
            return column["kind"]
    return "text"


def key_plan(data, col, rows, measure, top):
    """한 열의 값을 어떤 순서로 놓고 어느 값을 「기타」로 묶을지 정한다. 날짜와 숫자는 작은 값부터, 글자는 계산이 큰 값부터 놓는다."""
    get = getter(data, col)
    buckets = {}
    for row in rows:
        buckets.setdefault(key_text(get(row)), []).append(row)
    kind = column_kind_of(data, col)
    if kind in ("date", "number"):
        def order(key):
            if key == BLANK:
                return (1, 0.0, key)
            try:
                return (0, float(key) if kind == "number" else 0.0, key)
            except ValueError:
                return (0, 0.0, key)

        keys = sorted(buckets, key=order)
        if len(keys) > ORDERED_LIMIT:
            raise Stop(u"「%s」 열은 값이 %d가지라서 차트 하나에 담기 어렵습니다. 날짜는 월별이나 주별로 묶거나 --where 로 기간을 좁히세요."
                       % (col, len(keys)))
        return keys, {}
    score = {}
    for key, part in buckets.items():
        value = measure_of(data, measure, part)
        score[key] = -1e18 if value is None else value
    keys = sorted(buckets, key=lambda key: (-score[key], key))
    lump = {}
    if top and len(keys) > top:
        for key in keys[top:]:
            lump[key] = OTHER
        keys = keys[:top] + ([] if OTHER in keys[:top] else [OTHER])
    return keys, lump


def chart_table(data, panel):
    """차트에 넘길 표(줄마다 필드 이름과 값)를 만든다. 화면(engine.html)의 chartTable 과 같은 규칙이다."""
    keep = passes(data, panel["where"])
    rows = [row for row in data["rows"] if keep(row)]
    info = {"rows": len(rows), "lumped": {}, "sampled": 0}
    consts = panel.get("consts") or {}
    if panel.get("raw"):
        gets = [getter(data, name) for name in panel["raw"]]
        fields = [field_name(name) for name in panel["raw"]]
        step = max(1, -(-len(rows) // RAW_LIMIT))
        picked = rows[::step]
        if step > 1:
            info["sampled"] = len(picked)
        table = []
        for row in picked:
            item = dict(zip(fields, [get(row) for get in gets]))
            item.update(consts)
            table.append(item)
        return table, info
    measures, fields, groups = panel["measures"], panel["mfields"], panel["rows"]
    if not groups:
        values = [measure_of(data, measure, rows) for measure in measures]
        if panel["chart"] in LABEL_VALUE:
            return [{MELT_LABEL: measure["label"], MELT_VALUE: value} for measure, value in zip(measures, values)], info
        item = dict(zip(fields, values))
        item.update(consts)
        return [item], info
    plans = [key_plan(data, col, rows, measures[0], panel.get("top")) for col in groups]
    for col, (_keys, lump) in zip(groups, plans):
        if lump:
            info["lumped"][col] = len(lump)
    gets = [getter(data, col) for col in groups]
    cells = {}
    for row in rows:
        key = tuple(plan[1].get(key_text(get(row)), key_text(get(row))) for get, plan in zip(gets, plans))
        cells.setdefault(key, []).append(row)
    combos = [()]
    for keys, _lump in plans:
        combos = [combo + (key,) for combo in combos for key in keys]
    fill = panel["chart"] in GRID
    names = [field_name(col) for col in groups]
    if panel.get("wide"):
        table = []
        for first in plans[0][0]:
            item = {names[0]: first}
            for second in plans[1][0]:
                part = cells.get((first, second), [])
                item[field_name(second)] = measure_of(data, measures[0], part) if part or fill else None
            item.update(consts)
            table.append(item)
        return table, info
    table = []
    for combo in combos:
        part = cells.get(combo, [])
        if not part and not fill:
            continue
        item = dict(zip(names, combo))
        for name, measure in zip(fields, measures):
            item[name] = measure_of(data, measure, part)
        item.update(consts)
        table.append(item)
    return table, info


def table_fields(table):
    fields = []
    for item in table[:200]:
        for name in item:
            if name not in fields:
                fields.append(name)
    return fields


def default_encoding(kind, groups, values, raw=None, wide_keys=None):
    """--set 을 쓰지 않았을 때의 연결. groups 는 묶은 열, values 는 계산과 상수 필드, raw 는 [(열, 종류)]."""
    g = list(groups) + [None] * 3
    m = list(values) + [None] * 5
    options = {}
    if raw is not None:
        order = [name for name, _kind in raw] + [None] * 5
        numbers = [name for name, column in raw if column == "number"] + [None] * 6
        texts = [name for name, column in raw if column != "number"] + [None] * 4
        table = {
            "scatter": {"x": numbers[0], "y": numbers[1], "series": texts[0]},
            "bubble": {"x": numbers[0], "y": numbers[1], "size": numbers[2], "label": texts[0]},
            "beeswarm": {"value": numbers[0], "group": texts[0], "label": texts[1]},
            "ridgeline": {"group": texts[0], "value": numbers[0]},
            "box": {"group": texts[0], "value": numbers[0]},
            "histogram": {"value": numbers[0], "group": texts[0]},
            "candlestick": {"x": texts[0], "open": numbers[0], "high": numbers[1], "low": numbers[2], "close": numbers[3],
                            "volume": numbers[4]},
            "timeline": {"label": order[0], "start": order[1], "end": order[2], "status": order[3]},
            "parallel": {"label": texts[0]},
            "symbolMap": {"lon": numbers[0], "lat": numbers[1], "size": numbers[2], "label": texts[0]},
            "tree": {"group": texts[0], "label": texts[1], "value": numbers[0]},
            "sankey": {"dimensions": [name for name in texts if name]},
            "sparkline": {"x": texts[0], "y": numbers[0]},
            "calendar": {"date": texts[0], "value": numbers[0]},
        }
        encoding = table.get(kind, {})
        if kind == "parallel":
            options["dimensions"] = [name for name in numbers if name]
        return dict((channel, name) for channel, name in encoding.items() if name), options
    many = [name for name in values if name]
    if kind in LABEL_VALUE:
        encoding = {"label": g[0] or MELT_LABEL, "value": m[0] if g[0] else MELT_VALUE}
    elif kind in ("treemap", "sunburst", "tree"):
        encoding = {"group": g[0], "label": g[1], "value": m[0]} if g[1] else {"label": g[0], "value": m[0]}
    elif kind == "marimekko":
        encoding = {"x": g[0], "series": g[1], "value": m[0]}
    elif kind == "heatmap":
        encoding = {"y": g[0], "x": g[1], "value": m[0]}
    elif kind == "radar":
        encoding = {"axis": g[0], "series": g[1], "value": m[0] if g[1] or len(many) < 2 else many}
    elif kind == "bubble":
        encoding = {"label": g[0], "x": m[0], "y": m[1], "size": m[2]}
    elif kind == "scatter":
        encoding = {"label": g[0], "x": m[0], "y": m[1], "series": g[1]}
    elif kind in ("line", "area", "stream", "bar", "skyline", "horizon"):
        encoding = {"x": g[0], "y": m[0] if g[1] or len(many) < 2 else many, "series": g[1]}
    elif kind == "gauge":
        encoding = {"value": m[0], "target": m[1]}
    elif kind == "bullet":
        encoding = {"label": g[0], "value": m[0], "target": m[1]}
    elif kind == "sparkline":
        encoding = {"x": g[0], "y": m[0]}
    elif kind == "slope":
        encoding = {"x": g[0], "label": g[1], "value": m[0]}
    elif kind == "dumbbell":
        if wide_keys:
            encoding = {"label": g[0], "start": wide_keys[0], "end": wide_keys[-1]}
            options["labels"] = [wide_keys[0], wide_keys[-1]]
        else:
            encoding = {"label": g[0], "start": m[0], "end": m[1]}
    elif kind == "sankey":
        encoding = {"dimensions": list(groups), "value": m[0]} if g[2] else {"source": g[0], "target": g[1], "value": m[0]}
    elif kind in ("chord", "network", "flowMap"):
        encoding = {"source": g[0], "target": g[1], "value": m[0]}
    elif kind == "calendar":
        encoding = {"date": g[0], "value": m[0]}
    elif kind == "bump":
        encoding = {"x": g[0], "series": g[1], "value": m[0]}
    elif kind == "parallel":
        encoding = {"label": g[0]}
        options["dimensions"] = many
    elif kind in ("tileMap", "choropleth"):
        encoding = {"region": g[0], "value": m[0]}
    elif kind == "symbolMap":
        encoding = {"region": g[0], "size": m[0]}
    elif kind == "barRace":
        encoding = {"frame": g[0], "label": g[1], "value": m[0]}
    elif kind == "sparkTable":
        encoding = {"x": g[0], "label": g[1], "value": m[0], "target": m[1]}
    elif kind == "cohort":
        encoding = {"cohort": g[0], "period": g[1], "value": m[0], "size": m[1]}
    elif kind in ("beeswarm", "ridgeline", "box"):
        encoding = {"group": g[0], "value": m[0]}
    elif kind == "histogram":
        encoding = {"value": m[0]}
    else:
        encoding = {}
    return dict((channel, name) for channel, name in encoding.items() if name), options


def parse_option(one, name, text):
    """--opt 이름=값 의 값을 그 옵션의 종류에 맞게 읽는다."""
    known = dict((option["name"], option) for option in catalog()["common"])
    known.update((option["name"], option) for option in one["options"])
    if name not in known:
        import difflib

        close = difflib.get_close_matches(name, list(known), n=3, cutoff=0.5)
        raise Stop(u"%s 차트에는 「%s」 옵션이 없습니다.%s 쓸 수 있는 옵션은 python3 desk.py charts %s 로 봅니다."
                   % (one["type"], name, u" 비슷한 이름: %s." % u", ".join(close) if close else u"", one["type"]))
    kind = known[name]["type"]
    if kind == "string":
        return text
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if kind == "number":
        if not is_number(value):
            raise Stop(u"「%s」 옵션에는 숫자를 적습니다. 받은 값: %s" % (name, text))
        return value
    if kind == "boolean":
        if not isinstance(value, bool):
            raise Stop(u"「%s」 옵션에는 true 나 false 를 적습니다. 받은 값: %s" % (name, text))
        return value
    if kind == "enum":
        choices = known[name].get("enum") or []
        if choices and text not in choices:
            raise Stop(u"「%s」 옵션에는 %s 가운데 하나를 적습니다. 받은 값: %s" % (name, u", ".join(choices), text))
        return text
    if value is not None and not (kind == "highlight" and isinstance(value, bool)):
        return value
    if kind == "array":
        return split_names(text)
    return text


def check_encoding(one, encoding, table):
    channels = dict((channel["name"], channel) for channel in one["encoding"])
    fields = table_fields(table)
    for channel, picked in encoding.items():
        if channel not in channels:
            raise Stop(u"%s 차트에는 「%s」 자리가 없습니다. 있는 자리: %s" % (one["type"], channel, u", ".join(channels)))
        for name in picked if isinstance(picked, list) else [picked]:
            if name not in fields:
                raise Stop(u"「%s」 자리에 연결한 「%s」 필드가 표에 없습니다. 표에 있는 필드: %s" % (channel, name, u", ".join(fields)))
            if channels[channel]["type"] == "number":
                seen = [item.get(name) for item in table if item.get(name) is not None]
                if seen and not is_number(seen[0]):
                    raise Stop(u"「%s」 필드는 숫자가 아니라서 %s 자리에 쓸 수 없습니다. 숫자 필드를 연결하세요." % (name, channel))
    missing = [name for name, channel in channels.items() if channel["required"] and name not in encoding]
    if one["type"] == "sankey" and not ("dimensions" in encoding or ("source" in encoding and "target" in encoding)):
        missing = ["source", "target"]
    if missing:
        raise Stop(u"%s 차트의 %s 자리가 비어 있습니다. %s 표에 있는 필드: %s"
                   % (one["type"], u", ".join(missing), chart_hint(one["type"]), u", ".join(fields)))


def chart_hint(kind):
    """그 종류에 무엇을 주면 되는지 한 줄로."""
    if kind in RAW_HINT:
        return u"기본 연결(--raw \"열,열\" 로 줄을 그대로 줄 때): %s. 다르게 연결하려면 --set 자리=필드 를 씁니다." % RAW_HINT[kind]
    encoding, options = default_encoding(kind, [u"--rows 의 열", u"--cols 의 열"], [u"첫째 계산", u"둘째 계산", u"셋째 계산"])
    if not encoding:
        return u"--set 자리=필드 로 연결합니다."
    text = u"기본 연결: %s." % u", ".join(u"%s=%s" % (channel, name) for channel, name in encoding.items())
    if "dimensions" in options:
        text += u" 계산을 여러 개 주면 계산마다 축이 하나씩 생깁니다."
    if kind in LABEL_VALUE:
        text += u" --rows 없이 계산만 여러 개 주면 계산마다 한 줄이 됩니다."
    if kind == "sankey":
        text += u" --rows 에 열을 세 개 적으면 세 단계로 이어집니다."
    if kind == "dumbbell":
        text += u" --cols 를 주면 그 열의 첫 값과 끝 값을 잇습니다."
    return text


def put_chart(data, panel_id, spec):
    one = chart_def(spec.get("type"))
    kind = one["type"]
    if not spec.get("title"):
        raise Stop(u"차트 패널에는 --title 이 필요합니다.")
    groups = split_names(spec.get("rows")) + split_names(spec.get("cols"))
    raw = split_names(spec.get("raw"))
    texts = spec.get("measure") or []
    if raw and (groups or texts):
        raise Stop(u"--raw 는 줄을 그대로 쓰는 방법이라 --rows, --cols, --measure 와 함께 쓰지 않습니다.")
    if len(groups) > 3:
        raise Stop(u"묶는 열은 세 개까지 쓸 수 있습니다. 받은 열: %s" % u", ".join(groups))
    if len(set(groups)) < len(groups) or len(set(raw)) < len(raw):
        raise Stop(u"같은 열을 두 번 적었습니다.")
    for name in groups + raw:
        getter(data, name)
    measures = [parse_measure(data, text) for text in texts] if not raw else []
    if not raw and not measures:
        measures = [parse_measure(data, "count")]
    taken = [field_name(name) for name in groups]
    fields = []
    for measure in measures:
        name = field_name(measure["label"])
        if name in taken or name in fields:
            name += u"(계산)"
        if name in fields:
            raise Stop(u"같은 계산을 두 번 적었습니다: %s" % measure["label"])
        fields.append(name)
    consts = {}
    for item in spec.get("const") or []:
        name, sep, text = item.partition("=")
        try:
            consts[field_name(name.strip())] = float(text) if "." in text else int(text)
        except ValueError:
            sep = u""
        if not sep or not name.strip():
            raise Stop(u"--const 는 이름=숫자 모양으로 적습니다. 예: --const 목표=10. 받은 값: %s" % item)
    wide = bool(spec.get("wide")) or (kind == "dumbbell" and len(groups) == 2 and len(measures) == 1)
    if wide and len(groups) != 2:
        raise Stop(u"--wide 는 묶는 열이 두 개일 때 씁니다. 둘째 열의 값이 필드가 됩니다.")
    top = spec.get("top")
    if top is not None and top < 1:
        raise Stop(u"--top 은 1 이상이어야 합니다.")
    old = read_json(panel_path(data["name"], panel_id), {})
    panel = {
        "id": panel_id, "dataset": data["name"], "type": "chart", "chart": kind, "name": one["name"], "title": spec["title"],
        "rows": groups, "raw": raw, "measures": measures, "mfields": fields, "consts": consts, "wide": wide,
        "top": top if top is not None else (None if raw else CHART_TOP), "where": parse_where(data, spec.get("where")),
        "note": spec.get("note"), "by": spec.get("by"), "size": spec.get("size") or ("l" if kind in WIDE_PANELS else "m"),
        "made": old.get("made") or datetime.datetime.now().isoformat(), "changed": now(),
        "args": dict((key, spec.get(key)) for key in ("type", "title", "rows", "cols", "raw", "measure", "where", "top", "wide",
                                                      "set", "opt", "const", "highlight", "note", "by", "size")),
    }
    table, info = chart_table(data, panel)
    if not table:
        raise Stop(u"조건에 맞는 줄이 없어 차트를 그릴 수 없습니다. --where 를 확인하세요.")
    if raw:
        encoding, options = default_encoding(kind, [], [], raw=[(field_name(name), column_kind_of(data, name)) for name in raw])
    else:
        wide_keys = [name for name in table_fields(table) if name != field_name(groups[0]) and name not in consts] if wide else None
        encoding, options = default_encoding(kind, [field_name(name) for name in groups], fields + sorted(consts),
                                             wide_keys=wide_keys)
    for item in spec.get("set") or []:
        channel, sep, text = item.partition("=")
        if not sep or not text.strip():
            raise Stop(u"--set 은 자리=필드 모양으로 적습니다. 예: --set label=\"담당 센터\". 받은 값: %s" % item)
        multi = [channel_def for channel_def in one["encoding"] if channel_def["name"] == channel.strip() and channel_def["multi"]]
        names = [field_name(name) for name in split_names(text)]
        encoding[channel.strip()] = names if multi and len(names) > 1 else field_name(text.strip())
    for item in spec.get("opt") or []:
        name, sep, text = item.partition("=")
        if not sep:
            raise Stop(u"--opt 는 이름=값 모양으로 적습니다. 예: --opt unit=건. 받은 값: %s" % item)
        options[name.strip()] = parse_option(one, name.strip(), text.strip())
    if spec.get("highlight"):
        options["highlight"] = parse_option(one, "highlight", spec["highlight"].strip())
    if measures and measures[0]["kind"] == "rate" and kind != "radialBar" and "unit" not in options and "format" not in options:
        options["unit"] = "%"
    check_encoding(one, encoding, table)
    if raw:
        desc = u"원본 줄의 %s" % u", ".join(raw)
    elif groups:
        desc = u"%s별 %s" % (u", ".join(groups), u", ".join(measure["label"] for measure in measures))
    else:
        desc = u", ".join(measure["label"] for measure in measures)
    if spec.get("where"):
        desc += u", 조건 %s" % u", ".join(spec["where"])
    panel.update({"encoding": encoding, "options": options, "desc": desc})
    write_json(panel_path(data["name"], panel_id), panel)
    return panel, table, info


def spread_summary(panel, table):
    """줄을 그대로 넘긴 분포 차트는 줄 대신 묶음마다 건수, 가장 작은 값, 중앙값, 가장 큰 값, 평균을 보여 준다."""
    value, group = panel["encoding"].get("value"), panel["encoding"].get("group")
    if not panel["raw"] or not isinstance(value, str):
        return []
    buckets = {}
    for item in table:
        if is_number(item.get(value)):
            buckets.setdefault(key_text(item.get(group)) if group else u"전체", []).append(item[value])
    if not buckets:
        return []

    def middle(numbers):
        ordered = sorted(numbers)
        half = len(ordered) // 2
        return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2.0

    lines = [u"| %s | 건수 | 가장 작은 값 | 중앙값 | 가장 큰 값 | 평균 |" % (group or u"묶음"), u"|---|---:|---:|---:|---:|---:|"]
    for key in sorted(buckets, key=lambda name: (-middle(buckets[name]), name)):
        numbers = buckets[key]
        lines.append(u"| %s | %s | %s | %s | %s | %s |" % (key, num(len(numbers)), num(min(numbers)), num(tenth(10 * middle(numbers))),
                                                    num(max(numbers)), num(tenth(10 * sum(numbers) / len(numbers)))))
    return lines


def cmd_chart(args):
    data = load_dataset(args.name)
    panel_id = safe_name(args.id)
    spec = dict((key, getattr(args, key)) for key in ("type", "title", "rows", "cols", "raw", "measure", "where", "top", "wide",
                                                      "set", "opt", "const", "highlight", "note", "by", "size"))
    existed = os.path.isfile(panel_path(data["name"], panel_id))
    panel, table, info = put_chart(data, panel_id, spec)
    say(u"[완료] 「%s」 차트 패널을 %s: %s (%s %s)" % (panel_id, u"고쳤습니다" if existed else u"넣었습니다", panel["title"],
                                                panel["chart"], panel["name"]))
    say(u"  연결: %s" % u", ".join(u"%s=%s" % (channel, u"+".join(name) if isinstance(name, list) else name)
                                  for channel, name in panel["encoding"].items()))
    say(u"  표 %s줄 (조건에 맞는 %s줄에서 %s)" % (num(len(table)), num(info["rows"]), u"그대로 가져옴" if panel["raw"] else u"계산"))
    for col, count in info["lumped"].items():
        say(u"  「%s」 열은 위 %d가지만 두고 나머지 %d가지를 「%s」로 묶었습니다. --top 으로 바꿀 수 있습니다." % (col, panel["top"], count, OTHER))
    if info["sampled"]:
        say(u"  줄이 많아 고르게 뽑은 %s줄만 그립니다." % num(info["sampled"]))
    fields = table_fields(table)
    summary = spread_summary(panel, table)
    if summary:
        for line in summary:
            say(line)
    else:
        say(u"| %s |" % u" | ".join(fields))
        say(u"|%s" % (u"---|" * len(fields)))
        for item in table[:12]:
            say(u"| %s |" % u" | ".join(u"-" if item.get(name) is None else num(item[name]) if is_number(item[name]) else str(item[name])
                                        for name in fields))
        if len(table) > 12:
            say(u"(%s줄 가운데 12줄만 보였습니다)" % num(len(table)))
    if panel["chart"] in ("pie", "donut", "waffle", "segmented") and len(table) > 6:
        say(u"[안내] %s는 항목이 여섯 개를 넘으면 읽기 어렵습니다. --top 으로 줄이거나 bar, lollipop, treemap 을 쓰세요." % panel["name"])
    publish()
    return 0


def cmd_charts(args):
    book = catalog()
    groups = dict((group["id"], group["name"]) for group in book["groups"])
    levels = dict((level["id"], level["name"]) for level in book["levels"])
    if not args.kind:
        say(u"차트 %d종 (%s %s). 왼쪽 이름을 chart 명령의 --type 에 씁니다. 한 종류를 자세히 보려면 python3 desk.py charts <종류>"
            % (len(book["charts"]), book["library"], book["version"]))
        for group in book["groups"]:
            say(u"[%s]" % group["name"])
            for one in book["charts"]:
                if one["group"] == group["id"]:
                    need = u", ".join(channel["name"] for channel in one["encoding"] if channel["required"])
                    say(u"  %-12s %s: %s%s" % (one["type"], one["name"], one["summary"], u" (꼭 필요한 자리: %s)" % need if need else u""))
        say(u"화면에서 모양을 보려면 대시보드 오른쪽 위의 「차트 47종」 단추를 누릅니다.")
        return 0
    one = chart_def(args.kind)
    say(u"%s  %s  [%s, %s]" % (one["type"], one["name"], groups.get(one["group"], one["group"]), levels.get(one["level"], one["level"])))
    say(u"  %s" % one["summary"])
    say(u"  쓸 때: %s" % one["useWhen"])
    say(u"  피할 때: %s" % one["avoidWhen"])
    say(u"자리 (--set 자리=필드)")
    for channel in one["encoding"]:
        say(u"  %-11s %s%s%s" % (channel["name"], u"꼭 필요. " if channel["required"] else u"", u"여러 개 가능. " if channel["multi"] else u"",
                               channel["description"]))
    say(chart_hint(one["type"]))
    say(u"옵션 (--opt 이름=값)")
    for option in one["options"]:
        extra = u" (%s)" % u", ".join(option["enum"]) if option.get("enum") else u""
        default = u" 기본 %s" % json.dumps(option["default"], ensure_ascii=False) if "default" in option else u""
        say(u"  %-15s %s%s%s" % (option["name"], option["description"], extra, default))
    say(u"  공통: %s" % u", ".join(option["name"] for option in book["common"]))
    if one["type"] == "timeline":
        sample = u'--raw "<이름 열>,<시작 열>,<끝 열>"'
    elif one["type"] in RAW_FIRST:
        sample = u'--raw "<열>,<열>"'
    elif one["type"] == "gauge":
        sample = u'--measure "<계산>" --const 목표=<숫자>'
    elif one["type"] == "dumbbell" or u"둘째" in default_encoding(one["type"], [u"첫째", u"둘째"], [u"m"])[0].values():
        sample = u'--rows "<열>" --cols "<열>"'
    else:
        sample = u'--rows "<열>"'
    say(u"예: python3 desk.py chart <자료 이름> <패널 이름> --type %s --title \"<제목>\" %s --note \"<읽어 낸 것 한 줄>\"" % (one["type"], sample))
    return 0


# ---------------------------------------------------------------- 단서, 비용

def cmd_pin(args):
    path = os.path.join(DESK, "pins.json")
    pins = read_json(path, [])
    if args.rm:
        if not 1 <= args.rm <= len(pins):
            raise Stop(u"%d번 단서가 없습니다. 지금 단서는 %d개입니다." % (args.rm, len(pins)))
        gone = pins.pop(args.rm - 1)
        say(u"[완료] 단서를 뺐습니다: %s" % gone["text"])
    else:
        if not args.text:
            raise Stop(u"고정할 문장을 적어 주세요.")
        pins.append({"text": args.text.strip()[:140], "time": now()})
        say(u"[완료] 단서 %d번으로 고정했습니다." % len(pins))
    write_json(path, pins)
    publish()
    return 0


def cmd_cost(args):
    path = os.path.join(DESK, "cost.json")
    items = [item for item in read_json(path, []) if item["label"] != args.label]
    if args.usd < 0:
        raise Stop(u"비용은 0 이상이어야 합니다.")
    items.append({"label": args.label, "usd": round(args.usd, 4), "note": args.note, "time": now()})
    write_json(path, items)
    say(u"[완료] 조사 비용을 적었습니다: %s %.2f달러 (지금까지 %d줄, 가장 큰 값 %.2f달러)" % (
        args.label, args.usd, len(items), max(item["usd"] for item in items)))
    publish()
    return 0


# ---------------------------------------------------------------- 검산

def check_path(name):
    return os.path.join(DESK, "checks", name + ".json")


def cmd_check(args):
    data = load_dataset(args.name)
    saved = read_json(check_path(data["name"]), {})
    config = dict(saved.get("config") or {})
    for field in ("summary_sheet", "count_col", "sample", "id_col"):
        if getattr(args, field):
            config[field] = getattr(args, field)
    rules = []

    if config.get("summary_sheet"):
        book = open_book(data["file"])
        if config["summary_sheet"] not in book.sheetnames:
            raise Stop(u"요약 시트 「%s」 가 %s 에 없습니다. 있는 시트: %s" % (config["summary_sheet"], data["file"], u", ".join(book.sheetnames)))
        table = read_table(book, config["summary_sheet"])
        count_col = config.get("count_col")
        if not count_col or count_col not in table["columns"]:
            raise Stop(u"--count-col 로 건수 열을 알려 주세요. 요약 시트의 열: %s" % u", ".join(table["columns"]))
        ledger = main_sheet(book)
        if data["sheet"] != ledger:
            # 요약 시트는 대장을 집계한 표다. 같은 파일의 다른 시트(예: 일일 물량)를 올린 자료와는 줄 수가 다른 것이 정상이다.
            rules.append({"label": u"월별 건수가 요약 시트와 같다", "ok": True, "skipped": True,
                          "detail": u"요약 시트는 대장 시트 「%s」 를 집계한 표라서 「%s」 시트와는 맞춰 보지 않음" % (ledger, data["sheet"])})
        else:
            if not data["date"]:
                raise Stop(u"날짜 열이 없는 자료는 월별 건수를 맞춰 볼 수 없습니다.")
            month = getter(data, u"월별")
            mine = {}
            for row in data["rows"]:
                mine[month(row)] = mine.get(month(row), 0) + 1
            at = table["columns"].index(count_col)
            wrong, total = [], 0
            for row in table["rows"]:
                label = str(row[0]).strip()[:7]
                want = row[at]
                if not is_number(want):
                    continue
                total += 1
                if mine.get(label, 0) != int(want):
                    wrong.append(u"%s 요약 %s건, 대장 %s건" % (label, num(want), num(mine.get(label, 0))))
            rules.append({"label": u"월별 건수가 요약 시트와 같다", "ok": not wrong,
                          "detail": u"; ".join(wrong[:6]) if wrong else u"%d개 달 모두 일치" % total})
    else:
        rules.append({"label": u"월별 건수가 요약 시트와 같다", "ok": True, "skipped": True,
                      "detail": u"요약 시트를 알려 주지 않아 건너뜀"})

    tidy = data["tidy"]
    if tidy:
        left = u", ".join(u"%s(%s줄)" % (raw, num(count)) for raw, count in tidy["unmapped_values"][:5])
        rules.append({"label": u"%s 표기가 하나도 없다" % UNMAPPED, "ok": tidy["unmapped"] == 0,
                      "detail": u"모든 표기가 용어집에 있음" if tidy["unmapped"] == 0
                      else u"%s줄이 %s: %s" % (num(tidy["unmapped"]), UNMAPPED, left)})
    else:
        typed = hand_typed({"columns": column_names(data), "rows": data["rows"]})
        if typed:
            rules.append({"label": u"%s 표기가 하나도 없다" % UNMAPPED, "ok": False,
                          "detail": u"아직 용어집으로 정리하지 않음(손으로 입력한 열: %s)" % u", ".join(typed)})
        else:
            rules.append({"label": u"%s 표기가 하나도 없다" % UNMAPPED, "ok": True, "skipped": True,
                          "detail": u"손으로 입력한 분류 열이 없어 건너뜀"})

    if config.get("sample"):
        if not os.path.isfile(config["sample"]):
            raise Stop(u"표본 파일 %s 가 없습니다." % config["sample"])
        if not tidy:
            rules.append({"label": u"표본 정답과 같다", "ok": False, "detail": u"아직 용어집으로 정리하지 않음"})
        else:
            with io.open(config["sample"], encoding="utf-8-sig", newline="") as handle:
                lines = list(csv.reader(handle))
            head = [cell.strip() for cell in lines[0]]
            id_col = config.get("id_col") or head[0]
            if id_col not in column_names(data):
                raise Stop(u"표본의 첫 열 「%s」 이 자료에 없습니다. --id-col 로 줄을 구분하는 열을 알려 주세요." % id_col)
            get_id, get_value = getter(data, id_col), getter(data, tidy["col"])
            mine = dict((str(get_id(row)), get_value(row)) for row in data["rows"])
            wrong, total = [], 0
            for line in lines[1:]:
                if len(line) < 2 or not line[0].strip():
                    continue
                total += 1
                key, answer = line[0].strip(), line[-1].strip()
                if mine.get(key) != answer:
                    wrong.append(u"%s 정답 %s, 정리본 %s" % (key, answer, mine.get(key, u"없음")))
            rules.append({"label": u"표본 정답과 같다", "ok": not wrong,
                          "detail": u"표본 %d줄 가운데 %d줄 일치%s" % (total, total - len(wrong), u". 다른 줄: " + u"; ".join(wrong[:5]) if wrong else u"")})

    ok = all(rule["ok"] for rule in rules)
    write_json(check_path(data["name"]), {"config": config, "result": {
        "ok": ok, "rules": rules, "time": now(), "loaded": data["loaded"], "rows": len(data["rows"])}})
    say(u"[검산 통과] 「%s」 자료, %s줄" % (data["name"], num(len(data["rows"]))) if ok
        else u"[검산 불일치] 「%s」 자료에서 맞지 않는 곳이 있습니다" % data["name"])
    for rule in rules:
        mark = u"건너뜀" if rule.get("skipped") else (u"통과" if rule["ok"] else u"불일치")
        say(u"  - %s: %s (%s)" % (rule["label"], mark, rule["detail"]))
    if data["skipped"]:
        say(u"  참고: 날짜가 없는 줄 %s개는 올릴 때 뺐습니다." % num(data["skipped"]))
    if not ok:
        say(u"불일치가 남아 있으면 대시보드를 내보낼 수 없습니다. 원인을 고친 뒤 다시 검산하세요.")
    publish()
    return 0 if ok else 2


def check_state(data):
    saved = read_json(check_path(data["name"]), {})
    result = saved.get("result")
    if not result:
        return {"state": "none", "label": u"검산 전", "rules": []}
    if result.get("loaded") != data["loaded"]:
        return {"state": "stale", "label": u"자료가 바뀜, 다시 검산", "rules": result["rules"], "time": result["time"]}
    return {"state": "ok" if result["ok"] else "bad", "label": u"검산 통과" if result["ok"] else u"검산 불일치",
            "rules": result["rules"], "time": result["time"]}


# ---------------------------------------------------------------- 화면

def all_datasets():
    out = []
    for path in sorted(glob.glob(os.path.join(DESK, "datasets", "*.json")), key=os.path.getmtime):
        data = read_json(path)
        if data:
            out.append(data)
    out.sort(key=lambda data: data.get("first") or data["loaded"])
    return out


def build_state(only=None):
    datasets = [data for data in all_datasets() if only is None or data["name"] in only]
    names = set(data["name"] for data in datasets)
    files = []
    for folder, label in ((OUT, u"만든 파일"), (os.path.join(OUT, "samples"), u"샘플 엑셀")):
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                path = os.path.join(folder, name)
                if os.path.isfile(path) and name.rsplit(".", 1)[-1].lower() in ("xlsx", "zip", "html", "csv") and name not in ("index.html", GALLERY):
                    files.append({"name": name, "href": ("samples/" if folder != OUT else "") + name, "group": label,
                                  "size": os.path.getsize(path)})
    stamps = [os.path.getmtime(path) for path in glob.glob(os.path.join(DESK, "*.json")) + glob.glob(os.path.join(DESK, "*", "*.json"))]
    return {
        "app": "excel-desk",
        "root": os.path.abspath(OUT),
        "version": "%d-%d-%d" % (int(max(stamps or [0]) * 1000), len(stamps), len(files)),
        "datasets": [{"name": data["name"], "title": data["title"], "file": data["file"], "sheet": data["sheet"],
                      "date": data["date"], "tidy": {"col": data["tidy"]["col"], "raw": data["tidy"]["raw"],
                                                     "unmapped": data["tidy"]["unmapped"]} if data["tidy"] else None,
                      "columns": data["columns"], "rows": data["rows"], "skipped": data["skipped"],
                      "check": check_state(data)} for data in datasets],
        "panels": [dict((key, value) for key, value in panel.items() if key != "args")
                   for panel in all_panels() if panel["dataset"] in names],
        "gallery": GALLERY if os.path.isfile(os.path.join(OUT, GALLERY)) else None,
        "pins": read_json(os.path.join(DESK, "pins.json"), []),
        "cost": read_json(os.path.join(DESK, "cost.json"), []),
        "files": files,
    }


def engine_page(state=None):
    """대시보드 화면. state 를 주면 그 상태를 파일 안에 넣는다(내보내기). 차트 패널이 있으면 차트 묶음도 함께 넣는다."""
    with io.open(os.path.join(HERE, "engine.html"), encoding="utf-8") as handle:
        page = handle.read()
    library = ""
    if state is not None and any(panel.get("type") == "chart" for panel in state["panels"]):
        with io.open(os.path.join(HERE, CHART_LIB), encoding="utf-8") as handle:
            library = "<script>" + handle.read().replace("</script", "<\\/script") + "</script>"
    page = page.replace("<!--__ZTD__-->", library, 1)
    inline = "null" if state is None else json.dumps(state, ensure_ascii=False).replace("<", "\\u003c")
    return page.replace("/*__STATE__*/null", inline, 1)


def copy_assets():
    """차트 묶음과 차트 47종 화면을 out/ 에 둔다. 크기가 같으면 다시 쓰지 않는다."""
    for source, target in ((CHART_LIB, CHART_LIB), ("gallery.html", GALLERY)):
        origin, copy = os.path.join(HERE, source), os.path.join(OUT, target)
        if os.path.isfile(origin) and not (os.path.isfile(copy) and os.path.getsize(copy) == os.path.getsize(origin)):
            shutil.copyfile(origin, copy)


def publish(serve=True):
    """대시보드 화면(out/index.html)과 상태(out/state.json)를 다시 쓰고 서버가 꺼져 있으면 켠다."""
    os.makedirs(OUT, exist_ok=True)
    copy_assets()
    write_json(os.path.join(OUT, "state.json"), build_state())
    with io.open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as handle:
        handle.write(engine_page())
    if serve and not os.environ.get("DESK_NO_SERVE"):
        _ok, message = site_server.serve(OUT, int(os.environ.get("DESK_PORT", "8000")))
        say(u"  " + message)


def cmd_export(args):
    datasets = all_datasets()
    if args.name:
        datasets = [data for data in datasets if data["name"] == args.name]
    if not datasets:
        raise Stop(u"내보낼 자료가 없습니다.")
    blocked = []
    for data in datasets:
        state = check_state(data)
        if state["state"] != "ok":
            blocked.append(u"「%s」 %s" % (data["name"], state["label"]))
    if blocked:
        say(u"[내보내기 막힘] 검산을 통과하지 못한 자료가 있습니다: %s" % u", ".join(blocked))
        say(u"check 로 검산을 통과시킨 뒤 다시 내보내세요.")
        return 2
    state = build_state(only=set(data["name"] for data in datasets))
    state["files"] = []
    state["root"] = None
    state["gallery"] = None
    state["exported"] = now()
    name = "dashboard-%s.html" % (args.name or datetime.date.today().strftime("%Y%m%d"))
    path = os.path.join(OUT, name)
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write(engine_page(state))
    rows = sum(len(data["rows"]) for data in datasets)
    say(u"[완료] 대시보드를 한 파일로 내보냈습니다: %s (%.0fKB)" % (path, os.path.getsize(path) / 1024.0))
    say(u"  인터넷 없이 열리고 메일에 첨부할 수 있습니다. 원본 줄 %s개가 파일 안에 들어 있으니 보낼 곳을 확인하세요." % num(rows))
    publish()
    return 0


def quote(text):
    return '"%s"' % str(text).replace('"', '\\"')


def recipe_lines():
    lines = []
    for data in all_datasets():
        parts = ["python3 desk.py load", data["file"], "--sheet", quote(data["sheet"]), "--name", data["name"]]
        if data["date"]:
            parts += ["--date", quote(data["date"])]
        if data["tidy"]:
            parts += ["--col", quote(data["tidy"]["col"]), "--glossary", data["tidy"]["glossary"]]
        lines.append(u" ".join(parts))
        for panel in all_panels():
            if panel["dataset"] != data["name"]:
                continue
            if panel["type"] == "chart":
                lines.append(chart_recipe(panel))
                continue
            parts = ["python3 desk.py panel", data["name"], panel["id"], "--type", panel["type"], "--title", quote(panel["title"])]
            for field in ("group", "x", "series", "rows", "cols"):
                if panel.get(field):
                    parts += ["--" + field, quote(panel[field])]
            if panel["measure_text"] != "count":
                parts += ["--measure", quote(panel["measure_text"])]
            for cond in panel["where_text"]:
                parts += ["--where", quote(cond)]
            for field in ("note", "by"):
                if panel.get(field):
                    parts += ["--" + field, quote(panel[field])]
            lines.append(u" ".join(parts))
        config = (read_json(check_path(data["name"]), {}) or {}).get("config") or {}
        if config:
            parts = ["python3 desk.py check", data["name"]]
            for field, flag in (("summary_sheet", "--summary-sheet"), ("count_col", "--count-col"), ("sample", "--sample"),
                                ("id_col", "--id-col")):
                if config.get(field):
                    parts += [flag, quote(config[field])]
            lines.append(u" ".join(parts))
    return lines


def chart_recipe(panel):
    args = panel.get("args") or {}
    parts = ["python3 desk.py chart", panel["dataset"], panel["id"], "--type", panel["chart"], "--title", quote(panel["title"])]
    for flag in ("rows", "cols", "raw"):
        if args.get(flag):
            parts += ["--" + flag, quote(args[flag])]
    for flag in ("measure", "where", "set", "opt", "const"):
        for item in args.get(flag) or []:
            parts += ["--" + flag, quote(item)]
    if args.get("top") is not None:
        parts += ["--top", str(args["top"])]
    if args.get("wide"):
        parts += ["--wide"]
    for flag in ("highlight", "note", "by", "size"):
        if args.get(flag):
            parts += ["--" + flag, quote(args[flag])]
    return u" ".join(parts)


def cmd_recipe(_args):
    lines = recipe_lines()
    if not lines:
        raise Stop(u"아직 올린 자료가 없습니다.")
    say(u"지금 대시보드를 처음부터 다시 만드는 명령입니다. 위에서부터 차례로 실행합니다.")
    for line in lines:
        say(line)
    return 0


def cmd_status(_args):
    datasets = all_datasets()
    if not datasets:
        say(u"아직 올린 자료가 없습니다. python3 desk.py start <엑셀> 로 시작하세요.")
        return 0
    panels = all_panels()
    for data in datasets:
        tidy = data["tidy"]
        say(u"자료 「%s」: %s 시트 %s, %s줄, %s, %s" % (
            data["name"], data["file"], data["sheet"], num(len(data["rows"])),
            u"정리본(「%s」 열, %s %s줄)" % (tidy["col"], UNMAPPED, num(tidy["unmapped"])) if tidy else u"정리 전",
            check_state(data)["label"]))
        say(u"  열: %s" % u", ".join(known_columns(data)))
        for panel in panels:
            if panel["dataset"] == data["name"]:
                say(u"  패널 %s (%s): %s%s" % (panel["id"], "chart:" + panel["chart"] if panel["type"] == "chart" else panel["type"],
                                             panel["title"],
                                             u" / 만든 담당: " + panel["by"] if panel.get("by") else u""))
    pins = read_json(os.path.join(DESK, "pins.json"), [])
    for index, pin in enumerate(pins, start=1):
        say(u"단서 %d: %s" % (index, pin["text"]))
    for item in read_json(os.path.join(DESK, "cost.json"), []):
        say(u"비용 %s: %.2f달러" % (item["label"], item["usd"]))
    return 0


# ---------------------------------------------------------------- 묶기

SHIM = u'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""excel-desk 도구를 이 폴더에서 짧게 부르기 위한 파일. python3 desk.py <명령> 으로 쓴다."""
import os
import sys

KIT = %r
if not os.path.isfile(os.path.join(KIT, "desk.py")):
    sys.exit(u"[중단] excel-desk 도구를 찾지 못했습니다(%%s). 플러그인을 다시 설치한 뒤 /excel-desk:start 를 실행하세요." %% KIT)
sys.path.insert(0, KIT)
import desk  # noqa: E402

sys.exit(desk.main())
'''


def cmd_init(_args):
    for folder in (DESK, OUT, "data"):
        os.makedirs(folder, exist_ok=True)
    with io.open("desk.py", "w", encoding="utf-8") as handle:
        handle.write(SHIM % HERE)
    # 플러그인에 함께 묶인 용어집이 있으면 이 폴더로 가져온다. 이미 있는 용어집은 덮어쓰지 않는다.
    bundled = sorted(glob.glob(os.path.join(os.path.dirname(HERE), "skills", "*", "glossary", "*.csv")))
    copied = 0
    for path in bundled:
        target = os.path.join(DESK, "glossary", os.path.basename(path))
        if not os.path.isfile(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(path, target)
            copied += 1
    say(u"[완료] 이 폴더를 준비했습니다.")
    if copied:
        say(u"  플러그인에 들어 있던 용어집 %d개를 desk/glossary/ 로 가져왔습니다." % copied)
    say(u"  desk.py: 도구를 부르는 파일 (python3 desk.py <명령>)")
    say(u"  data/: 엑셀을 두는 곳, desk/: 대시보드 자료, out/: 만든 결과")
    say(u"  다음: 엑셀을 data/ 에 두고 python3 desk.py start data/<파일>.xlsx")
    return 0


def cmd_pack(args):
    name = safe_name(args.name)
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", name):
        raise Stop(u"플러그인 이름은 영문 소문자, 숫자, - 만 쓸 수 있습니다. 예: my-desk")
    skill_dir = os.path.join(".claude", "skills", args.skill)
    if not os.path.isfile(os.path.join(skill_dir, "SKILL.md")):
        have = sorted(os.path.basename(os.path.dirname(path)) for path in glob.glob(os.path.join(".claude", "skills", "*", "SKILL.md")))
        raise Stop(u"내 Skill 「%s」 을 찾지 못했습니다(%s). %s" % (args.skill, skill_dir, u"있는 Skill: " + u", ".join(have) if have
                                                          else u"먼저 내 Skill 을 만들어 저장하세요."))
    root = os.path.join(OUT, name)
    plugin = os.path.join(root, "plugins", name)
    if os.path.isdir(root):
        shutil.rmtree(root)
    base = os.path.dirname(HERE)
    shutil.copytree(HERE, os.path.join(plugin, "kit"), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for part in ("skills", "agents"):
        if os.path.isdir(os.path.join(base, part)):
            shutil.copytree(os.path.join(base, part), os.path.join(plugin, part))
    target = os.path.join(plugin, "skills", args.skill)
    if os.path.isdir(target):
        shutil.rmtree(target)
    shutil.copytree(skill_dir, target)
    terms = sorted(glob.glob(os.path.join(DESK, "glossary", "*.csv")))
    if terms:
        os.makedirs(os.path.join(target, "glossary"), exist_ok=True)
        for path in terms:
            shutil.copyfile(path, os.path.join(target, "glossary", os.path.basename(path)))
    skill_file = os.path.join(target, "SKILL.md")
    with io.open(skill_file, encoding="utf-8") as handle:
        text = handle.read()
    # 이 컴퓨터의 도구 경로가 적혀 있으면 묶음 안의 도구를 가리키게 바꾼다. 다른 컴퓨터에서는 그 경로가 없다.
    text = re.sub(r'"?/[^\s"`]*/kit/desk\.py"?', '"${CLAUDE_SKILL_DIR}/../../kit/desk.py"', text)
    text = text.replace("python3 desk.py", 'python3 "${CLAUDE_SKILL_DIR}/../../kit/desk.py"')
    with io.open(skill_file, "w", encoding="utf-8") as handle:
        handle.write(text)
    agents = sorted(glob.glob(os.path.join(".claude", "agents", "*.md")))
    os.makedirs(os.path.join(plugin, "agents"), exist_ok=True)
    for path in agents:
        shutil.copyfile(path, os.path.join(plugin, "agents", os.path.basename(path)))
    title = args.title or u"내 엑셀 조사 도구"
    write_json(os.path.join(plugin, ".claude-plugin", "plugin.json"), {
        "name": name, "description": title + u". 엑셀 대장을 정리하고 눌러서 좁혀 보는 대시보드를 만들고 검산한다.",
        "version": "0.1.0", "author": {"name": args.author or "me"}})
    write_json(os.path.join(root, ".claude-plugin", "marketplace.json"), {
        "name": name + "-market", "owner": {"name": args.author or "me"}, "description": title,
        "plugins": [{"name": name, "source": "./plugins/" + name, "description": title, "version": "0.1.0"}]})
    with io.open(os.path.join(root, "README.md"), "w", encoding="utf-8") as handle:
        handle.write(PACK_README.format(name=name, skill=args.skill, title=title))
    archive = os.path.join(OUT, name + ".zip")
    if os.path.isfile(archive):
        os.remove(archive)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for folder, _dirs, names in os.walk(root):
            for item in names:
                full = os.path.join(folder, item)
                bundle.write(full, os.path.join(name, os.path.relpath(full, root)))
    skills = sorted(os.listdir(os.path.join(plugin, "skills")))
    team = sorted(os.path.splitext(item)[0] for item in os.listdir(os.path.join(plugin, "agents")))
    say(u"[완료] 플러그인으로 묶었습니다: %s" % root)
    say(u"  Skill %d개: %s" % (len(skills), u", ".join(skills)))
    say(u"  조사원 %d명: %s" % (len(team), u", ".join(team)))
    say(u"  용어집 %d개, 대시보드 도구(kit) 포함" % len(terms))
    say(u"  묶음 파일: %s (%.0fKB)" % (archive, os.path.getsize(archive) / 1024.0))
    home = os.path.expanduser("~")
    for path in [skill_file] + sorted(glob.glob(os.path.join(plugin, "agents", "*.md"))):
        with io.open(path, encoding="utf-8") as handle:
            lines = [number for number, line in enumerate(handle, 1) if home in line]
        if lines:
            say(u"[안내] 묶음 안의 %s %s번째 줄에 이 컴퓨터의 경로가 적혀 있습니다. 원본 문서에서 그 경로를 지운 뒤 다시 묶으세요."
                % (os.path.relpath(path, root), u", ".join(str(n) for n in lines)))
    say(u"설치해 보기(터미널에서 두 줄):")
    say(u"  claude plugin marketplace add %s" % os.path.abspath(root))
    say(u"  claude plugin install %s@%s-market" % (name, name))
    publish()
    return 0


PACK_README = u"""# {name}

{title}. Claude Code 플러그인이다. 엑셀 대장을 정리하고 눌러서 좁혀 보는 대시보드를 만들고 검산한다.

## 설치

압축을 푼 폴더에서 터미널에 두 줄을 입력한다. Python 3 과 openpyxl 이 필요하다(`python3 -m pip install --user openpyxl`).

```bash
claude plugin marketplace add ./{name}
claude plugin install {name}@{name}-market
```

## 쓰는 법

1. 엑셀을 둔 폴더에서 Claude Code 를 시작하고 `/{name}:start` 를 한 번 실행한다. 이 폴더에 `desk.py` 와 작업 폴더가 생긴다.
2. `/{name}:{skill} <엑셀 경로>` 를 실행한다. 대시보드는 도구가 알려 주는 주소에서 연다.
3. 고칠 것은 말로 요청한다. 내보낸 대시보드 파일에는 원본 줄이 들어 있으므로 보낼 곳을 확인한다.

## 들어 있는 것

- `skills/`: 내 Skill(`{skill}`)과 살펴보기, 정리, 패널, 차트, 검산, 내보내기 Skill
- `agents/`: 분석 담당, 검산 담당, 내가 만든 조사원
- `kit/`: 대시보드를 만드는 도구. 차트 47종을 그리는 ztd-charts 묶음이 들어 있고 라이선스는 `kit/ZTD-CHARTS-NOTICE.md`에 있다
"""


def cmd_serve(_args):
    os.makedirs(OUT, exist_ok=True)
    publish(serve=False)
    ok, message = site_server.serve(OUT, int(os.environ.get("DESK_PORT", "8000")))
    say(message)
    return 0 if ok else 1


def cmd_doctor(_args):
    say(u"Python %s" % sys.version.split()[0])
    try:
        import openpyxl

        say(u"  openpyxl %s: 준비됨" % openpyxl.__version__)
        return 0
    except ImportError:
        say(u"  openpyxl 없음 (python3 -m pip install --user openpyxl)")
        return 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="desk.py", description=u"excel-desk: 엑셀 대장을 정리하고 대시보드로 살펴본다",
                                     epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command")

    def file_args(one, glossary=False):
        one.add_argument("file")
        one.add_argument("--sheet")
        if glossary:
            one.add_argument("--name")
            one.add_argument("--title")
            one.add_argument("--date")
            one.add_argument("--col")
            one.add_argument("--glossary")

    file_args(sub.add_parser("look"))
    one = sub.add_parser("values")
    file_args(one)
    one.add_argument("col_word", nargs="?")  # --col 없이 열 이름만 적어도 받는다
    one.add_argument("--col")
    file_args(sub.add_parser("sheet"))
    file_args(sub.add_parser("load"), glossary=True)
    file_args(sub.add_parser("start"), glossary=True)

    one = sub.add_parser("pivot")
    one.add_argument("name")
    one.add_argument("--rows", required=True)
    one.add_argument("--cols")
    one.add_argument("--measure")
    one.add_argument("--where", action="append")
    one.add_argument("--top", type=int, default=40)
    one.add_argument("--raw", action="store_true")

    one = sub.add_parser("rows")
    one.add_argument("name")
    one.add_argument("--where", action="append")
    one.add_argument("--cols")
    one.add_argument("--limit", type=int, default=700)

    one = sub.add_parser("panel")
    one.add_argument("name")
    one.add_argument("id")
    one.add_argument("--type", required=True)
    for flag in ("title", "group", "x", "series", "rows", "cols", "measure", "note", "by", "size"):
        one.add_argument("--" + flag)
    one.add_argument("--where", action="append")
    one.add_argument("--top", type=int)
    one = sub.add_parser("chart")
    one.add_argument("name")
    one.add_argument("id")
    one.add_argument("--type", required=True)
    for flag in ("title", "rows", "cols", "raw", "highlight", "note", "by", "size"):
        one.add_argument("--" + flag)
    for flag in ("measure", "where", "set", "opt", "const"):
        one.add_argument("--" + flag, action="append")
    one.add_argument("--top", type=int)
    one.add_argument("--wide", action="store_true")
    one = sub.add_parser("charts")
    one.add_argument("kind", nargs="?")
    one = sub.add_parser("panel-rm")
    one.add_argument("name")
    one.add_argument("id")

    one = sub.add_parser("pin")
    one.add_argument("text", nargs="?")
    one.add_argument("--rm", type=int)
    one = sub.add_parser("cost")
    one.add_argument("label")
    one.add_argument("usd", type=float)
    one.add_argument("--note")

    one = sub.add_parser("check")
    one.add_argument("name")
    one.add_argument("--summary-sheet", dest="summary_sheet")
    one.add_argument("--count-col", dest="count_col")
    one.add_argument("--sample")
    one.add_argument("--id-col", dest="id_col")

    one = sub.add_parser("export")
    one.add_argument("name", nargs="?")
    one = sub.add_parser("pack")
    one.add_argument("--name", required=True)
    one.add_argument("--skill", required=True)
    one.add_argument("--title")
    one.add_argument("--author")
    for name in ("recipe", "status", "serve", "init", "doctor"):
        sub.add_parser(name)

    args = parser.parse_args(argv)
    commands = {
        "look": cmd_look, "values": cmd_values, "sheet": cmd_sheet, "load": cmd_load, "start": cmd_start, "pivot": cmd_pivot,
        "rows": cmd_rows, "panel": cmd_panel, "chart": cmd_chart, "charts": cmd_charts, "panel-rm": cmd_panel_rm, "pin": cmd_pin, "cost": cmd_cost, "check": cmd_check,
        "export": cmd_export, "recipe": cmd_recipe, "status": cmd_status, "pack": cmd_pack, "serve": cmd_serve,
        "init": cmd_init, "doctor": cmd_doctor,
    }
    if args.command not in commands:
        parser.print_help()
        return 0
    # 엑셀 경로 자리에 올려 둔 자료 이름을 적었으면 그 자료의 엑셀 경로로 바꾼다.
    if getattr(args, "file", None) and not os.path.isfile(args.file):
        known = read_json(dataset_path(os.path.basename(args.file)))
        if known and os.path.isfile(known.get("file") or ""):
            args.file = known["file"]
    try:
        return commands[args.command](args)
    except Stop as stop:
        say(u"[중단] %s" % stop)
        return 2


if __name__ == "__main__":
    sys.exit(main())
