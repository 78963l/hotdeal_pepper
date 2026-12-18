import adbutils, sys
d = adbutils.adb.device()
src = "data/huchu_profile.png"
dst = "/sdcard/Pictures/huchu_profile.png"
d.sync.push(src, dst)
d.shell(f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file://{dst}")
print("pushed", d.shell(f"ls -la {dst}"))
