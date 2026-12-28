# 시세 데이터 출처 조사 — 분봉·체결(틱)까지 저장하려면 어디서 받나

- 조사일: 2026-11-19
- 왜: [ADR-0015](adr/0015-realtime-readiness.md) 보충. 원본은 체결(틱)이고, 봉은 묶어서 만들고, 차트는 닫힌 봉(저장소) + 열린 봉(스트림)으로 그린다. 그러려면 과거 움직임을 DB에 다 가지고 있어야 한다. 그 데이터를 어디서 받을 수 있나.
- 읽는 법: **확인**은 공식 문서·명세에서 직접 본 것이다. **2차 자료**는 블로그·비교 글에서 본 것이라 쓰기 전에 공식 문서로 다시 확인한다. 요금은 바뀌니 고를 때 다시 본다.

## 1. 먼저 알아 둘 것: 문제는 둘이다

거래소(업비트, 바이낸스)와 증권사(토스)는 체결이 자기에게서 일어나거나 시세를 직접 받는다. 그래서 과거 움직임을 처음부터 다 갖고 있고, 요청이 오면 자기 저장소에서 읽어 보여 준다. 우리는 남에게서 받아 쓰는 쪽이라 문제가 둘로 나뉜다.

1. **데이터를 얻을 수 있나.** 과거 분봉·체결을 얼마나 거슬러 받을 수 있나. 앞으로의 체결을 실시간으로 받을 수 있나.
2. **남에게 보여 줘도 되나 (라이선스).** 증권사 API는 대개 계좌 주인 본인이 쓰라고 연다. 받은 시세를 다른 회원에게 보여 주는 것(재배포·표시)은 거래소·데이터 회사와 따로 계약해야 하는 경우가 많다. ADR-0001의 "KIS 시세는 본인 계좌 용도라 첫 버전은 혼자 쓰고, 공개용 출처로 바꾼 뒤 남에게 연다"가 이 문제다.

**비용과 막힘은 대부분 2번에서 생긴다.** 1번만 보면 무료 증권사 API로도 꽤 된다.

## 2. 한국 주식

| 출처 | 분봉 | 체결(틱) | 과거를 얼마나 | 남에게 보여 주기 | 근거 |
| --- | --- | --- | --- | --- | --- |
| **토스증권 Open API** (지금 씀) | `GET /api/v1/candles?interval=1m`, 200개씩, `before` 커서 | 웹소켓 `wss://openapi-ws.tossinvest.com/ws/v1`의 `realtime-trade` 채널 (실시간) | 분봉을 얼마나 과거까지 주는지 명세에 없음. 실제로 불러 봐야 앎 | 약관을 찾지 못함. developers.tossinvest.com 약관 원문 확인 필요 | **확인**: 공개 명세 openapi.json 1.2.28, asyncapi.json |
| **한국투자증권 KIS Open API** | 당일 분봉 `FHKST03010200`(1회 30건, 당일만), 과거 일자 분봉 `FHKST03010230`(1회 120건, 날짜 지정) | 체결 조회 API와 실시간 웹소켓이 있음 | 과거 분봉 **최대 1년** (KIS 공식 예제 설명 문구라고 인용) | 본인 계좌 용도 ([ADR-0001](adr/0001-market-data-source.md)) | **2차 자료**: AlgoLab 2026-08-14 |
| **키움 REST API** | `ka10080` (1·3·5·10·15·30·45·60분) | `ka10079` 틱 차트 (1·3·5·10·30틱) | 명세 표에 숫자 없음. 연속 조회(`cont-yn`)를 끝까지 돌려 재 보라고 권함 | 확인 못 함 | **2차 자료**: AlgoLab 2026-08-23 |
| **KRX 정보데이터시스템** | — | 체결장·호가장 대용량 데이터 상품 (2025-05부터 클라우드로 내려받기) | 과거 전체 (상품별) | 유료 상품. 이용 조건은 상품 약관 확인 | **2차 자료**: 기사 2025-05-23 |
| **코스콤** | 실시간 시세 공급 | 실시간 시세 공급 | — | 서비스에 시세를 싣는 정식 경로. 견적을 따로 받아야 함 (ADR-0015 맥락) | **2차 자료** |

## 3. 미국 주식

