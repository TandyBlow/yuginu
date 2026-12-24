#ifndef R17_ARENA_H_
#define R17_ARENA_H_

#include <stdint.h>
#include <stddef.h>

#ifdef _WIN32
#define R17_API __declspec(dllexport)
#else
#define R17_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

typedef void* (*r17_lua_alloc_fn)(void* ud, void* ptr, size_t osize, size_t nsize);

R17_API int32_t r17_arena_create(uint64_t reserve_bytes);
R17_API void r17_arena_destroy(int32_t id);
R17_API int32_t r17_arena_push(int32_t id);
R17_API int32_t r17_arena_restore(int32_t id);
R17_API int32_t r17_arena_pop(int32_t id);
R17_API int32_t r17_arena_pop_to(int32_t id, int32_t depth);
R17_API int32_t r17_arena_depth(int32_t id);
R17_API int32_t r17_arena_reset(int32_t id);
R17_API int32_t r17_arena_stats(int32_t id, uint64_t* out, int32_t count);
R17_API int32_t r17_arena_self_check(int32_t id);
R17_API int32_t r17_arena_poisoned(int32_t id);

R17_API void* r17_arena_activate_duel(void* duel);
R17_API void* r17_arena_activate_id(int32_t id);
R17_API void r17_arena_activate_restore(void* prev);
R17_API void r17_arena_register_duel(void* duel, int32_t id);
R17_API void r17_arena_unregister_duel(void* duel);

R17_API int r17_arena_has_active(void);
R17_API void* r17_arena_alloc_active(size_t n);
R17_API int r17_arena_free_any(void* p);
R17_API void r17_arena_note_over_aligned(void);
R17_API void r17_arena_fail_duel(void* duel);
R17_API int r17_host_aligned_add(void* p);
R17_API int r17_host_aligned_take(void* p);
R17_API r17_lua_alloc_fn r17_lua_alloc_get(void);
R17_API void* r17_lua_alloc_get_ud(void);

#ifdef __cplusplus
}
R17_API int32_t r17_duel_query_state_impl(void* duel, uint8_t* buf, int32_t max_len);
R17_API int32_t r17_duel_query_state_mask_impl(void* duel, uint8_t* buf, int32_t max_len, uint32_t mask);
R17_API int32_t r17_duel_probe_units_impl(void* duel, uint64_t* out, int32_t max_count);
#endif

#endif /* R17_ARENA_H_ */
