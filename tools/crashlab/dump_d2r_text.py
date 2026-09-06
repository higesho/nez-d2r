"""Dump decrypted code/data sections of a running D2R.exe to disk (read-only)."""
import ctypes, ctypes.wintypes as wt, struct, sys, time, os
import pefile

OUT_DIR = r"C:/Project2/nez109/build/d2r-mem"
EXE = r"<Steam>/steamapps/common/Diablo II Resurrected/D2R.exe"
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.CloseHandle.argtypes = [wt.HANDLE]
psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p), wt.DWORD, ctypes.POINTER(wt.DWORD), wt.DWORD]
psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_wchar_p, wt.DWORD]

def find_pid(name="D2R.exe"):
    import subprocess
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith('"'):
            parts = line.strip().split('","')
            return int(parts[1].strip('"'))
    return None

def module_base(h, name="D2R.exe"):
    arr = (ctypes.c_void_p * 1024)()
    needed = wt.DWORD()
    if not psapi.EnumProcessModulesEx(h, arr, ctypes.sizeof(arr), ctypes.byref(needed), 0x03):
        raise OSError(ctypes.get_last_error())
    buf = ctypes.create_unicode_buffer(512)
    for i in range(needed.value // ctypes.sizeof(ctypes.c_void_p)):
        psapi.GetModuleFileNameExW(h, arr[i], buf, 512)
        if buf.value.lower().endswith(name.lower()):
            return arr[i]
    return None

def read(h, addr, size):
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t()
    ok = k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
    if not ok:
        # fall back to page-wise reading
        data = bytearray()
        page = 0x1000
        for off in range(0, size, page):
            b2 = ctypes.create_string_buffer(page)
            g2 = ctypes.c_size_t()
            if k32.ReadProcessMemory(h, ctypes.c_void_p(addr + off), b2, page, ctypes.byref(g2)):
                data += b2.raw[:g2.value]
            else:
                data += b"\0" * page
        return bytes(data[:size])
    return buf.raw[:got.value]

def main():
    deadline = time.time() + float(sys.argv[1]) if len(sys.argv) > 1 else time.time() + 120
    pid = None
    while time.time() < deadline and pid is None:
        pid = find_pid()
        if pid is None:
            time.sleep(1)
    if pid is None:
        print("D2R.exe not found"); return 1
    print("pid", pid, "at", time.strftime("%H:%M:%S"))
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        print("OpenProcess failed", ctypes.get_last_error()); return 1
    base = None
    for _ in range(60):
        try:
            base = module_base(h)
        except OSError:
            base = None
        if base:
            break
        time.sleep(0.5)
    print("base", hex(base) if base else None)
    if not base:
        return 1
    pe = pefile.PE(EXE, fast_load=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    # wait until .text no longer matches the encrypted on-disk bytes (loader decrypts in place)
    disk = open(EXE, "rb").read()
    text = [s for s in pe.sections if s.Name.startswith(b".text")][0]
    probe_rva = text.VirtualAddress + 0x1000
    disk_probe = disk[pe.get_offset_from_rva(probe_rva): pe.get_offset_from_rva(probe_rva) + 64]
    for i in range(120):
        mem_probe = read(h, base + probe_rva, 64)
        if mem_probe != disk_probe and any(mem_probe):
            break
        time.sleep(0.5)
    print("probe differs from disk:", mem_probe != disk_probe, "after", i * 0.5, "s")
    for s in pe.sections:
        nm = s.Name.rstrip(b"\0").decode()
        if nm not in (".text", ".rdata", ".data", ".pdata"):
            continue
        size = s.Misc_VirtualSize
        t0 = time.time()
        blob = read(h, base + s.VirtualAddress, size)
        fn = os.path.join(OUT_DIR, f"D2R{nm}.bin")
        open(fn, "wb").write(blob)
        print(f"{nm}: rva {s.VirtualAddress:#x} size {size:#x} -> {fn} ({len(blob)} bytes, {time.time()-t0:.1f}s) nonzero={sum(1 for b in blob[:0x100000] if b)}")
    open(os.path.join(OUT_DIR, "base.txt"), "w").write(f"{base:#x}\n")
    k32.CloseHandle(h)
    return 0

if __name__ == "__main__":
    sys.exit(main())
