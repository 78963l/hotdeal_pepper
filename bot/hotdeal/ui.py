"""부폰 UI 조작 도구: data/ui_cmd.txt 의 명령을 차례로 실행하고 화면 요소를 data/ui_out.txt 에 남긴다.
명령: open_room | open_url URL | text X | desc X | textc X | descc X | xy X Y | back | home | up | down | wait S | type X | dump TAG
"""
import re, time, traceback
import uiautomator2 as u2
from .config import cfg

def run():
    global d, out
    d = u2.connect(cfg.android_serial or None)
    d.screen_on(); time.sleep(0.5)
    try:
        d.unlock()
    except Exception:
        pass
    out = open("data/ui_out.txt", "w", encoding="utf-8")

    def dump(tag):
        xml = d.dump_hierarchy()
        rows = []
        for m in re.finditer(r'<node [^>]*?text="([^"]*)"[^>]*?resource-id="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?(checked="(?:true|false)")[^>]*?clickable="(true|false)"[^>]*?bounds="([^"]*)"', xml):
            t, rid, desc, chk, clk, b = m.groups()
            top = int(b.split(",")[1].split("]")[0])
            if (t or desc) and top >= 90 and rid.split("/")[-1] not in ("recent_apps", "back", "home", "trigger_container", "trigger_view"):
                rows.append(f"{'*' if clk=='true' else ' '} {t} | {desc} | {rid.split('/')[-1]} | {chk} | {b}")
        out.write(f"\n===== {tag} =====\n" + "\n".join(rows) + "\n"); out.flush()
        d.screenshot(f"data/ui_{tag}.png")

    def click(sel, what):
        if sel.exists(timeout=4):
            sel.click(); out.write(f"[ok] {what}\n"); return True
        out.write(f"[없음] {what}\n"); return False

    try:
        for line in open("data/ui_cmd.txt", encoding="utf-8").read().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            cmd, _, arg = line.partition(" ")
            if cmd == "open_room": d.open_url(cfg.kakao_room_url); time.sleep(4)
            elif cmd == "open_url": d.open_url(arg); time.sleep(4)
            elif cmd == "text": click(d(text=arg), line)
            elif cmd == "desc": click(d(description=arg), line)
            elif cmd == "textc": click(d(textContains=arg), line)
            elif cmd == "descc": click(d(descriptionContains=arg), line)
            elif cmd == "xy": x, y = map(int, arg.split()); d.click(x, y); out.write(f"[ok] {line}\n")
            elif cmd == "back": d.press("back")
            elif cmd == "home": d.press("home")
            elif cmd == "up": d.swipe_ext("up", 0.6)
            elif cmd == "down": d.swipe_ext("down", 0.6)
            elif cmd == "wait": time.sleep(float(arg))
            elif cmd == "type":
                el = d(focused=True)
                (el if el.exists else d(className="android.widget.EditText")).set_text(arg.replace("\\n", "\n")); out.write(f"[ok] {line}\n")
            elif cmd == "keys":                 # 웹뷰 등 포커스된 곳에 키보드로 입력
                d.send_keys(arg.replace("\\n", "\n"), clear=False); out.write(f"[ok] keys {arg[:20]}\n")
            elif cmd == "kakao":                # 현재 설정된 방(.env KAKAO_ROOM_URL)에 글 보내기
                from . import kakao
                out.write("[kakao] " + kakao.send(arg.replace("\\n", "\n")) + "\n")
            elif cmd == "enter": d.press("enter")
            elif cmd == "clip":                 # 클립보드에 넣기 (\\n 은 줄바꿈)
                d.set_clipboard(arg.replace("\\n", "\n")); out.write("[ok] clip\n")
            elif cmd == "paste": d.shell("input keyevent 279"); out.write("[ok] paste\n")
            elif cmd == "longxy":
                x, y = map(int, arg.split()); d.long_click(x, y, 1.0); out.write(f"[ok] {line}\n")
            elif cmd == "dump": dump(arg)
            time.sleep(1.2)
    except Exception:
        out.write(traceback.format_exc())
    out.close()


if __name__ == "__main__":
    run()
