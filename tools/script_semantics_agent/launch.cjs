// Persistent local RPC host. Session/runtime files deliberately live under .git.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { extensionPaths, latestGoal, isRetryableConnectionError } = require('./retry-policy.cjs');
const { createReconnect } = require('./reconnect.cjs');
const root = path.resolve(__dirname, '../..');
const runDir = path.resolve(process.argv[2] || '');
const runtimeBase = path.join(root, '.git', 'pi-semantic-goal') + path.sep;
if (!runDir.startsWith(runtimeBase)) throw new Error('Runtime directory outside project .git/pi-semantic-goal');
fs.mkdirSync(runDir, { recursive: true });
const statusFile = path.join(runDir, 'status.json');
const previous = fs.existsSync(statusFile) ? JSON.parse(fs.readFileSync(statusFile, 'utf8')) : null;
const status = { supervisorPid: process.pid, startedAt: new Date().toISOString(), root, phase: 'starting', budget: null };
const save = () => fs.writeFileSync(statusFile, JSON.stringify(status, null, 2));
save();
const events = fs.createWriteStream(path.join(runDir, 'events.jsonl'), { flags: 'a' });
const errors = fs.createWriteStream(path.join(runDir, 'stderr.log'), { flags: 'a' });
const record = x => events.write(JSON.stringify({ observedAt: new Date().toISOString(), ...x }) + '\n');
const env = { ...process.env, PI_OFFLINE: '1' };
const gitConfigCount = Number(env.GIT_CONFIG_COUNT || 0);
env.GIT_CONFIG_COUNT = String(gitConfigCount + 1);
env[`GIT_CONFIG_KEY_${gitConfigCount}`] = 'safe.directory';
env[`GIT_CONFIG_VALUE_${gitConfigCount}`] = root.replaceAll('\\', '/');
const cli = path.join(path.dirname(process.execPath), 'node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js');
const args = [cli, '--mode', 'rpc', '--offline', '--approve', '--session-dir', path.join(runDir, 'sessions'),
  '--name', '固定全集 Lua 语义翻译与独立验收', '--append-system-prompt',
  '用户明确要求启动后台总 goal、不设预算、每个完成的逻辑改动验证后立即提交，并正常推送至 origin 的 script-model-v2-phase1 分支。必须先读 script_model/docs/wire/project-goal-pi-v1.md，按其中约定核验推送结果、重试连接失败；不得强推或推其他分支。保留既有未跟踪文件，只暂存本次明确路径；不代替未决用户裁定，不擅改冻结合同。'];
