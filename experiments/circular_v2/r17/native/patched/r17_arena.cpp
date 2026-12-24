#include <windows.h>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <new>
#include <vector>
#include <algorithm>
#include "r17_arena.h"

namespace {

constexpr int kMaxArenas = 8;
constexpr int kMaxDuels = 32;
constexpr int kMaxHostAligned = 64;
constexpr size_t kBlockHeader = 16;
constexpr size_t kMaxSmall = 4096;
constexpr size_t kSmallClasses = kMaxSmall / 16;

struct BlockHeader {
    uint64_t block_size;
    uint64_t user_size;
};

inline uint8_t* user_of(void* block) {
    return (uint8_t*)block + kBlockHeader;
}

inline BlockHeader* header_of(void* user) {
    return (BlockHeader*)((uint8_t*)user - kBlockHeader);
}

inline size_t align_up(size_t v, size_t a) {
    return (v + a - 1) & ~(a - 1);
}

struct Checkpoint {
    size_t top = 0;
    void* free_lists[kSmallClasses] = {};
    void* large_head = nullptr;
    uint64_t live_bytes = 0;
    std::vector<uint64_t> dirty;
    std::vector<uint32_t> undo_pages;
    std::vector<uint8_t> undo_data;
};

struct Arena {
    uint8_t* base = nullptr;
    size_t reserved = 0;
    size_t committed = 0;
    size_t page_size = 4096;
    size_t commit_chunk = 256 * 1024;
    size_t top = 0;
    void* free_lists[kSmallClasses] = {};
    void* large_head = nullptr;
    uint64_t live_bytes = 0;
    uint64_t alloc_count = 0;
    uint64_t free_count = 0;
    uint64_t host_fallbacks = 0;
    uint64_t over_aligned = 0;
    uint64_t last_push_pages = 0;
    uint64_t last_restore_pages = 0;
    bool write_watch = false;
    bool poisoned = false;
    bool failed = false;
    std::vector<uint8_t> mirror;
    std::vector<Checkpoint> cps;
    std::vector<ULONG_PTR> dirty_scratch;

