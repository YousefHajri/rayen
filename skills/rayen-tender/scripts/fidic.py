#!/usr/bin/env python3
"""FIDIC library for the RAYEN tender engine.

Clause map and standard notice periods / time bars for the FIDIC Red, Yellow and
Silver Books, 1999 and 2017 editions, as published in the General Conditions.
Only clause numbers, short headings and periods are held here; FIDIC text is
copyright and is never reproduced. Every value is the General-Conditions default:
the Particular Conditions and Contract Data of the actual contract govern and must
be read (tender.json "contract.time_bar_overrides" / "particular_conditions").

    python3 fidic.py --list                 # editions / books
    python3 fidic.py 2017 Red               # clause map + time bars
"""
import sys

BOOKS = {
    "Red": "Conditions of Contract for Construction (Employer's design, Engineer administers)",
    "Yellow": "Plant and Design-Build (Contractor's design, Engineer administers)",
    "Silver": "EPC/Turnkey Projects (Contractor's design and most risks, Employer's Representative administers)",
}

CLAUSES = {
    2017: {1: "General Provisions", 2: "The Employer", 3: "The Engineer (Red, Yellow) / The Employer's Administration (Silver)", 4: "The Contractor",
           5: "Subcontracting (Red) / Design (Yellow, Silver)", 6: "Staff and Labour",
           7: "Plant, Materials and Workmanship", 8: "Commencement, Delays and Suspension",
           9: "Tests on Completion", 10: "Employer's Taking Over", 11: "Defects after Taking Over",
           12: "Measurement and Valuation (Red) / Tests after Completion (Yellow, Silver)",
           13: "Variations and Adjustments", 14: "Contract Price and Payment",
           15: "Termination by Employer", 16: "Suspension and Termination by Contractor",
           17: "Care of the Works and Indemnities", 18: "Exceptional Events", 19: "Insurance",
           20: "Employer's and Contractor's Claims", 21: "Disputes and Arbitration"},
    1999: {1: "General Provisions", 2: "The Employer", 3: "The Engineer (Red, Yellow) / The Employer's Administration (Silver)", 4: "The Contractor",
           5: "Nominated Subcontractors (Red) / Design (Yellow, Silver)", 6: "Staff and Labour",
           7: "Plant, Materials and Workmanship", 8: "Commencement, Delays and Suspension",
           9: "Tests on Completion", 10: "Employer's Taking Over", 11: "Defects Liability",
           12: "Measurement and Evaluation (Red) / Tests after Completion (Yellow, Silver)",
           13: "Variations and Adjustments", 14: "Contract Price and Payment",
           15: "Termination by Employer", 16: "Suspension and Termination by Contractor",
           17: "Risk and Responsibility", 18: "Insurance", 19: "Force Majeure",
           20: "Claims, Disputes and Arbitration"},
}

# Key sub-clauses a signage / fit-out / design-build bidder must check, by edition.
KEY = {
    2017: [("4.1", "Contractor's general obligations (fitness for purpose in Yellow/Silver)"),
           ("4.2", "Performance Security"), ("4.12", "Unforeseeable Physical Conditions"),
           ("5", "Design (Yellow/Silver) / Subcontracting (Red)"), ("3.7", "Agreement or Determination"),
           ("8.5", "Extension of Time for Completion"), ("8.8", "Delay Damages"),
           ("13", "Variations and Adjustments"), ("14.3", "Application for Interim Payment / retention"),
           ("14.7", "Payment"), ("1.15", "Limitation of Liability"), ("17", "Care of the Works and Indemnities"),
           ("18", "Exceptional Events"), ("19", "Insurance"), ("15", "Termination by Employer"),
           ("20.2", "Claims for payment and/or EOT"), ("21", "Disputes and Arbitration (DAAB)")],
    1999: [("4.1", "Contractor's general obligations (fitness for purpose in Yellow/Silver)"),
           ("4.2", "Performance Security"), ("4.12", "Unforeseeable Physical Conditions"),
           ("5", "Design (Yellow/Silver) / Nominated Subcontractors (Red)"), ("3.5", "Determinations"),
           ("8.4", "Extension of Time for Completion"), ("8.7", "Delay Damages"),
           ("13", "Variations and Adjustments"), ("14.3", "Application for Interim Payment Certificates / retention"),
           ("14.7", "Payment"), ("17.6", "Limitation of Liability"), ("17", "Risk and Responsibility"),
           ("19", "Force Majeure"), ("18", "Insurance"), ("15", "Termination by Employer"),
           ("20.1", "Contractor's Claims"), ("20.2-20.8", "Disputes (DAB) and Arbitration")],
}

