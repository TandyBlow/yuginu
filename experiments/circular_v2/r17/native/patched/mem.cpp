#include <cstdlib>
#include <new>
#include "r17_arena.h"

void* operator new(size_t size) {
	if (r17_arena_has_active()) {
		if (void* p = r17_arena_alloc_active(size)) return p;
		throw std::bad_alloc();
	}
	void* p = std::malloc(size ? size : 1);
	if (!p) throw std::bad_alloc();
	return p;
}

void* operator new[](size_t size) {
	return operator new(size);
}

void* operator new(size_t size, const std::nothrow_t&) noexcept {
	try { return operator new(size); } catch (...) { return nullptr; }
}

void* operator new[](size_t size, const std::nothrow_t&) noexcept {
	try { return operator new(size); } catch (...) { return nullptr; }
}

void operator delete(void* p) noexcept {
	if (!p) return;
	if (r17_host_aligned_take(p)) { _aligned_free(p); return; }
	if (r17_arena_free_any(p)) return;
	std::free(p);
}

void operator delete[](void* p) noexcept {
	operator delete(p);
}

void operator delete(void* p, size_t) noexcept {
	operator delete(p);
}

void operator delete[](void* p, size_t) noexcept {
	operator delete(p);
}

void operator delete(void* p, const std::nothrow_t&) noexcept {
	operator delete(p);
}

void operator delete[](void* p, const std::nothrow_t&) noexcept {
	operator delete(p);
}
