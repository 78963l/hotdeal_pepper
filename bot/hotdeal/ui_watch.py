"""data/ui_go 파일이 생기면 data/ui_cmd.txt 를 실행하고 data/ui_done 을 남긴다 (클릭 없이 부폰 조작)."""
import os, time, traceback
from . import ui
for f in ("data/ui_stop", "data/ui_go"):
    if os.path.exists(f):
        os.remove(f)
print("ui_watch 시작", flush=True)
while True:
    if os.path.exists("data/ui_go"):
        try:
            os.remove("data/ui_go")
        except Exception:
            pass
        try:
            import importlib
            importlib.reload(ui)
            ui.run()
        except Exception:
            open("data/ui_out.txt", "a", encoding="utf-8").write(traceback.format_exc())
        open("data/ui_done", "w").write(str(time.time()))
    if os.path.exists("data/ui_stop"):
        break
    time.sleep(1)
