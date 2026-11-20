'use strict';
const fs = require('node:fs');
const path = require('node:path');

function isRetryableConnectionError(message) {
  const text = String(message || '');
  if (/unauthori[sz]ed|invalid.{0,12}(api.?key|credential)|insufficient.{0,12}(quota|balance)|\b40[13]\b/i.test(text)) return false;
  return /connection error|connection (?:closed|reset|refused)|network error|fetch failed|socket hang up|ECONNRESET|ECONNREFUSED|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|timed?\s*out|timeout|\b(?:429|500|502|503|504)\b|service unavailable|rate.?limit|overloaded/i.test(text);
}

function latestGoal(sessionFile) {
  if (!sessionFile || !fs.existsSync(sessionFile)) return null;
  let goal = null;
  for (const line of fs.readFileSync(sessionFile, 'utf8').split('\n')) {
    try {
      const entry = JSON.parse(line);
      if (entry.type === 'custom' && entry.customType === 'goal') goal = entry.data?.goal || null;
    } catch { /* A concurrently written final JSONL record may be incomplete. */ }
  }
  return goal;
}

// Patch only a run-local copy. Keep the original accounting and all non-network audits.
function materializeGoalExtension(original, directory) {
  let source = fs.readFileSync(original, 'utf8');
  const needle = 'if (lastAssistant?.stopReason === "error") {';
  if (source.split(needle).length !== 2) throw new Error('Unsupported pi-goal error hook; refusing to patch');
  source = source.replace(needle, `${needle}
      if (__persistentConnectionRetry(lastAssistant.errorMessage)) {
        pi.appendEntry("goal-connection-retry", { goalId: goal.id, error: lastAssistant.errorMessage,
          policy: "keep-active; host retries after agent_settled" });
        updateStatus(ctx);
        return;
      }`);
  // Pi supplies its host peer modules to extensions; retain those import names.
  source += `\nconst __persistentConnectionRetry = ${isRetryableConnectionError.toString()};\n`;
  const target = path.join(directory, 'connection-retry-goal.ts');
  fs.writeFileSync(target, source);
  const license = path.join(path.dirname(original), 'LICENSE');
  if (fs.existsSync(license)) fs.copyFileSync(license, path.join(directory, 'pi-goal.LICENSE'));
  return target;
}

function extensionPaths(agentDir, runDir) {
  const settings = JSON.parse(fs.readFileSync(path.join(agentDir, 'settings.json'), 'utf8'));
  const extensions = [];
  let goalReplaced = false;
  for (const pkg of settings.packages || []) {
    if (typeof pkg !== 'string' || !pkg.startsWith('npm:')) throw new Error('Unsupported package configuration');
    const directory = path.join(agentDir, 'npm/node_modules', pkg.slice(4));
    const manifest = JSON.parse(fs.readFileSync(path.join(directory, 'package.json'), 'utf8'));
    for (const entry of manifest.pi?.extensions || []) {
      const original = path.resolve(directory, entry);
      if (manifest.name === '@fyeeme/pi-goal') {
        extensions.push(materializeGoalExtension(original, runDir)); goalReplaced = true;
      } else extensions.push(original);
    }
  }
  if (!goalReplaced) throw new Error('Configured pi-goal extension not found');
  const globalDir = path.join(agentDir, 'extensions');
  for (const entry of fs.readdirSync(globalDir, { withFileTypes: true })) {
    if (entry.isDirectory() || /\.(?:ts|js|mjs|cjs)$/.test(entry.name)) extensions.push(path.join(globalDir, entry.name));
  }
  for (const entry of settings.extensions || []) extensions.push(entry);
  return extensions;
}

module.exports = { isRetryableConnectionError, latestGoal, materializeGoalExtension, extensionPaths };
