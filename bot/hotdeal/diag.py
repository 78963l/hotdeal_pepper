import adbutils
d = adbutils.adb.device()
print("serial", d.serial)
print(d.shell("ps -A | grep -i -E 'uiautomator|devicekit|mobilenext|mobilecli|instrument|app_process' "))
print("---pkgs")
print(d.shell("pm list packages | grep -i -E 'mobilenext|devicekit|uiautomator|github|atx'"))
print("---instr")
print(d.shell("pm list instrumentation"))