if (previous?.session?.sessionFile) args.push('--session', previous.session.sessionFile);
const agentDir = env.PI_CODING_AGENT_DIR || path.join(env.USERPROFILE, '.pi', 'agent');
args.push('--no-extensions');
for (const extension of extensionPaths(agentDir, runDir)) args.push('--extension', extension);
const child = spawn(process.execPath, args, { cwd: root, env, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
status.piPid = child.pid;
save();
child.stderr.pipe(errors);
const pending = new Map();
let seq = 0;
function send(command) {
  reconnect.command(command);
  const id = `host-${++seq}`;
  record({ hostCommand: { ...command, id } });
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    child.stdin.write(JSON.stringify({ ...command, id }) + '\n');
  });
}
const reconnect = createReconnect({ status, save, send, record });
let buffer = '';
child.stdout.setEncoding('utf8');
child.stdout.on('data', chunk => {
  buffer += chunk;
  let end;
  while ((end = buffer.indexOf('\n')) >= 0) {
    const line = buffer.slice(0, end).replace(/\r$/, '');
    buffer = buffer.slice(end + 1);
    if (!line) continue;
    let e;
    try { e = JSON.parse(line); } catch { record({ nonProtocolOutput: line }); continue; }
    record({ event: e });
    if (e.type === 'response' && pending.has(e.id)) {
      const p = pending.get(e.id); pending.delete(e.id);
      if (e.success) p.resolve(e); else p.reject(new Error(e.error || 'RPC failed'));
    }
    if (e.type === 'agent_start') { status.phase = 'running'; status.lastRunStartedAt = new Date().toISOString(); save(); }
    if (e.type === 'agent_settled') { status.phase = 'settled'; save(); }
    if (e.type === 'tool_execution_start') { status.lastTool = e.toolName; status.lastActivityAt = new Date().toISOString(); save(); }
    if (e.type === 'message_end' && e.message?.role === 'assistant') {
      status.lastAssistantAt = new Date().toISOString();
      status.lastStopReason = e.message.stopReason;
      if (e.message.errorMessage) status.lastError = e.message.errorMessage;
      save();
    }
    reconnect.event(e);
  }
});
child.on('error', error => { status.phase = 'failed'; status.error = error.message; save(); });
child.on('exit', (code, signal) => {
  reconnect.close();
  status.phase = 'exited'; status.exitCode = code; status.signal = signal; save();
  for (const p of pending.values()) p.reject(new Error(`pi exited ${code}`));
  pending.clear(); clearInterval(controlTimer); events.end(); errors.end();
});
// Append RPC commands to control.jsonl for inspection, steering, /goal pause or resume.
let consumed = fs.existsSync(path.join(runDir, 'control.jsonl')) ? fs.statSync(path.join(runDir, 'control.jsonl')).size : 0;
let reading = false;
const controlFile = path.join(runDir, 'control.jsonl');
fs.writeFileSync(controlFile, '', { flag: 'a' });
const controlTimer = setInterval(async () => {
  if (reading) return;
  reading = true;
  try {
    const bytes = fs.readFileSync(controlFile);
    const tail = bytes.subarray(consumed);
    const end = tail.lastIndexOf(10);
    if (end >= 0) {
      consumed += end + 1;
      for (const line of tail.subarray(0, end).toString('utf8').split('\n')) {
        if (line.trim()) await send(JSON.parse(line));
      }
    }
  } catch (error) { record({ controlError: error.message }); }
  finally { reading = false; }
}, 1000);
const objective = '完成 script_model/docs/wire/project-goal-pi-v1.md 的锁定总目标及全部约束：固定 SHA daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef 的 13,224 件 Lua 脚本，全部翻译为完整、忠实、可查看、可追溯的语义原子表示；17 组起始缺口逐项留账，源码新增语义亦纳入。独立第二实现从源码重算内容与关系并自身验收，机器检查、实际负控制、双向覆盖、双跑及人工抽审按文件要求完成。先裁定与核验基础，再 G-dynamic/G-review 校准集，再按族扩展全池。每个完成的逻辑改动验证后立即显式暂存、提交并正常推送至 origin/script-model-v2-phase1，按文件约定核验推送结果并重试连接失败；不设 token、费用或运行时间预算。读取并继承文件中的现状、授权及未决裁定边界，不以阶段成功或 unknown 占位宣布完成。只有固定全集逐脚本通过验收、未完成缺口为零才可 complete；需要用户的具体裁定留账并继续无阻塞工作。现在开始执行。';
(async () => {
  try {
    const commands = await send({ type: 'get_commands' });
    const names = new Set((commands.data?.commands || []).map(c => c.name));
    if (!names.has('ultracode') || !names.has('goal')) throw new Error('Required ultracode/goal extension missing');
    status.extensionsVerified = ['ultracode', 'goal']; save();
    await send({ type: 'prompt', message: '/ultracode auto' });
    status.ultracode = 'auto'; status.ultracodeEnabledAt = new Date().toISOString(); save();
    await send({ type: 'prompt', message: '/ultracode status' });
    const initial = await send({ type: 'get_state' });
    status.session = initial.data; save();
    const goal = latestGoal(initial.data?.sessionFile);
    if (goal) {
      if (goal.status === 'active' || (goal.status === 'blocked' && isRetryableConnectionError(previous?.lastError))) {
        await send({ type: 'prompt', message: '/goal resume' });
      }
    } else await send({ type: 'prompt', message: '/goal ' + objective });
    status.goalCommandAccepted = true; status.goalSetAt = previous?.goalSetAt || new Date().toISOString(); save();
    await send({ type: 'prompt', message: '/goal' });
    const current = await send({ type: 'get_state' });
    status.session = current.data; save();
  } catch (error) {
    status.startupError = error.message; status.phase = 'startup_failed'; save();
    record({ startupError: error.message });
    child.stdin.end();
  }
})();
