import adbutils
for d in adbutils.adb.list(extended=True):
    print(d)
for d in adbutils.adb.device_list():
    try:
        print(d.serial, d.prop.model, d.shell("getprop ro.build.version.release"))
    except Exception as e:
        print(d.serial, "ERR", e)
