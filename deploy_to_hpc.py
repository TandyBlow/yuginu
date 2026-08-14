#!/usr/bin/env python3
"""
一键部署到 HPC 集群并提交作业
用法: python deploy_to_hpc.py your_username
"""
import sys, os, subprocess, tarfile, io

if len(sys.argv) < 2:
    print("用法: python deploy_to_hpc.py your_username")
    sys.exit(1)

USER = sys.argv[1]
HPC = f"{USER}@hpc.bnbu.edu.cn"
BASE = os.path.dirname(os.path.abspath(__file__))

# 1. 打包
print("打包文件...")
tarpath = os.path.join(BASE, 'ygo_ga.tar.gz')
with tarfile.open(tarpath, 'w:gz') as tar:
    for name in ['genetic_search_parallel.py', 'slurm_run.sh',
                 'precomputed_cards_cards.pkl', 'digital_bug_pool.pkl']:
        path = os.path.join(BASE, name)
        if os.path.exists(path):
            tar.add(path, arcname=name)
    tar.add(os.path.join(BASE, 'scorer'), arcname='scorer')
print(f"  打包完成: {tarpath} ({os.path.getsize(tarpath)//1024//1024}MB)")

# 2. 上传
print(f"\n上传到 {HPC}...")
subprocess.run(['scp', tarpath, f'{HPC}:~/'], check=True)

# 3. 远程解压 + 提交
print("\n远程解压并提交作业...")
subprocess.run(['ssh', HPC, 
    'tar xzf ~/ygo_ga.tar.gz -C ~/ && cd ~/ && sbatch slurm_run.sh && echo "作业已提交"'],
    check=True)

print("\n完成! 查看进度: ssh", HPC, "squeue -u $USER")
