package kr.huchu.price;

import android.accessibilityservice.AccessibilityService;
import android.graphics.Rect;
import android.os.Handler;
import android.os.Looper;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 토스 상품 화면에서 가격 글자만 읽는다. 아무것도 누르지 않는다.
 * (예외: 푸시가 직접 안 열릴 때 알림창에서 그 '쉐어링크 상품' 알림 하나만 누름, 끝나면 홈으로)
 * 지문/비밀번호 인증 화면은 건드리지 않고 사람이 풀 때까지 기다린다.
 */
public class A11yService extends AccessibilityService {
    static volatile A11yService instance;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Runnable scanTask = this::scan;
    private static final Pattern WON = Pattern.compile("^([\\d,]+)원$");
    private static final Pattern UNIT = Pattern.compile("^(.+당\\s*[\\d,]+원)$");
    private static final Pattern PCT = Pattern.compile("(\\d+)%");

    @Override protected void onServiceConnected() { instance = this; State.log("가격 읽기(접근성) 연결됨"); }
    @Override public void onInterrupt() { }
    @Override public void onDestroy() { instance = null; super.onDestroy(); }

    private static volatile long tossSeenAt = 0;   // 토스 화면 이벤트를 마지막으로 본 시각
    private long openedAt = 0;
    private boolean dumped = false;   // 상품명을 못 찾을 때 화면 글자를 한 번만 로그로 남김

    /**
     * 푸시를 연 직후 호출.
     * - 열기 요청이 성공했으면 토스가 뜰 때까지(로딩·지문 인증 포함) 최대 10초 기다리고,
     *   그동안 토스 화면이 한 번이라도 보이면 알림창은 건드리지 않는다.
     * - 열기 요청 자체가 실패했거나 10초 동안 토스가 전혀 안 떴을 때만 알림창에서 눌러 본다.
     */
    void afterPush(boolean opened) { afterPush(opened, false); }

    void afterPush(boolean opened, boolean retried) {
        openedAt = System.currentTimeMillis();
        dumped = false;   // (토스 홈 감지 후 다시 열기는 상품 화면을 홈으로 착각해 무한 반복돼서 뺌)
        if (!opened) { h.postDelayed(this::fallbackToShade, 300); return; }
        h.postDelayed(() -> {
            if (tossSeenAt >= openedAt || isTossFront()) return;     // 토스가 떴음 → 정상
            if (System.currentTimeMillis() > State.awaitingUntil) return;
            State.log("10초 동안 토스가 안 떠서 알림창에서 찾아볼게요");
            fallbackToShade();
        }, 10_000);
    }

    /** 토스가 앞에서 사라질 때까지 뒤로가기(최대 8번, '한 번 더 누르면 종료' 포함), 그다음 같은 푸시를 다시 연다. */
    private void closeTossThenReopen(int tries) {
        if (!isTossFront()) {
            State.log("토스 닫힘 → 푸시 다시 열기");
            h.postDelayed(() -> NotifService.open(this, State.lastOpened, true), 1_000);
            return;
        }
        if (tries >= 8) { State.log("토스가 안 닫혀요. 이번 가격은 건너뜀"); performGlobalAction(GLOBAL_ACTION_HOME); return; }
        performGlobalAction(GLOBAL_ACTION_BACK);
        h.postDelayed(() -> closeTossThenReopen(tries + 1), 500);
    }

