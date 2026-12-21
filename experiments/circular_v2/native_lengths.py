"""Local ocgcore message payload lengths."""
import struct


class UnsupportedMessage(ValueError):
    def __init__(self, msg_id, raw):
        super().__init__(f"unsupported message {msg_id} raw={raw.hex()}")
        self.msg_id, self.raw = msg_id, raw


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def length(t, b, o):
    if t in (1, 37, 61, 63, 65, 74, 112, 113, 114):
        return 0
    if t == 2:
        return 6
    if t == 5:
        return 2
    if t == 10:
        p = o + 1
        p += 1 + 11 * b[p]
        return p + 1 + 8 * b[p] + 2 - o
    if t == 11:
        p = o + 1
        for _ in range(5):
            p += 1 + 7 * b[p]
        p += 1 + 11 * b[p] + 3
        return p - o
    if t == 12:
        return 13
    if t == 13:
        return 5
    if t == 14:
        return 2 + 4 * b[o + 1]
    if t in (15, 20):
        return 5 + 8 * b[o + 4]
    if t == 16:
        return 11 + 14 * b[o + 1]
    if t in (18, 19, 24):
        return 6
    if t == 22:
        return 6 + 9 * b[o + 5]
    if t == 23:
        p = o + 8
        p += 1 + 11 * b[p]
        p += 1 + 11 * b[p]
        return p - o
    if t == 25:
        return 2 + 7 * b[o + 1]
    if t == 26:
        p = o + 6 + 8 * b[o + 5]
        return p + 1 + 8 * b[p] - o
    if t in (30, 42):
        return 2 + 7 * b[o + 1]
    if t == 31:
        return 3 + 7 * b[o + 2]
    if t == 32:
        return 1
    if t in (33, 39):
        return 2 + 4 * b[o + 1]
    if t == 35:
        return 1
    if t == 36:
        return 2 + 8 * b[o + 1]
    if t == 38:
        return 6
    if t == 40:
        return 1
    if t == 41:
        return 2
    if t == 50:
        return 16
    if t == 53:
        return 9
    if t == 54:
        return 8
    if t == 55:
        return 16
    if t == 56:
        return 4
    if t in (60, 62, 64):
        return 8
    if t == 70:
        return 16
    if t in (71, 72, 73, 75, 76):
        return 1
    if t == 81:
        return 2 + 4 * b[o + 1]
    if t == 83:
        return 1 + 4 * b[o]
    if t == 90:
        return 2 + 4 * b[o + 1]
    if t in (91, 92, 94, 100):
        return 5
    if t in (93, 96, 97):
        return 8
    if t in (101, 102):
        return 7
    if t == 110:
        return 8
    if t == 111:
        return 26
    if t == 120:
        return 8
    if t in (130, 131):
        return 2 + b[o + 1]
    if t in (132, 133):
        return 1
    if t in (140, 141):
        return 6
    if t in (142, 143, 144):
        return 2 + 4 * b[o + 1]
    if t == 160:
        return 9
    if t == 162:
        p = o + 1
        for _ in range(2):
            p += 4
            for _ in range(7):
                p += 1
                if b[p - 1]:
                    p += 2
            for _ in range(8):
                p += 1
                if b[p - 1]:
                    p += 1
            p += 6
        p += 1 + 15 * b[p]
        return p - o
    if t in (163, 164):
        return 3 + u16(b, o + 1)
    if t == 165:
        return 6
    if t == 170:
        return 4
    raise UnsupportedMessage(t, b[o:])
