"""Simple HPC deploy via scp/ssh with password"""
import subprocess, os, sys, tarfile, tempfile, time

HOST = 't330034047@hpc.bnbu.edu.cn'
BASE = os.path.dirname(os.path.abspath(__file__))

def scp(local, remote):
    subprocess.run(['scp', '-o', 'StrictHostKeyChecking=no',
                    local, f'{HOST}:{remote}'], check=True)

def ssh(cmd):
    r = subprocess.run(['ssh', '-o', 'StrictHostKeyChecking=no', HOST, cmd],
                      capture_output=True, text=True)
    return r.stdout, r.stderr

# Step 1: Package scorer
print("=== Step 1: 打包 scorer ===")
tarpath = os.path.join(BASE, 'scorer_orig.tar.gz')
with tarfile.open(tarpath, 'w:gz') as tar:
    tar.add(os.path.join(BASE, 'scorer'), arcname='scorer')
print(f'  {os.path.getsize(tarpath)//1024//1024}MB')

# Step 2: Upload
print("\n=== Step 2: 上传 ===")
for f in ['scorer_orig.tar.gz', 'fix_py36_v2.py', 'genetic_search_parallel.py',
          'precomputed_cards_cards.pkl', 'digital_bug_pool.pkl', 'slurm_run.sh']:
    if os.path.exists(os.path.join(BASE, f)):
        print(f'  {f}...')
        scp(os.path.join(BASE, f), f'~/{f}')

# Step 3: Setup
print("\n=== Step 3: 远程准备 ===")
out, err = ssh('rm -rf scorer && tar xzf scorer_orig.tar.gz && python3 fix_py36_v2.py')
print(out)

# Step 4: Fix genetic_search_parallel.py
print("\n=== Step 4: 修复主脚本 ===")
out, err = ssh(
    "python3 -c \"import re; "
    "c=open('genetic_search_parallel.py').read(); "
    "c=re.sub(r'(\\w+)\s*[|]\s*None',r'Optional[\\1]', c); "
    "c=re.sub(r'\\blist\\[','List[', c); "
    "c=re.sub(r'\\bdict\\[','Dict[', c); "
    "c=re.sub(r'\\btuple\\[','Tuple[', c); "
    "c=c.replace(': dict[int, Card] =\",\" =\"); "
    "open('genetic_search_parallel.py','w').write(c); print('ok')\"")
print(out)

# Step 5: Submit
print("\n=== Step 5: 提交作业 ===")
out, err = ssh('sbatch slurm_run.sh')
print(out)
job_id = out.strip().split()[-1] if 'Submitted batch job' in out else None
if not job_id:
    print("提交失败!")
    print(err)
    sys.exit(1)
print(f'  作业ID: {job_id}')

# Step 6: Monitor
print(f"\n=== Step 6: 监控 {job_id} ===")
for i in range(240):
    time.sleep(30)
    out, _ = ssh(f'squeue -u t330034047 -o "%i %T" 2>/dev/null')
    found = False
    for line in out.split('\n'):
        if job_id in line:
            parts = line.strip().split()
            s = parts[-1] if len(parts)>1 else '?'
            print(f'  [{i//2}min] {s}')
            found = True
    if not found:
        print(f'  [{i//2}min] 结束')
        break

# Step 7: Results
print("\n=== Step 7: 结果 ===")
out, err = ssh(f'cat ygo_ga_{job_id}.err 2>/dev/null; echo "---OUT---"; cat ygo_ga_{job_id}.out 2>/dev/null')
print(out)
if err.strip(): print('ERR:', err)

scp(f'{HOST}:~/digital_bug_best.ydk', os.path.join(BASE, 'digital_bug_best.ydk'))
print("\n=== 完成 ===")
