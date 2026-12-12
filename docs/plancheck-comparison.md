# Plan Check comparison: with and without the organisation profile

## Run 1 · 12 Dec 2026 (#8)

**Question.** Does sending the charity's organisation profile with its documents make Plan Check's report better?

**Answer, on this test set: no clear difference in gaps found.** Both versions are close to the ceiling, so the three sample documents are too easy to tell them apart. The profile version's findings were tidier, and neither version made a false claim. The decision is in `docs/decisions.md` (12 Dec 2026).

### What was run

| | |
|---|---|
| Command | `uv run python tools/compare_plancheck.py --live --runs 5` |
| Code | commit `5722949` (main, after #28) |
| Model | `claude-opus-5-5`, effort `medium`, `max_tokens` 16000, structured output (`checkup/plancheck.py`) |
| SDK | `anthropic` 2.17.0 |
| Prompt | `SYSTEM_PROMPT` in `checkup/plancheck.py` at that commit |
| Documents | the three fictional Riverside samples in `samples/riverside/` |
| Versions | **documents only:** a one-line block saying no profile was given (the API rejects empty text). **Documents + profile:** Riverside's seeded profile, as Plan Check sends it today |
| Answer key | `samples/riverside/expected-findings.json`, version 1: 9 planted gaps, 5 claims the documents contradict |
| Started | 2026-12-12 18:02 UTC, 10 calls one after another |
| Budget | $5 cap, agreed on #8 |

### Results, as the runner scored them

| Version | Gaps found (of 9) | Findings matching nothing | False claims | Question keys that fit | Resources that fit | Tokens in | Tokens out | Seconds | Failed runs |
|---|---|---|---|---|---|---|---|---|---|
| Documents only | 7.4 | 0.6 | 0 | 0.86 | 1.0 | 8,147 | 5,932 | 53 | 0 / 5 |
| Documents + profile | 6.8 | 0 | 0 | 0.85 | 1.0 | 8,440 | 5,322 | 50 | 0 / 5 |

Tokens out include the model's thinking, which is billed as output.

**Run by run**

| Run | Documents only: found | Missed | Documents + profile: found | Missed |
|---|---|---|---|---|
| 1 | 7 | new supplier unchecked, records kept forever | 8 | no IT lead |
| 2 | 7 * | no IT lead *, records kept forever | 8 | records kept forever |
| 3 | 8 | records kept forever | 8 | no IT lead |
| 4 | 8 | no incident plan | **2** | seven gaps (see below) |
| 5 | 7 * | no IT lead *, records kept forever | 8 | records kept forever |

\* The report had a finding titled "Nobody is in charge of IT and data protection", which the answer key didn't match (see below).

### Reading the numbers

- **One profile run went wrong.** Run 4 returned a valid report with 2 gaps, no supplier questions and no resources, in 3,010 output tokens, about half the usual. The runner keeps only scores, so the cause can't be checked. #29 makes the runner save each report.
- **The answer key under-credited documents-only.** In runs 2 and 5 the no-IT-lead gap was found but worded "nobody is in charge", which the key's match sets don't accept ("nobody" with "lead" or "responsib…"). #30 fixes the key.
- **Like for like:** documents-only finds about **7.8** gaps (counting those two), documents + profile **8.0** (leaving out run 4). That is no real difference on a ceiling this close.
- **Tidier findings with the profile:** no findings that matched nothing, against 0.6 a run without it.
- **No false claims** in any run, by either version.
- **Both usually missed** that the 2017 policy keeps records forever (7 of 10 runs).
- **Cost of the profile:** about 300 more input tokens a call, roughly a tenth of a cent.

### Cost

10 calls: 82,935 input tokens and 56,268 output tokens. At $4 and $20 per million: $0.33 + $1.13 = **about $1.46**, against the $5 cap.

### Next

The test set needs to be harder before another paid run is worth it (#31): gaps that only matter given the charity's situation, seriousness that should change with size, and a profile that contradicts the documents. With reports saved (#29) and the key fixed (#30), run 2 would be a separate decision with its own budget.