| 출처 | 무엇을 | 과거 | 남에게 보여 주기 | 비용 (조사 시점, 다시 확인) | 근거 |
| --- | --- | --- | --- | --- | --- |
| **Massive** (옛 Polygon.io, 2025-10-30 이름 바뀜) | 체결·분봉·초봉, 전 거래소 통합(SIP) | 오래 보관 | 사업자 요금제에 표시·재배포 권리가 따로 있음 | 사업자 요금제 월 $2,000~4,000 + 거래소 이용료 + 사용자당(비전문가 월 $1) 요금. ADR-0015의 2026-11-10 조사(월 $2,499 + $1,999 + 거래소)와 결이 같음 | **2차 자료** |
| **Alpaca** | 분봉·체결 | 있음 | 개인 투자용. 남에게 보여 주는 조건은 따로 확인 | 무료는 IEX 한 거래소(전체 거래량의 2~5%)만, 전 거래소(SIP)는 월 $99 | **2차 자료** |
| **Databento** | 체결(틱)·호가, 50개 넘는 거래소의 공식 배포사 | 깊음 | 라이선스 배포사라 계약으로 정함 | 쓴 만큼 냄. 실시간과 과거 요금이 따로 | **2차 자료** |
| **토스증권 Open API** | 미국 주식 일봉·분봉, 실시간 체결 | 한국과 같음 | 한국과 같음 | 무료 | **확인**: 명세 |

## 4. 우리에게 맞춰 보면

- **과거 분봉은 어디서도 길게 못 받는다.** 증권사 API는 1년 정도(KIS 기준)이고, 그보다 길면 유료 데이터 상품이다. 그래서 거래소처럼 과거를 다 가지려면 **받을 수 있게 된 날부터 우리가 쌓아야** 한다. 일봉 백필(5년)과 달리 분봉은 늦게 시작할수록 과거가 짧다.
- **공개 전(본인 용도) 동안은 무료 증권사 API로 데이터를 얻을 수 있다.** 설계는 여러 사용자 기준이고, 막히는 것은 남에게 보여 줄 권리뿐이다. 토스는 분봉과 실시간 체결을 이미 주고, 키 하나로 된다. 지금 일봉에 쓰는 백필·매일 수집과 같은 구조(`interval`만 다름, `candle_backfills`도 그대로)로 분봉을 쌓을 수 있다. 저장소는 ADR-0015대로 `daily_candles`가 아니라 따로 정한다.
- **남에게 열 때는 출처를 바꿔야 할 가능성이 크다.** 한국은 코스콤 또는 KRX 상품, 미국은 Massive·Databento 같은 공식 배포사다. 비용의 대부분이 여기서 나온다 (ADR-0015 맥락).

## 5. 정하기 전에 확인할 것

1. 토스 Open API 약관에 받은 시세를 다른 회원에게 보여 주는 것을 막는 조항이 있는지 (developers.tossinvest.com).
2. 토스 분봉(`interval=1m`)을 `before`로 얼마나 과거까지 받을 수 있는지. 토스 키가 있는 Windows에서 실제로 불러 본다.
3. KIS 과거 분봉 1년이 공식 문서 원문에서도 같은지 (apiportal.koreainvestment.com).
4. 코스콤·KRX 시세의 서비스 게재 조건과 견적.

## 출처

- 토스증권 공개 명세: [openapi.json](https://openapi.tossinvest.com/openapi-docs/latest/openapi.json), [asyncapi.json](https://openapi.tossinvest.com/openapi-docs/latest/asyncapi.json)
- KIS 분봉: [AlgoLab — KIS 분봉 데이터 (2026)](https://algolab.co.kr/blog/stock-minute-candle-data-kis-api-2026)
- 키움 차트: [AlgoLab — 키움 REST 일·분·틱 차트 (2026)](https://algolab.co.kr/blog/kiwoom-rest-api-chart-daily-minute-tick-2026)
- KRX 대용량 데이터: [The Korea Times (2025-05-23)](https://www.koreatimes.co.kr/business/20250523/korea-exchange-launches-cloud-service-for-large-scale-data-downloads)
- Massive 사업자 요금: [Massive 블로그 — Nasdaq Basic](https://massive.com/blog/polygon-integrates-nasdaq-basic-to-deliver-market-data-to-leading-applications-and-websites), [요금 정리 (qveris)](https://qveris.ai/guides/polygon-pricing-optimized/)
- Alpaca 과거 시세: [Alpaca 문서](https://docs.alpaca.markets/docs/historical-stock-data-1)
- Databento: [databento.com/stocks](https://databento.com/stocks)
- API 비교: [market data apis compared 2026](https://aifinhub-monorepo.pages.dev/articles/market-data-apis-compared-2026/)
