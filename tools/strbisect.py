# -*- coding: utf-8 -*-
"""Bisect which appended string entries crash D2R.
State in tools/strbisect_state.json; writes candidate item-names.json into the
deployed Steam mod, launches the game via launchtest.ps1, narrows the range.
"""
import json, re, os, subprocess, sys, collections

ROOT = r'C:\Project2\nez109'
DEPLOY = r'<Steam>\steamapps\common\Diablo II Resurrected\mods\nez\nez.mpq\data\local\lng\strings'
STATE = os.path.join(ROOT, 'tools', 'strbisect_state.json')

def jload(p):
    txt = open(p, encoding='utf-8-sig').read()
    return json.loads(re.sub(r',(\s*[\]}])', r'\1', txt))

def launch():
    r = subprocess.run(['powershell.exe', '-ExecutionPolicy', 'Bypass', '-File',
                        os.path.join(ROOT, 'tools', 'launchtest.ps1'), '-WaitSec', '60'],
                       capture_output=True, text=True, timeout=180)
    out = (r.stdout or '').strip().splitlines()
    return out[-1] if out else 'NO OUTPUT'

def write_candidate(base, subset):
    data = base + subset
    for fn in os.listdir(DEPLOY):
        os.remove(os.path.join(DEPLOY, fn))
    with open(os.path.join(DEPLOY, 'item-names.json'), 'w', encoding='utf-8-sig') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

def main(rounds):
    ours = jload(os.path.join(ROOT, r'build/nez/nez.mpq/data/local/lng/strings/item-names.json'))
    van_ids = {e['id'] for e in jload(os.path.join(ROOT, r'vanilla/D2R-main/item-names.json'))}
    base = [e for e in ours if e['id'] in van_ids]
    app = [e for e in ours if e['id'] not in van_ids]
    if os.path.exists(STATE):
        st = json.load(open(STATE))
    else:
        st = {'lo': 0, 'hi': len(app), 'log': [], 'phase': 'control'}
    for _ in range(rounds):
        if st['phase'] == 'control':
            write_candidate(base, [])
            res = launch()
            st['log'].append(('control-base-only', res))
            print('control (base, 0 appends):', res, flush=True)
            if 'ALIVE' in res:
                st['phase'] = 'bisect'
            else:
                st['phase'] = 'base-bad'
                break
        elif st['phase'] == 'bisect':
            lo, hi = st['lo'], st['hi']
            if hi - lo <= 1:
                st['phase'] = 'done'
                print('CULPRIT INDEX:', lo, flush=True)
                print('entry:', json.dumps(app[lo], ensure_ascii=False)[:400], flush=True)
                break
            mid = (lo + hi) // 2
            write_candidate(base, app[:mid])
            res = launch()
            st['log'].append(('appends[:%d]' % mid, res))
            print('appends[:%d]:' % mid, res, flush=True)
            if 'CRASH' in res:
                st['hi'] = mid
            elif 'ALIVE' in res:
                st['lo'] = mid
            else:
                print('inconclusive (%s), retrying' % res, flush=True)
        else:
            break
        json.dump(st, open(STATE, 'w'))
    json.dump(st, open(STATE, 'w'))
    print('state:', st['phase'], st.get('lo'), st.get('hi'), flush=True)

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
