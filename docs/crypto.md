# Where Firm Footing uses cryptography

**Checked 8 Dec 2026 against `main` (after PR #12).** This is the service's cryptography inventory, kept the way `docs/retention.md` is: one row per place cryptography is used, now or planned. It's here because an earlier move to post-quantum cryptography (PQC) now looks likely, and nobody can move what they haven't found.

**Status:** ✓ in the demo today · ◌ planned (designed, not built) · **?** a question for a supplier.

## The short version

- **The application code uses no cryptography of its own.** It doesn't import `hashlib`, `hmac`, `secrets`, `ssl` or any crypto library, and sets no cookies. A search of `checkup/` turns up `uuid4()` only.
- **The one place it matters today is the Plan Check call to Anthropic.** A charity's strategy, minutes and policies cross the internet under TLS. Those documents can need to stay private for years, so they're exactly what "harvest now, decrypt later" is about.
- **Nothing is encrypted at rest by the application.** The database and the evidence files rely on the disk they sit on.
- **Most of the cryptography to come arrives with accounts** (rows 8 to 12): invite tokens, passwords or passkeys, sessions, device cookies. Every one of them is designed but not built, so it can be built agile from the start.

## Today

| # | Where | What it protects | Algorithms | Who controls it | Must stay secret for | Can we change it? | Status |
|---|---|---|---|---|---|---|---|
| 1 | **Browser to Firm Footing** | Everything a charity or supplier sees and sends | None today: the demo serves plain HTTP on `localhost` | Us, and the host once deployed | As long as the data in rows 2–5 | Yes. TLS will be terminated by whoever hosts it | ✓ none (local demo only) · ◌ TLS and HSTS when hosted |
| 2 | **Firm Footing to Anthropic's Claude API** (Plan Check) | The charity's documents and profile going out, the report coming back | TLS, negotiated by Python's `ssl` module (OpenSSL 3.5.9 on the dev machine, Python 3.14), through the SDK's HTTP client (`httpx2`/`httpcore2`), trusting the operating system's certificate store (`truststore`) | Shared: our OpenSSL version picks what we offer; Anthropic's servers pick what's used. **Observed 8 Dec 2026 on Plan Check's own connection** (the SDK's SSL context, `tools/tls_check.py`, Python 3.14.10, OpenSSL 3.5.9): TLS 1.3, `TLS_AES_256_GCM_SHA384`, key exchange **`X25519MLKEM768`** (hybrid post-quantum). Server signature `ecdsa_secp256r1_sha256` (classical), seen with `openssl s_client -brief` | **Years.** Strategy, minutes and policies; possibly safeguarding or health details despite the request to remove names | Our side: keep Python and OpenSSL current. Their side: **?** | ✓ |
| 3 | **Anthropic credentials** | Access to the paid API in our name | An API key or an `ant auth login` profile, sent as a bearer credential inside row 2's TLS | Us (kept outside the repo), Anthropic (issues them) | Until rotated | Yes: rotate or revoke at any time | ✓ never in the repo or logs |
| 4 | **The database** (`data/checkup.db`, SQLite) | Reports, profiles, answers, evidence records, the audit log | None from the application. Whatever the host disk provides | Us, and the host | Reports: 12 months. Others: see `docs/retention.md` | Yes (host disk encryption, or an encrypted store later) | ✓ none · ◌ decide when hosted |
| 5 | **Evidence files** (`data/uploads/`) | Certificates and test reports suppliers upload | None from the application. Names are `uuid4()` (random, from the OS), and files are fetched by evidence id, not by stored name | Us, and the host | As long as the evidence row | Yes, as row 4 | ✓ none · ◌ as row 4 |
| 6 | **Dependencies** (`uv.lock`) | That the packages installed are the ones locked | SHA-256 hashes for every file (245 in the lock), checked by `uv` on install | Us (the lock), PyPI (TLS to the index) | n/a: integrity, not secrecy | Yes: relock | ✓ |
| 7 | **The code** (GitHub) | That the code is ours and unchanged | HTTPS to GitHub. Commits aren't signed | GitHub; us for signing | n/a: public repo | Yes: commit signing could be turned on | ✓ HTTPS · not signed |

## Planned (from `docs/flows.md` and the service rules)

| # | Where | Design | Algorithms to use | Status |
|---|---|---|---|---|
| 8 | **Supplier invite links** | Single use, expire after 14 days. Store only a hash of the token, never the token | A 256-bit random token from the OS (`secrets`). Store its SHA-256. Compare in constant time | ◌ |
| 9 | **Passwords or passkeys, plus a 2-step check** | Required for supplier accounts | Passwords: a memory-hard hash from a maintained library (Argon2id), parameters in one place. Passkeys: WebAuthn, where the device and platform choose the signature algorithm, so PQC there depends on them | ◌ |
| 10 | **Sessions** (rule 2.3) | Server-side, revocable, idle and absolute timeouts | A random session id in a `Secure; HttpOnly; SameSite` cookie. No signed client-side session data | ◌ |
| 11 | **Device registry and login alerts** (rule 2.2) | Long-lived device cookie, hashed device fingerprint, "This wasn't me" link | Random device id. Keyed hash (HMAC-SHA-256) of the fingerprint, with the key in configuration. Alert links are single-use tokens like row 8 | ◌ |
| 12 | **Email** (alerts, invites) | Sent through a notification service, never from a request handler | TLS to the email provider. Domain authentication (SPF, DKIM, DMARC) for the sending domain | ◌ **?** provider not chosen |
| 13 | **Backups** | Not designed yet (rule 1.5 is still a gap) | Must be encrypted, with the key held apart from the backup | ◌ not designed |

## Questions for our suppliers

Firm Footing asks charities to put these questions to their suppliers, so it should ask its own first:

| Supplier | What we ask |
|---|---|
| **Anthropic** (row 2) | Does the API offer post-quantum (hybrid) key exchange for TLS, and from when? How long are API inputs kept? That second question is already open in the DPIA, supplier-checkup #7 |
| **Host** (rows 1, 4, 5, 13), not chosen | TLS configuration and PQC plans; disk encryption at rest; how backups are encrypted |
| **Email provider** (row 12), not chosen | TLS between mail servers; PQC plans |
| **GitHub** (row 7) | Lower stakes: the repo is public. Nothing to ask now |

## Keeping it agile

- **No algorithm names in application logic.** When rows 8 to 11 are built, all hashing, token and cookie code goes in one module, with the algorithm choices as named settings. Changing an algorithm should mean one edit plus tests.
- **Prefer library defaults that track current advice**, and keep Python, OpenSSL and the dependencies current. Row 2's post-quantum readiness on our side is mostly a version number.
- **Re-check this file** when a dependency that handles cryptography changes, when the service is first hosted, and when accounts are built. Update the "Checked" date at the top.

## How row 2 was checked, and what's left

On 8 Dec 2026, from the dev machine (OpenSSL 3.5.9):

    openssl s_client -brief -connect api.anthropic.com:443 -servername api.anthropic.com </dev/null

The command reported `Negotiated TLS1.3 group: X25519MLKEM768`. So Anthropic's endpoint accepts hybrid post-quantum key exchange, and OpenSSL 3.5.9 offers it by default. That is the protection that matters against "harvest now, decrypt later" for documents in transit. For comparison, the same check against github.com negotiated classical `X25519`.

**Plan Check's own connection, checked the same day** (issue #13):

    uv run python tools/tls_check.py

- **The method.** The script builds the SSL context exactly as the SDK's HTTP client does (`httpx2.create_ssl_context()`, the default when no `verify` is given; on Linux a plain `ssl.SSLContext` with the system certificates and no changes to the groups). It makes one handshake and hangs up. It sends no HTTP request and reads no credential.
- **Reading the group.** Python 3.14 can't report the negotiated group, so the script reads it from the handshake messages themselves: TLS 1.3 sends the ClientHello and ServerHello before encryption starts.
- **What we offer:** the hybrid groups come first, `X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024`, then the classical ones. Key shares are sent for `X25519MLKEM768` and `X25519`.
- **What Anthropic chose:** `X25519MLKEM768`, first time, with no retry. So the documents Plan Check sends are protected in transit by hybrid post-quantum key exchange, as of this date, this machine and these versions.
- **For comparison,** the same script against github.com gets classical `X25519`, so the reading isn't just reporting what we offer.

**Still to check:**
- On Python 3.15 or later the script also prints the group as Python reports it, and flags any difference. Note the result when the project moves to it.
- The server's signature is still classical (ECDSA P-256). That's the same for nearly every site today, and it's a question for Anthropic's PQC roadmap, not something we can change.
- Repeat `tools/tls_check.py` whenever Python, OpenSSL or the SDK is upgraded, and when the service is first hosted, since the host's OpenSSL decides what we offer. A result is evidence for that day and that machine only.

Background and the reasons for this file: the design note *Knowing where the cryptography is* (v0.1, 8 Dec 2026) in the service baseline.