    private boolean isTossFront() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        return root != null && root.getPackageName() != null && NotifService.TOSS.equals(root.getPackageName().toString());
    }

    private void fallbackToShade() {
        if (isTossFront()) return;
        State.log("알림창에서 푸시 누르기 시도");
        performGlobalAction(GLOBAL_ACTION_NOTIFICATIONS);
        h.postDelayed(this::clickShareNotif, 1200);
    }

    private void clickShareNotif() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return;
        List<AccessibilityNodeInfo> found = root.findAccessibilityNodeInfosByText("쉐어링크");
        for (AccessibilityNodeInfo n : found) {
            AccessibilityNodeInfo c = n;
            while (c != null && !c.isClickable()) c = c.getParent();
            if (c != null) { c.performAction(AccessibilityNodeInfo.ACTION_CLICK); State.log("알림 누름"); return; }
        }
        State.log("알림창에서 쉐어링크 알림을 못 찾음");
        performGlobalAction(GLOBAL_ACTION_BACK);
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent e) {
        if (System.currentTimeMillis() > State.awaitingUntil || !State.running(this)) return;
        CharSequence p = e.getPackageName();
        if (p == null || !NotifService.TOSS.equals(p.toString())) return;
        tossSeenAt = System.currentTimeMillis();
        h.removeCallbacks(scanTask);
        h.postDelayed(scanTask, 700);
    }

    private static class N { String text, desc; Rect r = new Rect(); }

    private void collect(AccessibilityNodeInfo n, List<N> out, int depth) {
        if (n == null || depth > 60) return;
        N x = new N();
        x.text = n.getText() == null ? "" : n.getText().toString().trim();
        x.desc = n.getContentDescription() == null ? "" : n.getContentDescription().toString().trim();
        n.getBoundsInScreen(x.r);
        if (!x.text.isEmpty() || !x.desc.isEmpty()) out.add(x);
        for (int i = 0; i < n.getChildCount(); i++) collect(n.getChild(i), out, depth + 1);
    }

    private static int num(String s) { return Integer.parseInt(s.replaceAll("[^\\d]", "")); }

    private void scan() {
        if (System.currentTimeMillis() > State.awaitingUntil) return;
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null || root.getPackageName() == null || !NotifService.TOSS.equals(root.getPackageName().toString())) return;
        List<N> ns = new ArrayList<>();
        collect(root, ns, 0);
        String name = null, unit = "";
        Integer orig = null, pct = null, sale = null;
        int origY = -1;
        for (N x : ns) {
            if (name == null && x.desc.startsWith("상품명 ")) name = x.desc.substring(4).trim();
            if (pct == null && x.desc.startsWith("할인율")) { Matcher m = PCT.matcher(x.desc); if (m.find()) pct = Integer.parseInt(m.group(1)); }
            if (orig == null && x.desc.startsWith("원가")) { try { orig = num(x.desc); origY = x.r.top; } catch (Exception ignored) { } }
        }
        if (name == null) {                                         // 아직 상품 화면 아님 (인증 중 등)
            if (!dumped && System.currentTimeMillis() - openedAt > 5_000) {   // 5초 넘게 못 찾으면 화면 글자를 남겨 원인 파악
                dumped = true;
                StringBuilder sb = new StringBuilder();
                int k = 0;
                for (N x : ns) {
                    String v = !x.desc.isEmpty() ? "[" + x.desc + "]" : x.text;
                    if (v.length() > 30) v = v.substring(0, 30);
                    sb.append(v).append(" | ");
                    if (++k >= 15) break;
                }
                State.log("상품명을 못 찾음. 화면 글자: " + sb);
            }
            return;
        }
        State.productSeenAt = System.currentTimeMillis();
        for (N x : ns) {                                            // 판매가: 원가 아래쪽 첫 '0,000원' (원가 라벨이 아닌 것)
            Matcher m = WON.matcher(x.text);
            if (!m.matches() || x.desc.startsWith("원가")) continue;
            if (origY >= 0 && x.r.top < origY) continue;
            int v = num(m.group(1));
            if (orig != null && v >= orig) continue;
            sale = v; break;
        }
        for (N x : ns) { Matcher m = UNIT.matcher(x.text); if (m.matches() && unit.isEmpty()) unit = m.group(1); }
        if (sale == null) return;
        if (name.equals(State.lastDoneName) && System.currentTimeMillis() - State.lastDoneAt < 600_000) return;
        State.awaitingUntil = 0;
        State.lastDoneName = name; State.lastDoneAt = System.currentTimeMillis();
        final String fName = name, fUnit = unit; final int fSale = sale; final Integer fOrig = orig;
        State.log("읽음: " + name + " / " + sale + "원" + (orig != null ? " (원가 " + orig + ", " + pct + "%)" : "") + (unit.isEmpty() ? "" : " / " + unit));
        new Thread(() -> {
            String res;
            try { res = Slack.postPrice(this, fName, fSale, fOrig, fUnit); } catch (Exception ex) { res = "Slack 오류: " + ex.getMessage(); }
            State.log(res);
            if (res.contains("완료") || res.contains("전송")) {          // Slack에 잘 올라갔으면 그 토스 푸시는 지움
                if (!res.startsWith("전송 실패")) NotifService.clearPush();
            }
        }).start();
        h.postDelayed(() -> performGlobalAction(GLOBAL_ACTION_HOME), 800);   // 토스 화면 닫기
    }
}
