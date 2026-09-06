"""Sample a live (hung) D2R process: find the threads burning CPU and report
where they are executing, mapped to D2R.exe RVAs.

Read-only apart from a momentary SuspendThread/ResumeThread needed to read a
thread context.  Usage: python sample_threads.py [pid] [--top N]
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

TH32CS_SNAPTHREAD = 0x00000004
THREAD_QUERY_INFORMATION = 0x0040
THREAD_GET_CONTEXT = 0x0008
THREAD_SUSPEND_RESUME = 0x0002
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
CONTEXT_AMD64 = 0x00100000
CONTEXT_CONTROL = CONTEXT_AMD64 | 0x1
CONTEXT_INTEGER = CONTEXT_AMD64 | 0x2
RIP_OFFSET, RSP_OFFSET = 0xF8, 0x98


class THREADENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ThreadID", wt.DWORD),
        ("th32OwnerProcessID", wt.DWORD), ("tpBasePri", ctypes.c_long),
        ("tpDeltaPri", ctypes.c_long), ("dwFlags", wt.DWORD),
    ]


k32.OpenThread.restype = wt.HANDLE
k32.OpenThread.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.ReadProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t),
]


def find_pid(name="D2R.exe"):
    out = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
        capture_output=True, text=True,
    ).stdout
    for line in out.splitlines():
        if line.startswith('"'):
            return int(line.strip().split('","')[1].strip('"'))
    return None


def threads_of(pid):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0)
    entry = THREADENTRY32()
    entry.dwSize = ctypes.sizeof(THREADENTRY32)
    found = []
    if k32.Thread32First(snap, ctypes.byref(entry)):
        while True:
            if entry.th32OwnerProcessID == pid:
                found.append(entry.th32ThreadID)
            if not k32.Thread32Next(snap, ctypes.byref(entry)):
                break
    k32.CloseHandle(snap)
    return found


def cpu_time(tid):
    handle = k32.OpenThread(THREAD_QUERY_INFORMATION, False, tid)
    if not handle:
        return None
    times = [wt.FILETIME() for _ in range(4)]
    ok = k32.GetThreadTimes(handle, *[ctypes.byref(t) for t in times])
    k32.CloseHandle(handle)
    if not ok:
        return None
    def to_ns(ft):
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime
    return to_ns(times[2]) + to_ns(times[3])  # kernel + user


def context_of(tid):
    handle = k32.OpenThread(
        THREAD_GET_CONTEXT | THREAD_SUSPEND_RESUME | THREAD_QUERY_INFORMATION, False, tid)
    if not handle:
        return None
    buf = ctypes.create_string_buffer(1232 + 16)
    addr = (ctypes.addressof(buf) + 15) & ~15
    ctypes.memset(addr, 0, 1232)
    ctypes.c_uint32.from_address(addr + 0x30).value = CONTEXT_CONTROL | CONTEXT_INTEGER
    k32.SuspendThread(handle)
    ok = k32.GetThreadContext(handle, ctypes.c_void_p(addr))
    k32.ResumeThread(handle)
    k32.CloseHandle(handle)
    if not ok:
        return None
    return (ctypes.c_uint64.from_address(addr + RIP_OFFSET).value,
            ctypes.c_uint64.from_address(addr + RSP_OFFSET).value)


def module_base(pid, name="D2R.exe"):
    handle = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not handle:
        return None, None
    modules = (ctypes.c_void_p * 2048)()
    needed = wt.DWORD()
    psapi.EnumProcessModulesEx(
        handle, modules, ctypes.sizeof(modules), ctypes.byref(needed), 0x03)
    psapi.GetModuleFileNameExW.argtypes = [
        wt.HANDLE, ctypes.c_void_p, ctypes.c_wchar_p, wt.DWORD]
    path = ctypes.create_unicode_buffer(260)
    for i in range(needed.value // ctypes.sizeof(ctypes.c_void_p)):
        module = ctypes.c_void_p(modules[i])
        psapi.GetModuleFileNameExW(handle, module, path, 260)
        if path.value.lower().endswith(name.lower()):
            return handle, module.value
    return handle, None


def main() -> None:
    pid = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else find_pid()
    top = 6
    if "--top" in sys.argv:
        top = int(sys.argv[sys.argv.index("--top") + 1])
    if not pid:
        raise SystemExit("D2R.exe not running")
    handle, base = module_base(pid)
    print(f"pid {pid}  D2R.exe base {base:#x}" if base else f"pid {pid}  (base unknown)")

    tids = threads_of(pid)
    first = {t: cpu_time(t) for t in tids}
    time.sleep(2.0)
    second = {t: cpu_time(t) for t in tids}
    busy = sorted(
        ((second[t] - first[t], t) for t in tids if first.get(t) and second.get(t)),
        reverse=True,
    )
    print(f"{len(tids)} threads; busiest over 2s:")
    for delta, tid in busy[:top]:
        seconds = delta / 1e7
        context = context_of(tid)
        if not context:
            print(f"  tid {tid:<8} cpu {seconds:5.2f}s  (context unavailable)")
            continue
        rip, rsp = context
        rva = rip - base if base and rip > base else None
        where = f"D2R.exe+{rva:#x}" if rva and 0 < rva < 0x3000000 else f"{rip:#x} (other module)"
        print(f"  tid {tid:<8} cpu {seconds:5.2f}s  rip={rip:#018x}  {where}  rsp={rsp:#x}")


if __name__ == "__main__":
    main()
