"""Keep reading D2R.exe's .text pages until the process exits, capturing every
page the loader decrypts at first execution (including crash-only paths).

Usage: python text_poll.py [--restore-g1g2]
Merges captured pages into build/d2r-mem/D2R.text.bin.
"""
import ctypes, ctypes.wintypes as wt, os, subprocess, sys, time
import pefile

EXE = r"<Steam>/steamapps/common/Diablo II Resurrected/D2R.exe"
OUT = r"C:/Project2/nez109/build/d2r-mem/D2R.text.bin"
ROOT = r"<Steam>\steamapps\common\Diablo II Resurrected\mods\nez"
k32 = ctypes.WinDLL("kernel32", use_last_error=True); psapi = ctypes.WinDLL("psapi", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE; k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p), wt.DWORD, ctypes.POINTER(wt.DWORD), wt.DWORD]
psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_wchar_p, wt.DWORD]

def find_pid():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq D2R.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith('"'):
            return int(line.split('","')[1].strip('"'))
    return None

def module_base(h):
    arr = (ctypes.c_void_p * 1024)(); needed = wt.DWORD()
    if not psapi.EnumProcessModulesEx(h, arr, ctypes.sizeof(arr), ctypes.byref(needed), 0x03):
        return None
    buf = ctypes.create_unicode_buffer(512)
    for i in range(needed.value // ctypes.sizeof(ctypes.c_void_p)):
        psapi.GetModuleFileNameExW(h, arr[i], buf, 512)
        if buf.value.lower().endswith("d2r.exe"):
            return arr[i]
    return None

def main():
    pe = pefile.PE(EXE, fast_load=True)
    text = [s for s in pe.sections if s.Name.startswith(b".text")][0]
    rva, size = text.VirtualAddress, text.Misc_VirtualSize
    acc = bytearray(open(OUT, "rb").read()) if os.path.exists(OUT) else bytearray(size)
    pending = {off for off in range(0, size, 0x1000) if not any(acc[off: off + 0x1000])}
    print(f"pages pending {len(pending)} of {size // 0x1000}", flush=True)
    pid = None
    t0 = time.time()
    while pid is None and time.time() - t0 < 600:
        pid = find_pid(); time.sleep(0.5)
    if pid is None:
        print("no D2R.exe"); return 1
    h = k32.OpenProcess(0x0400 | 0x0010 | 0x00100000, False, pid)
    base = None
    while base is None and k32.WaitForSingleObject(h, 0) != 0:
        base = module_base(h); time.sleep(0.5)
    print(f"pid {pid} base {base:#x}", flush=True)
    page = ctypes.create_string_buffer(0x1000); got = ctypes.c_size_t()
    captured = 0; last_report = time.time()
    while k32.WaitForSingleObject(h, 0) != 0:
        for off in list(pending):
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base + rva + off), page, 0x1000, ctypes.byref(got)) and got.value == 0x1000:
                data = page.raw
                if any(data):
                    acc[off: off + 0x1000] = data; pending.discard(off); captured += 1
        if time.time() - last_report > 10:
            print(f"+{time.time() - t0:.0f}s captured {captured} pages, pending {len(pending)}", flush=True); last_report = time.time()
        time.sleep(0.05)
    open(OUT, "wb").write(acc)
    print(f"process exited; captured {captured} new pages, pending {len(pending)}; saved {OUT}", flush=True)
    subprocess.run(["taskkill", "/IM", "BlizzardError.exe", "/F"], capture_output=True)
    if "--restore-g1g2" in sys.argv:
        time.sleep(2)
        full = os.path.join(ROOT, "nez.mpq"); backup = os.path.join(ROOT, "nez.mpq.g1g2-animdata-ok-20260903-1530")
        if os.path.exists(os.path.join(full, "data", "global", "excel", "levels.txt")) and os.path.exists(backup):
            os.rename(full, os.path.join(ROOT, "nez.mpq.full-crash-20260903-1540")); os.rename(backup, full)
            print("restored g1-g2 deployment", flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
