# Where Firm Footing uses cryptography

**Checked 8 Dec 2026 against `main` (after PR #6).** This is the service's cryptography inventory, kept the way `docs/retention.md` is: one row per place cryptography is used, now or planned. It's here because an earlier move to post-quantum cryptography (PQC) now looks likely, and nobody can move what they haven't found.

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
| 2 | **Firm Footing to Anthropic's Claude API** (Plan Check) | The charity's documents and profile going out, the report coming back | TLS, negotiated by Python's `ssl` module (OpenSSL 3.5.9 on the dev machine, Python 3.14), through the SDK's HTTP client (`httpx2`/`httpcore2`), trusting the operating system's certificate store (`truststore`) | Shared: our OpenSSL version picks what we offer; Anthropic's servers pick what's used | **Years.** Strategy, minutes and policies; possibly safeguarding or health details despite the request to remove names | Our side: keep Python and OpenSSL current. Their side: **?** | ✓ |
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

## To check

These come from general knowledge, not yet from the primary source:
- whether the OpenSSL 3.5 line offers hybrid post-quantum key exchange in TLS by default, and whether Python's `ssl` module exposes it
- whether Anthropic's API endpoints accept it

Settle both before claiming anything about row 2's post-quantum status.

Background and the reasons for this file: the design note *Knowing where the cryptography is* (v0.1, 8 Dec 2026) in the service baseline.
