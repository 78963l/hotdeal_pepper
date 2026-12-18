package kr.huchu.price;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.os.Bundle;

/** 자동 모드가 꺼져 있을 때: 푸시마다 '가격 확인할까요?' 확인/취소. */
public class ConfirmActivity extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        setShowWhenLocked(true);
        setTurnScreenOn(true);
        new AlertDialog.Builder(this)
            .setTitle("🌶️ 가격 확인할까요?")
            .setMessage(State.pendingTitle + "\n\n확인을 누르면 토스를 열어 가격을 읽고 Slack에 답장해요.")
            .setPositiveButton("확인", (d, w) -> {
                PendingIntent pi = State.pendingIntent;
                State.pendingIntent = null;
                State.log("✅ 확인 → 실행");
                NotifService.open(getApplicationContext(), pi);
                finish();
            })
            .setNegativeButton("취소", (d, w) -> { State.pendingIntent = null; State.log("❌ 취소함"); finish(); })
            .setOnCancelListener(d -> { State.pendingIntent = null; State.log("❌ 취소함"); finish(); })
            .show();
    }
}
