#include <cstring>
#include <unordered_set>
#include <cstdint>
#include "duel.h"
#include "field.h"
#include "card.h"
#include "effect.h"
#include "group.h"
#include "interpreter.h"
#include "mtrandom.h"
#include "r17_arena.h"

namespace {

inline uint64_t mix64(uint64_t h, uint64_t v) {
    v += 0x9e3779b97f4a7c15ull;
    v = (v ^ (v >> 30)) * 0xbf58476d1ce4e5b9ull;
    v = (v ^ (v >> 27)) * 0x94d049bb133111ebull;
    v ^= v >> 31;
    h ^= v;
    h *= 1099511628211ull;
    return h;
}

inline uint64_t pairhash(uint64_t a, uint64_t b) {
    return mix64(0x243f6a8885a308d3ull ^ a, b);
}

inline uint64_t comm(uint64_t acc, uint64_t v) {
    uint64_t x = pairhash(v, v + 0x9e3779b97f4a7c15ull);
    return (acc ^ x) + x;
}

struct HashReg {
    const std::unordered_set<const card*>* cards{};
    const std::unordered_set<const effect*>* effects{};
    const std::unordered_set<const group*>* groups{};
};
thread_local const HashReg* g_hash_reg = nullptr;

inline uint64_t ptr_tag(uint64_t tag, const void* p) {
    return mix64(tag, (uint64_t)(uintptr_t)p);
}
inline uint64_t cardid_of(const card* c) {
    if (!c) return 0;
    if (g_hash_reg && !g_hash_reg->cards->count(c)) return ptr_tag(0xca11d, c);
    return c->cardid;
}
inline uint64_t effectref_of(const effect* e) {
    if (!e) return 0;
    if (g_hash_reg && !g_hash_reg->effects->count(e)) return ptr_tag(0xeffec7, e);
    return (uint64_t)(uint32_t)e->ref_handle;
}

uint64_t hash_group(const group* g) {
    if (!g) return 0;
    if (g_hash_reg && !g_hash_reg->groups->count(g)) return ptr_tag(0x6700f, g);
    uint64_t h = mix64(0x1111, g->is_readonly);
    h = mix64(h, g->container.size());
    uint64_t acc = 0;
    for (const auto* c : g->container) acc = comm(acc, cardid_of(c));
    return mix64(h, acc);
}

uint64_t hash_card_state(const card_state& s) {
    uint64_t h = mix64(0x2222, s.code);
    h = mix64(h, s.code2);
    h = mix64(h, s.setcode.size());
    for (auto v : s.setcode) h = mix64(h, v);
    h = mix64(h, s.type);
    h = mix64(h, s.level);
    h = mix64(h, s.rank);
    h = mix64(h, s.link);
    h = mix64(h, s.lscale);
    h = mix64(h, s.rscale);
    h = mix64(h, s.attribute);
    h = mix64(h, s.race);
    h = mix64(h, (uint32_t)s.attack);
    h = mix64(h, (uint32_t)s.defense);
    h = mix64(h, (uint32_t)s.base_attack);
    h = mix64(h, (uint32_t)s.base_defense);
    h = mix64(h, s.controler);
    h = mix64(h, s.location);
    h = mix64(h, s.sequence);
    h = mix64(h, s.position);
    h = mix64(h, s.reason);
    h = mix64(h, cardid_of(s.reason_card));
    h = mix64(h, effectref_of(s.reason_effect));
    h = mix64(h, s.reason_player);
    h = mix64(h, s.pzone ? 1 : 0);
    return h;
}

uint64_t hash_event(const tevent& e) {
    uint64_t h = mix64(0x3333, e.event_code);
    h = mix64(h, e.event_value);
    h = mix64(h, e.reason);
    h = mix64(h, e.event_player);
    h = mix64(h, e.reason_player);
    h = mix64(h, cardid_of(e.trigger_card));
    h = mix64(h, effectref_of(e.reason_effect));
    h = mix64(h, hash_group(e.event_cards));
    return h;
}

uint64_t hash_effect_short(const effect* e) {
    if (!e) return 0;
    uint64_t h = mix64(0x4444, (uint32_t)e->ref_handle);
    h = mix64(h, e->code);
    h = mix64(h, e->id);
    h = mix64(h, e->description);
    h = mix64(h, e->type);
    h = mix64(h, e->status);
    h = mix64(h, e->count_limit);
    h = mix64(h, cardid_of(e->handler));
    h = mix64(h, cardid_of(e->owner));
    return h;
}

uint64_t hash_chain(const chain& c) {
    uint64_t h = mix64(0x5555, c.chain_id);
    h = mix64(h, c.chain_count);
    h = mix64(h, c.triggering_player);
    h = mix64(h, c.triggering_controler);
    h = mix64(h, c.triggering_location);
    h = mix64(h, c.triggering_sequence);
    h = mix64(h, c.triggering_position);
    h = mix64(h, hash_card_state(c.triggering_state));
    h = mix64(h, effectref_of(c.triggering_effect));
    h = mix64(h, hash_group(c.target_cards));
    h = mix64(h, (uint32_t)c.replace_op);
    h = mix64(h, c.target_player);
    h = mix64(h, (uint32_t)c.target_param);
    h = mix64(h, effectref_of(c.disable_reason));
    h = mix64(h, c.disable_player);
    h = mix64(h, hash_event(c.evt));
    uint64_t acc = 0;
    for (const auto& kv : c.opinfos) {
        uint64_t v = pairhash(hash_group(kv.second.op_cards),
            pairhash(kv.second.op_count, pairhash(kv.second.op_player, (uint32_t)kv.second.op_param)));
        acc = comm(acc, pairhash(kv.first, v));
    }
    h = mix64(h, acc);
    h = mix64(h, c.flag);
    h = mix64(h, c.required_handorset_effects.size());
    for (auto* e : c.required_handorset_effects) h = mix64(h, effectref_of(e));
    return h;
}

uint64_t hash_unit(const processor_unit& u) {
    uint64_t h = mix64(0x6666, u.type);
    h = mix64(h, u.step);
    h = mix64(h, effectref_of(u.peffect));
    h = mix64(h, hash_group(u.ptarget));
    h = mix64(h, u.arg1);
    h = mix64(h, u.arg2);
    h = mix64(h, u.arg3);
    h = mix64(h, u.arg4);
    h = mix64(h, (uint32_t)u.value1);
    h = mix64(h, (uint32_t)u.value2);
    h = mix64(h, (uint32_t)u.value3);
    h = mix64(h, (uint32_t)u.value4);
    return h;
}

uint64_t hash_effect_container(const effect_container& c) {
    uint64_t h = mix64(0x7777, c.size());
    for (const auto& kv : c) {
        h = mix64(h, kv.first);
        h = mix64(h, hash_effect_short(kv.second));
    }
    return h;
}

uint64_t hash_card_vector(const card_vector& v) {
    uint64_t h = mix64(0x8888, v.size());
    for (auto* c : v) h = mix64(h, cardid_of(c));
    return h;
}

uint64_t hash_effect_vector(const effect_vector& v) {
    uint64_t h = mix64(0x9999, v.size());
    for (auto* e : v) h = mix64(h, effectref_of(e));
    return h;
}

uint64_t hash_effect_set(const effect_set_v& v) {
    uint64_t h = mix64(0xaaaa, v.size());
    for (auto* e : v) h = mix64(h, effectref_of(e));
    return h;
}

uint64_t hash_card_set(const card_set& s) {
    uint64_t acc = 0;
    for (auto* c : s) acc = comm(acc, cardid_of(c));
    return mix64(0xbbbb, s.size() * 1000003ull + acc);
}

uint64_t hash_effect_collection(const effect_collection& s) {
    uint64_t acc = 0;
    for (auto* e : s) acc = comm(acc, effectref_of(e));
    return mix64(0xcccc, s.size() * 1000003ull + acc);
}

uint64_t hash_unit_list(const processor_list& lst) {
    uint64_t h = mix64(0xdddd, lst.size());
    for (const auto& u : lst) h = mix64(h, hash_unit(u));
    return h;
}

uint64_t hash_event_list(const event_list& lst) {
    uint64_t h = mix64(0xeeee, lst.size());
    for (const auto& e : lst) h = mix64(h, hash_event(e));
    return h;
}

uint64_t hash_chain_array(const chain_array& lst) {
    uint64_t h = mix64(0x1010, lst.size());
    for (const auto& c : lst) h = mix64(h, hash_chain(c));
    return h;
}

uint64_t hash_chain_list(const chain_list& lst) {
    uint64_t h = mix64(0x2020, lst.size());
    for (const auto& c : lst) h = mix64(h, hash_chain(c));
    return h;
}

uint64_t hash_delayed(const delayed_effect_collection& s) {
    uint64_t acc = 0;
    for (const auto& p : s) acc = comm(acc, pairhash(effectref_of(p.first), hash_event(p.second)));
    return mix64(0x3030, s.size() * 1000003ull + acc);
}

uint64_t hash_activity(const activity_map& m) {
    uint64_t acc = 0;
    for (const auto& kv : m) {
        acc = comm(acc, pairhash((uint32_t)kv.first,
            pairhash((uint32_t)kv.second.first, kv.second.second)));
    }
    return mix64(0x4040, m.size() * 1000003ull + acc);
}

uint64_t hash_effect_count_map(const std::unordered_map<uint32_t, int32_t>& m) {
    uint64_t acc = 0;
    for (const auto& kv : m) acc = comm(acc, pairhash(kv.first, (uint32_t)kv.second));
    return mix64(0x5050, m.size() * 1000003ull + acc);
}

uint64_t hash_effect_count_map3(const std::unordered_map<uint32_t, int32_t> m[3]) {
    uint64_t h = 0x6060;
    for (int i = 0; i < 3; ++i) h = mix64(h, hash_effect_count_map(m[i]));
    return h;
}

uint64_t hash_chain_limit(const processor::chain_limit_list& v) {
    uint64_t h = mix64(0x7070, v.size());
    for (const auto& c : v) h = mix64(h, mix64((uint32_t)c.function, (uint32_t)c.player));
    return h;
}

uint64_t hash_card(const card* c) {
    uint64_t h = mix64(0x8080, c->cardid);
    h = mix64(h, c->data.code);
    h = mix64(h, c->data.alias);
    for (int i = 0; i < SIZE_SETCODE; ++i) h = mix64(h, c->data.setcode[i]);
    h = mix64(h, c->data.type);
    h = mix64(h, c->data.level);
    h = mix64(h, c->data.attribute);
    h = mix64(h, c->data.race);
    h = mix64(h, (uint32_t)c->data.attack);
    h = mix64(h, (uint32_t)c->data.defense);
    h = mix64(h, c->data.lscale);
    h = mix64(h, c->data.rscale);
    h = mix64(h, c->data.link_marker);
    h = mix64(h, hash_card_state(c->previous));
    h = mix64(h, hash_card_state(c->temp));
    h = mix64(h, hash_card_state(c->current));
    h = mix64(h, hash_card_state(c->spsummon));
    h = mix64(h, c->owner);
    h = mix64(h, c->summon_player);
    h = mix64(h, c->summon_info);
    h = mix64(h, c->status);
    h = mix64(h, c->sendto_param.playerid);
    h = mix64(h, c->sendto_param.position);
    h = mix64(h, c->sendto_param.location);
    h = mix64(h, c->sendto_param.sequence);
    h = mix64(h, c->release_param);
    h = mix64(h, c->sum_param);
    h = mix64(h, c->position_param);
    h = mix64(h, c->spsummon_param);
    h = mix64(h, c->to_field_param);
    h = mix64(h, c->attack_announce_count);
    h = mix64(h, c->direct_attackable);
    h = mix64(h, c->announce_count);
    h = mix64(h, c->attacked_count);
    h = mix64(h, c->attack_all_target);
    h = mix64(h, c->attack_controler);
    h = mix64(h, c->fieldid);
    h = mix64(h, c->fieldid_r);
    h = mix64(h, c->activate_count_id);
    h = mix64(h, c->turnid);
    h = mix64(h, c->turn_counter);
    h = mix64(h, c->unique_pos[0]);
    h = mix64(h, c->unique_pos[1]);
    h = mix64(h, c->unique_fieldid);
    h = mix64(h, c->unique_code);
    h = mix64(h, c->unique_location);
    h = mix64(h, (uint32_t)c->unique_function);
    h = mix64(h, effectref_of(c->unique_effect));
    h = mix64(h, c->spsummon_code);
    h = mix64(h, c->spsummon_counter[0]);
    h = mix64(h, c->spsummon_counter[1]);
    h = mix64(h, c->assume_type);
    h = mix64(h, c->assume_value);
    h = mix64(h, cardid_of(c->equiping_target));
    h = mix64(h, cardid_of(c->pre_equip_target));
    h = mix64(h, cardid_of(c->overlay_target));
    uint64_t acc = 0;
    for (const auto& kv : c->relations) acc = comm(acc, pairhash(cardid_of(kv.first), kv.second));
    h = mix64(h, acc);
    acc = 0;
    for (const auto& kv : c->counters) acc = comm(acc, pairhash(kv.first, kv.second));
    h = mix64(h, acc);
    acc = 0;
    for (const auto& kv : c->indestructable_effects) acc = comm(acc, pairhash(kv.first, (uint32_t)kv.second));
    h = mix64(h, acc);
    acc = 0;
    for (const auto& kv : c->announced_cards)
        acc = comm(acc, pairhash(kv.first, pairhash(cardid_of(kv.second.first), kv.second.second)));
    h = mix64(h, acc);
    acc = 0;
    for (const auto& kv : c->attacked_cards)
        acc = comm(acc, pairhash(kv.first, pairhash(cardid_of(kv.second.first), kv.second.second)));
    h = mix64(h, acc);
    acc = 0;
    for (const auto& kv : c->battled_cards)
        acc = comm(acc, pairhash(kv.first, pairhash(cardid_of(kv.second.first), kv.second.second)));
    h = mix64(h, acc);
    h = mix64(h, hash_card_set(c->equiping_cards));
    h = mix64(h, hash_card_set(c->material_cards));
    h = mix64(h, hash_card_set(c->effect_target_owner));
    h = mix64(h, hash_card_set(c->effect_target_cards));
    h = mix64(h, hash_card_vector(c->xyz_materials));
    h = mix64(h, c->xyz_materials_previous_count_onfield);
    h = mix64(h, hash_effect_container(c->single_effect));
    h = mix64(h, hash_effect_container(c->field_effect));
    h = mix64(h, hash_effect_container(c->equip_effect));
    h = mix64(h, hash_effect_container(c->target_effect));
    h = mix64(h, hash_effect_container(c->xmaterial_effect));
    acc = 0;
    for (const auto& p : c->relate_effect)
        acc = comm(acc, pairhash(effectref_of(p.first), p.second));
    h = mix64(h, acc);
    h = mix64(h, hash_effect_set(c->immune_effect));
    h = mix64(h, hash_effect_collection(c->initial_effect));
    h = mix64(h, hash_effect_collection(c->owning_effect));
    return h;
}

uint64_t hash_effect(const effect* e) {
    uint64_t h = mix64(0x9090, (uint32_t)e->ref_handle);
    h = mix64(h, cardid_of(e->owner));
    h = mix64(h, cardid_of(e->handler));
    h = mix64(h, e->effect_owner);
    h = mix64(h, e->description);
    h = mix64(h, e->code);
    h = mix64(h, e->id);
    h = mix64(h, e->type);
    h = mix64(h, e->copy_id);
    h = mix64(h, e->range);
    h = mix64(h, e->s_range);
    h = mix64(h, e->o_range);
    h = mix64(h, e->count_limit);
    h = mix64(h, e->count_limit_max);
    h = mix64(h, e->status);
    h = mix64(h, (uint32_t)e->reset_count);
    h = mix64(h, e->reset_flag);
    h = mix64(h, e->count_code);
    h = mix64(h, e->category);
    h = mix64(h, e->flag[0]);
    h = mix64(h, e->flag[1]);
    h = mix64(h, e->hint_timing[0]);
    h = mix64(h, e->hint_timing[1]);
    h = mix64(h, e->card_type);
    h = mix64(h, e->active_type);
    h = mix64(h, e->active_location);
    h = mix64(h, e->active_sequence);
    h = mix64(h, cardid_of(e->active_handler));
    h = mix64(h, cardid_of(e->last_handler));
    h = mix64(h, e->label.size());
    for (auto v : e->label) h = mix64(h, (uint64_t)v);
    h = mix64(h, e->label_object);
    h = mix64(h, e->condition);
    h = mix64(h, e->cost);
    h = mix64(h, e->target);
    h = mix64(h, e->value);
    h = mix64(h, e->operation);
    h = mix64(h, e->cost_checked);
    h = mix64(h, (int32_t)e->object_type);
    h = mix64(h, e->required_handorset_effects.size());
    for (auto* x : e->required_handorset_effects) h = mix64(h, effectref_of(x));
    return h;
}

uint64_t hash_field_effects(const field_effect& fe) {
    uint64_t h = 0xa0a0;
    h = mix64(h, hash_effect_container(fe.aura_effect));
    h = mix64(h, hash_effect_container(fe.ignition_effect));
    h = mix64(h, hash_effect_container(fe.activate_effect));
    h = mix64(h, hash_effect_container(fe.trigger_o_effect));
    h = mix64(h, hash_effect_container(fe.trigger_f_effect));
    h = mix64(h, hash_effect_container(fe.quick_o_effect));
    h = mix64(h, hash_effect_container(fe.quick_f_effect));
    h = mix64(h, hash_effect_container(fe.continuous_effect));
    uint64_t acc = 0;
    for (const auto& kv : fe.oath) acc = comm(acc, pairhash(effectref_of(kv.first), effectref_of(kv.second)));
    h = mix64(h, acc);
    h = mix64(h, hash_effect_collection(fe.pheff));
    h = mix64(h, hash_effect_collection(fe.cheff));
    h = mix64(h, hash_effect_collection(fe.rechargeable));
    h = mix64(h, hash_effect_collection(fe.spsummon_count_eff));
    uint64_t list_h = mix64(0xa1a1, fe.disable_check_list.size());
    for (auto* c : fe.disable_check_list) list_h = mix64(list_h, cardid_of(c));
    h = mix64(h, list_h);
    uint64_t set_acc = 0;
    for (auto* c : fe.disable_check_set) set_acc = comm(set_acc, cardid_of(c));
    h = mix64(h, set_acc);
    acc = 0;
    for (const auto& kv : fe.grant_effect) {
        uint64_t inner = 0;
        for (const auto& kv2 : kv.second) inner = comm(inner, pairhash(cardid_of(kv2.first), effectref_of(kv2.second)));
        acc = comm(acc, pairhash(effectref_of(kv.first), inner));
    }
    h = mix64(h, acc);
    return h;
}

uint64_t hash_player(const player_info& p) {
    uint64_t h = mix64(0xb0b0, (uint32_t)p.lp);
    h = mix64(h, (uint32_t)p.start_count);
    h = mix64(h, (uint32_t)p.draw_count);
    h = mix64(h, p.used_location);
    h = mix64(h, p.disabled_location);
    h = mix64(h, p.extra_p_count);
    h = mix64(h, p.tag_extra_p_count);
    h = mix64(h, (uint32_t)p.szone_size);
    h = mix64(h, hash_card_vector(p.list_mzone));
    h = mix64(h, hash_card_vector(p.list_szone));
    h = mix64(h, hash_card_vector(p.list_main));
    h = mix64(h, hash_card_vector(p.list_grave));
    h = mix64(h, hash_card_vector(p.list_hand));
    h = mix64(h, hash_card_vector(p.list_remove));
    h = mix64(h, hash_card_vector(p.list_extra));
    h = mix64(h, hash_card_vector(p.tag_list_main));
    h = mix64(h, hash_card_vector(p.tag_list_hand));
    h = mix64(h, hash_card_vector(p.tag_list_extra));
    return h;
}

uint64_t hash_processor_scalars(const processor& c, uint32_t mask) {
    uint64_t h = 0xc0c0;
    auto m = [&](uint64_t v) { h = mix64(h, v); };
    if (mask & (1u<<16)) {
    m(hash_unit_list(c.units));
    m(hash_unit_list(c.subunits));
    m(hash_unit(c.damage_step_reserved));
    m(hash_unit(c.summon_reserved));
    }
    if (mask & (1u<<17)) {
    m(hash_card_vector(c.select_cards));
    m(hash_card_vector(c.unselect_cards));
    m(hash_card_vector(c.summonable_cards));
    m(hash_card_vector(c.spsummonable_cards));
    m(hash_card_vector(c.repositionable_cards));
    m(hash_card_vector(c.msetable_cards));
    m(hash_card_vector(c.ssetable_cards));
    m(hash_card_vector(c.attackable_cards));
    m(hash_effect_vector(c.select_effects));
    m(c.select_options.size());
    for (auto v : c.select_options) m(v);
    m(hash_card_vector(c.must_select_cards));
    }
    if (mask & (1u<<18)) {
    m(hash_card_set(c.leave_confirmed));
    m(hash_card_set(c.special_summoning));
    m(hash_card_set(c.unable_tofield_set));
    m(hash_card_set(c.equiping_cards));
    m(hash_card_set(c.control_adjust_set[0]));
    m(hash_card_set(c.control_adjust_set[1]));
    m(hash_card_set(c.unique_destroy_set));
    m(hash_card_set(c.self_destroy_set));
    m(hash_card_set(c.self_tograve_set));
    m(hash_card_set(c.trap_monster_adjust_set[0]));
    m(hash_card_set(c.trap_monster_adjust_set[1]));
    m(hash_card_set(c.release_cards));
    m(hash_card_set(c.release_cards_ex));
    m(hash_card_set(c.release_cards_ex_oneof));
    m(hash_card_set(c.battle_destroy_rep));
    m(hash_card_set(c.fusion_materials));
    m(hash_card_set(c.synchro_materials));
    m(hash_card_set(c.operated_set));
    m(hash_card_set(c.discarded_set));
    m(hash_card_set(c.destroy_canceled));
    m(hash_card_set(c.indestructable_count_set));
    m(hash_card_set(c.delayed_enable_set));
    m(hash_card_set(c.set_group_pre_set));
    m(hash_card_set(c.set_group_set));
    }
    uint64_t acc = 0;
    if (mask & (1u<<19)) {
    m(hash_effect_set(c.disfield_effects));
    m(hash_effect_set(c.extra_mzone_effects));
    m(hash_effect_set(c.extra_szone_effects));
    acc = 0;
    for (auto* e : c.reseted_effects) acc = comm(acc, effectref_of(e));
    m(acc);
    acc = 0;
    for (const auto& kv : c.readjust_map) acc = comm(acc, pairhash(cardid_of(kv.first), kv.second));
    m(acc);
    for (int i = 0; i < 2; ++i) {
        acc = 0;
        for (auto* p : c.unique_cards[i]) acc = comm(acc, cardid_of(p));
        m(acc);
    }
    m(hash_effect_count_map3(c.effect_count_code));
    m(hash_effect_count_map3(c.effect_count_code_duel));
    m(hash_effect_count_map3(c.effect_count_code_chain));
    for (int i = 0; i < 2; ++i) {
        acc = 0;
        for (const auto& kv : c.spsummon_once_map[i]) acc = comm(acc, pairhash(kv.first, kv.second));
        m(acc);
    }
    }
    if (mask & (1u<<20)) {
    acc = 0;
    for (const auto& kv : c.xmaterial_lst) acc = comm(acc, pairhash((int32_t)kv.first, cardid_of(kv.second)));
    m(acc);
    }
    if (mask & (1u<<21)) {
    for (int i = 0; i < 4; ++i) m((uint32_t)c.temp_var[i]);
    m(c.global_flag);
    m(c.pre_field[0]);
    m(c.pre_field[1]);
    acc = 0;
    for (auto v : c.opp_mzone) acc = comm(acc, v);
    m(acc);
    m(c.opp_mzone.size());
    m(hash_chain_limit(c.chain_limit));
    m(hash_chain_limit(c.chain_limit_p));
    m(c.chain_solving);
    m(c.conti_solving);
    m(c.win_player);
    m(c.win_reason);
    m(c.re_adjust);
    m(effectref_of(c.reason_effect));
    m(c.reason_player);
    m(cardid_of(c.summoning_card));
    m(c.summon_depth);
    m(c.summon_cancelable);
    m(cardid_of(c.attacker));
    m(cardid_of(c.attack_target));
    m(c.attacker_player);
    m(c.attack_target_player);
    m(c.limit_extra_summon_zone);
    m(c.limit_extra_summon_releasable);
    m(cardid_of(c.limit_tuner));
    m(hash_group(c.limit_syn));
    m((uint32_t)c.limit_syn_minc);
    m((uint32_t)c.limit_syn_maxc);
    m(hash_group(c.limit_xyz));
    m((uint32_t)c.limit_xyz_minc);
    m((uint32_t)c.limit_xyz_maxc);
    m(hash_group(c.limit_link));
    m(cardid_of(c.limit_link_card));
    m((uint32_t)c.limit_link_minc);
    m((uint32_t)c.limit_link_maxc);
    m(c.not_material);
    m(c.attack_cancelable);
    m(c.attack_rollback);
    m(c.effect_damage_step);
    m((uint32_t)c.battle_damage[0]);
    m((uint32_t)c.battle_damage[1]);
    m((uint32_t)c.summon_count[0]);
    m((uint32_t)c.summon_count[1]);
    m(c.extra_summon[0]);
    m(c.extra_summon[1]);
    m((uint32_t)c.spe_effect[0]);
    m((uint32_t)c.spe_effect[1]);
    m((uint32_t)c.last_select_hint[0]);
    m((uint32_t)c.last_select_hint[1]);
    m(c.duel_options);
    m((uint32_t)c.duel_rule);
    m(c.copy_reset);
    m((uint32_t)c.copy_reset_count);
    m(c.last_control_changed_id);
    m(c.set_group_used_zones);
    for (int i = 0; i < 7; ++i) m(c.set_group_seq[i]);
    for (int i = 0; i < 5; ++i) m(c.dice_result[i]);
    for (int i = 0; i < MAX_COIN_COUNT; ++i) m(c.coin_result[i]);
    m((uint32_t)c.coin_count);
    m(c.is_target_ready ? 1 : 0);
    m(c.is_gemini_summoning ? 1 : 0);
    m(c.is_summon_negated ? 1 : 0);
    m(c.to_bp);
    m(c.to_m2);
    m(c.to_ep);
    m(c.skip_m2);
    m(c.chain_attack);
    m(c.chain_attacker_id);
    m(cardid_of(c.chain_attack_target));
    m(c.attack_player);
    m(c.selfdes_disabled);
    m(c.overdraw[0]);
    m(c.overdraw[1]);
    m((uint32_t)c.check_level);
    m(c.shuffle_check_disabled);
    m(c.shuffle_hand_check[0]);
    m(c.shuffle_hand_check[1]);
    m(c.shuffle_deck_check[0]);
    m(c.shuffle_deck_check[1]);
    m(c.deck_reversed);
    m(c.remove_brainwashing);
    m(c.flip_delayed);
    m(c.damage_calculated);
    m(c.hand_adjusted);
    for (int i = 0; i < 2; ++i) m(c.summon_state_count[i]);
    for (int i = 0; i < 2; ++i) m(c.normalsummon_state_count[i]);
    for (int i = 0; i < 2; ++i) m(c.flipsummon_state_count[i]);
    for (int i = 0; i < 2; ++i) m(c.spsummon_state_count[i]);
    for (int i = 0; i < 2; ++i) m(c.attack_state_count[i]);
    for (int i = 0; i < 2; ++i) m(c.battle_phase_count[i]);
    for (int i = 0; i < 2; ++i) m(c.battled_count[i]);
    m(c.phase_action);
    m(c.hint_timing[0]);
    m(c.hint_timing[1]);
    m(c.current_player);
    m(c.conti_player);
    m(c.select_deck_sequence_revealed);
    m(c.selecting_player);
    }
    if (mask & (1u<<22)) {
    m(hash_activity(c.summon_counter));
    m(hash_activity(c.normalsummon_counter));
    m(hash_activity(c.spsummon_counter));
    m(hash_activity(c.flipsummon_counter));
    m(hash_activity(c.attack_counter));
    m(hash_activity(c.chain_counter));
    m(hash_unit_list(c.recover_damage_reserve));
    m(hash_effect_vector(c.dec_count_reserve));
    }
    return h;
}

uint64_t hash_processor_events(const processor& c) {
    uint64_t h = 0xd0d0;
    auto m = [&](uint64_t v) { h = mix64(h, v); };
    m(hash_event_list(c.point_event));
    m(hash_event_list(c.instant_event));
    m(hash_event_list(c.queue_event));
    m(hash_event_list(c.delayed_activate_event));
    m(hash_event_list(c.full_event));
    m(hash_event_list(c.used_event));
    m(hash_event_list(c.single_event));
    m(hash_event_list(c.solving_event));
    m(hash_event_list(c.sub_solving_event));
    m(hash_chain_array(c.select_chains));
    m(hash_chain_array(c.current_chain));
    m(hash_chain_array(c.ignition_priority_chains));
    m(hash_chain_list(c.continuous_chain));
    m(hash_chain_list(c.solving_continuous));
    m(hash_chain_list(c.sub_solving_continuous));
    m(hash_chain_list(c.delayed_continuous_tp));
    m(hash_chain_list(c.delayed_continuous_ntp));
    m(hash_chain_list(c.desrep_chain));
    m(hash_chain_list(c.new_fchain));
    m(hash_chain_list(c.new_fchain_s));
    m(hash_chain_list(c.new_ochain));
    m(hash_chain_list(c.new_ochain_s));
    m(hash_chain_list(c.new_fchain_b));
    m(hash_chain_list(c.new_ochain_b));
    m(hash_chain_list(c.new_ochain_h));
    m(hash_chain_list(c.new_chains));
    m(hash_delayed(c.delayed_quick_tmp));
    m(hash_delayed(c.delayed_quick));
    uint64_t acc = 0;
    for (const auto& kv : c.quick_f_chain) acc = comm(acc, pairhash(effectref_of(kv.first), hash_chain(kv.second)));
    m(acc);
    m(c.quick_f_chain.size());
    return h;
}

uint64_t hash_lua_state(const duel* d) {
    uint64_t h = 0xe0e0;
    if (d->lua) {
        h = mix64(h, (uint32_t)d->lua->no_action);
        h = mix64(h, (uint32_t)d->lua->call_depth);
        h = mix64(h, d->lua->params.size());
        for (const auto& p : d->lua->params) {
            h = mix64(h, (int32_t)p.second);
            switch (p.second) {
                case PARAM_TYPE_CARD:
                    h = mix64(h, cardid_of((const card*)p.first.ptr));
                    break;
                case PARAM_TYPE_GROUP:
                    h = mix64(h, hash_group((const group*)p.first.ptr));
                    break;
                case PARAM_TYPE_EFFECT:
                    h = mix64(h, effectref_of((const effect*)p.first.ptr));
                    break;
                case PARAM_TYPE_INT:
                case PARAM_TYPE_BOOLEAN:
                case PARAM_TYPE_INDEX:
                    h = mix64(h, (uint32_t)p.first.integer);
                    break;
                default:
                    break;
            }
        }
        h = mix64(h, d->lua->resumes.size());
        for (const auto& p : d->lua->resumes) h = mix64(h, (int32_t)p.second);
        uint64_t acc = 0;
        for (const auto& kv : d->lua->coroutines) {
            acc = comm(acc, pairhash((uint32_t)kv.first, (uint32_t)kv.second.second));
        }
        h = mix64(h, d->lua->coroutines.size());
        h = mix64(h, acc);
        h = mix64(h, d->lua->enable_unsafe_feature ? 1 : 0);
        if (d->lua->lua_state) h = mix64(h, (uint32_t)lua_gettop(d->lua->lua_state));
        if (d->lua->current_state) {
            h = mix64(h, (uint32_t)lua_gettop(d->lua->current_state));
            h = mix64(h, (uint64_t)lua_rawlen(d->lua->current_state, LUA_REGISTRYINDEX));
        }
        h = mix64(h, d->lua->current_state == d->lua->lua_state ? 1 : 0);
    }
    return h;
}

inline uint64_t hash_bytes(const void* p, size_t n) {
    const uint8_t* q = (const uint8_t*)p;
    uint64_t h = 1469598103934665603ull;
    for (size_t i = 0; i < n; ++i) {
        h ^= q[i];
        h *= 1099511628211ull;
    }
    return h;
}

} // namespace

