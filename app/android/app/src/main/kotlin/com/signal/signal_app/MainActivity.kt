package com.signal.signal_app

import android.os.Build
import android.os.Bundle
import io.flutter.embedding.android.FlutterActivity

class MainActivity : FlutterActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // 안드로이드 12부터는 OS가 시작 그림을 흐리게 지우며 걷는다. 앱의 스플래시가 같은 그림에서 이어받으므로
        // 바로 걷어야 깜빡이지 않는다 (lib/ui/splash/splash_gate.dart).
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            splashScreen.setOnExitAnimationListener { it.remove() }
        }
    }
}
