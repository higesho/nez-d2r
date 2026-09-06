"""Wait for BlizzardError.exe, then full-dump D2R.exe before it goes away.

Usage: python crash_watch.py <out.dmp> [timeout_seconds] [--restore-g1g2]
After the dump the game and the reporter are terminated.  With --restore-g1g2
the Steam mod folder is swapped back to the g1-g2 backup.
"""
import os, subprocess, sys, time

ROOT = r"<Steam>\steamapps\common\Diablo II Resurrected\mods\nez"

def running(name):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return any(line.startswith('"') for line in out.splitlines())

def main():
    out = sys.argv[1]
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else 900
    t0 = time.time()
    print("watching for BlizzardError.exe ...", flush=True)
    while time.time() - t0 < timeout:
        if running("BlizzardError.exe"):
            print(f"reporter seen at +{time.time() - t0:.1f}s; dumping D2R.exe", flush=True)
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "dump_process.py"), out, "--full"],
                               capture_output=True, text=True)
            print(r.stdout.strip(), r.stderr.strip(), flush=True)
            break
        if not running("D2R.exe") and time.time() - t0 > 60:
            print("D2R.exe exited without a crash reporter", flush=True)
            break
        time.sleep(0.5)
    else:
        print("timeout", flush=True)
    for name in ("D2R.exe", "BlizzardError.exe"):
        subprocess.run(["taskkill", "/IM", name, "/F"], capture_output=True)
    if "--restore-g1g2" in sys.argv:
        time.sleep(2)
        full = os.path.join(ROOT, "nez.mpq"); backup = os.path.join(ROOT, "nez.mpq.g1g2-animdata-ok-20260903-1530")
        if os.path.exists(os.path.join(full, "data", "global", "excel", "levels.txt")) and os.path.exists(backup):
            os.rename(full, os.path.join(ROOT, "nez.mpq.full-crash-20260903-1540"))
            os.rename(backup, full)
            print("restored g1-g2 deployment", flush=True)
    print("done", flush=True)

if __name__ == "__main__":
    main()