int32_t r17_duel_query_state_mask_impl(void* duel_ptr, uint8_t* buf, int32_t max_len, uint32_t mask) {
    const int32_t kRequired = 8 + 16 * 8;
    if (!duel_ptr) return 0;
    if (!buf || max_len < kRequired) return kRequired;
    duel* d = (duel*)duel_ptr;
    field* f = d->game_field;
    if (!f) return 0;
    std::unordered_set<const card*> reg_cards;
    reg_cards.reserve(d->cards.size() * 2 + 8);
    for (auto* c : d->cards) reg_cards.insert(c);
    std::unordered_set<const effect*> reg_effects;
    reg_effects.reserve(d->effects.size() * 2 + 8);
    for (auto* e : d->effects) reg_effects.insert(e);
    std::unordered_set<const group*> reg_groups;
    reg_groups.reserve((d->groups.size() + d->sgroups.size()) * 2 + 8);
    for (auto* g : d->groups) reg_groups.insert(g);
    for (auto* g : d->sgroups) reg_groups.insert(g);
    HashReg reg{&reg_cards, &reg_effects, &reg_groups};
    const HashReg* prev_reg = g_hash_reg;
    g_hash_reg = &reg;
    struct RegGuard { const HashReg* prev; ~RegGuard() { g_hash_reg = prev; } } reg_guard{prev_reg};
    uint64_t sec[16] = {};

    if (mask & (1u<<0)) {
    sec[0] = mix64(0x1000, (uint32_t)d->rng_version);
    sec[0] = mix64(sec[0], d->random.state_hash());
    sec[0] = mix64(sec[0], hash_bytes(d->strbuffer, sizeof(d->strbuffer)));
    sec[0] = mix64(sec[0], d->message_buffer.size());
    sec[0] = mix64(sec[0], hash_bytes(d->message_buffer.data(), d->message_buffer.size()));

    }
    if (mask & (1u<<1)) {
    sec[1] = mix64(0x1001, f->infos.card_id);
    sec[1] = mix64(sec[1], (uint32_t)f->infos.field_id);
    sec[1] = mix64(sec[1], f->infos.copy_id);
    sec[1] = mix64(sec[1], f->infos.turn_id);
    sec[1] = mix64(sec[1], f->infos.turn_id_by_player[0]);
    sec[1] = mix64(sec[1], f->infos.turn_id_by_player[1]);
    sec[1] = mix64(sec[1], f->infos.phase);
    sec[1] = mix64(sec[1], f->infos.turn_player);
    sec[1] = mix64(sec[1], f->infos.priorities[0]);
    sec[1] = mix64(sec[1], f->infos.priorities[1]);
    sec[1] = mix64(sec[1], f->infos.can_shuffle);

    }
    if (mask & (1u<<2)) sec[2] = hash_player(f->player[0]);
    if (mask & (1u<<3)) sec[3] = hash_player(f->player[1]);
    if (mask & (1u<<4)) sec[4] = hash_field_effects(f->effects);
    if (mask & (1u<<5)) sec[5] = hash_processor_scalars(f->core, mask);
    if (mask & (1u<<6)) sec[6] = hash_processor_events(f->core);
    if (mask & (1u<<10)) sec[10] = hash_lua_state(d);
    if (mask & (1u<<11)) sec[11] = hash_bytes(f->returns.bvalue, SIZE_RETURN_VALUE);
    if (mask & (1u<<7)) {
    uint64_t cards_acc = 0;
    for (auto* c : d->cards) cards_acc = comm(cards_acc, hash_card(c));
    sec[7] = mix64(mix64(0x1007, d->cards.size()), cards_acc);
    }
    if (mask & (1u<<8)) {
    uint64_t eff_acc = 0;
    for (auto* e : d->effects) eff_acc = comm(eff_acc, hash_effect(e));
    sec[8] = mix64(mix64(0x1008, d->effects.size()), eff_acc);

    }
    if (mask & (1u<<9)) {
    uint64_t g_acc = 0;
    for (auto* g : d->groups) g_acc = comm(g_acc, hash_group(g));
    uint64_t sg_acc = 0;
    for (auto* g : d->sgroups) sg_acc = comm(sg_acc, hash_group(g));
    sec[9] = mix64(mix64(mix64(0x1009, d->groups.size()), g_acc), mix64(d->sgroups.size(), sg_acc));

    }
    if (mask & (1u<<12)) {
    sec[12] = mix64(0x100c, d->assumes.size());
    sec[12] = mix64(sec[12], d->uncopy.size());
    sec[12] = mix64(sec[12], cardid_of(f->temp_card));
    sec[12] = mix64(sec[12], hash_event(f->nil_event));

    }
    if (mask & (1u<<13)) {
    sec[13] = mix64(0x100d, f->core.temp_var[0]);
    sec[13] = mix64(sec[13], f->core.win_player);
    sec[13] = mix64(sec[13], f->core.win_reason);

    }
    uint64_t total = 0x1234;
    for (int i = 0; i < 14; ++i) total = mix64(total, sec[i]);
    sec[14] = total;

    auto put32 = [&](int off, uint32_t v) {
        buf[off] = (uint8_t)(v & 0xff);
        buf[off + 1] = (uint8_t)((v >> 8) & 0xff);
        buf[off + 2] = (uint8_t)((v >> 16) & 0xff);
        buf[off + 3] = (uint8_t)((v >> 24) & 0xff);
    };
    put32(0, 0x52313753u);
    put32(4, 1u);
    for (int i = 0; i < 16; ++i) {
        uint64_t v = sec[i];
        for (int b = 0; b < 8; ++b) {
            buf[8 + i * 8 + b] = (uint8_t)((v >> (8 * b)) & 0xff);
        }
    }
    return kRequired;
}