    bool Init(size_t reserve_bytes);
    bool CommitTo(size_t end);
    bool Bump(size_t total);
    void* Alloc(size_t n);
    void Free(void* p);
    void* Realloc(void* p, size_t nsize);
    void EnsureMirror();
    size_t SyncDirty();
    int Push();
    int Restore();
    int Pop();
    int PopTo(int depth);
    void Reset();
    uint64_t UndoBytes() const;
    int SelfCheck() const;
};

thread_local Arena* t_active = nullptr;
Arena* g_arenas[kMaxArenas] = {};

struct DuelEntry {
    void* duel;
    int32_t arena_id;
};
DuelEntry g_duels[kMaxDuels] = {};
void* g_host_aligned[kMaxHostAligned] = {};

Arena* find_arena(int32_t id) {
    if (id < 0 || id >= kMaxArenas) return nullptr;
    return g_arenas[id];
}

Arena* lookup_duel_arena(void* duel) {
    if (!duel) return nullptr;
    for (int i = 0; i < kMaxDuels; ++i) {
        if (g_duels[i].duel == duel) return find_arena(g_duels[i].arena_id);
    }
    return nullptr;
}

struct HostScope {
    Arena* prev;
    HostScope() : prev(t_active) { t_active = nullptr; }
    ~HostScope() { t_active = prev; }
};

bool Arena::Init(size_t reserve_bytes) {
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    page_size = si.dwPageSize ? si.dwPageSize : 4096;
    if (reserve_bytes == 0) reserve_bytes = 256ull * 1024 * 1024;
    reserve_bytes = align_up(reserve_bytes, 64 * 1024);
    if (reserve_bytes < 1024 * 1024) reserve_bytes = 1024 * 1024;
    commit_chunk = align_up(commit_chunk, page_size);

    base = (uint8_t*)VirtualAlloc(nullptr, reserve_bytes,
        MEM_RESERVE | MEM_WRITE_WATCH, PAGE_READWRITE);
    if (base) {
        write_watch = true;
    } else {
        base = (uint8_t*)VirtualAlloc(nullptr, reserve_bytes, MEM_RESERVE, PAGE_READWRITE);
        if (!base) return false;
        write_watch = false;
    }
    reserved = reserve_bytes;
    committed = 0;
    top = 0;
    dirty_scratch.reserve(reserved / page_size + 2);
    return true;
}

bool Arena::CommitTo(size_t end) {
    if (end <= committed) return true;
    if (end > reserved) return false;
    size_t want = align_up(end, commit_chunk);
    if (want > reserved) want = reserved;
    if (want <= committed) return true;
    void* p = VirtualAlloc(base + committed, want - committed, MEM_COMMIT, PAGE_READWRITE);
    if (!p) return false;
    committed = want;
    return true;
}

bool Arena::Bump(size_t total) {
    if (total > reserved - top) {
        failed = true;
        return false;
    }
    if (!CommitTo(top + total)) {
        failed = true;
        return false;
    }
    return true;
}

void* Arena::Alloc(size_t n) {
    if (n == 0) n = 1;
    size_t need = align_up(n, 16);
    if (need >= reserved) {
        failed = true;
        return nullptr;
    }
    if (need <= kMaxSmall) {
        size_t cls = need >> 4;
        void* h = free_lists[cls - 1];
        if (h) {
            free_lists[cls - 1] = *(void**)user_of(h);
            ((BlockHeader*)h)->user_size = n;
            live_bytes += need;
            alloc_count++;
            return user_of(h);
        }
        if (!Bump(kBlockHeader + need)) return nullptr;
        BlockHeader* bh = (BlockHeader*)(base + top);
        top += kBlockHeader + need;
        bh->block_size = need;
        bh->user_size = n;
        live_bytes += need;
        alloc_count++;
        return user_of(bh);
    }
    void* prev = nullptr;
    void* cur = large_head;
    while (cur) {
        BlockHeader* bh = (BlockHeader*)cur;
        void* next = *(void**)user_of(cur);
        if (bh->block_size >= need) {
            if (prev) *(void**)user_of(prev) = next;
            else large_head = next;
            bh->user_size = n;
            live_bytes += bh->block_size;
            alloc_count++;
            return user_of(cur);
        }
        prev = cur;
        cur = next;
    }
    if (!Bump(kBlockHeader + need)) return nullptr;
    BlockHeader* bh = (BlockHeader*)(base + top);
    top += kBlockHeader + need;
    bh->block_size = need;
    bh->user_size = n;
    live_bytes += need;
    alloc_count++;
    return user_of(bh);
}

void Arena::Free(void* p) {
    if (!p) return;
    uint8_t* up = (uint8_t*)p;
    BlockHeader* bh = header_of(p);
    if (up < base + kBlockHeader || up > base + top || (uint8_t*)bh < base) {
        poisoned = true;
        return;
    }
    size_t bs = bh->block_size;
    if (bs == 0 || bs > reserved || (bs & 15) || (uint8_t*)bh + kBlockHeader + bs > base + top) {
        poisoned = true;
        return;
    }
    if (bs <= kMaxSmall) {
        size_t cls = bs >> 4;
        *(void**)user_of(bh) = free_lists[cls - 1];
        free_lists[cls - 1] = bh;
    } else {
        *(void**)user_of(bh) = large_head;
        large_head = bh;
    }
    if (live_bytes >= bs) live_bytes -= bs;
    else live_bytes = 0;
    free_count++;
}

void* Arena::Realloc(void* p, size_t nsize) {
    if (!p) return Alloc(nsize);
    if (nsize == 0) {
        Free(p);
        return nullptr;
    }
    BlockHeader* bh = header_of(p);
    if (nsize <= bh->block_size) {
        bh->user_size = nsize;
        return p;
    }
    void* np = Alloc(nsize);
    if (!np) return nullptr;
    size_t copy = bh->user_size < nsize ? (size_t)bh->user_size : nsize;
    std::memcpy(np, p, copy);
    Free(p);
    return np;
}

void Arena::EnsureMirror() {
    if (mirror.size() >= committed) return;
    size_t old = mirror.size();
    mirror.resize(committed);
    if (committed > old) {
        std::memcpy(mirror.data() + old, base + old, committed - old);
    }
}

size_t Arena::SyncDirty() {
    size_t pages = committed / page_size;
    if (cps.empty()) {
        if (write_watch && committed) {
            ULONG_PTR count = (ULONG_PTR)pages + 2;
            if (dirty_scratch.size() < pages + 2) dirty_scratch.resize(pages + 2);
            ULONG gran = 0;
            GetWriteWatch(WRITE_WATCH_FLAG_RESET, base, committed,
                (PVOID*)dirty_scratch.data(), &count, &gran);
        }
        return pages;
    }
    Checkpoint& cp = cps.back();
    size_t words = pages / 64 + 2;
    if (cp.dirty.size() < words) cp.dirty.resize(words, 0);
    if (!write_watch) {
        if (pages) {
            for (size_t i = 0; i < pages; ++i) cp.dirty[i >> 6] |= 1ull << (i & 63);
        }
        return pages;
    }
    if (dirty_scratch.size() < pages + 2) dirty_scratch.resize(pages + 2);
    ULONG_PTR count = (ULONG_PTR)pages + 2;
    ULONG gran = 0;
    if (GetWriteWatch(WRITE_WATCH_FLAG_RESET, base, committed,
        (PVOID*)dirty_scratch.data(), &count, &gran) != 0) {
        for (size_t i = 0; i < pages; ++i) cp.dirty[i >> 6] |= 1ull << (i & 63);
        return pages;
    }
    for (ULONG_PTR i = 0; i < count; ++i) {
        ULONG_PTR addr = dirty_scratch[i];
        if (addr < (ULONG_PTR)base) continue;
        size_t pg = (size_t)((addr - (ULONG_PTR)base) / page_size);
        if (pg < pages) cp.dirty[pg >> 6] |= 1ull << (pg & 63);
    }
    return (size_t)count;
}

int Arena::Push() {
    HostScope host;
    if (failed) return -1;
    EnsureMirror();
    SyncDirty();
    size_t pages = 0;
    if (!cps.empty()) {
        Checkpoint& parent = cps.back();
        size_t words = parent.dirty.size();
        for (size_t w = 0; w < words; ++w) {
            uint64_t bits = parent.dirty[w];
            while (bits) {
                unsigned b = 0;
                while (!(bits & (1ull << b))) ++b;
                bits &= bits - 1;
                size_t pg = (w << 6) + b;
                size_t off = pg * page_size;
                if (off < parent.top && off + page_size <= mirror.size()) {
                    parent.undo_pages.push_back((uint32_t)pg);
                    size_t at = parent.undo_data.size();
                    parent.undo_data.resize(at + page_size);
                    std::memcpy(parent.undo_data.data() + at, mirror.data() + off, page_size);
                }
                if (off + page_size <= mirror.size() && off < committed) {
                    std::memcpy(mirror.data() + off, base + off, page_size);
                }
                pages++;
            }
        }
    } else {
        if (committed) std::memcpy(mirror.data(), base, committed);
        pages = committed / page_size;
    }
    Checkpoint cp;
    cp.top = top;
    cp.large_head = large_head;
    cp.live_bytes = live_bytes;
    std::memcpy(cp.free_lists, free_lists, sizeof(free_lists));
    cp.dirty.assign(committed / page_size / 64 + 2, 0);
    cps.push_back(std::move(cp));
    last_push_pages = pages;
    return (int)cps.size();
}

int Arena::Restore() {
    HostScope host;
    if (cps.empty()) return -1;
    SyncDirty();
    Checkpoint& cp = cps.back();
    size_t pages = 0;
    size_t words = cp.dirty.size();
    for (size_t w = 0; w < words; ++w) {
        uint64_t bits = cp.dirty[w];
        while (bits) {
            unsigned b = 0;
            while (!(bits & (1ull << b))) ++b;
            bits &= bits - 1;
            size_t pg = (w << 6) + b;
            size_t off = pg * page_size;
            if (off + page_size > mirror.size() || off >= cp.top) continue;
            std::memcpy(base + off, mirror.data() + off, page_size);
            pages++;
        }
    }
    top = cp.top;
    large_head = cp.large_head;
    live_bytes = cp.live_bytes;
    std::memcpy(free_lists, cp.free_lists, sizeof(free_lists));
    std::fill(cp.dirty.begin(), cp.dirty.end(), 0);
    if (write_watch && committed) ResetWriteWatch(base, committed);
    last_restore_pages = pages;
    return (int)cps.size();
}

int Arena::Pop() {
    HostScope host;
    if (cps.empty()) return -1;
    SyncDirty();
    std::vector<uint64_t> child_dirty = cps.back().dirty;
    Restore();
    cps.pop_back();
    if (cps.empty()) return 0;
    Checkpoint& parent = cps.back();
    if (parent.dirty.size() < child_dirty.size()) parent.dirty.resize(child_dirty.size(), 0);
    for (size_t i = 0; i < child_dirty.size(); ++i) parent.dirty[i] |= child_dirty[i];
    for (size_t i = 0; i < parent.undo_pages.size(); ++i) {
        size_t off = (size_t)parent.undo_pages[i] * page_size;
        if (off + page_size <= mirror.size()) {
            std::memcpy(mirror.data() + off, parent.undo_data.data() + i * page_size, page_size);
        }
    }
    parent.undo_pages.clear();
    parent.undo_data.clear();
    return (int)cps.size();
}

int Arena::PopTo(int depth) {
    if (depth < 0 || depth > (int)cps.size()) return -1;
    if (depth == (int)cps.size()) return depth;
    HostScope host;
    while ((int)cps.size() > depth) Pop();
    if (depth >= 1) Restore();
    return depth;
}

void Arena::Reset() {
    HostScope host;
    top = 0;
    std::memset(free_lists, 0, sizeof(free_lists));
    large_head = nullptr;
    live_bytes = 0;
    poisoned = false;
    failed = false;
    cps.clear();
    if (write_watch && committed) ResetWriteWatch(base, committed);
}

uint64_t Arena::UndoBytes() const {
    uint64_t n = mirror.capacity();
    for (const auto& cp : cps) {
        n += cp.dirty.capacity() * sizeof(uint64_t);
        n += cp.undo_pages.capacity() * sizeof(uint32_t);
        n += cp.undo_data.capacity();
    }
    return n;
}

int Arena::SelfCheck() const {
    if (poisoned) return 1;
    if (!base) return 2;
    if (top > committed || committed > reserved) return 3;
    for (size_t i = 0; i < kSmallClasses; ++i) {
        void* cur = free_lists[i];
        size_t guard = 0;
        while (cur) {
            if (++guard > 10000000) return 4;
            if ((uint8_t*)cur < base + kBlockHeader || (uint8_t*)cur >= base + top) return 5;
            BlockHeader* bh = (BlockHeader*)cur;
            if (bh->block_size != (i + 1) * 16) return 6;
            cur = *(void**)user_of(cur);
        }
    }
    void* cur = large_head;
    size_t guard = 0;
    while (cur) {
        if (++guard > 10000000) return 7;
        if ((uint8_t*)cur < base + kBlockHeader || (uint8_t*)cur >= base + top) return 8;
        BlockHeader* bh = (BlockHeader*)cur;
        if (bh->block_size <= kMaxSmall || bh->block_size > reserved) return 9;
        cur = *(void**)user_of(cur);
    }
    if (cps.size() > 100000) return 10;
    return 0;
}

void* LuaAllocThunk(void* ud, void* ptr, size_t osize, size_t nsize) {
    Arena* a = (Arena*)ud;
    if (!a) return nullptr;
    (void)osize;
    if (nsize == 0) {
        a->Free(ptr);
        return nullptr;
    }
    if (!ptr) return a->Alloc(nsize);
    return a->Realloc(ptr, nsize);
}

} // namespace

