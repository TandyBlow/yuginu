"""引擎 Debug.Message 有长度限制；按序校验十六进制帧，禁止截断误报。"""


def decode(logs):
    groups, output = {}, []
    for log in logs:
        text = log["message"]
        if not text.startswith("SM_FRAME "):
            continue
        serial, index, count, data = text[9:].split(":", 3)
        serial, index, count = int(serial), int(index), int(count)
        if serial not in groups:
            groups[serial] = (count, {})
        expected, parts = groups[serial]
        if expected != count or index in parts or not 1 <= index <= count:
            raise ValueError("invalid/duplicate engine observation frame")
        parts[index] = bytes.fromhex(data)
    for _, (count, parts) in sorted(groups.items()):
        if len(parts) != count:
            raise ValueError("incomplete engine observation frame")
        output.append(b"".join(parts[i] for i in range(1, count + 1)).decode("utf-8"))
    return output
