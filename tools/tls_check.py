"""Which TLS settings does Plan Check's own connection to Anthropic negotiate?

    uv run python tools/tls_check.py [host]

The host (port 443) defaults to the one the Anthropic SDK would use: ANTHROPIC_BASE_URL
(host and port) if set, otherwise api.anthropic.com.

It makes one TLS handshake with the same SSL context the SDK's HTTP client builds
(httpx2.create_ssl_context(), the default when no `verify` is given), then hangs up. It sends
no HTTP request and reads no API key or other credential.

Python 3.14 can't report the negotiated key-exchange group, so the handshake runs over
ssl.MemoryBIO and the script reads the groups from the handshake messages themselves:
the ClientHello (what we offer) and the ServerHello (what the server chose). In TLS 1.3 both
are sent before encryption starts. Where Python can report the group itself (3.15+),
the two answers are compared.

Exit codes: 0 handshake completed, 1 handshake failed, 2 bad arguments.
Standard library plus httpx2, which the SDK already installs. Result goes into docs/crypto.md.
"""
from __future__ import annotations

import os
import platform
import socket
import ssl
import struct
import sys
from dataclasses import dataclass, field
from urllib.parse import urlsplit

# TLS NamedGroup code points (IANA "TLS Supported Groups" registry).
GROUPS = {
    0x0017: "secp256r1", 0x0018: "secp384r1", 0x0019: "secp521r1",
    0x001D: "X25519", 0x001E: "X448",
    0x0100: "ffdhe2048", 0x0101: "ffdhe3072", 0x0102: "ffdhe4096", 0x0103: "ffdhe6144", 0x0104: "ffdhe8192",
    0x0200: "MLKEM512", 0x0201: "MLKEM768", 0x0202: "MLKEM1024",
    0x11EB: "SecP256r1MLKEM768", 0x11EC: "X25519MLKEM768", 0x11ED: "SecP384r1MLKEM1024",
    0x6399: "X25519Kyber768Draft00",
}
POST_QUANTUM = {"MLKEM512", "MLKEM768", "MLKEM1024", "SecP256r1MLKEM768", "X25519MLKEM768",
                "SecP384r1MLKEM1024"}
VERSIONS = {0x0304: "TLS 1.3", 0x0303: "TLS 1.2", 0x0302: "TLS 1.1", 0x0301: "TLS 1.0"}
EXT_SUPPORTED_GROUPS, EXT_SUPPORTED_VERSIONS, EXT_KEY_SHARE = 0x000A, 0x002B, 0x0033
# A HelloRetryRequest is a ServerHello with this fixed "random" (RFC 8446, 4.1.3).
HRR_RANDOM = bytes.fromhex("CF21AD74E59A6111BE1D8C021E65B891C2A211167ABB8C5E079E09E2C8A8339C")


def group_name(code: int) -> str:
    return GROUPS.get(code, f"0x{code:04X}")


def default_target() -> tuple[str, int]:
    """The host and port the SDK would talk to. Reads only ANTHROPIC_BASE_URL, never a credential."""
    url = urlsplit(os.environ.get("ANTHROPIC_BASE_URL") or "https://api.anthropic.com")
    return url.hostname or "api.anthropic.com", url.port or 443


def handshake_messages(stream: bytes) -> list[tuple[int, bytes]]:
    """(type, body) for each handshake message in the plaintext records of `stream`.
    Stops at the first record that isn't a handshake or ChangeCipherSpec: after that it's encrypted."""
    payload, i = b"", 0
    while i + 5 <= len(stream):
        rtype, _ver, length = struct.unpack("!BHH", stream[i:i + 5])
        body = stream[i + 5:i + 5 + length]
        if len(body) < length:
            break  # record not complete yet
        i += 5 + length
        if rtype == 0x16:
            payload += body
        elif rtype != 0x14:
            break
    out, j = [], 0
    while j + 4 <= len(payload):
        mtype = payload[j]
        mlen = int.from_bytes(payload[j + 1:j + 4], "big")
        if j + 4 + mlen > len(payload):
            break
        out.append((mtype, payload[j + 4:j + 4 + mlen]))
        j += 4 + mlen
    return out


def _extensions(data: bytes) -> dict[int, bytes]:
    exts, k = {}, 0
    while k + 4 <= len(data):
        etype, elen = struct.unpack("!HH", data[k:k + 4])
        exts[etype] = data[k + 4:k + 4 + elen]
        k += 4 + elen
    return exts


def parse_client_hello(body: bytes) -> dict:
    """Offered groups, and the groups the client sent a key share for."""
    k = 2 + 32                                   # legacy_version, random
    k += 1 + body[k]                             # session id
    k += 2 + int.from_bytes(body[k:k + 2], "big")  # cipher suites
    k += 1 + body[k]                             # compression methods
    exts = _extensions(body[k + 2:k + 2 + int.from_bytes(body[k:k + 2], "big")])
    offered = []
    if sg := exts.get(EXT_SUPPORTED_GROUPS):
        offered = [group_name(c) for (c,) in struct.iter_unpack("!H", sg[2:2 + int.from_bytes(sg[:2], "big")])]
    shares, ks = [], exts.get(EXT_KEY_SHARE, b"")
    m = 2
    while m + 4 <= len(ks):
        code, klen = struct.unpack("!HH", ks[m:m + 4])
        shares.append(group_name(code))
        m += 4 + klen
    return {"offered": offered, "key_shares": shares}


