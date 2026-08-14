"""Quick deploy + run fixed GA on HPC"""
import paramiko, os, sys, time

HOST = 'hpc.bnbu.edu.cn'
USER = 't330034047'
PASS = 'Tt20112510'
BASE = os.path.dirname(os.path.abspath(__file__))

def ssh_client():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS, timeout=30)
    return c

def do(cmd, timeout=120):
    c = ssh_client()
    stdin, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors='replace')
    err = stderr.read().decode(errors='replace')
    c.close()
    return out, err

def put(local, remote=None):
    if remote is None: remote = os.path.basename(local)
    print(f'  Upload: {remote} ({os.path.getsize(local)//1024}KB)')
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    sftp.put(local, f'/home/student/{USER}/{remote}')
    sftp.close(); t.close()

# 1. Check env
print("=== 1. Check server ===")
out, err = do('pwd && python3 --version 2>&1 && ls genetic_search_parallel.py slurm_run.sh digital_bug_pool_py36.pkl 2>&1')
print(out)
if err.strip(): print('[err]', err.strip())

# 2. Upload fixed script
print("\n=== 2. Upload fixed genetic_search_parallel.py ===")
put(os.path.join(BASE, 'genetic_search_parallel.py'))

# 3. Fix Python 3.6 compatibility
print("\n=== 3. Fix Python 3.6 type annotations ===")
fix_cmd = """python3 -c "
import re
c = open('genetic_search_parallel.py').read()
c = re.sub(r'(\\\\w+)\\\\s*[|]\\\\s*None', r'Optional[\\\\1]', c)
c = re.sub(r'\\\\blist\\\\[', 'List[', c)
c = re.sub(r'\\\\bdict\\\\[', 'Dict[', c)
c = re.sub(r'\\\\btuple\\\\[', 'Tuple[', c)
c = re.sub(r'\\\\bset\\\\[', 'Set[', c)
if 'from typing import' in c:
    needed = set()
    for t in ['Dict','List','Set','Optional','Tuple']:
        if re.search(r'\\\\b'+t+r'\\\\b', c):
            old = re.search(r'from typing import (.+?)\\\\n', c)
            if old and t not in old.group(1):
                needed.add(t)
    if needed:
        old = re.search(r'from typing import (.+?)\\\\n', c)
        c = c.replace(old.group(0), 'from typing import ' + ', '.join(sorted(old.group(1).split(', ')+list(needed))) + '\\n')
else:
    needed = []
    for t in ['Dict','List','Set','Optional','Tuple']:
        if re.search(r'\\\\b'+t+r'\\\\b', c): needed.append(t)
    if needed:
        c = c.replace('from model.card import Card', 'from typing import ' + ', '.join(sorted(needed)) + '\\nfrom model.card import Card', 1)
open('genetic_search_parallel.py','w').write(c)
print('ok')
" 2>&1"""
out, err = do(fix_cmd)
print(out)
if err.strip(): print('[err]', err.strip())

# 4. Verify syntax
print("\n=== 4. Verify Python syntax ===")
out, err = do('python3 -c "import py_compile; py_compile.compile(\'genetic_search_parallel.py\', doraise=True); print(\'syntax ok\')" 2>&1')
print(out)
if err.strip(): print('[err]', err.strip())

# 5. Submit SLURM
print("\n=== 5. Submit SLURM job ===")
out, err = do('cd ~ && sbatch slurm_run.sh 2>&1')
print(out)
if err.strip(): print('[err]', err.strip())

job_id = None
for line in out.split('\n'):
    if 'Submitted batch job' in line:
        job_id = line.strip().split()[-1]
        break

if not job_id:
    print("FAILED to submit!")
    sys.exit(1)

print(f'\n  JobID: {job_id}')

# 6. Monitor
print(f"\n=== 6. Monitor {job_id} (checking every 60s) ===")
for i in range(240):
    time.sleep(60)
    out, err = do(f'squeue -u {USER} -o "%i %T %.10M" 2>/dev/null', timeout=30)
    found = False
    for line in out.split('\n'):
        if job_id in line:
            parts = line.strip().split()
            status = parts[1] if len(parts)>1 else '?'
            runtime = parts[2] if len(parts)>2 else '?'
            print(f'  [{i+1}min] Status={status} Runtime={runtime}')
            found = True
            break
    if not found:
        print(f'  [{i+1}min] Job completed!')
        break
else:
    print("Monitoring timeout (4 hours)")

# 7. Results
print(f"\n=== 7. Results ===")
out, err = do(f'cat ygo_ga_{job_id}.err 2>/dev/null | tail -50')
if out.strip(): print("STDERR:\n" + out.strip())
out, err = do(f'cat ygo_ga_{job_id}.out 2>/dev/null | tail -80')
if out.strip(): print("STDOUT:\n" + out.strip())

# 8. Check output file
out, err = do('ls -la digital_bug_best.ydk 2>&1')
print(out)
if 'digital_bug_best.ydk' in out:
    out, err = do('cat digital_bug_best.ydk')
    print("Deck content:\n" + out)
