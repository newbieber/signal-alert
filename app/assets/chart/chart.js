// 앱 차트 (ADR-0024). Dart가 window.signalChart의 함수를 부르고, 이 파일은 SignalChart 채널로 Dart에 알린다.
// 색은 docs/design/ui-concept.md 7-4: 봉 up·down, 거래량은 옅은 회색(volume), 바탕 paper, 글자 ink-2.
// 지표 패널(RSI, MACD)과 켜진 날 마커는 4단계(method)에서 붙인다.
(function () {
  'use strict';
  const C = { paper: '#FFFFFF', ink2: '#626B67', line: '#E6EAE8', volume: '#C9D0CD', up: '#CE2A2E', down: '#2A67D9' };
  // 보이는 맨 왼쪽 봉이 이만큼 안쪽으로 들어오면 더 과거를 달라고 한다.
  const OLDER_MARGIN = 20;

  const LWC = window.LightweightCharts;
  const chart = LWC.createChart(document.getElementById('chart'), {
    autoSize: true,
    // attributionLogo는 TradingView 링크 표기다. 라이선스 조건이라 끄지 않는다 (ADR-0024).
    layout: {
      background: { color: C.paper }, textColor: C.ink2, attributionLogo: true,
      panes: { separatorColor: C.line },
    },
    grid: { vertLines: { visible: false }, horzLines: { color: C.line } },
    rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false },
    localization: { locale: 'ko-KR' },
  });
  const candles = chart.addSeries(LWC.CandlestickSeries, {
    upColor: C.up, downColor: C.down, borderUpColor: C.up, borderDownColor: C.down,
    wickUpColor: C.up, wickDownColor: C.down,
  });
  // 거래량은 아래 패널(1)에 따로 둔다.
  const volume = chart.addSeries(LWC.HistogramSeries, { color: C.volume, priceFormat: { type: 'volume' } }, 1);
  const panes = chart.panes();
  if (panes.length > 1) panes[1].setHeight(80);

  let bars = [];
  let hasOlder = false;
  let askedOlder = false;

  function post(message) {
    if (window.SignalChart) window.SignalChart.postMessage(JSON.stringify(message));
  }

  // 원화는 소수 없이, 그 밖(달러)은 소수 두 자리.
  function useCurrency(currency) {
    const krw = currency === 'KRW';
    const digits = krw ? 0 : 2;
    const text = new Intl.NumberFormat('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
    candles.applyOptions({
      priceFormat: { type: 'custom', minMove: krw ? 1 : 0.01, formatter: price => text.format(price) },
    });
  }

  function draw() {
    candles.setData(bars.map(b => ({ time: b.t, open: b.o, high: b.h, low: b.l, close: b.c })));
    volume.setData(bars.map(b => ({ time: b.t, value: b.v })));
  }

  chart.timeScale().subscribeVisibleLogicalRangeChange(range => {
    if (!range || !hasOlder || askedOlder) return;
    if (range.from < OLDER_MARGIN) {
      askedOlder = true;
      post({ type: 'older' });
    }
  });

  window.signalChart = {
    // 처음 쪽. bars는 오래된 순 [{t:'YYYY-MM-DD', o,h,l,c,v}].
    show(json, older, currency) {
      useCurrency(currency);
      bars = JSON.parse(json);
      hasOlder = older;
      askedOlder = false;
      draw();
      chart.timeScale().fitContent();
    },
    // 더 과거 쪽을 앞에 붙인다. 보던 자리가 튀지 않게 붙인 수만큼 보이는 구간을 옮긴다.
    prepend(json, older) {
      const added = JSON.parse(json);
      const range = chart.timeScale().getVisibleLogicalRange();
      bars = added.concat(bars);
      hasOlder = older;
      askedOlder = false;
      draw();
      if (range) chart.timeScale().setVisibleLogicalRange({ from: range.from + added.length, to: range.to + added.length });
    },
    // 최근 n개 봉만 보이게 한다 (3개월 ≈ 63, 1년 ≈ 250, 5년 ≈ 1250).
    showLast(n) {
      const total = bars.length;
      chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, total - n), to: total - 1 });
    },
  };
  post({ type: 'ready' });
})();