# (id, event, clause, days, trigger, consequence) — General-Conditions defaults.
# days None = no fixed period ("promptly", "as soon as practicable") or set in Contract Data.
TIME_BARS = {
    2017: [
        ("PS", "Deliver the Performance Security", "4.2", 28, "after receiving the Letter of Acceptance (Silver: after both parties sign the Contract Agreement)", "breach; can lead to termination (15.2)"),
        ("CD", "Commencement Date", "8.1", 42, "after the Contractor receives the Letter of Acceptance (Engineer gives at least 14 days' notice)", "programme baseline"),
        ("PG", "Submit the initial programme", "8.3", 28, "after receiving the notice under 8.1", "Engineer may withhold / no basis for EOT"),
        ("AW", "Advance warning of events that may affect the Works", "8.4", None, "as soon as practicable", "weakens later claims"),
        ("NC", "Notice of Claim (time bar)", "20.2.1", 28, "after the Contractor became aware, or should have become aware, of the event", "TIME BAR: entitlement to EOT / payment lost"),
        ("DC", "Fully detailed Claim", "20.2.4", 84, "after becoming aware of the event", "Notice of Claim lapses unless the Engineer accepts late submission"),
        ("IC", "Interim updates of a continuing Claim", "20.2.6", 30, "monthly intervals after the fully detailed Claim (or as agreed)", "claim incomplete"),
        ("EN", "Engineer: consult / agree, then Determination", "3.7.3", 42, "each, after receiving the Claim (42 days to agree + 42 days to determine)", "deemed rejection; refer to DAAB"),
        ("ND", "Notice of Dissatisfaction with the Engineer's Determination", "3.7.5", 28, "after receiving the Determination", "TIME BAR: Determination becomes final and binding"),
        ("EE", "Notice of an Exceptional Event", "18.2", 14, "after becoming aware of the event", "relief only from the date of notice"),
        ("IP", "Engineer issues the Interim Payment Certificate", "14.6", 28, "after receiving the Statement and supporting documents", "Contractor may suspend (16.1)"),
        ("PY", "Employer pays the interim amount", "14.7", 56, "after the Engineer receives the Statement", "financing charges (14.8); suspension (16.1)"),
        ("SU", "Contractor's notice before suspending for non-payment", "16.1", 21, "notice period before suspension", "no right to suspend without notice"),
        ("TO", "Taking-Over Certificate", "10.1", 28, "after the Engineer receives the Contractor's application", "deemed issued if the Engineer fails to act"),
        ("DN", "Defects Notification Period", "11 / Contract Data", 365, "from the date of taking over (default when the Contract Data is silent)", "defects obligation and retention release"),
        ("FS", "Submit the draft Final Statement", "14.11", 56, "after the Performance Certificate is issued", "final account delayed"),
        ("DA", "DAAB decision", "21.4.3", 84, "after the DAAB receives the referral", "either party may give NOD"),
        ("DD", "Notice of Dissatisfaction with a DAAB decision", "21.4.4", 28, "after receiving the decision", "TIME BAR: decision final and binding"),
        ("AS", "Amicable settlement before arbitration", "21.5", 28, "after the NOD (arbitration may start after this period)", "-"),
    ],
    1999: [
        ("PS", "Deliver the Performance Security", "4.2", 28, "after receiving the Letter of Acceptance", "breach; can lead to termination (15.2)"),
        ("CD", "Commencement Date", "8.1", 42, "after the Contractor receives the Letter of Acceptance (Engineer gives at least 7 days' notice)", "programme baseline"),
        ("PG", "Submit the programme", "8.3", 28, "after receiving the notice under 8.1", "no basis for EOT"),
        ("NC", "Notice of claim (time bar)", "20.1", 28, "after the Contractor became aware, or should have become aware, of the event", "TIME BAR: entitlement to EOT / payment lost"),
        ("DC", "Fully detailed claim", "20.1", 42, "after becoming aware of the event", "claim incomplete"),
        ("ER", "Engineer responds to the claim", "20.1", 42, "after receiving the fully detailed claim", "refer to DAB"),
        ("FM", "Notice of Force Majeure", "19.2", 14, "after becoming aware of the event", "relief lost / reduced"),
        ("IP", "Engineer issues the Interim Payment Certificate", "14.6", 28, "after receiving the Statement and supporting documents", "Contractor may suspend (16.1)"),
        ("PY", "Employer pays the interim amount", "14.7", 56, "after the Engineer receives the Statement", "financing charges (14.8); suspension (16.1)"),
        ("SU", "Contractor's notice before suspending for non-payment", "16.1", 21, "notice period before suspension", "no right to suspend without notice"),
        ("TO", "Taking-Over Certificate", "10.1", 28, "after the Engineer receives the Contractor's application", "deemed issued if the Engineer fails to act"),
        ("DN", "Defects Notification Period", "11 / Appendix to Tender", 365, "from the date of taking over (one year when the Appendix is silent)", "defects obligation and retention release"),
        ("FS", "Submit the draft Final Statement", "14.11", 56, "after the Performance Certificate is issued", "final account delayed"),
        ("DA", "DAB decision", "20.4", 84, "after the DAB receives the reference", "either party may give NOD"),
        ("DD", "Notice of dissatisfaction with a DAB decision", "20.4", 28, "after receiving the decision", "TIME BAR: decision final and binding"),
        ("AS", "Amicable settlement before arbitration", "20.5", 56, "after the notice of dissatisfaction", "-"),
    ],
}