extern "C" {

int32_t r17_arena_create(uint64_t reserve_bytes) {
    HostScope host;
    int slot = -1;
    for (int i = 0; i < kMaxArenas; ++i) {
        if (!g_arenas[i]) { slot = i; break; }
    }
    if (slot < 0) return -1;
    Arena* a = new (std::nothrow) Arena();
    if (!a) return -1;
    if (!a->Init((size_t)reserve_bytes)) {
        delete a;
        return -1;
    }
    g_arenas[slot] = a;
    return slot;
}

void r17_arena_destroy(int32_t id) {
    HostScope host;
    Arena* a = find_arena(id);
    if (!a) return;
    g_arenas[id] = nullptr;
    if (a->base) VirtualFree(a->base, 0, MEM_RELEASE);
    delete a;
}

int32_t r17_arena_push(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return a->Push();
}

int32_t r17_arena_restore(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return a->Restore();
}

int32_t r17_arena_pop(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return a->Pop();
}

int32_t r17_arena_pop_to(int32_t id, int32_t depth) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return a->PopTo(depth);
}

int32_t r17_arena_depth(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return (int32_t)a->cps.size();
}

int32_t r17_arena_reset(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    if (!a->cps.empty()) return -2;
    a->Reset();
    return 0;
}

int32_t r17_arena_stats(int32_t id, uint64_t* out, int32_t count) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    if (!out || count < 16) return -2;
    out[0] = a->reserved;
    out[1] = a->committed;
    out[2] = a->top;
    out[3] = a->live_bytes;
    out[4] = a->cps.size();
    out[5] = a->write_watch ? 1 : 0;
    out[6] = a->alloc_count;
    out[7] = a->free_count;
    out[8] = a->host_fallbacks;
    out[9] = a->over_aligned;
    out[10] = a->last_push_pages;
    out[11] = a->last_restore_pages;
    out[12] = a->UndoBytes();
    out[13] = a->mirror.capacity();
    out[14] = a->poisoned ? 1 : 0;
    out[15] = a->failed ? 1 : 0;
    return 0;
}

