"""Upload original scorer + minimal py36 fixes"""
import paramiko, os, time, tarfile, tempfile, sys

HOST = 'hpc.bnbu.edu.cn'
USER = 't330034047'
PASS = 'Tt20112510'
BASE = os.path.dirname(os.path.abspath(__file__))
REMOTE = '/home/student/t330034047'

def ssh():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS)
    return c

def run(cmd):
    c = ssh()
    stdin, stdout, stderr = c.exec_command(f'cd {REMOTE} && {cmd}', timeout=120)
    out = stdout.read().decode()
    err = stderr.read().decode()
    c.close()
    return out, err

def upload_file(local, remote_name=None):
    if remote_name is None:
        remote_name = os.path.basename(local)
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    sftp.put(local, f'{REMOTE}/{remote_name}')
    sftp.close()
    t.close()

def download_file(remote, local):
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    try:
        sftp.get(f'{REMOTE}/{remote}', local)
        return True
    except:
        return False
    finally:
        sftp.close()
        t.close()

# Step 1: Package original scorer
print("=== Step 1: 打包原始 scorer ===")
tarpath = os.path.join(tempfile.gettempdir(), 'scorer_orig.tar.gz')
with tarfile.open(tarpath, 'w:gz') as tar:
    tar.add(os.path.join(BASE, 'scorer'), arcname='scorer')
sz = os.path.getsize(tarpath) // 1024 // 1024
print(f'  {tarpath} ({sz}MB)')

# Step 2: Upload scorer
print("\n=== Step 2: 上传原始 scorer ===")
upload_file(tarpath, 'scorer_orig.tar.gz')

# Step 3: Extract on HPC
print("\n=== Step 3: 解压 ===")
run('rm -rf scorer && tar xzf scorer_orig.tar.gz')

# Step 4: Upload and run targeted fix
print("\n=== Step 4: 上传针对性修复脚本 ===")
os.system(f'scp {os.path.join(BASE, "fix_py36_v2.py")} {USER}@{HOST}:{REMOTE}/')
out, err = run('python3 fix_py36_v2.py')
print(out)

# Step 5: Also fix genetic_search_parallel.py (not in scorer/)
print("\n=== Step 5: 修复 genetic_search_parallel.py ===")
upload_file(os.path.join(BASE, 'genetic_search_parallel.py'), 'ga_fixed.py')
run('python3 -c "'
    'import re;'
    "c = open(\"ga_fixed.py\").read();"
    "c = re.sub(r\"(\\w+)\\s*[|]\\s*None\", r\"Optional[\\1]\", c);"
    "c = re.sub(r\"\\blist\\[\", \"List[\", c);"
    "c = re.sub(r\"\\bdict\\[\", \"Dict[\", c);"
    "c = c.replace(\": dict[int, Card] =\", \" =\");"
    "c = c.replace(\"_cards_pkl_path: str\", \"_cards_pkl_path\");"
    "open(\"genetic_search_parallel.py\",\"w\").write(c)"
'"')
print("  done")

# Step 6: Submit
print("\n=== Step 6: 提交作业 ===")
out, err = run('sbatch slurm_run.sh')
print(out)
job_id = out.strip().split()[-1] if 'Submitted' in out else None
print(f'  作业ID: {job_id}')

# Step 7: Monitor
print(f"\n=== Step 7: 监控作业 {job_id} ===")
for i in range(240):
    time.sleep(30)
    out, _ = run(f'squeue -u {USER} -o "%i %T" 2>/dev/null')
    found = False
    for line in out.split('\n'):
        if job_id in line:
            parts = line.strip().split()
            status = parts[-1] if len(parts) > 1 else '?'
            elapsed = (i+1)*30 // 60
            print(f'  [{elapsed}min] 状态: {status}')
            found = True
            break
    if not found:
        print(f'  [{elapsed}min] 作业已结束')
        break

# Step 8: Results
print("\n=== Step 8: 结果 ===")
out, _ = run(f'cat ygo_ga_{job_id}.err 2>/dev/null')
if out.strip():
    print(f'ERR:\n{out}')
    sys.exit(1)

out, _ = run(f'cat ygo_ga_{job_id}.out 2>/dev/null')
print(f'OUT:\n{out}')

if download_file('digital_bug_best.ydk', os.path.join(BASE, 'digital_bug_best.ydk')):
    print("\n=== 成功! digital_bug_best.ydk 已下载 ===")
else:
    print("结果文件未生成")
