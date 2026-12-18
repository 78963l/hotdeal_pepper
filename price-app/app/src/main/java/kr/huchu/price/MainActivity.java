package kr.huchu.price;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public class MainActivity extends Activity {
    private TextView status, log;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(40, 80, 40, 40);

        TextView title = new TextView(this);
        title.setText("🌶️ 후추 가격봇");
        title.setTextSize(24);
        root.addView(title);

        status = new TextView(this);
        status.setTextSize(16);
        status.setPadding(0, 20, 0, 20);
        root.addView(status);

        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        Button start = new Button(this); start.setText("▶ 실행");
        Button stop = new Button(this); stop.setText("■ 중지");
        start.setOnClickListener(v -> { State.setRunning(this, true); refresh(); });
        stop.setOnClickListener(v -> { State.setRunning(this, false); State.awaitingUntil = 0; refresh(); });
        row.addView(start, new LinearLayout.LayoutParams(0, -2, 1));
        row.addView(stop, new LinearLayout.LayoutParams(0, -2, 1));
        root.addView(row);

        android.widget.Switch auto = new android.widget.Switch(this);
        auto.setText("🤖 자동 (끄면 푸시마다 확인 팝업)");
        auto.setTextSize(16);
        auto.setPadding(0, 20, 0, 20);
        auto.setChecked(State.auto(this));
        auto.setOnCheckedChangeListener((v, on) -> { State.setAuto(this, on); refresh(); });
        root.addView(auto);

        Button n = new Button(this); n.setText("① 알림 접근 권한 열기");
        n.setOnClickListener(v -> startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)));
        root.addView(n);
        Button a = new Button(this); a.setText("② 접근성 권한 열기");
        a.setOnClickListener(v -> startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)));
        root.addView(a);

        ScrollView sv = new ScrollView(this);
        log = new TextView(this);
        log.setTextSize(12);
        log.setTextColor(Color.LTGRAY);
        sv.addView(log);
        root.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root);
        State.onLog = () -> runOnUiThread(this::refresh);
    }

    @Override protected void onResume() { super.onResume(); refresh(); }

    private void refresh() {
        boolean notif = Settings.Secure.getString(getContentResolver(), "enabled_notification_listeners") != null
                && Settings.Secure.getString(getContentResolver(), "enabled_notification_listeners")
                   .contains(new ComponentName(this, NotifService.class).flattenToString());
        boolean a11y = A11yService.instance != null;
        String slack = State.cfg(this, "SLACK_BOT_TOKEN").isEmpty() ? "❌" : "✅";
        status.setText((State.running(this) ? (State.auto(this) ? "🟢 실행 중 · 자동" : "🟢 실행 중 · 확인 팝업") : "⚪ 중지됨")
                + "\n알림 권한 " + (notif ? "✅" : "❌") + "   접근성 " + (a11y ? "✅" : "❌") + "   Slack " + slack);
        log.setText(State.logText());
    }
}
