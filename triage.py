"""Offline, single-day inbox replay. No mail transport or external services."""
import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
REF = re.compile(r"\bsr[ -]*(\d+)\b", re.I)
PRIVATE = re.compile(r"(?<!\d)\+?\d(?:[ -]?\d){9,}(?!\d)")
# Priority order matters. A reference never overrides an exceptional intent.
RULES = [
    (r"burn|smoke|spark|shock|fire|safe to use", "Urgent", "Product safety",
     "Possible appliance hazard. Alert the duty lead now and use the approved safety procedure. Do not give usage advice."),
    (r"aadhaar|aadhar|passport|identity document", "Priority", "Privacy",
     "Identity document mentioned. Restrict access to the original and ask the privacy lead to review collection and retention."),
    (r"cash|rude|behavio[u]?r|bribe", "Priority", "Conduct",
     "Possible misconduct. Escalate privately to a supervisor for investigation, even if the job is closed."),
    (r"consumer forum|leaking|third visit|complaint", "Priority", "Service recovery",
     "Check repair history and arrange a supervisor callback. Review whether to reopen the case."),
    (r"cancel|reschedule", "Priority", "Booking changes",
     "Verify the requester and check dispatch before changing the booking. No change has been made."),
    (r"refund|money back", "Review", "Returns",
     "Look up the order and payment ledger. The service export cannot establish refund timing."),
    (r"payment reminder|arrange payment", "Redirect", "Accounts payable",
     "Route supplier correspondence to accounts for invoice verification."),
    (r"partnership|show you how", "Redirect", "Commercial",
     "Sales outreach. Move out of customer support without a service response."),
    (r"installation|new booking", "Review", "New bookings",
     "Check installation eligibility and the approved booking channel for this purchase."),
    (r"disappointed|nobody|still waiting|no.show", "Priority", "Dispatch",
     "Check the live technician assignment and contact history before giving an ETA."),
]


def local(value):
    stamp = datetime.fromisoformat(value)
    if not stamp.tzinfo:
        raise ValueError("Expected a timestamp with a UTC offset")
    return stamp.astimezone(IST)


def decide(text, ref, ticket, received, snapshot, count):
    for pattern, queue, owner, action in RULES:
        if re.search(pattern, text, re.I):
            return queue, owner, action, None
    if PRIVATE.search(text):
        return "Priority", "Privacy", "Review possible personal data in the original securely.", None
    if not ref:
        return "Review", "Support", "Missing or ambiguous reference. Verify the request manually.", None
    if len(ref) != 8:
        return "Review", "Support", "Ask for the full reference. Never guess a missing digit.", None
    if not ticket:
        return "Review", "Support", "No unique export match. Verify the reference in the live system.", None
    if count > 1:
        return "Priority", "Dispatch", "Repeated contact. Check prior replies and coordinate one update after verifying the thread.", None
    if not re.search(r"status|update|when|scheduled|confirmed|kab|service date|confirm the date", text, re.I):
        return "Review", "Support", "Unclear intent. Read the original before responding.", None
    if snapshot > received or snapshot.date() != received.date():
        return "Review", "Dispatch", "Snapshot outside this replay day. Refresh the record.", None

    hindi = bool(re.search(r"\bkab\b", text, re.I))
    stamp = snapshot.strftime("%d %b %Y, %H:%M IST")
    prefix = f"{stamp} ke record mein {ref}" if hindi else f"Our {stamp} record for {ref}"
    status = ticket["status"]
    if status == "scheduled":
        try:
            day = datetime.strptime(ticket["visit_date"], "%Y-%m-%d").date()
            start, end = ticket["slot"].split("-")
            if day <= received.date() or datetime.strptime(start, "%H:%M") >= datetime.strptime(end, "%H:%M"):
                raise ValueError
        except (ValueError, TypeError, AttributeError, KeyError):
            return "Review", "Dispatch", "Check live dispatch. Visit is today, past or incomplete.", None
        window = f"{day:%d %b %Y}, {start}–{end} IST"
        line = f"ki visit {window} ke liye scheduled thi." if hindi else f"shows a visit scheduled for {window}."
    elif status == "unassigned" and not (ticket.get("visit_date") or ticket.get("slot")):
        line = ("ke liye technician assign nahi hua tha. Visit ka time abhi confirm nahi hai."
                if hindi else "shows no technician assigned and no confirmed visit time.")
    elif status == "awaiting_part" and not (ticket.get("visit_date") or ticket.get("slot")) and not hindi:
        line = "shows we were waiting for a part. No visit date was listed."
    else:
        return "Review", "Support", "Check ticket state and history manually.", None
    return "Draft", "Service desk", "Verify the sender and refresh the ticket before using this draft.", f"{prefix} {line}"


def process(data):
    export = data["open_tickets_export"]
    snapshot = local(export["exported_at"])
    index = defaultdict(list)
    for ticket in export["tickets"]:
        index[ticket["ticket"]].append(ticket)
    messages = sorted(data["inbox"], key=lambda m: local(m["received"]))
    if len({m["id"] for m in messages}) != len(messages):
        raise ValueError("Duplicate message ID")
    groups = defaultdict(list)
    parsed = []
    for m in messages:
        text = m["subject"] + "\n" + m["body"]
        refs = set(REF.findall(text))
        ref = "SR-" + refs.pop() if len(refs) == 1 else None
        ticket = index[ref][0] if ref and len(index[ref]) == 1 else None
        if ticket:
            groups[ref].append(m["id"])
        parsed.append((m, text, ref, ticket))

    rows = []
    for m, text, ref, ticket in parsed:
        related = groups[ref] if ticket else []
        received = local(m["received"])
        queue, owner, action, draft = decide(text, ref, ticket, received, snapshot, len(related))
        rows.append(dict(id=m["id"], received=received.isoformat(), subject=PRIVATE.sub("[removed]", m["subject"]),
                         body=PRIVATE.sub("[removed]", m["body"]), reference=ref, ticket=ticket,
                         related=[x for x in related if x != m["id"]], queue=queue,
                         owner=owner, action=action, draft=draft, auto_send=False))
    return dict(snapshot=snapshot.isoformat(), messages=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", nargs="?", default="client-inbox.json", type=Path)
    args = parser.parse_args()
    result = process(json.loads(args.input.read_text(encoding="utf8")))
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    Path("results.json").write_text(payload + "\n", encoding="utf8")
    template = Path(__file__).with_name("review.template.html").read_text(encoding="utf8")
    Path("review.html").write_text(template.replace("__DATA__", payload.replace("<", r"\u003c")), encoding="utf8")
    rows = result["messages"]
    print(len(rows), "messages |", dict(Counter(r["queue"] for r in rows)), "| 0 sent")
    print("Open review.html or inspect results.json")
