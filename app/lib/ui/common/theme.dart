import 'package:flutter/material.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 앱 테마 (docs/design/ui-concept.md). 색·글자·모서리·버튼 규칙은 여기 한 곳에만 둔다.
///
/// 오류 글에도 빨강을 쓰지 않는다. 빨강은 가격 상승 색이라 굵은 먹색 글과 테두리로 알린다.
ThemeData signalTheme() {
  const scheme = ColorScheme.light(
    primary: keyColor,
    onPrimary: paperColor,
    secondary: keyColor,
    onSecondary: paperColor,
    surface: paperColor,
    onSurface: inkColor,
    onSurfaceVariant: ink2Color,
    surfaceTint: Colors.transparent,
    outline: mutedColor,
    outlineVariant: lineColor,
    error: inkColor,
    onError: paperColor,
  );
  final button = RoundedRectangleBorder(borderRadius: BorderRadius.circular(16));
  final input = BorderRadius.circular(14);
  const buttonText = TextStyle(fontSize: 16, fontWeight: FontWeight.w700, letterSpacing: 0);

  OutlineInputBorder outline(Color color, double width) => OutlineInputBorder(
    borderRadius: input,
    borderSide: BorderSide(color: color, width: width),
  );

  return ThemeData(
    colorScheme: scheme,
    scaffoldBackgroundColor: paperColor,
    textTheme: _text,
    appBarTheme: AppBarTheme(
      backgroundColor: paperColor,
      foregroundColor: inkColor,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleSpacing: 20,
      titleTextStyle: _text.titleLarge,
    ),
    dividerTheme: const DividerThemeData(color: lineColor, thickness: 1, space: 1),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: const Size(64, 54), shape: button, textStyle: buttonText),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(64, 52),
        foregroundColor: inkColor,
        backgroundColor: fillColor,
        side: BorderSide.none,
        shape: button,
        textStyle: buttonText.copyWith(fontSize: 15, fontWeight: FontWeight.w600),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: ink2Color,
        shape: button,
        textStyle: buttonText.copyWith(fontSize: 15, fontWeight: FontWeight.w600),
      ),
    ),
    switchTheme: SwitchThemeData(
      thumbColor: const WidgetStatePropertyAll(paperColor),
      trackColor: WidgetStateProperty.resolveWith(
        (states) => states.contains(WidgetState.selected) ? keyColor : mutedColor,
      ),
      trackOutlineColor: const WidgetStatePropertyAll(Colors.transparent),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: fillColor,
      border: OutlineInputBorder(borderRadius: input, borderSide: BorderSide.none),
      enabledBorder: OutlineInputBorder(borderRadius: input, borderSide: BorderSide.none),
      focusedBorder: outline(keyColor, 1.5),
      errorBorder: outline(inkColor, 1.5),
      focusedErrorBorder: outline(inkColor, 2),
      hintStyle: _text.bodyMedium!.copyWith(color: ink2Color),
      labelStyle: const TextStyle(color: ink2Color, letterSpacing: 0),
      helperStyle: _text.bodySmall,
      errorStyle: problemStyle,
      errorMaxLines: 3,
    ),
    listTileTheme: ListTileThemeData(
      contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 4),
      titleTextStyle: _text.titleSmall,
      subtitleTextStyle: _text.bodySmall,
      iconColor: mutedColor,
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 64,
      backgroundColor: paperColor,
      elevation: 0,
      indicatorColor: Colors.transparent,
      iconTheme: WidgetStateProperty.resolveWith(
        (states) => IconThemeData(size: 26, color: states.contains(WidgetState.selected) ? inkColor : mutedColor),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (states) => _style(
          12,
          states.contains(WidgetState.selected) ? FontWeight.w700 : FontWeight.w500,
          color: states.contains(WidgetState.selected) ? inkColor : ink2Color,
        ),
      ),
    ),
    progressIndicatorTheme: const ProgressIndicatorThemeData(color: keyColor, linearTrackColor: fillColor),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: inkColor,
      contentTextStyle: _text.bodyMedium!.copyWith(color: paperColor),
      behavior: SnackBarBehavior.floating,
      elevation: 0,
      shape: button,
    ),
  );
}

/// 칸 아래에 붙는 거절·오류 문장.
final problemStyle = _style(13, FontWeight.w700);

/// 글자 크기 (ui-concept.md 4번). 시스템 글꼴, 숫자는 고정폭.
final _text = TextTheme(
  headlineMedium: _style(26, FontWeight.w700, height: 1.3), // 큰 물음·안내 제목
  headlineSmall: _style(32, FontWeight.w700, height: 1.2), // 종목 상세의 가격
  titleLarge: _style(22, FontWeight.w700, height: 1.3), // 화면 제목
  titleMedium: _style(18, FontWeight.w700, height: 1.35), // 칸 제목
  titleSmall: _style(16, FontWeight.w600, height: 1.35), // 종목 이름, 줄 제목, 값
  bodyLarge: _style(15, FontWeight.w400),
  bodyMedium: _style(15, FontWeight.w400),
  bodySmall: _style(13, FontWeight.w400, color: ink2Color), // 기준일, 고지, 코드·시장
);

TextStyle _style(double size, FontWeight weight, {double height = 1.45, Color color = inkColor}) => TextStyle(
  fontSize: size,
  fontWeight: weight,
  height: height,
  letterSpacing: 0,
  color: color,
  fontFeatures: const [FontFeature.tabularFigures()],
);
