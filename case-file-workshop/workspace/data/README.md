# 샘플 엑셀

모두 실습용으로 지어낸 자료다. 회사 이름 다온마켓도 지은 이름이고 실제 회사, 직원, 고객과 관계가 없다. `scripts/make-data.py`가 만든다.

| 파일 | 내용 | 손으로 입력한 열 |
|---|---|---|
| `cs-tickets.xlsx` | 고객 문의 대장 2,940줄 | 문의 유형 |
| `delivery-log.xlsx` | 배송 지연 대장 3,790줄, 센터별 일일 물량 | 지연 사유 |
| `hr-attendance.xlsx` | 초과근무 대장 4,760줄, 퇴사 대장, 직원 명부 | 신청 사유, 퇴사 사유 |
| `orders-returns.xlsx` | 반품 대장 990줄, 주문 8,960줄 | 반품 사유 |
| `ads-performance.xlsx` | 캠페인 일별 성과 830줄 | 캠페인명 |
| `expansion-schedule.xlsx` | 센터 증설 작업 120개 | 상태, 지연 사유 |

`checks/cs-sample.csv`는 고객 문의 대장에서 뽑은 30줄에 사람이 맞춰 둔 정답을 붙인 표본이다. 검산에 쓴다.
