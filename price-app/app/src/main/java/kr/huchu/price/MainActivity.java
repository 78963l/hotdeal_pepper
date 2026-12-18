package kr.huchu.price;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.PowerManager;
import android.os.Bundle;
import android.provider.Settings;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;

public class MainActivity extends Activity {
    private static final int GREEN = 0xFF2E7D32, RED = 0xFFC62828, CARD = 0xFF1E1E1E, LINE = 0xFF333333;
    private TextView status, log, chipNotif, chipA11y, chipBattery, chipSlack;
    private Button power;
    private Switch auto;

    private int dp(float v) { return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()); }

    private GradientDrawable rounded(int color, float radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color); g.setCornerRadius(dp(radiusDp));
        return g;
    }

    private LinearLayout.LayoutParams lp(int w, int h, int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(w, h);
        p.topMargin = dp(top);
        return p;
    }

    private Button wideButton(String text, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTextColor(Color.WHITE);
        b.setBackground(rounded(0xFF2A2A2A, 14));
        b.setPadding(dp(16), dp(14), dp(16), dp(14));
        b.setOnClickListener(l);
        return b;
    }

    /** 상태 칩: 켜져 있으면 초록, 꺼져 있으면 빨강. 누르면 해당 설정으로 */
    private TextView chip(View.OnClickListener l) {
        TextView t = new TextView(this);
        t.setTextSize(14);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setTextColor(Color.WHITE);
        t.setGravity(Gravity.CENTER);
        t.setPadding(dp(6), dp(12), dp(6), dp(12));
        t.setOnClickListener(l);
        return t;
    }

    private void setChip(TextView t, String name, boolean ok) {
        t.setText(name + "\n" + (ok ? "✓ 켜짐" : "✗ 꺼짐"));
        GradientDrawable g = rounded(ok ? GREEN : RED, 14);
        t.setBackground(g);
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        ScrollView page = new ScrollView(this);
        page.setFillViewport(true);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(24), dp(40), dp(24), dp(24));
        page.addView(root);

        TextView title = new TextView(this);
        title.setText("🌶️ 후추 가격봇");
        title.setTextSize(26);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextColor(Color.WHITE);
        title.setGravity(Gravity.CENTER);
        root.addView(title);

        status = new TextView(this);
        status.setTextSize(17);
        status.setTextColor(Color.WHITE);
        status.setGravity(Gravity.CENTER);
        status.setLineSpacing(dp(4), 1f);
        root.addView(status, lp(-1, -2, 12));

        // 알림 / 접근성 / Slack 상태 칩
        LinearLayout chips = new LinearLayout(this);
        chips.setOrientation(LinearLayout.HORIZONTAL);
        chipNotif = chip(v -> openNotifAccess());
        chipA11y = chip(v -> openA11y());
        chipBattery = chip(v -> openBattery());
        chipSlack = chip(v -> State.log(State.cfg(this, "SLACK_BOT_TOKEN").isEmpty()
                ? "Slack 토큰이 없어요. PC에서 slack.env 넣고 다시 빌드해 주세요" : "Slack 토큰 들어 있어요"));
        TextView[] cs = { chipNotif, chipA11y, chipBattery, chipSlack };
        for (int i = 0; i < cs.length; i++) {
            LinearLayout.LayoutParams cp = new LinearLayout.LayoutParams(0, -2, 1f);
            if (i > 0) cp.leftMargin = dp(8);
            chips.addView(cs[i], cp);
        }
        root.addView(chips, lp(-1, -2, 14));

        // 동그란 실행/중지 토글 버튼 하나
        power = new Button(this);
        power.setTextSize(24);
        power.setTypeface(Typeface.DEFAULT_BOLD);
        power.setTextColor(Color.WHITE);
        power.setAllCaps(false);
        power.setOnClickListener(v -> {
            boolean on = !State.running(this);
            if (on && openFirstMissing()) return;      // 권한이 빠져 있으면 실행 대신 그 설정부터 연다
            State.setRunning(this, on);
            if (!on) { State.awaitingUntil = 0; State.pendingIntent = null; }
            refresh();
        });
        LinearLayout.LayoutParams pp = new LinearLayout.LayoutParams(dp(180), dp(180));
        pp.gravity = Gravity.CENTER_HORIZONTAL;
        pp.topMargin = dp(28);
        root.addView(power, pp);

        // 자동 토글 (카드)
        LinearLayout autoCard = new LinearLayout(this);
        autoCard.setOrientation(LinearLayout.VERTICAL);
        autoCard.setBackground(rounded(CARD, 16));
        autoCard.setPadding(dp(18), dp(14), dp(18), dp(14));
        auto = new Switch(this);
        auto.setText("🤖 자동 실행");
        auto.setTextSize(17);
        auto.setTextColor(Color.WHITE);
        auto.setMinHeight(dp(48));
        auto.setChecked(State.auto(this));
        auto.setOnCheckedChangeListener((v, on) -> { State.setAuto(this, on); refresh(); });
        autoCard.addView(auto);
        TextView autoHint = new TextView(this);
        autoHint.setText("끄면 푸시가 올 때마다 확인/취소 팝업이 떠요");
        autoHint.setTextSize(13);
        autoHint.setTextColor(0xFF999999);
        autoCard.addView(autoHint);
        root.addView(autoCard, lp(-1, -2, 28));

        root.addView(wideButton("① 알림 접근 권한 열기", v -> openNotifAccess()), lp(-1, -2, 20));
        root.addView(wideButton("② 접근성 권한 열기", v -> openA11y()), lp(-1, -2, 12));
        root.addView(wideButton("③ 배터리 제한 없음으로 설정", v -> openBattery()), lp(-1, -2, 12));
        TextView batHint = new TextView(this);
        batHint.setText("삼성폰은 설정 → 배터리 → 백그라운드 사용 한도에서 '절전 예외 앱'에 후추 가격봇도 넣어 주세요");
        batHint.setTextSize(13);
        batHint.setTextColor(0xFF999999);
        root.addView(batHint, lp(-1, -2, 6));

        TextView logTitle = new TextView(this);
        logTitle.setText("로그");
        logTitle.setTextSize(14);
        logTitle.setTextColor(0xFF999999);
        root.addView(logTitle, lp(-1, -2, 28));

        log = new TextView(this);
        log.setTextSize(13);
        log.setTextColor(0xFFBBBBBB);
        log.setLineSpacing(dp(3), 1f);
        log.setBackground(rounded(CARD, 12));
        log.setPadding(dp(14), dp(12), dp(14), dp(12));
        log.setMinHeight(dp(160));
        root.addView(log, lp(-1, -2, 8));

        page.setBackgroundColor(0xFF121212);
        setContentView(page);
        State.onLog = () -> runOnUiThread(this::refresh);
    }

    @Override protected void onResume() { super.onResume(); refresh(); }

    // ---------- 권한 ----------
    private boolean hasNotif() {
        String listeners = Settings.Secure.getString(getContentResolver(), "enabled_notification_listeners");
        return listeners != null && listeners.contains(new ComponentName(this, NotifService.class).flattenToString());
    }

    private boolean hasA11y() {
        if (A11yService.instance != null) return true;
        String s = Settings.Secure.getString(getContentResolver(), Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
        return s != null && s.contains(new ComponentName(this, A11yService.class).flattenToString());
    }

    private boolean hasBattery() {
        PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
        return pm != null && pm.isIgnoringBatteryOptimizations(getPackageName());
    }

    /** 첫 번째로 빠진 권한 설정을 연다. 열었으면 true */
    private boolean openFirstMissing() {
        if (!hasNotif()) { State.log("먼저 알림 접근 권한을 켜 주세요"); openNotifAccess(); return true; }
        if (!hasA11y()) { State.log("먼저 접근성 권한을 켜 주세요"); openA11y(); return true; }
        if (!hasBattery()) { State.log("배터리 제한 없음으로 바꿔 주세요"); openBattery(); return true; }
        return false;
    }

    private boolean tryStart(Intent i) {
        try { startActivity(i); return true; } catch (Exception e) { return false; }
    }

    private void openNotifAccess() {
        Intent d = new Intent("android.settings.NOTIFICATION_LISTENER_DETAIL_SETTINGS")   // 안드로이드 11+: 우리 앱 화면으로 바로
                .putExtra("android.provider.extra.NOTIFICATION_LISTENER_COMPONENT_NAME",
                        new ComponentName(this, NotifService.class).flattenToString());
        if (!tryStart(d)) tryStart(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS));
    }

    private void openA11y() {
        Intent d = new Intent("android.settings.ACCESSIBILITY_DETAILS_SETTINGS")          // 지원하는 폰은 우리 서비스 화면으로 바로
                .putExtra(Intent.EXTRA_COMPONENT_NAME, new ComponentName(this, A11yService.class).flattenToString());
        if (!tryStart(d)) tryStart(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
        State.log("설치된 앱 → 후추 가격봇 (토스 가격 읽기)를 켜 주세요");
    }

    private void openBattery() {
        if (hasBattery()) { State.log("배터리 제한 없음 이미 켜져 있어요"); tryStart(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)); return; }
        Intent req = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName()));
        if (!tryStart(req)) tryStart(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
    }

    private void refresh() {
        boolean notif = hasNotif();
        boolean a11y = hasA11y();
        boolean battery = hasBattery();
        boolean slack = !State.cfg(this, "SLACK_BOT_TOKEN").isEmpty();
        boolean on = State.running(this);

        power.setText(on ? "■\n중지" : "▶\n실행");
        GradientDrawable circle = new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);
        circle.setColor(on ? RED : GREEN);
        circle.setStroke(dp(6), on ? 0x55C62828 : 0x552E7D32);
        power.setBackground(circle);

        status.setText(on ? (State.auto(this) ? "🟢 실행 중 · 자동" : "🟢 실행 중 · 확인 팝업") : "⚪ 중지됨");
        setChip(chipNotif, "알림", notif);
        setChip(chipA11y, "접근성", a11y);
        setChip(chipBattery, "배터리", battery);
        setChip(chipSlack, "Slack", slack);
        if (auto.isChecked() != State.auto(this)) auto.setChecked(State.auto(this));
        String t = State.logText();
        log.setText(t.isEmpty() ? "아직 기록이 없어요" : t);
    }
}
