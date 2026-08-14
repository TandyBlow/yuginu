"""Deploy to HPC with paramiko"""
import paramiko, os, sys, time, tarfile

HOST = 'hpc.bnbu.edu.cn'
USER = 't330034047'
PASS = 'Tt20112510'
BASE = os.path.dirname(os.path.abspath(__file__))

def do(cmd, timeout=120):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS, timeout=30)
    stdin, stdout, stderr = c.exec_command(f'cd /home/student/t330034047 && {cmd}', timeout=timeout)
    out = stdout.read().decode()
    err = stderr.read().decode()
    c.close()
    if out.strip(): print(out.strip())
    if err.strip(): print('[err]', err.strip())
    return out, err

def put(local, remote=None):
    if remote is None: remote = os.path.basename(local)
    print(f'  Upload: {remote}')
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    sftp.put(local, f'/home/student/t330034047/{remote}')
    sftp.close(); t.close()

def get(remote, local):
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    sftp.get(f'/home/student/t330034047/{remote}', local)
    sftp.close(); t.close()

# 1. Package scorer
print("=== 1. Pack scorer ===")
tarpath = os.path.join(BASE, 'scorer_tmp.tar.gz')
with tarfile.open(tarpath, 'w:gz') as tar:
    tar.add(os.path.join(BASE, 'scorer'), arcname='scorer')
print(f'  {os.path.getsize(tarpath)//1024//1024}MB')

# 2. Upload
print("\n=== 2. Upload ===")
for f in ['scorer_tmp.tar.gz', 'fix_py36_v2.py', 'genetic_search_parallel.py',
          'precomputed_cards_cards.pkl', 'digital_bug_pool.pkl']:
    put(os.path.join(BASE, f))

# 3. Fix dataclasses
print("\n=== 3. Fix dataclasses ===")
do('pip3 uninstall -y dataclasses 2>&1; pip3 install --user dataclasses 2>&1 | tail -3')

# 4. Extract + fix scorer
print("\n=== 4. Extract + fix ===")
do('rm -rf scorer && tar xzf scorer_tmp.tar.gz')
out, err = do('python3 fix_py36_v2.py')

# 5. Fix genetic_search_parallel.py
print("\n=== 5. Fix main script ===")
# Write fix as a heredoc script on the remote side
fix_script = """import re
c = open("genetic_search_parallel.py").read()
c = re.sub(r'(\\w+)\\s*[|]\\s*None', r'Optional[\\1]', c)
c = re.sub(r'\\blist\\[', 'List[', c)
c = re.sub(r'\\bdict\\[', 'Dict[', c)
c = re.sub(r'\\btuple\\[', 'Tuple[', c)
c = c.replace(': dict[int, Card] =', ' =')
if 'from typing import' in c:
    if 'Dict' not in c.split('from typing import')[1].split('\\n')[0]:
        c = c.replace('from typing import', 'from typing import Dict, List, Optional, Tuple,')
else:
    c = c.replace('from model.card import Card', 'from typing import Dict, List, Optional, Tuple\\nfrom model.card import Card', 1)
open('genetic_search_parallel.py','w').write(c)
print('ok')
"""
do(f"python3 -c '{fix_script}'")

# 6. Submit
print("\n=== 6. Submit ===")
out, err = do('sbatch slurm_run.sh')
job_id = None
for line in out.split('\n'):
    if 'Submitted batch job' in line:
        job_id = line.strip().split()[-1]
if not job_id:
    print("FAILED!"); sys.exit(1)
print(f'  JobID: {job_id}')

# 7. Monitor
print(f"\n=== 7. Monitor {job_id} ===")
for i in range(240):
    time.sleep(30)
    out, _ = do(f'squeue -u {USER} -o "%i %T" 2>/dev/null', timeout=30)
    found = False
    for line in out.split('\n'):
        if job_id in line:
            parts = line.strip().split()
            s = parts[-1] if len(parts)>1 else '?'
            print(f'  [{i//2}min] {s}')
            found = True
    if not found:
        print(f'  [{i//2}min] Done')
        break

# 8. Results
print("\n=== 8. Results ===")
do(f'cat ygo_ga_{job_id}.err 2>/dev/null')
do(f'cat ygo_ga_{job_id}.out 2>/dev/null')
try:
    get('digital_bug_best.ydk', os.path.join(BASE, 'digital_bug_best.ydk'))
    print("\n=== SUCCESS! digital_bug_best.ydk downloaded ===")
except:
    print("No output file yet")
