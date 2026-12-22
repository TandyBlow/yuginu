"""Node schedulers: BFS, fair root-branch round-robin, and novelty priority."""
from collections import deque
import heapq


class QueueScheduler:
    def __init__(self, algorithm):
        self.algorithm = algorithm
        self.queue = deque()
        self.branch_queues = {}
        self.branch_order = []
        self.next_branch = 0
        self.heap = []
        self.counter = 0
        root = {"prefix": [], "depth": 0, "ancestors": frozenset(),
                "branch": 0, "novelty": 1}
        self.push(root)

    def push(self, node):
        if self.algorithm == "novelty":
            self.counter += 1
            heapq.heappush(self.heap, (-node.get("novelty", 0),
                                       node["depth"], self.counter, node))
        elif self.algorithm == "fair":
            b = node.get("branch", 0)
            if b not in self.branch_queues:
                self.branch_queues[b] = deque()
                self.branch_order.append(b)
            self.branch_queues[b].appendleft(node)
        else:
            self.queue.append(node)

    def pop(self):
        if self.algorithm == "novelty":
            return heapq.heappop(self.heap)[3] if self.heap else None
        if self.algorithm == "bfs":
            return self.queue.popleft() if self.queue else None
        if self.queue:
            return self.queue.popleft()
        for _ in range(len(self.branch_order)):
            b = self.branch_order[self.next_branch % len(self.branch_order)]
            self.next_branch += 1
            if self.branch_queues[b]:
                return self.branch_queues[b].popleft()
        return None
