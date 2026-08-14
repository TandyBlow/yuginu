"""一键修复+提交+监控 HPC 作业"""
import paramiko, os, time, sys

HOST = 'hpc.bnbu.edu.cn'
USER = 't330034047'
PASS = 'Tt20112510'
BASE = os.path.dirname(os.path.abspath(__file__))
REMOTE_DIR = '/home/student/t330034047'

def ssh():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS)
    return c

def run(cmd, print_output=True, timeout=60):
    """运行命令，返回 stdout"""
    client = ssh()
    stdin, stdout, stderr = client.exec_command(f'cd {REMOTE_DIR} && {cmd}', timeout=timeout)
    out = stdout.read().decode()
    err = stderr.read().decode()
    client.close()
    if print_output:
        if out.strip(): print(out.strip())
        if err.strip(): print(f'[stderr] {err.strip()}')
    return out, err

def upload(local, remote_name=None):
    """上传文件"""
    if remote_name is None:
        remote_name = os.path.basename(local)
    print(f'Uploading {local} ...')
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    sftp.put(local, f'{REMOTE_DIR}/{remote_name}')
    sftp.close()
    t.close()
    print('  done')

def download(remote_name, local_name=None):
    if local_name is None:
        local_name = remote_name
    print(f'Downloading {remote_name} ...')
    t = paramiko.Transport((HOST, 22))
    t.connect(username=USER, password=PASS)
    sftp = paramiko.SFTPClient.from_transport(t)
    sftp.get(f'{REMOTE_DIR}/{remote_name}', local_name)
    sftp.close()
    t.close()
    print(f'  -> {local_name}')

# ===== 主流程 =====
print("=== Step 1: 上传修复脚本 ===")
upload(os.path.join(BASE, 'fix_py36_v2.py'))

print("\n=== Step 2: 远程修复 Python 3.6 兼容性 ===")
out, err = run('python3 fix_py36_v2.py')

print("\n=== Step 3: 提交作业 ===")
out, err = run('sbatch slurm_run.sh')
job_id = None
for line in out.split('\n'):
    if 'Submitted batch job' in line:
        job_id = line.strip().split()[-1]
        print(f'  作业ID: {job_id}')
        break

if not job_id:
    print("提交失败!")
    print(out, err)
    sys.exit(1)

print(f"\n=== Step 4: 监控作业 {job_id} ===")
for i in range(120):  # 最多等 2 小时
    time.sleep(30)
    out, _ = run(f'squeue -u {USER} -o "%i %T" 2>/dev/null', print_output=False)
    running = False
    for line in out.split('\n'):
        if job_id in line:
            status = line.strip().split()[-1] if len(line.strip().split()) > 1 else '?'
            running = True
            elapsed = (i+1)*30
            print(f'  [{elapsed}s] 状态: {status}')
            break
    if not running:
        print("  作业已完成!")
        break

print(f"\n=== Step 5: 下载结果 ===")
out, _ = run(f'ls -la ygo_ga_{job_id}.* digital_bug_best.ydk 2>/dev/null', print_output=True)
run(f'cat ygo_ga_{job_id}.out 2>/dev/null', print_output=True)
# 下载结果文件
try:
    download('digital_bug_best.ydk', os.path.join(BASE, 'digital_bug_best.ydk'))
    print("\n=== 完成! digital_bug_best.ydk 已下载到本地 ===")
except:
    # 可能还没生成，从 err 日志看错误
    print("\n结果文件未生成，检查错误日志:")
    run(f'cat ygo_ga_{job_id}.err 2>/dev/null', print_output=True)
