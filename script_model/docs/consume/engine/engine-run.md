# ④ 同版引擎场景对照与运行时适配

- 场景：11/11 通过，覆盖六张固定样例。
- 两边使用同一 ocgcore.dll、CDB、初始场面、种子与响应；逐项比较引擎事件、最终状态和原始消息字节。
- V2 后端编译 functions/top_body（含三库与依赖卡），不使用原 Lua 补漏；源 Lua 仅用作独立参考分支。
- 运行时清单：真实引擎完成 48 次读取/副作用请求：{'helper:AddCodeList': 16, 'card_method:GetOriginalType': 2, 'engine_call:Duel.AddCustomActivityCounter': 7, 'card_method:GetLink': 3, 'card_method:EnableReviveLimit': 18, 'card_method:SetSPSummonOnce': 1, 'helper:RegisterMergedDelayedEvent_ToSingleCard': 1}。
- 清单外仍有 0 次原生动作待实现；详见 JSON，不宣称整卡完全适配。
- live 创建点状态：{'executed_structural': 74, 'handler_scope': 2}；L11/L12 的 handler 不提前进入。
- 变异负例检出：True（V2 首次 Recover 300 改为 301，最终 LP 出现差异）。
- V2 SQLite 原文件字节不变：True；rt_det=287847，unresolved_register=0。

| 场景 | 卡 | 结果 |
| --- | --- | --- |
| recover_both_players | 2139640 | 通过 |
| sixth_sense | 3280747 | 通过 |
| dna_label_cross_handler | 74701381 | 通过 |
| thomas_target_and_return | 41546 | 通过 |
| absolute_ritual_empty_target | 11398951 | 通过 |
| mitsurugi_filter_and_empty_release | 49721684 | 通过 |
| sixth_sense_draw | 3280747 | 通过 |
| absolute_ritual_cancel_retry | 11398951 | 通过 |
| mitsurugi_related_chain | 49721684 | 通过 |
| mitsurugi_unrelated_chain | 49721684 | 通过 |
| thomas_destroy_grant | 41546 | 通过 |

完整证据见 [engine-results.json](engine-results.json)；范围与限制见 [engine-acceptance.md](../engine-acceptance.md)。
