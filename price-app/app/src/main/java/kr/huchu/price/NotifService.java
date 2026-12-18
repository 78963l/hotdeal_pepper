package kr.huchu.price;

import android.app.ActivityOptions;
import android.app.Notification;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

/** 토스 '쉐어링크 상품' 푸시를 감지. 자동 모드면 바로 열고, 아니면 확인 팝업을 띄운다. */
public class NotifService extends NotificationListenerService {
    static final String TOSS = "viva.republica.toss";
    static volatile NotifService instance;
    private static String lastLabel = "";

    @Override public void onListenerConnected() { instance = this; }
    @Override public void onListenerDisconnected() { instance = null; }

    /** 가격을 Slack에 보낸 뒤 처리한 토스 푸시를 알림창에서 지운다. */
    static void clearPush() {
        String k = State.pushKey;
        NotifService s = instance;
        if (k == null || s == null) return;
        try { s.cancelNotification(k); State.pushKey = null; State.log("처리한 토스 알림 지움"); }
        catch (Exception e) { State.log("알림 지우기 실패: " + e.getMessage()); }
    }
    private static long lastAt = 0;

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (!State.running(this) || !TOSS.equals(sbn.getPackageName())) return;
        Notification n = sbn.getNotification();
        Bundle ex = n.extras;
        String title = String.valueOf(ex.getCharSequence(Notification.EXTRA_TITLE));
        String text = String.valueOf(ex.getCharSequence(Notification.EXTRA_TEXT));
        if (!(title + " " + text).contains("쉐어링크")) return;
        String label = text.equals("null") ? title : text;
        long now = System.currentTimeMillis();
        if (label.equals(lastLabel) && now - lastAt < 8000) return;   // 같은 푸시가 연달아 갱신될 때 한 번만
        lastLabel = label; lastAt = now;
        State.log("푸시 감지: " + label);
        State.pushKey = sbn.getKey();
        if (State.auto(this)) { open(this, n.contentIntent); return; }
        State.pendingIntent = n.contentIntent;
        State.pendingTitle = label;
        Intent i = new Intent(this, ConfirmActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        try {   // 접근성 서비스 쪽에서 띄우면 백그라운드 실행 제한을 받지 않음
            Context c = A11yService.instance != null ? A11yService.instance : this;
            c.startActivity(i);
            State.log("확인 팝업 띄움");
        } catch (Exception e) { State.log("팝업 실패: " + e.getMessage()); }
    }

    /** 토스 푸시를 열고 가격 읽기를 시작한다. */
    static void open(Context c, PendingIntent pi) { open(c, pi, false); }

    /** retry=true 는 토스 홈으로 열려서 토스를 닫은 뒤 같은 푸시를 다시 여는 경우. */
    static void open(Context c, PendingIntent pi, boolean retry) {
        State.awaitingUntil = System.currentTimeMillis() + 150_000;
        State.lastOpened = pi;
        boolean opened = false;
        try {
            if (pi != null) {
                if (Build.VERSION.SDK_INT >= 34) {
                    ActivityOptions o = ActivityOptions.makeBasic();
                    o.setPendingIntentBackgroundActivityStartMode(ActivityOptions.MODE_BACKGROUND_ACTIVITY_START_ALLOWED);
                    pi.send(c, 0, null, null, null, null, o.toBundle());
                } else pi.send();
                opened = true;
                State.log("토스 여는 중 (지문 인증이 뜨면 풀어 주세요)");
            }
        } catch (PendingIntent.CanceledException e) {
            State.log("푸시 열기 실패: " + e.getMessage());
        }
        if (A11yService.instance != null) A11yService.instance.afterPush(opened, retry);
    }
}