int32_t r17_duel_query_state_impl(void* duel_ptr, uint8_t* buf, int32_t max_len) {
    return r17_duel_query_state_mask_impl(duel_ptr, buf, max_len, 0xffffffffu);
}

int32_t r17_duel_probe_units_impl(void* duel_ptr, uint64_t* out, int32_t max) {
    duel* d = (duel*)duel_ptr;
    if (!d || !d->game_field || !out || max < 1) return 0;
    field* f = d->game_field;
    std::unordered_set<const effect*> effs;
    for (auto* e : d->effects) effs.insert(e);
    std::unordered_set<const group*> grps;
    for (auto* g : d->groups) grps.insert(g);
    for (auto* g : d->sgroups) grps.insert(g);
    int32_t n = 0;
    auto emit = [&](const processor_unit& u, uint32_t kind) {
        if (n + 7 > max) return;
        out[n++] = (uint64_t)kind;
        out[n++] = u.type;
        out[n++] = u.step;
        out[n++] = (uint64_t)(uintptr_t)u.peffect;
        out[n++] = effs.count(u.peffect) ? 1 : 0;
        out[n++] = (uint64_t)(uintptr_t)u.ptarget;
        out[n++] = grps.count(u.ptarget) ? 1 : 0;
    };
    emit(f->core.damage_step_reserved, 9);
    emit(f->core.summon_reserved, 8);
    for (const auto& u : f->core.units) emit(u, 1);
    for (const auto& u : f->core.subunits) emit(u, 2);
    return n;
}
