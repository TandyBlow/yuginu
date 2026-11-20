'use strict';
const { isRetryableConnectionError, latestGoal } = require('./retry-policy.cjs');

function createReconnect({ status, save, send, record, timers = globalThis, readGoal = latestGoal }) {
  let timer = null;
  let attempts = 0;
  let networkError = null;
  let manualStop = false;
  function cancel() {
    if (timer !== null) timers.clearTimeout(timer);
    timer = null; delete status.nextRetryAt;
  }
  function allowedGoal() {
    const goal = readGoal(status.session?.sessionFile);
    return goal?.status === 'active';
  }
  function schedule() {
    if (timer !== null || manualStop || !networkError || !allowedGoal()) return;
    const delay = Math.min(120000, 10000 * 2 ** Math.min(attempts, 4));
    status.phase = 'retrying'; status.connectionError = networkError;
    status.nextRetryAt = new Date(Date.now() + delay).toISOString();
    status.retryAttempts = attempts; status.retryLimit = null; save();
    record({ reconnect: 'scheduled', delayMs: delay, attempt: attempts + 1, error: networkError });
    timer = timers.setTimeout(async () => {
      timer = null; delete status.nextRetryAt;
      if (manualStop || !allowedGoal()) { status.phase = 'settled'; save(); return; }
      attempts++; status.retryAttempts = attempts; status.phase = 'reconnecting'; save();
      try {
        // Resume queues the existing objective; it never creates a replacement goal.
        await send({ type: 'prompt', message: '/goal resume' });
      } catch (error) {
        record({ reconnect: 'command_failed', error: error.message }); schedule();
      }
    }, delay);
  }
  return {
    command(command) {
      if (command.type !== 'prompt') return;
      if (/^\/goal\s+(pause|clear)(?:\s|$)/i.test(command.message || '')) {
        manualStop = true; cancel();
      } else if (/^\/goal\s+resume\s*$/i.test(command.message || '')) manualStop = false;
    },
    event(event) {
      if (event.type === 'message_end' && event.message?.role === 'assistant') {
        const message = event.message;
        if (message.stopReason === 'error' && isRetryableConnectionError(message.errorMessage)) {
          networkError = message.errorMessage;
        } else if (message.stopReason !== 'error') {
          networkError = null; attempts = 0; delete status.connectionError;
          delete status.nextRetryAt; delete status.lastError;
        } else networkError = null;
      }
      if (event.type === 'agent_settled') schedule();
    },
    close: cancel,
  };
}
module.exports = { createReconnect };
