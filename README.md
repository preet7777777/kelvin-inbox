# Kelvin | Support inbox review

**[Open the live demo](https://kelvin-inbox.vercel.app/)**

The public demo uses short summaries of the synthetic emails and includes all 24 routing decisions. Reviews stay in your tab until exported. No emails are sent.

[Client note](CLIENT.md) · [Screen recording](demo.mp4) · [All 24 decisions](results.json)

Run from the repository root with Python 3.10+ and the standard library.

```sh
python3 triage.py
```

Open **review.html** locally. Both outputs are checked in, so you can also open it directly after downloading the repo. No model, API key, network, server or mail permissions. Built with Codex.

## Try a review

1. Start with m11, the microwave hazard. The urgent label is a prompt for the reviewer. No alert has been dispatched.
2. Choose **Draft**, open m05 and compare the proposed date and slot with the ticket. Edit the draft or owner, add a note and save. **Export reviews** downloads saved decisions as JSON keyed by message ID within each record. Changes stay in memory until reload. Editing a saved decision requires saving it again.
3. Choose **All** and search for 40112. Follow the related links to read all three contacts. Verify the sender and thread in the helpdesk before coordinating a response.

## What the run found

| Queue | Count | Message IDs |
|---|---:|---|
| Urgent | 1 | m11 |
| Priority | 9 | m01, m03, m07, m08, m12, m13, m15, m20, m22 |
| Review | 5 | m02, m14, m18, m21, m23 |
| Draft for review | 7 | m04, m05, m09, m10, m17, m19, m24 |
| Redirect | 2 | m06, m16 |

The [invented source](https://hiring.id8devhub.com/datasets/client-inbox.json) is bundled with the example phone and Aadhaar numbers removed. To replay the untouched download use `python3 triage.py /path/to/client-inbox.json`. Both commands overwrite review.html and results.json. Use only synthetic data here. The simple number mask is incomplete and outputs include message text.

## Decision path

- Use the timestamps in the file (Friday 11 December IST), despite the brief saying Thursday. Replay at message time. The checked-in drafts are historical examples.
- Scan subject and body. Normalize SR references including “sr 40133”. Require one distinct five-digit reference and a unique ticket row. Never expand m14’s short ID or infer that m21’s absent record was cancelled.
- Apply ordered exception rules before drafting. Closed tickets can still be serious complaints (m03, m20). Refund orders have no ledger here. There are no attachment files to inspect.
- Link matching references across the full batch. Hold both m12 and m22 even though the appointment looks routine. This uses later messages and cannot work unchanged on a live stream. A ticket number alone proves neither ownership nor conversation identity.
- Draft only recognized status requests with a same-day snapshot no later than receipt. Future slots, unassigned visits and parts delays have separate templates. Show the source time. Same-day dispatch needs a live check. Every result has auto_send set to false.

Run `python3 -m unittest -v` for coverage, exception precedence, masking, repeat contacts, stale snapshots and ambiguous IDs. These are regression checks against a small sample, not an accuracy estimate. Keyword rules can miss indirect hazards, quoted text or mixed intents. A final human check is essential.

## At 1,800 emails a week

Assuming five eight-hour days, that is 45 emails/hour on average. I’d start with a mailbox webhook, durable queue and one worker. Deduplicate on provider message ID, check thread history, verify ownership and refresh the individual ticket. Retry transient failures with backoff and surface failures to the team. Page the safety lead separately, restrict sensitive records, and record reviewer, time, original recommendation and correction in an access-controlled audit log.

Planning allowance for a small pilot using the existing helpdesk and database is **$10–30/month** for hosting and logs, **$0** model spend. This is a budget assumption excluding integration work, licenses and staff. At 30 seconds per initial check, 1,800 messages take 15 team hours/week before case resolution. Measure actual review time and peak backlog before promising savings.

**First change:** replace batch grouping with verified thread history and invalidate pending drafts when a follow-up arrives. Compare against a second week labeled by agents, including missed hazards and wrong-ticket matches. Only trial a narrow send policy after stakeholder review, with a send ledger and immediate off switch.
