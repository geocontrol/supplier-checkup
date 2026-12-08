"""tools/tls_check.py: parsing the handshake, and the check itself, all offline."""
import os
import ssl
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import tls_check  # noqa: E402

TOOL = Path(tls_check.__file__)


def ext(etype: int, data: bytes) -> bytes:
    return struct.pack("!HH", etype, len(data)) + data


def handshake(mtype: int, body: bytes) -> bytes:
    return bytes([mtype]) + len(body).to_bytes(3, "big") + body


def record(payload: bytes, rtype: int = 0x16) -> bytes:
    return struct.pack("!BHH", rtype, 0x0303, len(payload)) + payload


def server_hello(group: int, random: bytes = b"\x11" * 32, cipher: int = 0x1302) -> bytes:
    exts = ext(0x002B, b"\x03\x04") + ext(0x0033, struct.pack("!HH", group, 4) + b"abcd")
    body = b"\x03\x03" + random + b"\x00" + struct.pack("!H", cipher) + b"\x00" + struct.pack("!H", len(exts)) + exts
    return handshake(2, body)


def hello_retry(group: int) -> bytes:
    exts = ext(0x002B, b"\x03\x04") + ext(0x0033, struct.pack("!H", group))
    body = b"\x03\x03" + tls_check.HRR_RANDOM + b"\x00" + struct.pack("!H", 0x1302) + b"\x00" + struct.pack("!H", len(exts)) + exts
    return handshake(2, body)


def client_hello(groups: list[int], shares: list[int]) -> bytes:
    sg = struct.pack("!H", 2 * len(groups)) + b"".join(struct.pack("!H", g) for g in groups)
    ks_entries = b"".join(struct.pack("!HH", g, 2) + b"xy" for g in shares)
    exts = ext(0x000A, sg) + ext(0x0033, struct.pack("!H", len(ks_entries)) + ks_entries)
    body = (b"\x03\x03" + b"\x22" * 32 + b"\x00" + struct.pack("!H", 2) + b"\x13\x02" + b"\x01\x00"
            + struct.pack("!H", len(exts)) + exts)
    return handshake(1, body)


def test_server_hello_gives_the_chosen_group_and_version():
    [(t, body)] = tls_check.handshake_messages(record(server_hello(0x11EC)))
    sh = tls_check.parse_server_hello(body)
    assert t == 2 and sh == {"retry": False, "version": "TLS 1.3", "cipher": "0x1302", "group": "X25519MLKEM768"}


def test_client_hello_gives_offered_groups_and_key_shares():
    [(t, body)] = tls_check.handshake_messages(record(client_hello([0x11EC, 0x001D, 0x0017], [0x11EC, 0x001D])))
    assert t == 1
    assert tls_check.parse_client_hello(body) == {
        "offered": ["X25519MLKEM768", "X25519", "secp256r1"], "key_shares": ["X25519MLKEM768", "X25519"]}


def test_unknown_group_codes_are_shown_not_guessed():
    assert tls_check.group_name(0xABCD) == "0xABCD"


def test_messages_split_across_records_and_stop_at_encrypted_data():
    msg = server_hello(0x001D)
    stream = record(msg[:20]) + record(msg[20:]) + record(b"\x01", rtype=0x14) + record(b"secret", rtype=0x17)
    assert [t for t, _ in tls_check.handshake_messages(stream)] == [2]


class FakeSocket:
    """Plays back server bytes and records what the client sends. No network."""
    def __init__(self, replies):
        self.replies, self.sent = list(replies), b""
    def sendall(self, data):
        self.sent += data
    def recv(self, n):
        return self.replies.pop(0) if self.replies else b""
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        return False


def run_fake(replies, monkeypatch):
    for var in [v for v in os.environ if v.startswith("ANTHROPIC_")]:
        monkeypatch.delenv(var)
    fake = FakeSocket(replies)
    res = tls_check.check("api.example.test", context=ssl.create_default_context(),
                          connect=lambda host, port, timeout: fake)
    return res, fake


def test_check_reads_both_hellos_without_credentials_or_network(monkeypatch):
    res, fake = run_fake([record(server_hello(0x11EC))], monkeypatch)
    assert fake.sent.startswith(b"\x16\x03")          # a real ClientHello went out
    assert res.offered and res.key_shares             # parsed from what this Python's OpenSSL sent
    assert res.group == "X25519MLKEM768"              # parsed from the fake ServerHello
    assert res.completed is False and res.error       # a fake server can't finish a handshake
    report = tls_check.report(res)
    assert "FAILED" in report and "post-quantum hybrid" in report


def test_a_retry_request_is_skipped_for_the_real_server_hello(monkeypatch):
    res, _ = run_fake([record(hello_retry(0x001D) + server_hello(0x001D))], monkeypatch)
    assert res.retried is True and res.group == "X25519"


def test_failed_connection_is_reported_not_raised(monkeypatch):
    def refuse(host, port, timeout):
        raise OSError("connection refused")
    res = tls_check.check("api.example.test", context=ssl.create_default_context(), connect=refuse)
    assert res.completed is False and "could not connect" in res.error
    assert tls_check.main(["tls_check.py", "-h"]) == 2


def test_host_follows_the_sdk_base_url_and_nothing_else(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    assert tls_check.default_target() == ("api.anthropic.com", 443)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example.test:8443/v1")
    assert tls_check.default_target() == ("proxy.example.test", 8443)


def test_the_tool_never_reads_credentials_or_imports_the_sdk_client():
    source = TOOL.read_text()
    for forbidden in ("API_KEY", "AUTH_TOKEN", "import anthropic", "from anthropic", "Authorization"):
        assert forbidden not in source
    assert source.count("os.environ") == 1 and "ANTHROPIC_BASE_URL" in source
