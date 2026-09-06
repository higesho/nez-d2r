"""Write a minidump of the running D2R.exe (read-only; the game keeps running).

Usage: python dump_process.py [out_path] [--full]
  --full  include all process memory (several GB) instead of private RW + stacks.
"""
import ctypes, ctypes.wintypes as wt, subprocess, sys, time, os

MiniDumpWithDataSegs = 0x1
MiniDumpWithFullMemory = 0x2
MiniDumpWithHandleData = 0x4
MiniDumpWithIndirectlyReferencedMemory = 0x40
MiniDumpWithPrivateReadWriteMemory = 0x200
MiniDumpWithFullMemoryInfo = 0x800
MiniDumpWithThreadInfo = 0x1000

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
dbg = ctypes.WinDLL("dbghelp", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.CreateFileW.restype = wt.HANDLE
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
k32.CloseHandle.argtypes = [wt.HANDLE]
dbg.MiniDumpWriteDump.restype = wt.BOOL
dbg.MiniDumpWriteDump.argtypes = [wt.HANDLE, wt.DWORD, wt.HANDLE, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]


def find_pid(name="D2R.exe"):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith('"'):
            return int(line.split('","')[1].strip('"'))
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    full = "--full" in sys.argv
    out = args[0] if args else os.path.join(r"C:\Project2\nez109\build\d2r-mem",
                                              time.strftime("D2R-live-%Y%m%d-%H%M%S.dmp"))
    pid = find_pid()
    if pid is None:
        print("D2R.exe not running"); return 1
    h = k32.OpenProcess(0x1F0FFF, False, pid)
    if not h:
        print("OpenProcess failed", ctypes.get_last_error()); return 1
    f = k32.CreateFileW(out, 0x40000000, 0, None, 2, 0x80, None)
    if f == wt.HANDLE(-1).value or not f:
        print("CreateFile failed", ctypes.get_last_error()); return 1
    flags = (MiniDumpWithDataSegs | MiniDumpWithHandleData | MiniDumpWithThreadInfo |
             MiniDumpWithFullMemoryInfo | MiniDumpWithIndirectlyReferencedMemory)
    flags |= MiniDumpWithFullMemory if full else MiniDumpWithPrivateReadWriteMemory
    t0 = time.time()
    ok = dbg.MiniDumpWriteDump(h, pid, f, flags, None, None, None)
    err = ctypes.get_last_error()
    k32.CloseHandle(f); k32.CloseHandle(h)
    if not ok:
        print("MiniDumpWriteDump failed", hex(err)); return 1
    print(f"wrote {out} ({os.path.getsize(out) / 1e6:.0f} MB) in {time.time() - t0:.1f}s, pid {pid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