int32_t r17_arena_self_check(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return a->SelfCheck();
}

int32_t r17_arena_poisoned(int32_t id) {
    Arena* a = find_arena(id);
    if (!a) return -1;
    return (a->poisoned || a->failed) ? 1 : 0;
}

void* r17_arena_activate_duel(void* duel) {
    Arena* prev = t_active;
    t_active = lookup_duel_arena(duel);
    return prev;
}

void* r17_arena_activate_id(int32_t id) {
    Arena* prev = t_active;
    t_active = find_arena(id);
    return prev;
}

void r17_arena_activate_restore(void* prev) {
    t_active = (Arena*)prev;
}

void r17_arena_register_duel(void* duel, int32_t id) {
    if (!duel) return;
    for (int i = 0; i < kMaxDuels; ++i) {
        if (g_duels[i].duel == duel) {
            g_duels[i].arena_id = id;
            return;
        }
    }
    for (int i = 0; i < kMaxDuels; ++i) {
        if (!g_duels[i].duel) {
            g_duels[i].duel = duel;
            g_duels[i].arena_id = id;
            return;
        }
    }
}

void r17_arena_unregister_duel(void* duel) {
    if (!duel) return;
    for (int i = 0; i < kMaxDuels; ++i) {
        if (g_duels[i].duel == duel) {
            g_duels[i].duel = nullptr;
            g_duels[i].arena_id = -1;
            return;
        }
    }
}

