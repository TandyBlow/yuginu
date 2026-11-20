# full11 acceptance 续跑交接（v1，2026-11-18）

本文件记录 full11 验收的**未完成状态**与续跑方法。项目未完成，不得把本文件读成通过。

## 1 已完成

| 项 | 值 |
| --- | --- |
| 交付 | `script_model/_out/pool_delivery_full11`，13,224 卡 / 2,250,320 记录 |
| 分块内容核验 | **9,200 / 13,224** 脚本；1,500,732 agrees / 66,026 unjudged / **0 differs** |
| 子集判定 | 25 accepted_clean / 9,077 accepted_unverified / **98 blocked** |
| 阻塞原因 | 98 张全部 `instance_no_record`（Q-§7 库返回效果） |
| 未判原因 | `receiver_grounded_only` 9,174（A-3）；`endpoint_not_in_contract` 1,922（Q10）；`rule_unchecked` 11 |
| 证据目录 | `.git/pi-semantic-goal/runs/fpc11_chunked`（per_script/coverage/diffs）与 `.git/pi-semantic-goal/runs/acceptance11_partial` |

## 2 为什么停

一次全池 `full_pool_content` 与随后每 200 脚本一进程的分块运行，均被系统以
「内存不足」停止；系统明确要求不要自行重启。最后停在 9,200 卡（第 46 块）。
这不是判据或代码失败，是运行环境资源限制。

2026-11-18 16:5x 实测：本机剩余物理内存 **3.67GB / 15.64GB**。后台任务在会话空闲时
触发了内存压力回收；续跑建议把块大小降到 **50 脚本**，并在**前台**分批执行
（每批 10–15 块），避免空闲回收。用户也可以 `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1`
启动 Claude Code 后再跑后台。

## 3 未跑：4,024 个脚本

done 集合 = full11 `manifest.jsonl` 的前 9,200 行；剩余从
`script/c71821687.lua` 开始（manifest 顺序）。续跑规则：

1. 在内存充足的机器上，对剩余 paths 以每 200 卡一进程调用
   `slice_stage.full_pool_content.run(delivery, chunk_dir, wanted=set, coverage=True)`；
2. 把各 chunk 的 `per_script.jsonl`、`coverage.jsonl`、`diffs.jsonl` 追加到同一个 run 目录；
3. 跑 `slice_stage.acceptance.run(full11, run_dir, instance_ledger_full2/instances.jsonl, out)`；
4. 全量 `differs` 应为 0；剩余 blocked 预期仍是 Q-§7 的 `instance_no_record`。

驱动代码（与本次分块一致，起始块改为 46）：

```python
import json, pathlib, shutil, subprocess, sys, os
DEL = 'script_model/_out/pool_delivery_full11'
RUN = pathlib.Path('.git/pi-semantic-goal/runs/fpc11_resume')
RUN.mkdir(parents=True, exist_ok=True)
paths = [json.loads(l)['path'] for l in open(f'{DEL}/manifest.jsonl', encoding='utf-8')][9200:]
CHILD = "import pathlib,sys; from slice_stage import full_pool_content as f; "         "f.run(%r, sys.argv[2], wanted=set(pathlib.Path(sys.argv[1]).read_text().splitlines()), coverage=True)" % DEL
for i in range(0, len(paths), 200):
    chunk = paths[i:i+200]
    lf = RUN / f'c_{i}.txt'; lf.write_text('
'.join(chunk) + '
', encoding='utf-8')
    cd = RUN / f'c_{i}'
    subprocess.run([sys.executable, '-c', CHILD, str(lf), str(cd)], check=True,
                   env=dict(os.environ, PYTHONPATH='script_model/docs/wire'))
    for name in ('per_script.jsonl', 'coverage.jsonl', 'diffs.jsonl'):
        src = cd / name
        if src.exists():
            with src.open(encoding='utf-8') as f, (RUN / name).open('a', encoding='utf-8') as o:
                shutil.copyfileobj(f, o)
    shutil.rmtree(cd); lf.unlink()
```

