package kr.huchu.price;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

/** Slack: 봇 질문 스레드를 찾아 '가격:' 답장을 단다. */
final class Slack {
    private static String http(String method, String url, String token, String json) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setRequestMethod(method);
        c.setConnectTimeout(15000); c.setReadTimeout(15000);
        c.setRequestProperty("Authorization", "Bearer " + token);
        if (json != null) {
            c.setDoOutput(true);
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            try (OutputStream o = c.getOutputStream()) { o.write(json.getBytes(StandardCharsets.UTF_8)); }
        }
        try (InputStream in = c.getResponseCode() < 400 ? c.getInputStream() : c.getErrorStream()) {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] buf = new byte[8192]; int n;
            while ((n = in.read(buf)) > 0) b.write(buf, 0, n);
            return b.toString("UTF-8");
        }
    }

    static String key(String name) {
        String s = name.replaceAll("[\\s,]", "");
        return s.length() > 14 ? s.substring(0, 14) : s;
    }

    /** 결과 문자열 반환 */
    static String postPrice(Context ctx, String name, int sale, Integer orig, String extra) throws Exception {
        String token = State.cfg(ctx, "SLACK_BOT_TOKEN"), ch = State.cfg(ctx, "SLACK_CHANNEL_ID");
        if (token.isEmpty() || ch.isEmpty()) return "Slack 설정 없음";
        String hist = http("GET", "https://slack.com/api/conversations.history?limit=40&channel=" + URLEncoder.encode(ch, "UTF-8"), token, null);
        JSONObject h = new JSONObject(hist);
        if (!h.optBoolean("ok")) return "Slack 조회 실패: " + h.optString("error");
        JSONArray msgs = h.getJSONArray("messages");
        String want = key(name), threadTs = null;
        for (int i = 0; i < msgs.length(); i++) {
            JSONObject m = msgs.getJSONObject(i);
            String t = m.optString("text");
            if (m.has("bot_id") && key(t.replace("*", "")).length() > 0 && t.replace("*", "").replaceAll("[\\s,]", "").contains(want)
                    && t.contains("답장")) { threadTs = m.getString("ts"); break; }
        }
        String body = "가격: " + sale + (orig != null ? " " + orig : "") + (extra.isEmpty() ? "" : "\n단위: " + extra)
                + "\n(📱 본폰 자동 확인)";
        JSONObject p = new JSONObject();
        p.put("channel", ch);
        p.put("username", "duri");
        if (threadTs != null) p.put("thread_ts", threadTs);
        else body = "📱 가격 확인 (질문 스레드 못 찾음): " + name + "\n" + body;
        p.put("text", body);
        JSONObject r = new JSONObject(http("POST", "https://slack.com/api/chat.postMessage", token, p.toString()));
        return r.optBoolean("ok") ? (threadTs != null ? "스레드에 답장 완료" : "새 메시지로 전송") : "전송 실패: " + r.optString("error");
    }
}
