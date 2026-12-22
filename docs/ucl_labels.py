"""Optional stdlib reference client. Run off the emulator's input/render thread."""
import json
import socket


def devices(timeout=0.45):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.connect(("127.0.0.1",26773))
        sock.send(b"UCL-LABELS/1")
        reply = json.loads(sock.recv(65535))
        if reply.get("version") != 1 or "devices" not in reply:
            raise ValueError("Unsupported UCL label response")
        return reply["devices"]


def physical_names(rows, slot, action):
    """Only for an already resolved UCL digital action, never a raw axis index."""
    matches = [row for row in rows if slot is not None and row["slot"] == slot]
    if len(matches) != 1:
        return []
    row = matches[0]
    return [row["labels"][key] for key in row["sources"].get(action, [])]


if __name__ == "__main__":
    print(json.dumps(devices(), indent=2))