## 4 98 张 blocked（全部 Q-§7）

- `script/c10928224.lua`
- `script/c12061457.lua`
- `script/c12157563.lua`
- `script/c12381100.lua`
- `script/c1295111.lua`
- `script/c14735698.lua`
- `script/c16310544.lua`
- `script/c16849715.lua`
- `script/c17947697.lua`
- `script/c18890039.lua`
- `script/c19316241.lua`
- `script/c20050865.lua`
- `script/c20448151.lua`
- `script/c20665527.lua`
- `script/c21036656.lua`
- `script/c21056275.lua`
- `script/c21924381.lua`
- `script/c22420202.lua`
- `script/c23160024.lua`
- `script/c23536866.lua`
- `script/c23732205.lua`
- `script/c24269961.lua`
- `script/c24644634.lua`
- `script/c25148255.lua`
- `script/c25726386.lua`
- `script/c25801745.lua`
- `script/c26913989.lua`
- `script/c27561302.lua`
- `script/c2772337.lua`
- `script/c28669235.lua`
- `script/c28715905.lua`
- `script/c29537493.lua`
- `script/c29649320.lua`
- `script/c30312361.lua`
- `script/c3072808.lua`
- `script/c31036355.lua`
- `script/c31322640.lua`
- `script/c32476434.lua`
- `script/c33543890.lua`
- `script/c33750856.lua`
- `script/c35871958.lua`
- `script/c37129797.lua`
- `script/c37720300.lua`
- `script/c387282.lua`
- `script/c40551410.lua`
- `script/c40740224.lua`
- `script/c4160316.lua`
- `script/c43150717.lua`
- `script/c43219114.lua`
- `script/c43266605.lua`
- `script/c43534808.lua`
- `script/c44161893.lua`
- `script/c46005939.lua`
- `script/c46518210.lua`
- `script/c48017189.lua`
- `script/c49352945.lua`
- `script/c49721684.lua`
- `script/c50485594.lua`
- `script/c5088741.lua`
- `script/c51296484.lua`
- `script/c5141117.lua`
- `script/c51786039.lua`
- `script/c5205146.lua`
- `script/c52430902.lua`
- `script/c525110.lua`
- `script/c52834429.lua`
- `script/c53309998.lua`
- `script/c53813120.lua`
- `script/c53956001.lua`
- `script/c54178659.lua`
- `script/c54700519.lua`
- `script/c55154344.lua`
- `script/c55423549.lua`
- `script/c55697723.lua`
- `script/c55936191.lua`
- `script/c56240989.lua`
- `script/c57357130.lua`
- `script/c58153103.lua`
- `script/c58288218.lua`
- `script/c60037599.lua`
- `script/c60921537.lua`
- `script/c6148016.lua`
- `script/c61496006.lua`
- `script/c62753201.lua`
- `script/c63017368.lua`
- `script/c63223260.lua`
- `script/c63233638.lua`
- `script/c63941169.lua`
- `script/c65384188.lua`
- `script/c66431519.lua`
- `script/c66787942.lua`
- `script/c66938505.lua`
- `script/c68663427.lua`
- `script/c68831625.lua`
- `script/c70156946.lua`
- `script/c71095768.lua`
- `script/c7150545.lua`
- `script/c71797713.lua`

这些卡的 `blocked` 均为 `instance_no_record`；其中包含已知的
`c12157563`（`aux.AddRitualProcEqual2` 返回效果）。修 Q-§7 后应重跑判定。

## 5 本文件不表示什么

- **不表示 full11 通过验收**：4,024 卡未跑；全量 acceptance11 未产出。
- **不表示剩余 blocked 只有 Q-§7**：只统计了已跑的 9,200 卡。
- **不表示 A-3／Q10 已解决**：9,174 与 1,922 条未判仍按未判列示。
- **不表示人工抽审**：26,475 条未开始。
- **不表示可以在本会话里自行重启重跑**：系统已因内存停止两次并禁止自行重启。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