def parse_server_hello(body: bytes) -> dict:
    """Version, cipher and chosen group from a ServerHello (or HelloRetryRequest)."""
    random = body[2:34]
    k = 34
    k += 1 + body[k]                             # session id echo
    cipher = int.from_bytes(body[k:k + 2], "big")
    k += 2 + 1                                   # cipher suite, compression
    exts = _extensions(body[k + 2:k + 2 + int.from_bytes(body[k:k + 2], "big")])
    version = int.from_bytes(body[:2], "big")
    if sv := exts.get(EXT_SUPPORTED_VERSIONS):
        version = int.from_bytes(sv[:2], "big")
    ks = exts.get(EXT_KEY_SHARE)
    return {"retry": random == HRR_RANDOM, "version": VERSIONS.get(version, f"0x{version:04X}"),
            "cipher": f"0x{cipher:04X}", "group": group_name(int.from_bytes(ks[:2], "big")) if ks else None}


@dataclass
class Result:
    host: str
    completed: bool = False
    error: str | None = None
    version: str | None = None
    cipher: str | None = None
    group: str | None = None                     # read from the ServerHello
    group_from_python: str | None = None         # from SSLObject.group(), where Python has it
    retried: bool = False                        # the server asked for another key share first
    offered: list[str] = field(default_factory=list)
    key_shares: list[str] = field(default_factory=list)


def connect(host: str, port: int, timeout: float):
    return socket.create_connection((host, port), timeout=timeout)


def check(host: str, port: int = 443, context: ssl.SSLContext | None = None,
          connect=connect, timeout: float = 15.0) -> Result:
    """One handshake over MemoryBIO, recording both directions. Sends no application data."""
    if context is None:
        import httpx2  # the SDK's HTTP client: same context it builds when `verify` isn't given
        context = httpx2.create_ssl_context()
    res, sent, received = Result(host), b"", b""
    incoming, outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
    tls = context.wrap_bio(incoming, outgoing, server_hostname=host)
    try:
        sock = connect(host, port, timeout)
    except OSError as e:
        res.error = f"could not connect: {e}"
        return res
    with sock:
        try:
            while True:
                try:
                    tls.do_handshake()
                    res.completed = True
                except ssl.SSLWantReadError:
                    pass
                if out := outgoing.read():
                    sent += out
                    sock.sendall(out)
                if res.completed:
                    break
                data = sock.recv(65536)
                if not data:
                    raise ConnectionError("the server closed the connection during the handshake")
                received += data
                incoming.write(data)
        except (ssl.SSLError, OSError, ConnectionError) as e:
            res.error = str(e) or type(e).__name__
        if res.completed:
            res.version, res.cipher = tls.version(), (tls.cipher() or (None,))[0]
            if hasattr(tls, "group"):            # Python 3.15+
                res.group_from_python = tls.group()
            try:
                tls.unwrap()
            except (ssl.SSLError, OSError):
                pass

    hellos = [b for t, b in handshake_messages(sent) if t == 1]
    if hellos:
        ch = parse_client_hello(hellos[0])
        res.offered, res.key_shares = ch["offered"], ch["key_shares"]
    for t, b in handshake_messages(received):
        if t != 2:
            continue
        sh = parse_server_hello(b)
        res.retried = res.retried or sh["retry"]
        if not sh["retry"]:
            res.group = sh["group"]
            res.version = res.version or sh["version"]
            break
    return res


def report(res: Result) -> str:
    lines = [f"Host: {res.host}",
             f"Python {platform.python_version()}, {ssl.OPENSSL_VERSION}",
             "SSL context: httpx2.create_ssl_context(), as the Anthropic SDK builds it",
             f"Handshake: {'completed' if res.completed else 'FAILED: ' + (res.error or 'unknown error')}"]
    if res.version:
        lines.append(f"Protocol: {res.version}")
    if res.cipher:
        lines.append(f"Cipher: {res.cipher}")
    if res.offered:
        lines.append(f"Groups offered: {', '.join(res.offered)}")
        lines.append(f"Key shares sent: {', '.join(res.key_shares) or 'none'}")
    if res.group:
        pq = "post-quantum hybrid" if res.group in POST_QUANTUM else "classical"
        lines.append(f"Key exchange group: {res.group} ({pq}){' after a retry request' if res.retried else ''}")
    else:
        lines.append("Key exchange group: not seen in the handshake (not TLS 1.3, or the handshake stopped early)")
    if res.group_from_python is not None:
        same = "matches" if res.group_from_python == res.group else "DIFFERS from the handshake"
        lines.append(f"Group as Python reports it: {res.group_from_python} ({same})")
    else:
        lines.append("Group as Python reports it: not reported by this Python (needs 3.15+)")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) > 2 or (len(argv) == 2 and argv[1].startswith("-")):
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    host, port = (argv[1], 443) if len(argv) == 2 else default_target()
    res = check(host, port)
    print(report(res))
    return 0 if res.completed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
