package kr.huchu.price;

import android.content.Context;
import android.content.SharedPreferences;

import java.io.InputStream;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.Properties;

/** 앱 전역 상태 (실행 여부, 대기 중인 푸시, 로그, 설정). */
final class State {
    static volatile long awaitingUntil = 0;      // 푸시를 연 뒤 가격을 기다리는 마감 시각
    static volatile String lastDoneName = "";
    static volatile long lastDoneAt = 0;
    private static final List<String> logs = new ArrayList<>();
    static Runnable onLog;

    static volatile android.app.PendingIntent pendingIntent;   // 확인 대기 중인 토스 푸시
    static volatile android.app.PendingIntent lastOpened;      // 마지막으로 연 토스 푸시 (홈으로 열렸을 때 다시 열기용)
    static volatile long productSeenAt = 0;
    static volatile String pushKey;                            // 지금 처리 중인 토스 푸시 (가격 보낸 뒤 지우기용)                    // 토스 상품 화면(상품명)을 마지막으로 본 시각
    static volatile String pendingTitle = "";
    static boolean auto(Context c) { return prefs(c).getBoolean("auto", false); }
    static void setAuto(Context c, boolean v) { prefs(c).edit().putBoolean("auto", v).apply(); log(v ? "🤖 자동 모드 켬" : "🙋 확인 모드 (자동 끔)"); }
    static boolean running(Context c) { return prefs(c).getBoolean("running", false); }
    static void setRunning(Context c, boolean v) { prefs(c).edit().putBoolean("running", v).apply(); log(v ? "▶ 실행" : "■ 중지"); }
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences("huchu", Context.MODE_PRIVATE); }

    static synchronized void log(String m) {
        String t = new SimpleDateFormat("HH:mm:ss", Locale.KOREA).format(new Date());
        logs.add(0, t + "  " + m);
        while (logs.size() > 60) logs.remove(logs.size() - 1);
        Runnable r = onLog;
        if (r != null) r.run();
    }
    static synchronized String logText() { return String.join("\n", logs); }

    private static Properties cfg;
    static synchronized String cfg(Context c, String k) {
        if (cfg == null) {
            cfg = new Properties();
            try (InputStream in = c.getAssets().open("config.properties")) {
                Properties raw = new Properties();
                raw.load(new java.io.InputStreamReader(in, java.nio.charset.StandardCharsets.UTF_8));
                for (String rk : raw.stringPropertyNames()) cfg.setProperty(rk.replace("\uFEFF", "").trim(), raw.getProperty(rk));
            } catch (Exception ignored) { }
        }
        return cfg.getProperty(k, "").trim();
    }
}