int r17_arena_has_active(void) {
    return t_active ? 1 : 0;
}

void* r17_arena_alloc_active(size_t n) {
    Arena* a = t_active;
    if (!a) return nullptr;
    void* p = a->Alloc(n);
    if (!p) return nullptr;
    return p;
}

int r17_arena_free_any(void* p) {
    if (!p) return 0;
    uintptr_t u = (uintptr_t)p;
    for (int i = 0; i < kMaxArenas; ++i) {
        Arena* a = g_arenas[i];
        if (!a || !a->base) continue;
        uintptr_t lo = (uintptr_t)a->base;
        if (u >= lo + kBlockHeader && u < lo + a->reserved) {
            a->Free(p);
            return 1;
        }
    }
    return 0;
}

void r17_arena_fail_duel(void* duel) {
    Arena* a = lookup_duel_arena(duel);
    if (a) {
        a->failed = true;
        a->poisoned = true;
    }
}

void r17_arena_note_over_aligned(void) {
    if (t_active) {
        t_active->over_aligned++;
        t_active->poisoned = true;
    }
}

int r17_host_aligned_add(void* p) {
    for (int i = 0; i < kMaxHostAligned; ++i) {
        if (g_host_aligned[i] == p) return 1;
        if (!g_host_aligned[i]) {
            g_host_aligned[i] = p;
            return 1;
        }
    }
    return 0;
}

int r17_host_aligned_take(void* p) {
    for (int i = 0; i < kMaxHostAligned; ++i) {
        if (g_host_aligned[i] == p) {
            g_host_aligned[i] = nullptr;
            return 1;
        }
    }
    return 0;
}

r17_lua_alloc_fn r17_lua_alloc_get(void) {
    return t_active ? &LuaAllocThunk : nullptr;
}

void* r17_lua_alloc_get_ud(void) {
    return (void*)t_active;
}

} // extern "C"
