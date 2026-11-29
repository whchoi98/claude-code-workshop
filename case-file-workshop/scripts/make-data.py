#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Case File 캡스톤의 샘플 엑셀 여섯 개와 진행자용 정답지를 만든다.

    python3 scripts/make-data.py

만드는 것
  workspace/data/*.xlsx              참가자가 받는 샘플 엑셀 (모두 지어낸 자료)
  workspace/data/checks/cs-sample.csv  검산에 쓰는 표본 30행의 정답
  answers/answer-key.json            진행자용 정답: 용어집 전체와 심어 둔 사건
  answers/facts.json                 랩 가이드에 적는 숫자의 근거

seed 를 고정했으므로 다시 실행해도 같은 자료가 나온다. 자료를 바꾸면 랩 가이드의 숫자와
체크포인트도 함께 바꿔야 한다. 사건은 하나다. 2026년 8월 10일부터 16일까지 할인 행사로 주문이
몰렸고 증설이 늦어진 동부 센터에서 물량이 넘쳐 배송이 지연됐고 문의와 반품과 초과근무가 늘었다.
8월 12일과 13일의 폭우는 그럴듯하지만 원인이 아닌 함정 단서다.
"""
import csv
import datetime
import json
import os
import random

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

D = datetime.date
SEED = 20261202
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "workspace", "data")
ANSWERS = os.path.join(HERE, "answers")

COMPANY = u"다온마켓"
MONTHS = [6, 7, 8, 9, 10, 11]
CENTERS = [u"동부", u"서부", u"남부", u"북부", u"중부"]
SHARE = [0.28, 0.20, 0.20, 0.16, 0.16]
EVENT = (D(2026, 8, 10), D(2026, 8, 16))
STORM = (D(2026, 8, 12), D(2026, 8, 13))
GROUPS = [(u"신선식품", 0.25), (u"가공식품", 0.15), (u"생활용품", 0.20), (u"가전", 0.12), (u"패션", 0.15), (u"뷰티", 0.13)]
WEEKDAY = [1.15, 1.0, 1.0, 1.0, 1.0, 0.8, 0.7]


def weighted(rng, pairs):
    total = sum(weight for _value, weight in pairs)
    point = rng.random() * total
    for value, weight in pairs:
        point -= weight
        if point <= 0:
            return value
    return pairs[-1][0]


def month_days(month):
    day = D(2026, month, 1)
    out = []
    while day.month == month:
        out.append(day)
        day += datetime.timedelta(days=1)
    return out


def pick_day(rng, days):
    return weighted(rng, [(day, WEEKDAY[day.weekday()]) for day in days])


def span(first, last):
    out = []
    day = first
    while day <= last:
        out.append(day)
        day += datetime.timedelta(days=1)
    return out


def ramp(first, weights):
    """first 부터 하루씩, 날짜와 가중치 쌍을 돌려준다."""
    return [(first + datetime.timedelta(days=index), weight) for index, weight in enumerate(weights)]


def center(rng, east=None):
    """east 를 주면 동부가 그 비율이고 나머지는 네 센터가 고르게 나눈다."""
    if east is None:
        return weighted(rng, list(zip(CENTERS, SHARE)))
    return u"동부" if rng.random() < east else rng.choice(CENTERS[1:])


def spell(rng, table, standard):
    return weighted(rng, table[standard])


def month_key(day):
    return day.strftime("%Y-%m")


# ---------------------------------------------------------------- 엑셀 쓰기

HEAD_FILL = PatternFill("solid", fgColor="1F2937")
HEAD_FONT = Font(bold=True, color="FFFFFF")
NOTE_FONT = Font(bold=True, size=14)


def guide_sheet(book, title, lines):
    sheet = book.active
    sheet.title = u"안내"
    sheet["A1"] = title
    sheet["A1"].font = NOTE_FONT
    for index, line in enumerate(lines, start=3):
        sheet.cell(row=index, column=1, value=line)
    sheet.column_dimensions["A"].width = 110
    return sheet


def table_sheet(book, name, header, rows, widths=None, title=None, text_dates=None):
    """header 와 rows 를 쓴다. title 을 주면 제목 줄과 빈 줄을 머리글 위에 둔다.
    text_dates 는 (열 번호, 비율, 표기) 이고 그 비율만큼 날짜를 글자로 적는다."""
    sheet = book.create_sheet(name)
    top = 1
    if title:
        sheet.cell(row=1, column=1, value=title).font = NOTE_FONT
        top = 3
    for col, label in enumerate(header, start=1):
        cell = sheet.cell(row=top, column=col, value=label)
        cell.font = HEAD_FONT
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(horizontal="center")
    rng = random.Random(SEED + len(rows))
    for offset, row in enumerate(rows, start=1):
        for col, value in enumerate(row, start=1):
            if isinstance(value, datetime.date):
                if text_dates and col == text_dates[0] and rng.random() < text_dates[1]:
                    value = value.strftime(text_dates[2])
                    sheet.cell(row=top + offset, column=col, value=value)
                    continue
                cell = sheet.cell(row=top + offset, column=col, value=value)
                cell.number_format = "yyyy-mm-dd"
            else:
                sheet.cell(row=top + offset, column=col, value=value)
    for col, width in enumerate(widths or [], start=1):
        sheet.column_dimensions[sheet.cell(row=top, column=col).column_letter].width = width
    sheet.freeze_panes = sheet.cell(row=top + 1, column=1)
    return sheet


def standard_sheet(book, column, items):
    """회사가 정한 표준 표기 목록. 손으로 입력한 열을 정리할 때 이 이름으로 맞춘다."""
    table_sheet(book, u"표준 분류", [u"표준 표기", u"설명", u"정리할 열"], [[name, note, column] for name, note in items], [18, 60, 12])


def save(book, name):
    stamp = datetime.datetime(2026, 12, 1, 9, 0, 0)
    book.properties.created = stamp
    book.properties.modified = stamp
    book.properties.creator = u"Claude Code Workshop"
    path = os.path.join(DATA, name)
    book.save(path)
    return path


GUIDE_TAIL = [
    u"",
    u"이 파일은 Claude Code 워크숍 실습용으로 지어낸 자료입니다. 실제 회사, 직원, 고객과 관계가 없습니다.",
    u"회사 이름 %s 도 실습용으로 지은 이름입니다." % COMPANY,
    u"자료 기간: 2026년 6월 1일부터 11월 30일까지.",
]


# ---------------------------------------------------------------- 1. 고객 문의 대장

CS_TYPES = {
    u"배송 지연": [(u"배송 지연", 1), (u"배송지연", 1), (u"배달 늦음", 1), (u"도착 지연", 1), (u"지연 문의", 1)],
    u"오배송": [(u"오배송", 0.55), (u"잘못 배송", 0.2), (u"다른 상품 옴", 0.15), (u"오 배송", 0.1)],
    u"상품 불량": [(u"상품 불량", 0.85), (u"불량", 0.08), (u"상품불량", 0.07)],
    u"교환 반품": [(u"교환 반품", 0.5), (u"교환/반품", 0.25), (u"반품 문의", 0.15), (u"교환 문의", 0.10)],
    u"환불": [(u"환불", 0.6), (u"환불 문의", 0.25), (u"환불요청", 0.15)],
    u"결제": [(u"결제", 0.5), (u"결제 오류", 0.25), (u"결제오류", 0.15), (u"카드 결제", 0.10)],
    u"주문 변경": [(u"주문 변경", 0.5), (u"주문변경", 0.2), (u"주문 취소", 0.2), (u"취소", 0.1)],
    u"계정": [(u"계정", 0.5), (u"로그인", 0.3), (u"회원 정보", 0.2)],
}
CS_BASE = [(u"배송 지연", 0.15), (u"오배송", 0.09), (u"상품 불량", 0.19), (u"교환 반품", 0.17), (u"환불", 0.12),
           (u"결제", 0.10), (u"주문 변경", 0.10), (u"계정", 0.08)]
CS_MONTH = {6: 430, 7: 455, 8: 450, 9: 480, 10: 470, 11: 445}
CS_INCIDENT = ramp(D(2026, 8, 10), [6, 9, 11, 12, 12, 10, 9, 9, 8, 6, 5, 4, 3, 2, 2])
CS_TAIL = ramp(D(2026, 9, 1), [5, 4, 4, 3, 2, 1, 1])
CS_MEMO = [u"재안내 완료", u"고객 요청으로 보류", u"담당자 전달", u"회신 대기", u"문자 안내 완료"]
CS_EAST_MEMO = [u"동부 센터 출고 지연", u"출고 대기 중", u"물량 몰려 출고 지연", u"행사 물량으로 지연"]
STORM_MEMO_DAYS = (D(2026, 8, 12), D(2026, 8, 13), D(2026, 8, 14))


def cs_ticket(rng, day, incident):
    if incident:
        kind = u"배송 지연"
        place = center(rng, 0.86)
        group = weighted(rng, [(u"신선식품", 0.55)] + [(name, 0.09) for name, _w in GROUPS[1:]])
        hours = min(72.0, round(rng.lognormvariate(2.5, 0.5), 1))
        again = rng.random() < 0.30
        score = weighted(rng, [(5, 0.05), (4, 0.15), (3, 0.30), (2, 0.30), (1, 0.20)])
    else:
        kind = weighted(rng, CS_BASE)
        place = center(rng)
        group = weighted(rng, GROUPS)
        hours = min(72.0, round(rng.lognormvariate(1.5, 0.6), 1))
        again = rng.random() < (0.12 if kind == u"배송 지연" else 0.065)
        score = weighted(rng, [(5, 0.35), (4, 0.38), (3, 0.17), (2, 0.07), (1, 0.03)])
    memo = None
    if kind == u"배송 지연" and day in STORM_MEMO_DAYS and rng.random() < 0.42:
        memo = u"폭우로 지연 안내"
    elif incident and place == u"동부" and rng.random() < 0.30:
        memo = rng.choice(CS_EAST_MEMO)
    elif rng.random() < 0.06:
        memo = rng.choice(CS_MEMO)
    return {
        "day": day,
        "slot": weighted(rng, [(u"오전", 0.40), (u"오후", 0.42), (u"야간", 0.18)]),
        "channel": weighted(rng, [(u"전화", 0.35), (u"채팅", 0.30), (u"앱", 0.25), (u"이메일", 0.10)]),
        "center": place,
        "kind": kind,
        "raw": spell(rng, CS_TYPES, kind),
        "group": group,
        "hours": hours,
        "again": u"Y" if again else u"N",
        "score": None if rng.random() < 0.10 else score,
        "memo": memo,
    }


def make_cs(facts, key):
    rng = random.Random(SEED + 1)
    tickets = []
    for month, count in CS_MONTH.items():
        days = month_days(month)
        for _ in range(count):
            tickets.append(cs_ticket(rng, pick_day(rng, days), False))
    for _ in range(190):
        tickets.append(cs_ticket(rng, weighted(rng, CS_INCIDENT), True))
    for _ in range(20):
        tickets.append(cs_ticket(rng, weighted(rng, CS_TAIL), True))
    tickets.sort(key=lambda t: (t["day"], rng.random()))
    for index, ticket in enumerate(tickets, start=1):
        ticket["id"] = "T-%05d" % index

    book = Workbook()
    guide_sheet(book, u"%s 고객 문의 대장" % COMPANY, [
        u"시트 「접수대장」: 고객 문의 한 건이 한 줄입니다. 상담원이 손으로 입력했습니다.",
        u"시트 「월별 요약」: 접수대장을 달마다 집계한 표입니다.",
        u"시트 「표준 분류」: 회사가 정한 표준 표기 목록입니다. 손으로 입력한 열은 이 이름으로 정리합니다.",
        u"열 설명",
        u"  문의 유형: 상담원이 직접 적은 분류입니다. 같은 뜻이 여러 표기로 적혀 있습니다.",
        u"  처리 시간(시간): 접수부터 답변 완료까지 걸린 시간입니다.",
        u"  재문의 여부: 같은 건으로 다시 문의했으면 Y 입니다.",
        u"  만족도: 답변 뒤 고객이 준 점수(1~5)이고 응답하지 않으면 비어 있습니다.",
    ] + GUIDE_TAIL)
    header = [u"접수번호", u"접수일", u"접수 시간대", u"채널", u"담당 센터", u"문의 유형", u"상품군",
              u"처리 시간(시간)", u"재문의 여부", u"만족도", u"비고"]
    rows = [[t["id"], t["day"], t["slot"], t["channel"], t["center"], t["raw"], t["group"], t["hours"], t["again"],
             t["score"], t["memo"]] for t in tickets]
    table_sheet(book, u"접수대장", header, rows, [11, 12, 11, 8, 10, 14, 10, 14, 11, 8, 26],
                text_dates=(2, 0.15, "%Y.%m.%d"))

    summary = []
    for month in MONTHS:
        mine = [t for t in tickets if t["day"].month == month]
        again = sum(1 for t in mine if t["again"] == u"Y")
        scores = [t["score"] for t in mine if t["score"]]
        summary.append([
            "2026-%02d" % month, len(mine), round(sum(t["hours"] for t in mine) / len(mine), 1), again,
            round(100.0 * again / len(mine), 1), round(sum(scores) / float(len(scores)), 2),
        ])
    table_sheet(book, u"월별 요약",
                [u"월", u"접수 건수", u"평균 처리 시간(시간)", u"재문의 건수", u"재문의율(%)", u"평균 만족도"],
                summary, [10, 11, 20, 12, 12, 12])
    standard_sheet(book, u"문의 유형", [
        (u"배송 지연", u"약속한 날보다 늦게 오거나 아직 오지 않았다는 문의"),
        (u"오배송", u"주문과 다른 상품이나 다른 주소로 배송됐다는 문의"),
        (u"상품 불량", u"받은 상품에 흠이나 고장이 있다는 문의"),
        (u"교환 반품", u"교환이나 반품 절차를 묻는 문의"),
        (u"환불", u"환불 금액이나 환불 시점을 묻는 문의"),
        (u"결제", u"결제가 되지 않거나 결제 수단을 묻는 문의"),
        (u"주문 변경", u"주문 내용을 바꾸거나 취소하려는 문의"),
        (u"계정", u"로그인이나 회원 정보를 묻는 문의"),
    ])
    save(book, "cs-tickets.xlsx")

    # 검산용 표본 30행. 애매한 표기 「지연 문의」가 여섯 줄 들어가게 고른다.
    pool = random.Random(SEED + 11)
    vague = [t for t in tickets if t["raw"] == u"지연 문의"]
    rest = [t for t in tickets if t["raw"] != u"지연 문의"]
    sample = sorted(pool.sample(vague, 6) + pool.sample(rest, 24), key=lambda t: t["id"])
    os.makedirs(os.path.join(DATA, "checks"), exist_ok=True)
    with open(os.path.join(DATA, "checks", "cs-sample.csv"), "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([u"접수번호", u"문의 유형(원본)", u"정답"])
        for ticket in sample:
            writer.writerow([ticket["id"], ticket["raw"], ticket["kind"]])

    key["cs-tickets.xlsx"] = glossary(CS_TYPES, u"접수대장", u"문의 유형")
    august = [t for t in tickets if t["day"].month == 8]
    facts["cs"] = {
        "rows": len(tickets),
        "summary": summary,
        "raw_top_all": top(tickets, "raw"),
        "tidy_top_all": top(tickets, "kind"),
        "raw_top_august": top(august, "raw"),
        "tidy_top_august": top(august, "kind"),
        "delay_by_center_august": top([t for t in august if t["kind"] == u"배송 지연"], "center"),
        "delay_by_center_july": top([t for t in tickets if t["day"].month == 7 and t["kind"] == u"배송 지연"], "center"),
        "delay_by_day_august_east": by_day([t for t in august if t["kind"] == u"배송 지연" and t["center"] == u"동부"]),
        "delay_by_day_august_others": by_day([t for t in august if t["kind"] == u"배송 지연" and t["center"] != u"동부"]),
        "storm_memo": sum(1 for t in tickets if t["memo"] == u"폭우로 지연 안내"),
        "vague_rows": len(vague),
    }
    return tickets


def glossary(table, sheet, column):
    pairs = []
    for standard, spellings in table.items():
        for raw, _weight in spellings:
            pairs.append([raw, standard])
    return {"sheet": sheet, "column": column, "standards": list(table), "pairs": pairs}


def top(items, field, limit=8):
    counts = {}
    for item in items:
        counts[item[field]] = counts.get(item[field], 0) + 1
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]


def by_day(items):
    counts = {}
    for item in items:
        counts[item["day"].isoformat()] = counts.get(item["day"].isoformat(), 0) + 1
    return sorted(counts.items())


# ---------------------------------------------------------------- 2. 배송 지연 대장

DL_REASONS = {
    u"물량 초과": [(u"물량 초과", 1), (u"물량초과", 1), (u"물량 과다", 1), (u"처리 한도 초과", 1), (u"물량 몰림", 1), (u"출고 지연", 1)],
    u"기상 악화": [(u"기상 악화", 0.8), (u"폭우", 0.12), (u"날씨", 0.08)],
    u"차량 고장": [(u"차량 고장", 0.7), (u"차량고장", 0.2), (u"차 고장", 0.1)],
    u"주소 오류": [(u"주소 오류", 0.7), (u"주소 불명", 0.2), (u"주소오류", 0.1)],
    u"고객 부재": [(u"고객 부재", 0.8), (u"부재", 0.12), (u"부재중", 0.08)],
    u"분류 오류": [(u"분류 오류", 0.8), (u"오분류", 0.2)],
    u"교통 정체": [(u"교통 정체", 0.7), (u"정체", 0.15), (u"교통체증", 0.15)],
}
DL_BASE = [(u"고객 부재", 0.24), (u"주소 오류", 0.18), (u"교통 정체", 0.16), (u"기상 악화", 0.12), (u"차량 고장", 0.10),
           (u"분류 오류", 0.10), (u"물량 초과", 0.10)]
DL_INCIDENT = ramp(D(2026, 8, 10), [8, 11, 12, 13, 13, 12, 11, 10, 9, 7, 6, 5, 4, 3, 2])
DL_EAST_MEMO = [u"분류 설비 처리 한도 초과", u"임시 인력 투입", u"다음 날 출고", u"증설 설비 미가동"]


def delay_row(rng, day, mode):
    if mode == "incident":
        reason, place = u"물량 초과", center(rng, 0.90)
        hours = min(60.0, round(rng.lognormvariate(2.2, 0.5), 1))
        memo = rng.choice(DL_EAST_MEMO) if place == u"동부" and rng.random() < 0.25 else None
    elif mode == "storm":
        reason, place = u"기상 악화", center(rng)
        hours = min(60.0, round(rng.lognormvariate(1.6, 0.5), 1))
        memo = u"폭우" if rng.random() < 0.6 else None
    else:
        reason, place = weighted(rng, DL_BASE), center(rng)
        hours = min(60.0, round(rng.lognormvariate(1.0, 0.6), 1))
        memo = None
    return {
        "day": day, "center": place, "area": u"%s %d권역" % (place, rng.randint(1, 3)), "kind": reason,
        "raw": spell(rng, DL_REASONS, reason), "hours": hours,
        "car": weighted(rng, [(u"1톤", 0.6), (u"2.5톤", 0.25), (u"이륜", 0.15)]), "memo": memo,
    }


def make_delivery(facts, key):
    rng = random.Random(SEED + 2)
    items = []
    for month in MONTHS:
        days = month_days(month)
        for _ in range(550):
            items.append(delay_row(rng, pick_day(rng, days), "base"))
    for _ in range(420):
        items.append(delay_row(rng, weighted(rng, DL_INCIDENT), "incident"))
    for _ in range(70):
        items.append(delay_row(rng, rng.choice(STORM), "storm"))
    items.sort(key=lambda t: (t["day"], rng.random()))
    for index, item in enumerate(items, start=1):
        item["id"] = "D-%05d" % index

    late = {}
    for item in items:
        late[(item["day"], item["center"])] = late.get((item["day"], item["center"]), 0) + 1
    daily = []
    for day in span(D(2026, 6, 1), D(2026, 11, 30)):
        busy = EVENT[0] <= day <= EVENT[1]
        for place, share in zip(CENTERS, SHARE):
            volume = 1500 * share * WEEKDAY[day.weekday()] * rng.uniform(0.93, 1.07)
            if busy:
                volume *= 1.9 if place == u"동부" else 1.45
            if place == u"동부":
                limit = 800 if day >= D(2026, 9, 21) else 520
            else:
                limit = int(round(1500 * share * 1.6, -1))
            daily.append([day, place, int(round(volume)), limit, late.get((day, place), 0)])

    book = Workbook()
    guide_sheet(book, u"%s 배송 지연 대장" % COMPANY, [
        u"시트 「지연대장」: 약속한 날보다 늦게 배송된 건이 한 줄입니다. 센터 담당자가 손으로 입력했습니다.",
        u"시트 「일일 물량」: 센터별 하루 배송 건수와 하루에 처리할 수 있는 물량입니다.",
        u"시트 「월별 요약」: 지연대장을 달마다 집계한 표입니다.",
        u"시트 「표준 분류」: 회사가 정한 표준 표기 목록입니다. 손으로 입력한 열은 이 이름으로 정리합니다.",
        u"열 설명",
        u"  지연 사유: 담당자가 직접 적은 사유입니다. 같은 뜻이 여러 표기로 적혀 있습니다.",
        u"  지연 시간(시간): 약속 시각보다 늦은 시간입니다.",
    ] + GUIDE_TAIL)
    table_sheet(book, u"지연대장",
                [u"지연번호", u"배송일", u"센터", u"배송 권역", u"지연 사유", u"지연 시간(시간)", u"차량", u"비고"],
                [[t["id"], t["day"], t["center"], t["area"], t["raw"], t["hours"], t["car"], t["memo"]] for t in items],
                [11, 12, 8, 13, 16, 15, 8, 26], title=u"2026년 하반기 배송 지연 대장",
                text_dates=(2, 0.12, "%Y/%m/%d"))
    table_sheet(book, u"일일 물량", [u"일자", u"센터", u"배송 건수", u"처리 가능 물량", u"지연 건수"], daily,
                [12, 8, 11, 14, 10])
    summary = []
    for month in MONTHS:
        mine = [t for t in items if t["day"].month == month]
        summary.append(["2026-%02d" % month, len(mine), round(sum(t["hours"] for t in mine) / len(mine), 1)])
    table_sheet(book, u"월별 요약", [u"월", u"지연 건수", u"평균 지연 시간(시간)"], summary, [10, 11, 20])
    standard_sheet(book, u"지연 사유", [
        (u"물량 초과", u"센터가 하루에 처리할 수 있는 물량을 넘어 출고가 밀림"),
        (u"기상 악화", u"비, 눈, 태풍 같은 날씨로 배송이 늦어짐"),
        (u"차량 고장", u"배송 차량 고장"),
        (u"주소 오류", u"주소가 틀리거나 찾을 수 없음"),
        (u"고객 부재", u"받는 사람이 없어 다시 배송"),
        (u"분류 오류", u"센터에서 다른 권역으로 잘못 분류"),
        (u"교통 정체", u"도로 정체로 늦어짐"),
    ])
    save(book, "delivery-log.xlsx")

    key["delivery-log.xlsx"] = glossary(DL_REASONS, u"지연대장", u"지연 사유")
    august = [t for t in items if t["day"].month == 8]
    facts["delivery"] = {
        "rows": len(items), "summary": summary,
        "raw_top_august": top(august, "raw"), "tidy_top_august": top(august, "kind"),
        "overflow_by_center_august": top([t for t in august if t["kind"] == u"물량 초과"], "center"),
        "weather_by_center_august": top([t for t in august if t["kind"] == u"기상 악화"], "center"),
    }


# ---------------------------------------------------------------- 3. 인사 근태

HR_REASONS = {
    u"물량 증가": [(u"물량 증가", 1), (u"물량증가", 1), (u"물량 급증", 1), (u"행사 물량", 1), (u"출고 지연 대응", 1), (u"주문 폭주", 1)],
    u"결원 대체": [(u"결원 대체", 0.8), (u"결원", 0.12), (u"대체 근무", 0.08)],
    u"마감 업무": [(u"마감 업무", 0.8), (u"마감", 0.2)],
    u"재고 조사": [(u"재고 조사", 0.8), (u"재고조사", 0.2)],
    u"설비 점검": [(u"설비 점검", 0.8), (u"점검", 0.2)],
    u"교육": [(u"교육", 0.8), (u"교육 참석", 0.2)],
}
HR_BASE = [(u"결원 대체", 0.26), (u"마감 업무", 0.22), (u"재고 조사", 0.16), (u"물량 증가", 0.14), (u"설비 점검", 0.12), (u"교육", 0.10)]
HR_INCIDENT = ramp(D(2026, 8, 10), [9, 11, 12, 13, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1])
HR_LEAVE = {
    u"업무 과중": [(u"업무 과중", 0.3), (u"업무과중", 0.2), (u"과로", 0.2), (u"초과근무 부담", 0.3)],
    u"계약 만료": [(u"계약 만료", 0.8), (u"계약만료", 0.2)],
    u"이직": [(u"이직", 0.8), (u"타사 이직", 0.2)],
    u"개인 사정": [(u"개인 사정", 0.8), (u"개인사정", 0.2)],
    u"건강": [(u"건강", 0.7), (u"건강 문제", 0.3)],
}
HR_LEAVE_BASE = [(u"계약 만료", 0.35), (u"이직", 0.25), (u"개인 사정", 0.25), (u"건강", 0.08), (u"업무 과중", 0.07)]


def make_hr(facts, key):
    rng = random.Random(SEED + 3)
    staff = []
    for index in range(1, 1201):
        place = center(rng)
        job = weighted(rng, [(u"물류 현장", 0.55), (u"배송", 0.25), (u"사무", 0.12), (u"고객지원", 0.08)])
        short = rng.random() < (0.45 if job == u"물류 현장" else 0.18)
        staff.append({
            "id": "E%05d" % index, "center": place, "job": job, "contract": u"단기 계약" if short else u"정규",
            "joined": "%d-%02d" % (rng.choice([2022, 2023, 2024, 2025, 2026]), rng.randint(1, 5)), "left": None,
        })
    field = [s for s in staff if s["job"] in (u"물류 현장", u"배송")]
    east_field = [s for s in field if s["center"] == u"동부"]

    def overtime(day, incident):
        if incident:
            who = rng.choice(east_field) if rng.random() < 0.92 else rng.choice(field)
            reason, hours = u"물량 증가", rng.choice([3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0])
        else:
            who, reason = rng.choice(staff), weighted(rng, HR_BASE)
            hours = rng.choice([1.5, 2.0, 2.0, 2.5, 3.0, 3.5, 4.0])
        return {"day": day, "who": who, "center": who["center"], "kind": reason,
                "raw": spell(rng, HR_REASONS, reason), "hours": hours}

    items = []
    for month in MONTHS:
        days = month_days(month)
        for _ in range(700):
            items.append(overtime(pick_day(rng, days), False))
    for _ in range(560):
        items.append(overtime(weighted(rng, HR_INCIDENT), True))
    items.sort(key=lambda t: (t["day"], rng.random()))
    for index, item in enumerate(items, start=1):
        item["id"] = "OT-%05d" % index

    leaves = []
    for month in MONTHS:
        days = month_days(month)
        for _ in range(28):
            who = rng.choice([s for s in staff if not s["left"]])
            reason = weighted(rng, HR_LEAVE_BASE)
            who["left"] = pick_day(rng, days)
            leaves.append({"who": who, "day": who["left"], "kind": reason, "raw": spell(rng, HR_LEAVE, reason)})
    east_short = [s for s in east_field if s["contract"] == u"단기 계약"]
    for _ in range(70):
        who = rng.choice([s for s in east_short if not s["left"]])
        who["left"] = rng.choice(span(D(2026, 9, 1), D(2026, 10, 31)))
        leaves.append({"who": who, "day": who["left"], "kind": u"업무 과중", "raw": spell(rng, HR_LEAVE, u"업무 과중")})
    leaves.sort(key=lambda t: t["day"])

    book = Workbook()
    guide_sheet(book, u"%s 인사 근태 자료" % COMPANY, [
        u"시트 「초과근무 대장」: 초과근무 신청 한 건이 한 줄입니다. 달이 끝나는 곳마다 소계 줄이 있습니다.",
        u"시트 「퇴사 대장」: 퇴사한 직원이 한 줄입니다. 퇴사 사유는 면담 담당자가 손으로 적었습니다.",
        u"시트 「직원 명부」: 직원 한 명이 한 줄입니다. 이름과 연락처는 없고 사번만 있습니다.",
        u"시트 「월별 요약」: 초과근무 대장을 달마다 집계한 표입니다.",
        u"시트 「표준 분류」: 회사가 정한 표준 표기 목록입니다. 손으로 입력한 열은 이 이름으로 정리합니다.",
        u"열 설명",
        u"  신청 사유: 신청자가 직접 적은 사유입니다. 같은 뜻이 여러 표기로 적혀 있습니다.",
    ] + GUIDE_TAIL)
    rows = []
    summary = []
    for month in MONTHS:
        mine = [t for t in items if t["day"].month == month]
        for t in mine:
            rows.append([t["id"], t["day"], t["who"]["id"], t["center"], t["who"]["job"], t["who"]["contract"],
                         t["raw"], t["hours"], None])
        total = sum(t["hours"] for t in mine)
        rows.append([u"소계", None, None, None, None, None, u"%d월 합계" % month, total, u"%d건" % len(mine)])
        summary.append(["2026-%02d" % month, len(mine), total])
    table_sheet(book, u"초과근무 대장",
                [u"신청번호", u"근무일", u"사번", u"소속 센터", u"직군", u"고용 형태", u"신청 사유", u"초과근무 시간", u"비고"],
                rows, [12, 12, 9, 10, 10, 10, 16, 13, 10], text_dates=(2, 0.10, "%Y.%m.%d"))
    table_sheet(book, u"퇴사 대장", [u"사번", u"퇴사일", u"소속 센터", u"직군", u"고용 형태", u"퇴사 사유", u"비고"],
                [[t["who"]["id"], t["day"], t["who"]["center"], t["who"]["job"], t["who"]["contract"], t["raw"], None]
                 for t in leaves], [9, 12, 10, 10, 10, 16, 14])
    table_sheet(book, u"직원 명부", [u"사번", u"소속 센터", u"직군", u"고용 형태", u"입사 연월", u"재직 상태"],
                [[s["id"], s["center"], s["job"], s["contract"], s["joined"], u"퇴사" if s["left"] else u"재직"]
                 for s in staff], [9, 10, 10, 10, 10, 10])
    table_sheet(book, u"월별 요약", [u"월", u"초과근무 신청 건수", u"초과근무 시간 합계"], summary, [10, 18, 18])
    standard_sheet(book, u"신청 사유", [
        (u"물량 증가", u"주문이나 출고 물량이 늘어 근무 시간을 늘림"),
        (u"결원 대체", u"빠진 사람의 자리를 대신 근무"),
        (u"마감 업무", u"월말, 분기 말 마감"),
        (u"재고 조사", u"재고 실사"),
        (u"설비 점검", u"설비 점검과 수리 대응"),
        (u"교육", u"교육 참석"),
    ])
    save(book, "hr-attendance.xlsx")

    key["hr-attendance.xlsx"] = glossary(HR_REASONS, u"초과근무 대장", u"신청 사유")
    key["hr-attendance.xlsx"]["second"] = glossary(HR_LEAVE, u"퇴사 대장", u"퇴사 사유")
    august = [t for t in items if t["day"].month == 8]
    facts["hr"] = {
        "rows": len(items), "summary": summary,
        "raw_top_august": top(august, "raw"), "tidy_top_august": top(august, "kind"),
        "volume_by_center_august": top([t for t in august if t["kind"] == u"물량 증가"], "center"),
        "leave_by_month": sorted({m: sum(1 for t in leaves if t["day"].month == m) for m in MONTHS}.items()),
        "burnout_leave_east_sep_oct": sum(1 for t in leaves if t["kind"] == u"업무 과중" and t["who"]["center"] == u"동부"
                                           and t["day"].month in (9, 10)),
    }


# ---------------------------------------------------------------- 4. 주문과 반품

RT_REASONS = {
    u"배송 지연": [(u"배송 지연", 1), (u"늦게 도착", 1), (u"배송지연", 1), (u"도착 지연", 1), (u"지연으로 신선도 저하", 1), (u"배송 늦음", 1)],
    u"단순 변심": [(u"단순 변심", 0.86), (u"변심", 0.08), (u"마음이 바뀜", 0.06)],
    u"상품 불량": [(u"상품 불량", 0.8), (u"불량", 0.2)],
    u"사이즈 불일치": [(u"사이즈 불일치", 0.7), (u"사이즈", 0.2), (u"크기 안 맞음", 0.1)],
    u"오배송": [(u"오배송", 0.8), (u"다른 상품", 0.2)],
    u"설명과 다름": [(u"설명과 다름", 0.7), (u"상세 설명과 다름", 0.3)],
    u"파손": [(u"파손", 0.8), (u"배송 중 파손", 0.2)],
}
RT_BASE = [(u"단순 변심", 0.34), (u"상품 불량", 0.17), (u"사이즈 불일치", 0.15), (u"오배송", 0.09), (u"설명과 다름", 0.09),
           (u"파손", 0.09), (u"배송 지연", 0.07)]
RT_INCIDENT = ramp(D(2026, 8, 12), [6, 9, 11, 12, 13, 13, 12, 11, 10, 8, 7, 6, 5, 4, 3, 3, 2, 2, 1, 1])
PRICE = {u"신선식품": (8000, 45000), u"가공식품": (5000, 40000), u"생활용품": (6000, 60000), u"가전": (50000, 600000),
         u"패션": (15000, 180000), u"뷰티": (9000, 90000)}


def make_orders(facts, key):
    rng = random.Random(SEED + 4)
    orders = []
    for day in span(D(2026, 6, 1), D(2026, 11, 30)):
        busy = EVENT[0] <= day <= EVENT[1]
        count = int(round((95 if busy else 50) * WEEKDAY[day.weekday()] * rng.uniform(0.9, 1.1)))
        for _ in range(count):
            place = center(rng, 0.40) if busy else center(rng)
            group = weighted(rng, [(u"신선식품", 0.45)] + [(name, 0.11) for name, _w in GROUPS[1:]]) if busy else weighted(rng, GROUPS)
            low, high = PRICE[group]
            orders.append({
                "day": day, "center": place, "group": group, "amount": int(round(rng.uniform(low, high), -2)),
                "event": u"Y" if rng.random() < (0.60 if busy else 0.05) else u"N",
                "pay": weighted(rng, [(u"카드", 0.62), (u"간편결제", 0.30), (u"계좌이체", 0.08)]),
            })
    for index, order in enumerate(orders, start=1):
        order["id"] = "O-%06d" % index
    by_date = {}
    for order in orders:
        by_date.setdefault(order["day"], []).append(order)

    def returned(day, incident):
        for _ in range(40):
            bought = day - datetime.timedelta(days=rng.randint(1, 7))
            pool = by_date.get(bought, [])
            if incident:
                want_east, want_fresh = rng.random() < 0.85, rng.random() < 0.70
                pool = [o for o in pool if (o["center"] == u"동부") == want_east and (o["group"] == u"신선식품") == want_fresh]
            if pool:
                order = rng.choice(pool)
                reason = u"배송 지연" if incident else weighted(rng, RT_BASE)
                return {"day": day, "order": order, "center": order["center"], "group": order["group"], "kind": reason,
                        "raw": spell(rng, RT_REASONS, reason), "amount": order["amount"]}
        return None

    items = []
    for month in MONTHS:
        days = [day for day in month_days(month) if day >= D(2026, 6, 3)]
        for _ in range(140):
            items.append(returned(pick_day(rng, days), False))
    for _ in range(150):
        items.append(returned(weighted(rng, RT_INCIDENT), True))
    items = [item for item in items if item]
    items.sort(key=lambda t: (t["day"], rng.random()))
    for index, item in enumerate(items, start=1):
        item["id"] = "R-%05d" % index

    book = Workbook()
    guide_sheet(book, u"%s 주문과 반품 자료" % COMPANY, [
        u"시트 「반품 대장」: 반품 한 건이 한 줄입니다. 반품 사유는 고객이 적은 말을 상담원이 옮겨 적었습니다.",
        u"시트 「주문」: 주문 한 건이 한 줄입니다. 전체 주문에서 일부를 뽑은 표본입니다.",
        u"시트 「월별 요약」: 주문과 반품 대장을 달마다 집계한 표입니다.",
        u"시트 「표준 분류」: 회사가 정한 표준 표기 목록입니다. 손으로 입력한 열은 이 이름으로 정리합니다.",
        u"열 설명",
        u"  반품 사유: 손으로 입력한 사유입니다. 같은 뜻이 여러 표기로 적혀 있습니다.",
        u"  행사 상품 여부: 할인 행사 상품이면 Y 입니다.",
    ] + GUIDE_TAIL)
    table_sheet(book, u"반품 대장",
                [u"반품번호", u"반품 접수일", u"주문번호", u"담당 센터", u"상품군", u"반품 사유", u"환불 금액(원)", u"비고"],
                [[t["id"], t["day"], t["order"]["id"], t["center"], t["group"], t["raw"], t["amount"], None] for t in items],
                [11, 12, 11, 10, 10, 20, 14, 12], text_dates=(2, 0.12, "%Y.%m.%d"))
    table_sheet(book, u"주문", [u"주문번호", u"주문일", u"담당 센터", u"상품군", u"주문 금액(원)", u"행사 상품 여부", u"결제 수단"],
                [[o["id"], o["day"], o["center"], o["group"], o["amount"], o["event"], o["pay"]] for o in orders],
                [11, 12, 10, 10, 14, 14, 10])
    summary = []
    for month in MONTHS:
        bought = sum(1 for o in orders if o["day"].month == month)
        back = sum(1 for t in items if t["day"].month == month)
        summary.append(["2026-%02d" % month, bought, back, round(100.0 * back / bought, 1)])
    table_sheet(book, u"월별 요약", [u"월", u"주문 건수", u"반품 건수", u"반품률(%)"], summary, [10, 11, 11, 11])
    standard_sheet(book, u"반품 사유", [
        (u"배송 지연", u"늦게 도착해서 반품"),
        (u"단순 변심", u"마음이 바뀌어 반품"),
        (u"상품 불량", u"흠이나 고장이 있어 반품"),
        (u"사이즈 불일치", u"크기가 맞지 않아 반품"),
        (u"오배송", u"다른 상품이 와서 반품"),
        (u"설명과 다름", u"상품 설명과 실제가 달라 반품"),
        (u"파손", u"배송 중 깨지거나 망가져 반품"),
    ])
    save(book, "orders-returns.xlsx")

    key["orders-returns.xlsx"] = glossary(RT_REASONS, u"반품 대장", u"반품 사유")
    august = [t for t in items if t["day"].month == 8]
    week = {}
    for order in orders:
        start = order["day"] - datetime.timedelta(days=order["day"].weekday())
        week[start.isoformat()] = week.get(start.isoformat(), 0) + 1
    facts["orders"] = {
        "orders": len(orders), "returns": len(items), "summary": summary,
        "raw_top_august": top(august, "raw"), "tidy_top_august": top(august, "kind"),
        "delay_returns_by_center_august": top([t for t in august if t["kind"] == u"배송 지연"], "center"),
        "delay_returns_by_group_august": top([t for t in august if t["kind"] == u"배송 지연"], "group"),
        "orders_by_week_july_september": sorted((k, v) for k, v in week.items() if "2026-07-20" <= k <= "2026-09-07"),
    }


# ---------------------------------------------------------------- 5. 광고 성과 (선택)

AD_NAMES = {
    u"한여름 장보기 주간": [(u"한여름 장보기 주간", 1), (u"한여름장보기", 1), (u"여름 행사", 1), (u"SUMMER_WEEK", 1), (u"8월 장보기 행사", 1)],
    u"상시 검색": [(u"상시 검색", 0.6), (u"상시검색", 0.25), (u"always_on_search", 0.15)],
    u"신규 가입": [(u"신규 가입", 0.7), (u"신규가입 프로모션", 0.3)],
    u"재구매 쿠폰": [(u"재구매 쿠폰", 0.7), (u"재구매쿠폰", 0.3)],
    u"브랜드 영상": [(u"브랜드 영상", 0.7), (u"brand_video", 0.3)],
    u"추석 선물": [(u"추석 선물", 0.5), (u"추석선물세트", 0.3), (u"추석 행사", 0.2)],
}
AD_PLAN = [  # 캠페인, 매체, 시작, 끝, 하루 광고비(원), 광고비 1만 원당 주문 수
    (u"상시 검색", u"검색", D(2026, 6, 1), D(2026, 11, 30), 900000, 1.6),
    (u"신규 가입", u"소셜", D(2026, 6, 1), D(2026, 11, 30), 600000, 0.9),
    (u"재구매 쿠폰", u"디스플레이", D(2026, 6, 1), D(2026, 11, 30), 400000, 1.9),
    (u"브랜드 영상", u"영상", D(2026, 6, 1), D(2026, 11, 30), 500000, 0.3),
    (u"한여름 장보기 주간", u"검색", D(2026, 8, 3), D(2026, 8, 16), 2600000, 2.4),
    (u"한여름 장보기 주간", u"소셜", D(2026, 8, 3), D(2026, 8, 16), 2200000, 2.0),
    (u"한여름 장보기 주간", u"디스플레이", D(2026, 8, 3), D(2026, 8, 16), 1500000, 1.5),
    (u"한여름 장보기 주간", u"영상", D(2026, 8, 3), D(2026, 8, 16), 1200000, 0.8),
    (u"추석 선물", u"검색", D(2026, 9, 7), D(2026, 9, 27), 1100000, 1.8),
    (u"추석 선물", u"소셜", D(2026, 9, 7), D(2026, 9, 27), 800000, 1.4),
]


def make_ads(facts, key):
    rng = random.Random(SEED + 5)
    items = []
    for name, media, first, last, spend, rate in AD_PLAN:
        for day in span(first, last):
            cost = int(round(spend * rng.uniform(0.8, 1.2), -3))
            clicks = int(cost / rng.uniform(380, 620))
            bought = int(cost / 10000.0 * rate * rng.uniform(0.8, 1.2))
            items.append({"day": day, "kind": name, "raw": spell(rng, AD_NAMES, name), "media": media, "cost": cost,
                          "views": clicks * rng.randint(35, 60), "clicks": clicks, "orders": bought,
                          "sales": bought * rng.randint(28000, 41000)})
    items.sort(key=lambda t: (t["day"], rng.random()))

    book = Workbook()
    guide_sheet(book, u"%s 광고 성과 자료" % COMPANY, [
        u"시트 「캠페인 일별 성과」: 캠페인과 매체별 하루 성과가 한 줄입니다.",
        u"시트 「월별 요약」: 달마다 집계한 표입니다.",
        u"시트 「표준 분류」: 회사가 정한 표준 표기 목록입니다. 손으로 입력한 열은 이 이름으로 정리합니다.",
        u"열 설명",
        u"  캠페인명: 담당자마다 적는 규칙이 달라 같은 캠페인이 여러 이름으로 적혀 있습니다.",
    ] + GUIDE_TAIL)
    table_sheet(book, u"캠페인 일별 성과",
                [u"일자", u"캠페인명", u"매체", u"광고비(원)", u"노출 수", u"클릭 수", u"주문 수", u"매출(원)"],
                [[t["day"], t["raw"], t["media"], t["cost"], t["views"], t["clicks"], t["orders"], t["sales"]] for t in items],
                [12, 20, 10, 13, 11, 10, 9, 14])
    summary = []
    for month in MONTHS:
        mine = [t for t in items if t["day"].month == month]
        summary.append(["2026-%02d" % month, len(mine), sum(t["cost"] for t in mine), sum(t["orders"] for t in mine)])
    table_sheet(book, u"월별 요약", [u"월", u"집행 건수", u"광고비 합계(원)", u"주문 수 합계"], summary, [10, 11, 16, 13])
    standard_sheet(book, u"캠페인명", [
        (u"한여름 장보기 주간", u"8월 3일부터 16일까지 진행한 할인 행사 광고"),
        (u"상시 검색", u"연중 집행하는 검색 광고"),
        (u"신규 가입", u"신규 회원 가입 유도"),
        (u"재구매 쿠폰", u"기존 고객 재구매 쿠폰 안내"),
        (u"브랜드 영상", u"브랜드 영상 광고"),
        (u"추석 선물", u"9월 추석 선물 세트 광고"),
    ])
    save(book, "ads-performance.xlsx")

    key["ads-performance.xlsx"] = glossary(AD_NAMES, u"캠페인 일별 성과", u"캠페인명")
    august = [t for t in items if t["day"].month == 8]
    spend = {}
    for t in august:
        spend[t["kind"]] = spend.get(t["kind"], 0) + t["cost"]
    facts["ads"] = {"rows": len(items), "summary": summary,
                    "august_spend_by_campaign": sorted(spend.items(), key=lambda pair: -pair[1])}


# ---------------------------------------------------------------- 6. 센터 증설 일정 (선택)

PROJECTS = [  # 프로젝트, 센터, 계획 시작, 계획 종료, 작업 수, 밀린 날 수, 지연이 시작되는 작업 번호
    (u"동부 센터 자동 분류 설비 증설", u"동부", D(2026, 3, 2), D(2026, 7, 31), 36, 49, 14),
    (u"서부 센터 냉장 구역 확장", u"서부", D(2026, 2, 2), D(2026, 6, 26), 24, 4, 20),
    (u"남부 센터 도크 증설", u"남부", D(2026, 6, 1), D(2026, 10, 30), 24, -2, 99),
    (u"북부 센터 조명 교체", u"북부", D(2026, 7, 6), D(2026, 8, 28), 16, -1, 99),
    (u"중부 센터 주차장 확장", u"중부", D(2026, 9, 1), D(2026, 12, 18), 20, 0, 99),
]
STEPS = [u"설계 검토", u"업체 선정", u"자재 발주", u"기초 공사", u"전기 공사", u"설비 반입", u"설비 설치", u"배선 연결",
         u"소프트웨어 설정", u"시운전", u"안전 점검", u"작업자 교육", u"인수 검사"]
STATE = {u"완료": [(u"완료", 0.6), (u"완료됨", 0.25), (u"종료", 0.15)], u"지연": [(u"지연", 0.5), (u"지연 중", 0.3), (u"일정 지연", 0.2)],
         u"진행": [(u"진행", 0.5), (u"진행중", 0.3), (u"진행 중", 0.2)], u"예정": [(u"예정", 0.7), (u"시작 전", 0.3)]}
LATE_WHY = [(u"설비 납기 지연", 0.4), (u"납기 지연", 0.25), (u"제조사 납기 지연", 0.2), (u"설비 입고 지연", 0.15)]
TODAY = D(2026, 11, 30)


def make_expansion(facts, key):
    rng = random.Random(SEED + 6)
    rows = []
    recap = []
    number = 0
    for name, place, first, last, count, slip, turn in PROJECTS:
        length = (last - first).days + 1
        step = length / float(count)
        finished = None
        for index in range(count):
            number += 1
            plan_start = first + datetime.timedelta(days=int(round(index * step)))
            plan_end = first + datetime.timedelta(days=int(round((index + 1) * step)) - 1)
            shift = slip if index + 1 >= turn else (0 if slip >= 0 else slip)
            if 0 < slip and index + 1 >= turn:
                shift = int(round(slip * min(1.0, (index + 2 - turn) / 3.0)))
            real_start = plan_start + datetime.timedelta(days=shift + rng.randint(0, 1))
            real_end = plan_end + datetime.timedelta(days=shift + rng.randint(0, 1))
            why, memo = None, None
            if real_start > TODAY:
                state, real_start, real_end = u"예정", None, None
            elif real_end > TODAY:
                state, real_end = u"진행", None
            elif shift > 7:
                state, why = u"지연", weighted(rng, LATE_WHY)
                if index + 1 == turn:
                    memo = u"분류 설비 제조사 출하가 7주 밀림"
            else:
                state = u"완료"
            if real_end:
                finished = real_end
            label = u"%s %d차" % (STEPS[index % len(STEPS)], index // len(STEPS) + 1)
            if place == u"동부" and index + 1 == turn:
                label = u"분류 설비 반입"
            rows.append(["W-%03d" % number, name, place, label, rng.choice([u"시설팀", u"물류기획팀", u"구매팀", u"IT운영팀"]),
                         plan_start, plan_end, real_start, real_end, weighted(rng, STATE[state]), why, memo])
        done = finished if slip != 0 or last <= TODAY else None
        if last > TODAY:
            done = None
        recap.append([name, place, first, last, done, (done - last).days if done else None])

    book = Workbook()
    guide_sheet(book, u"%s 센터 증설 일정" % COMPANY, [
        u"시트 「작업 목록」: 증설 작업 하나가 한 줄입니다. 상태와 지연 사유는 담당자가 손으로 적었습니다.",
        u"시트 「프로젝트 요약」: 프로젝트별 계획 완료일과 실제 완료일입니다.",
        u"기준일: 2026년 11월 30일. 그 뒤에 끝나는 작업은 실제 종료일이 비어 있습니다.",
    ] + GUIDE_TAIL)
    table_sheet(book, u"작업 목록",
                [u"작업번호", u"프로젝트", u"센터", u"작업명", u"담당 부서", u"계획 시작일", u"계획 종료일", u"실제 시작일",
                 u"실제 종료일", u"상태", u"지연 사유", u"비고"], rows, [9, 30, 7, 20, 11, 12, 12, 12, 12, 9, 16, 30])
    table_sheet(book, u"프로젝트 요약", [u"프로젝트", u"센터", u"계획 시작일", u"계획 완료일", u"실제 완료일", u"지연 일수"],
                recap, [30, 7, 12, 12, 12, 10])
    save(book, "expansion-schedule.xlsx")
    facts["expansion"] = {"tasks": len(rows), "recap": [[c.isoformat() if isinstance(c, D) else c for c in line] for line in recap]}


def main():
    os.makedirs(DATA, exist_ok=True)
    os.makedirs(ANSWERS, exist_ok=True)
    facts, key = {}, {}
    make_cs(facts, key)
    make_delivery(facts, key)
    make_hr(facts, key)
    make_orders(facts, key)
    make_ads(facts, key)
    make_expansion(facts, key)
    key["story"] = {
        "event": [EVENT[0].isoformat(), EVENT[1].isoformat()],
        "storm": [STORM[0].isoformat(), STORM[1].isoformat()],
        "chain": [
            u"8월 3일부터 16일까지 행사 광고비가 크게 늘었다 (ads-performance.xlsx)",
            u"8월 10일부터 16일까지 주문이 평소의 두 배 가까이 몰렸다 (orders-returns.xlsx 주문)",
            u"동부 센터 분류 설비 증설은 7월 31일 완료 계획이었지만 9월 중순에 끝났다 (expansion-schedule.xlsx)",
            u"동부 센터에서 물량 초과 지연이 8월 10일부터 24일까지 집중됐다 (delivery-log.xlsx)",
            u"배송 지연 문의와 재문의가 늘었다 (cs-tickets.xlsx)",
            u"배송 지연 반품이 신선식품 중심으로 늘었다 (orders-returns.xlsx 반품 대장)",
            u"동부 센터 초과근무가 늘고 9월과 10월에 단기 계약 퇴사가 늘었다 (hr-attendance.xlsx)",
        ],
        "trap": u"8월 12일과 13일의 폭우. 비고에 폭우 메모가 많지만 지연은 10일에 시작해 24일까지 이어졌고 동부 센터에만 몰렸다.",
    }
    with open(os.path.join(ANSWERS, "answer-key.json"), "w", encoding="utf-8") as handle:
        json.dump(key, handle, ensure_ascii=False, indent=1)
    with open(os.path.join(ANSWERS, "facts.json"), "w", encoding="utf-8") as handle:
        json.dump(facts, handle, ensure_ascii=False, indent=1)
    for name in sorted(os.listdir(DATA)):
        if name.endswith(".xlsx"):
            print("%-26s %7.0f KB" % (name, os.path.getsize(os.path.join(DATA, name)) / 1024.0))


if __name__ == "__main__":
    main()
