import 'package:flutter/painting.dart';

/// 화면 색 토큰 (docs/design/ui-concept.md 3번). 이름은 문서와 같다. 화면은 색 값을 직접 적지 않고 여기 것을 쓴다.
const paperColor = Color(0xFFFFFFFF);

/// 검색창, 카드, 고르는 칸의 옅은 바탕.
const fillColor = Color(0xFFF4F6F5);
const inkColor = Color(0xFF191D1B);

/// 보조 글자. 고지, 기준일, 코드·시장, 상장 폐지 종목에 쓴다.
const ink2Color = Color(0xFF626B67);

/// 아이콘과 꺼진 상태. 글자로는 쓰지 않는다 (대비가 모자란다).
const mutedColor = Color(0xFF87908C);
const lineColor = Color(0xFFE6EAE8);

/// 누를 곳: 주 버튼, 켜고 끄기, 고칠 수 있는 숫자.
const keyColor = Color(0xFF007A5A);
const keySoftColor = Color(0xFFE5F4EF);
const keyTextColor = Color(0xFF006E52);

/// 램프. 조건이 켜졌다는 뜻으로만 쓴다. 버튼이나 장식에 쓰지 않는다.
const lampColor = Color(0xFFC77800);

/// 빨강·파랑은 가격이 오르고 내린 방향에만 쓴다.
const upColor = Color(0xFFCE2A2E);
const downColor = Color(0xFF2A67D9);

/// 등락 방향의 색. 0이면 보조 글자색.
Color changeColor(num change) => change > 0 ? upColor : (change < 0 ? downColor : ink2Color);

/// 앱 아이콘과 스플래시에만 쓰는 색 (ui-concept.md 6번). 아이콘의 램프는 어두운 바탕 위라 [lampColor]보다 밝다.
const markInkColor = Color(0xFF1C1915);
const markLineColor = Color(0xFFF4F1EA);
const markLampColor = Color(0xFFF0A63A);
const markLampOffColor = Color(0xFF4A443B);

/// 종목 첫 글자 표시의 바탕. 뜻이 없는 색이라 가격 색·램프 색과 겹치지 않는 것만 둔다.
const avatarColors = [
  Color(0xFF3B5B92),
  Color(0xFF7D4A73),
  Color(0xFF2C6E74),
  Color(0xFF6B5B4B),
  Color(0xFF4A4F58),
  Color(0xFF5A5296),
];