# Contract Data / Appendix to Tender items the bid must read and price.
CONTRACT_DATA = [
    ("delay_damages", "Delay damages rate per day and maximum (cap)"),
    ("performance_security", "Performance Security amount (% of Contract Price) and form"),
    ("retention", "Retention percentage and limit, release stages"),
    ("advance_payment", "Advance payment amount, repayment and guarantee"),
    ("dnp", "Defects Notification Period"),
    ("time_for_completion", "Time for Completion (and Sections, if any)"),
    ("liability_cap", "Limitation of liability (total cap)"),
    ("insurances", "Insurances required and amounts"),
    ("governing_law", "Governing law and language"),
    ("dispute_board", "DAAB / DAB composition and appointment"),
    ("arbitration", "Arbitration rules and seat"),
    ("currency", "Currencies of payment and exchange rate"),
    ("price_adjustment", "Adjustment for changes in cost (indices) — included or not"),
]


def normalise(contract):
    """Return (edition int, book str, problems list) from tender.json 'contract'."""
    problems = []
    try:
        ed = int(contract.get("edition") or 0)
    except (TypeError, ValueError):
        ed = 0
    if ed not in TIME_BARS:
        problems.append(f"FIDIC edition '{contract.get('edition')}' not recognised (1999 or 2017) — "
                        "standard time bars cannot be applied; read every period from the contract")
    book = str(contract.get("book") or "").strip().title()
    if book not in BOOKS:
        problems.append(f"FIDIC book '{contract.get('book')}' not recognised (Red, Yellow, Silver)")
    return ed, book, problems


def time_bar_rows(contract):
    """Rows for the time-bar sheet, applying Particular-Conditions overrides."""
    ed, book, _ = normalise(contract)
    ov = contract.get("time_bar_overrides", {}) or {}
    rows = []
    for tid, event, clause, days, trig, cons in TIME_BARS.get(ed, []):
        o = ov.get(tid) or {}
        proj = o.get("days", days)
        src = o.get("source") or ("General Conditions default — verify against PC / Contract Data")
        if book == "Silver" and "Engineer" in event:
            event = event.replace("Engineer", "Employer / Employer's Representative")
        rows.append({"id": tid, "event": event, "clause": clause, "gc_days": days, "days": proj,
                     "trigger": trig, "consequence": cons, "source": src,
                     "shortened": isinstance(days, int) and isinstance(proj, int) and proj < days,
                     "owner": o.get("owner", "Contracts / Project Manager")})
    return rows


def checks(contract):
    """(blockers, warnings) for the FIDIC part of tender.json."""
    blockers, warnings = [], []
    ed, book, problems = normalise(contract)
    warnings += problems
    for r in time_bar_rows(contract):
        if r["shortened"]:
            warnings.append(f"FIDIC {r['clause']} {r['event']}: shortened from {r['gc_days']} to {r['days']} days by the Particular Conditions")
    cd = contract.get("contract_data", {}) or {}
    missing = [label for key, label in CONTRACT_DATA if key not in cd or cd.get(key) in (None, "")]
    if missing:
        warnings.append("FIDIC Contract Data not captured (read and price before submission): " + "; ".join(missing))
    for a in contract.get("particular_conditions", []):
        lvl = str(a.get("risk", "")).upper()
        if lvl in ("HIGH", "CRITICAL") and not str(a.get("response", "")).strip():
            blockers.append(f"FIDIC PC amendment {a.get('clause')} ({lvl}) has no response: {a.get('change')}")
    if book == "Silver":
        warnings.append("Silver Book: the Contractor carries design and most unforeseeable risks (e.g. 4.12) — price and qualify accordingly")
    if book in ("Yellow", "Silver"):
        warnings.append(f"{book} Book: check fitness-for-purpose under 4.1 against Newtech's design insurance")
    if str(cd.get("governing_law", "")).lower().find("saudi") >= 0 or "سعود" in str(cd.get("governing_law", "")):
        warnings.append("Saudi governing law: time bars, delay-damage caps and penalties need Saudi legal review "
                        "(Civil Transactions Law) — do not rely on FIDIC defaults alone")
    return blockers, warnings


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3 or sys.argv[1] == "--list":
        for ed in TIME_BARS:
            print(ed, ", ".join(BOOKS))
        return
    c = {"edition": sys.argv[1], "book": sys.argv[2]}
    ed, book, probs = normalise(c)
    for p in probs:
        print("!", p)
    print(f"FIDIC {ed} {book} — {BOOKS.get(book, '')}")
    for n, t in CLAUSES.get(ed, {}).items():
        print(f"  {n:>2}  {t}")
    print("Time bars / notice periods (General Conditions defaults):")
    for r in time_bar_rows(c):
        print(f"  {r['clause']:<18} {str(r['days'] or '-'):>4} d  {r['event']} — {r['trigger']}")


if __name__ == "__main__":
    main()
