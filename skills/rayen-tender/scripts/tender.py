#!/usr/bin/env python3
"""
RAYEN tender workbook engine (anas method).

  python3 tender.py tender.json -o Tender-Workbook.xlsx
  python3 tender.py --example > tender.json

Sheets: Summary (readiness verdict), Documents, Clauses, SWOT, Risks (P x I formulas),
Schedule (duration check), Compliance, Disqualification, Conflicts, Clarifications,
Strategy, Audit, Score; for FIDIC contracts ("contract": {"form": "FIDIC", ...})
also FIDIC-TimeBars, FIDIC-PC and FIDIC-ContractData (library in fidic.py).

Rules enforced:
  - compliance status in {Compliant, Partially Compliant, Non-Compliant,
    Clarification Required, Not Applicable}; "Compliant" needs evidence.
  - mandatory requirements not fully Compliant -> Disqualification sheet.
  - risk P and I on 1..5; score = P*I; 1-4 LOW, 5-9 MEDIUM, 10-16 HIGH, 20-25 CRITICAL.
  - sequential phase durations (sequential: true) must add up to total_duration_days.
  - READY only if: no mandatory non-compliance, no open critical clarification,
    no open critical/high conflict, no audit axis "Fail", no unreadable document.
Exit code 0 always when the file is written; the verdict is printed and stored.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fidic  # noqa: E402

STATUSES = ["Compliant", "Partially Compliant", "Non-Compliant", "Clarification Required", "Not Applicable"]
PRIORITIES = ["Critical", "Methodology", "Time/Resources", "Cost/Risk", "Optional"]
DEFAULT_SCORE = [
    ("الالتزام بمتطلبات المناقصة", 25), ("جودة المنهجية الفنية", 20), ("فهم المشروع ونطاق العمل", 15),
    ("واقعية خطة التنفيذ والجدول الزمني", 10), ("إدارة المخاطر والجودة", 10),
    ("كفاءة الموارد والفريق", 10), ("الاحترافية والوضوح والاتساق", 10),
]
AUDIT_AXES = ["التعاقدي", "الفني", "النطاق", "الزمني", "الموارد", "الاتساق", "الامتثال", "اللغوي", "الافتراضات", "قابلية التنفيذ"]

EXAMPLE = {
    "tender": {
        "name": "Supply & Installation of Wayfinding Signage — Example Mall",
        "owner": "Owner name (TO BE CONFIRMED)",
        "ref": "RFP-0000",
        "type": "RFP",
        "submission_date": "2026-12-20",
        "language": "Arabic + English",
        "bidder": "Newtech",
        "total_duration_days": 90,
        "duration_start": "From site handover date (Contract clause 5.1 — VERIFIED)",
        "source": "Example only — replace every row with values read from the actual documents"
    },
    "documents": [
        {"file": "01-Conditions-of-Contract.pdf", "type": "General & particular conditions", "pages": 42, "legible": True, "date": "2026-11-10", "importance": "High", "status": "Received", "notes": "Annex C referenced (cl. 12.3) but not attached"},
        {"file": "02-Technical-Specs.pdf", "type": "Technical specification", "pages": 35, "legible": True, "date": "2026-11-10", "importance": "High", "status": "Received", "notes": ""},
        {"file": "03-BOQ.xlsx", "type": "Bill of quantities", "pages": 4, "legible": True, "date": "2026-11-12", "importance": "High", "status": "Received", "notes": "Rev differs from spec date"},
        {"file": "04-Drawings.pdf", "type": "Tender drawings", "pages": 18, "legible": False, "date": "", "importance": "High", "status": "Partly unreadable", "notes": "Pages 7-9 scanned at low resolution; OCR failed"},
        {"file": "Annex C — Evaluation criteria", "type": "Evaluation criteria", "pages": 0, "legible": False, "date": "", "importance": "Critical", "status": "Missing", "notes": "Referenced in cl. 12.3, not attached"}
    ],
    "clauses": [
        {"topic": "Scope of work", "ref": "Specs §2, p.3", "requires": "Design, supply, install 120 wayfinding signs", "obligation": "Full design responsibility", "response": "Design + shop drawings + fabrication in Newtech factory", "risk": "Design liability", "confirm": "Design approval authority", "proposal": "Section 4/5", "tag": "VERIFIED"},
        {"topic": "Delay penalties", "ref": "Contract cl. 18.2, p.21", "requires": "0.1% per day, cap 10%", "obligation": "Pay LDs", "response": "Programme with float on approvals", "risk": "LDs if approvals slip", "confirm": "Whether owner approval delays extend time", "proposal": "Section 11", "tag": "VERIFIED"}
    ],
    "opportunities": ["Scope matches Newtech core products (signage, LED)", "Design-and-build allows value engineering"],
    "weaknesses": ["Evaluation criteria annex missing", "Quantities in BOQ differ from drawings for type W-03"],
    "risks": [
        {"risk": "Approval delays by consultant", "cause": "No review period stated", "p": 4, "i": 4, "treatment": "Clarify review period; programme approval as a CPM activity", "owner": "Tender Manager", "impact": "Time + LDs"},
        {"risk": "Quantity mismatch W-03", "cause": "BOQ 40 nos vs drawings 52 nos", "p": 5, "i": 3, "treatment": "Raise query; price per drawings with stated assumption", "owner": "QS", "impact": "Cost"},
        {"risk": "Imported LED lead time", "cause": "Supplier lead time 6-8 weeks (ASSUMED)", "p": 3, "i": 4, "treatment": "Early PO after award; local alternative", "owner": "Procurement", "impact": "Time"}
    ],
    "schedule": [
        {"phase": "Design & shop drawings", "activities": "Survey, design, shop drawings", "duration_days": 20, "deliverables": "Shop drawing package", "approval": "Consultant", "source": "Specs §6.1"},
        {"phase": "Approval", "activities": "Consultant review", "duration_days": None, "deliverables": "Approved drawings", "approval": "Consultant", "source": "NOT STATED — clarification Q1"},
        {"phase": "Fabrication", "activities": "Factory production + QC", "duration_days": 40, "deliverables": "Signs ready", "approval": "QA/QC", "source": "ASSUMED"},
        {"phase": "Installation & handover", "activities": "Install, test, snag, handover", "duration_days": 25, "deliverables": "Handover certificate", "approval": "Owner", "source": "Specs §6.3"}
    ],
    "schedule_sequential": True,
    "compliance": [
        {"id": "C-01", "requirement": "Valid Saudi CR and Zakat certificate", "source": "ITT §3.1", "mandatory": True, "response": "Attach CR + Zakat", "status": "Compliant", "evidence": "CR on file (user confirmed)"},
        {"id": "C-02", "requirement": "ISO 9001 certificate", "source": "ITT §3.4", "mandatory": True, "response": "Attach certificate", "status": "Clarification Required", "evidence": ""},
        {"id": "C-03", "requirement": "5 similar projects in last 5 years", "source": "ITT §3.5", "mandatory": True, "response": "Reference list", "status": "Partially Compliant", "evidence": "3 projects confirmed"},
        {"id": "C-04", "requirement": "LED IP65 outdoor rating", "source": "Specs §4.2", "mandatory": True, "response": "Datasheet", "status": "Compliant", "evidence": ""},
        {"id": "C-05", "requirement": "Optional BIM model", "source": "Specs §8", "mandatory": False, "response": "LOD 300 IFC via rayen-bim", "status": "Compliant", "evidence": "In-house capability"}
    ],
    "conflicts": [
        {"id": "X-01", "doc1": "03-BOQ.xlsx item 3.2 (40 nos)", "doc2": "04-Drawings p.12 (52 nos)", "description": "Quantity of W-03 signs differs", "impact": "Price and scope", "question": "Which quantity governs?", "severity": "High", "status": "Open"},
        {"id": "X-02", "doc1": "Contract cl. 5.1 (90 days)", "doc2": "Specs §6 (phases sum 85 days + approval)", "description": "Programme logic vs total", "impact": "Time", "question": "Does approval time count inside the 90 days?", "severity": "Critical", "status": "Open"}
    ],
    "clarifications": [
        {"id": "Q1", "priority": "Critical", "question": "What is the consultant review period and is it inside the 90 days?", "reason": "No review period stated", "ref": "Contract 5.1; Specs §6", "impact": "Programme and LDs exposure", "options": "a) inside; b) excluded", "recommendation": "Request exclusion or a fixed 7-day review", "status": "Open"},
        {"id": "Q2", "priority": "Critical", "question": "Please issue Annex C (evaluation criteria)", "reason": "Referenced but missing", "ref": "cl. 12.3", "impact": "Cannot target the scoring", "options": "", "recommendation": "Ask before the query deadline", "status": "Open"},
        {"id": "Q3", "priority": "Cost/Risk", "question": "Which W-03 quantity governs?", "reason": "BOQ vs drawings", "ref": "X-01", "impact": "Price", "options": "BOQ / drawings", "recommendation": "Price drawings qty with assumption", "status": "Open"}
    ],
    "strategy": [
        {"option": "A — Conservative", "description": "Literal compliance", "pros": "Lowest disqualification risk", "cons": "No differentiation", "risks": "Price-only competition", "recommended": False},
        {"option": "B — Balanced", "description": "Full compliance + VE on fixings and LED drivers", "pros": "Competitive price, compliant", "cons": "Needs approved equals", "risks": "Equal not approved", "recommended": True},
        {"option": "C — Value-adding", "description": "B + digital wayfinding screens", "pros": "Strong technical score", "cons": "Outside scope", "risks": "Seen as non-compliant if not optional", "recommended": False}
    ],
    "audit": [{"axis": a, "status": "Pending", "notes": "", "action": ""} for a in AUDIT_AXES],
    "score": {"official_criteria": [], "internal": [{"criterion": c, "weight": w, "score": None, "reason": ""} for c, w in DEFAULT_SCORE]}
}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def risk_rating(s):
    return "CRITICAL" if s >= 20 else "HIGH" if s >= 10 else "MEDIUM" if s >= 5 else "LOW"


def analyse(d):
    """Return (errors, warnings, blockers, disq rows)."""
    errors, warnings, blockers = [], [], []
    for c in d.get("compliance", []):
        st = c.get("status")
        if st not in STATUSES:
            errors.append(f"Compliance {c.get('id')}: status '{st}' not in {STATUSES}")
        if st == "Compliant" and not str(c.get("evidence", "")).strip():
            warnings.append(f"Compliance {c.get('id')}: 'Compliant' without evidence -> treat as Clarification Required")
            c["status"] = "Clarification Required"
            c["evidence"] = "NO EVIDENCE — downgraded by engine"
    disq = [c for c in d.get("compliance", []) if c.get("mandatory") and c.get("status") not in ("Compliant", "Not Applicable")]
    for c in disq:
        blockers.append(f"Mandatory {c.get('id')} is {c.get('status')}: {c.get('requirement')}")
    for r in d.get("risks", []):
        for k in ("p", "i"):
            if not isinstance(r.get(k), int) or not 1 <= r[k] <= 5:
                errors.append(f"Risk '{r.get('risk')}': {k} must be an integer 1..5")
        if isinstance(r.get("p"), int) and isinstance(r.get("i"), int):
            if r["p"] * r["i"] >= 10 and not str(r.get("treatment", "")).strip():
                blockers.append(f"Risk '{r.get('risk')}' is {risk_rating(r['p']*r['i'])} with no treatment")
    for q in d.get("clarifications", []):
        if q.get("priority") not in PRIORITIES:
            warnings.append(f"Clarification {q.get('id')}: priority '{q.get('priority')}' not in {PRIORITIES}")
        if q.get("priority") == "Critical" and q.get("status", "Open") not in ("Closed", "Assumption approved"):
            blockers.append(f"Critical clarification {q.get('id')} open: {q.get('question')}")
    for x in d.get("conflicts", []):
        if x.get("severity") in ("Critical", "High") and x.get("status", "Open") != "Closed":
            blockers.append(f"{x.get('severity')} conflict {x.get('id')} open: {x.get('description')}")
    for doc in d.get("documents", []):
        if not doc.get("legible", True) or doc.get("status") in ("Missing", "Partly unreadable"):
            blockers.append(f"Document issue: {doc.get('file')} — {doc.get('status')}")
    for a in d.get("audit", []):
        if a.get("status") == "Fail":
            blockers.append(f"Audit axis {a.get('axis')} failed: {a.get('notes')}")
    # schedule check
    total = d.get("tender", {}).get("total_duration_days")
    sch = d.get("schedule", [])
    if sch:
        unknown = [s["phase"] for s in sch if s.get("duration_days") in (None, "")]
        if unknown:
            warnings.append("Phases without a stated duration (ask, do not guess): " + ", ".join(unknown))
        if d.get("schedule_sequential") and total:
            s = sum(x["duration_days"] for x in sch if isinstance(x.get("duration_days"), (int, float)))
            if s > total:
                blockers.append(f"Sequential phases total {s} d > contract {total} d")
            elif unknown:
                warnings.append(f"Known sequential phases = {s} d of {total} d; {total - s} d left for: {', '.join(unknown)}")
        elif not d.get("schedule_sequential"):
            warnings.append("Phases overlap or logic unknown: durations not summed (use rayen-pmo-pmp CPM)")
    if is_fidic(d):
        fb, fw = fidic.checks(d["contract"])
        blockers += fb
        warnings += fw
    return errors, warnings, blockers, disq


def is_fidic(d):
    return str(d.get("contract", {}).get("form", "")).strip().upper().startswith("FIDIC")


def build(d, out):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.worksheet.datavalidation import DataValidation

    errors, warnings, blockers, disq = analyse(d)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        sys.exit(2)

    wb = Workbook()
    hdr_fill = PatternFill("solid", fgColor="1F3864")
    hdr_font = Font(bold=True, color="FFFFFF")
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")
    red = PatternFill("solid", fgColor="F8CBAD")
    amber = PatternFill("solid", fgColor="FFE699")
    green = PatternFill("solid", fgColor="C6EFCE")

    def sheet(title, headers, rows, widths=None, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.sheet_view.rightToLeft = True
        ws.append(headers)
        for c in ws[1]:
            c.fill, c.font, c.alignment, c.border = hdr_fill, hdr_font, Alignment(wrap_text=True, vertical="center"), border
        for r in rows:
            ws.append(["" if v is None else v for v in r])
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment, c.border = wrap, border
        for i, w in enumerate(widths or [], start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        ws.freeze_panes = "A2"
        return ws

    t = d.get("tender", {})
    verdict = "READY" if not blockers else "NOT READY"
    ws = sheet("Summary", ["البند", "القيمة"], [
        ["المشروع / Tender", t.get("name")], ["الجهة المالكة", t.get("owner")], ["المرجع", t.get("ref")],
        ["النوع", t.get("type")], ["آخر موعد للتقديم", t.get("submission_date")], ["لغة العرض", t.get("language")],
        ["المدة الإجمالية (يوم)", t.get("total_duration_days")], ["بداية احتساب المدة", t.get("duration_start")],
        ["المصدر", t.get("source")], ["حكم الجاهزية", verdict],
        ["عدد المعوّقات", len(blockers)],
    ] + [["معوّق", b] for b in blockers] + [["تنبيه", w] for w in warnings], [28, 100], first=True)
    for row in ws.iter_rows(min_row=2):
        if row[0].value == "حكم الجاهزية":
            row[1].fill = green if verdict == "READY" else red
            row[1].font = Font(bold=True)
        if row[0].value == "معوّق":
            row[1].fill = red

    sheet("Documents", ["المستند", "النوع/الوظيفة", "الصفحات", "مقروء", "تاريخ الإصدار", "الأهمية", "الحالة", "الملاحظات"],
          [[x.get("file"), x.get("type"), x.get("pages"), "نعم" if x.get("legible", True) else "لا", x.get("date"),
            x.get("importance"), x.get("status"), x.get("notes")] for x in d.get("documents", [])],
          [34, 26, 9, 8, 13, 10, 16, 45])

    sheet("Clauses", ["الموضوع", "المرجع (صفحة/بند)", "ماذا يطلب", "الالتزام علينا", "كيف نلبيه", "المخاطر", "ما يحتاج تأكيد", "انعكاسه في العرض", "التصنيف"],
          [[c.get("topic"), c.get("ref"), c.get("requires"), c.get("obligation"), c.get("response"), c.get("risk"),
            c.get("confirm"), c.get("proposal"), c.get("tag")] for c in d.get("clauses", [])],
          [18, 18, 30, 26, 30, 24, 26, 16, 12])

    ops, wks = d.get("opportunities", []), d.get("weaknesses", [])
    sheet("SWOT", ["الإيجابيات (Opportunities)", "السلبيات (Weaknesses)"],
          [[ops[i] if i < len(ops) else "", wks[i] if i < len(wks) else ""] for i in range(max(len(ops), len(wks)))], [60, 60])

    ws = sheet("Risks", ["الخطر", "السبب", "الاحتمالية (1-5)", "التأثير (1-5)", "الدرجة", "مستوى الخطورة", "الأثر (تكلفة/وقت/جودة/تعاقدي)", "المعالجة", "المالك"], [], [30, 30, 12, 12, 9, 13, 26, 40, 16])
    for n, r in enumerate(d.get("risks", []), start=2):
        ws.append([r.get("risk"), r.get("cause"), r.get("p"), r.get("i"), f"=C{n}*D{n}",
                   f'=IF(E{n}>=20,"CRITICAL",IF(E{n}>=10,"HIGH",IF(E{n}>=5,"MEDIUM","LOW")))',
                   r.get("impact"), r.get("treatment"), r.get("owner")])
    last = ws.max_row
    if last >= 2:
        ws.conditional_formatting.add(f"E2:F{last}", FormulaRule(formula=[f"$E2>=10"], fill=red))
        ws.conditional_formatting.add(f"E2:F{last}", FormulaRule(formula=[f"AND($E2>=5,$E2<10)"], fill=amber))
        ws.conditional_formatting.add(f"E2:F{last}", FormulaRule(formula=[f"$E2<5"], fill=green))
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment, c.border = wrap, border

    sch = d.get("schedule", [])
    ws = sheet("Schedule", ["المرحلة", "الأنشطة", "المدة (يوم)", "المخرجات", "الاعتماد", "المصدر"],
               [[s.get("phase"), s.get("activities"), s.get("duration_days") if s.get("duration_days") is not None else "غير محدد — استفسار",
                 s.get("deliverables"), s.get("approval"), s.get("source")] for s in sch], [24, 34, 14, 26, 16, 30])
    if sch:
        n = len(sch) + 1
        ws.append(["المجموع (إن كانت متتابعة)" if d.get("schedule_sequential") else "متداخلة — لا تُجمع", "", f"=SUM(C2:C{n})" if d.get("schedule_sequential") else "", "", "", ""])
        ws.append(["المدة التعاقدية", "", t.get("total_duration_days"), "", "", t.get("duration_start")])
        if d.get("schedule_sequential"):
            ws.append(["المتبقي للمراحل غير المحددة", "", f"=C{n+2}-C{n+1}", "", "", ""])
            ws.conditional_formatting.add(f"C{n+3}", CellIsRule(operator="lessThan", formula=["0"], fill=red))
        for row in ws.iter_rows(min_row=n + 1):
            row[0].font = Font(bold=True)

    ws = sheet("Compliance", ["رقم المتطلب", "وصف المتطلب", "مصدره", "درجة الإلزام", "طريقة الاستجابة", "حالة الامتثال", "الدليل"],
               [[c.get("id"), c.get("requirement"), c.get("source"), "إلزامي" if c.get("mandatory") else "اختياري",
                 c.get("response"), c.get("status"), c.get("evidence")] for c in d.get("compliance", [])],
               [11, 40, 16, 11, 30, 22, 30])
    last = ws.max_row
    if last >= 2:
        dv = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=False)
        ws.add_data_validation(dv)
        dv.add(f"F2:F{last + 50}")
        ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="equal", formula=['"Compliant"'], fill=green))
        ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="equal", formula=['"Non-Compliant"'], fill=red))
        ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="equal", formula=['"Partially Compliant"'], fill=amber))
        ws.conditional_formatting.add(f"F2:F{last}", CellIsRule(operator="equal", formula=['"Clarification Required"'], fill=amber))

    sheet("Disqualification", ["رقم المتطلب", "المتطلب الإلزامي", "مصدره", "الحالة", "الإجراء المطلوب قبل التقديم"],
          [[c.get("id"), c.get("requirement"), c.get("source"), c.get("status"), c.get("response")] for c in disq],
          [11, 44, 16, 22, 40])

    sheet("Conflicts", ["رقم", "المستند الأول", "المستند الثاني", "وصف التعارض", "أثره", "السؤال المطلوب", "الخطورة", "الحالة"],
          [[x.get("id"), x.get("doc1"), x.get("doc2"), x.get("description"), x.get("impact"), x.get("question"),
            x.get("severity"), x.get("status", "Open")] for x in d.get("conflicts", [])],
          [7, 28, 28, 34, 20, 34, 11, 10])

    order = {p: i for i, p in enumerate(PRIORITIES)}
    qs = sorted(d.get("clarifications", []), key=lambda q: order.get(q.get("priority"), 99))
    sheet("Clarifications", ["رقم", "الأولوية", "السؤال", "السبب", "المرجع", "أثر عدم الإجابة", "الخيارات", "التوصية", "الحالة"],
          [[q.get("id"), q.get("priority"), q.get("question"), q.get("reason"), q.get("ref"), q.get("impact"),
            q.get("options"), q.get("recommendation"), q.get("status", "Open")] for q in qs],
          [6, 14, 40, 26, 18, 26, 22, 30, 12])

    sheet("Strategy", ["الخيار", "الوصف", "المزايا", "العيوب", "المخاطر", "موصى به"],
          [[s.get("option"), s.get("description"), s.get("pros"), s.get("cons"), s.get("risks"),
            "✔ RECOMMENDED" if s.get("recommended") else ""] for s in d.get("strategy", [])],
          [20, 36, 30, 30, 30, 16])

    sheet("Audit", ["محور التدقيق", "الحالة", "الملاحظات", "الإجراء التصحيحي"],
          [[a.get("axis"), a.get("status"), a.get("notes"), a.get("action")] for a in (d.get("audit") or [{"axis": x, "status": "Pending"} for x in AUDIT_AXES])],
          [20, 12, 50, 40])

    sc = d.get("score", {})
    rows = sc.get("official_criteria") or sc.get("internal") or [{"criterion": c, "weight": w} for c, w in DEFAULT_SCORE]
    basis = "معايير الجهة المالكة الرسمية" if sc.get("official_criteria") else "التقييم الداخلي (لا توجد معايير رسمية)"
    ws = sheet("Score", ["المعيار", "الوزن", "الدرجة", "السبب / الدليل"],
               [[r.get("criterion"), r.get("weight"), r.get("score"), r.get("reason")] for r in rows], [40, 10, 10, 60])
    n = len(rows) + 1
    ws.append(["الإجمالي — " + basis, f"=SUM(B2:B{n})", f"=SUM(C2:C{n})", "لا درجات مرتفعة دون دليل"])
    ws.cell(n + 1, 1).font = Font(bold=True)

    if is_fidic(d):
        c = d["contract"]
        ed, book, _ = fidic.normalise(c)
        ws = sheet("FIDIC-TimeBars", ["رقم", "الحدث / الإشعار", "البند", "المهلة الافتراضية (يوم)", "مهلة العقد (يوم)",
                                      "يبدأ احتسابها", "أثر التأخر", "المصدر", "المسؤول عن المتابعة"],
                   [[r["id"], r["event"], r["clause"], r["gc_days"], r["days"], r["trigger"], r["consequence"],
                     r["source"], r["owner"]] for r in fidic.time_bar_rows(c)],
                   [6, 38, 12, 12, 12, 40, 34, 34, 22])
        for row in ws.iter_rows(min_row=2):
            if "TIME BAR" in str(row[6].value):
                row[6].fill = red
            if isinstance(row[3].value, int) and isinstance(row[4].value, int) and row[4].value < row[3].value:
                row[4].fill = amber
        ws.append([])
        ws.append(["", f"FIDIC {ed} {book} — {fidic.BOOKS.get(book, '')}. الأرقام هي القيم الافتراضية في الشروط العامة؛ "
                       "الشروط الخاصة وبيانات العقد هي الحاكمة. لا يُنقل نص FIDIC (محفوظ الحقوق)."])
        ws = sheet("FIDIC-PC", ["البند", "عنوان البند في الشروط العامة", "التعديل في الشروط الخاصة", "أثره علينا",
                                "مستوى الخطورة", "الاستجابة (قبول/تحفظ/استفسار/تسعير)", "الاستفسار المرتبط"],
                   [[a.get("clause"), fidic.CLAUSES.get(ed, {}).get(_clause_no(a.get("clause")), ""), a.get("change"),
                     a.get("effect"), a.get("risk"), a.get("response"), a.get("clarification")]
                    for a in c.get("particular_conditions", [])]
                   + [[k, t, "", "", "", "راجع الشروط الخاصة لهذا البند", ""] for k, t in fidic.KEY.get(ed, [])
                      if not any(str(a.get("clause", "")).startswith(k) for a in c.get("particular_conditions", []))],
                   [10, 32, 44, 32, 12, 34, 12])
        for row in ws.iter_rows(min_row=2):
            v = str(row[4].value or "").upper()
            if v in ("HIGH", "CRITICAL"):
                row[4].fill = red
            elif v == "MEDIUM":
                row[4].fill = amber
        cd = c.get("contract_data", {}) or {}
        ws = sheet("FIDIC-ContractData", ["البند", "الوصف", "القيمة في العقد", "الحالة"],
                   [[k, label, cd.get(k, ""), "مُدخل" if cd.get(k) not in (None, "") else "غير مُدخل — اقرأه وسعّره"]
                    for k, label in fidic.CONTRACT_DATA], [20, 50, 40, 26])
        for row in ws.iter_rows(min_row=2):
            if str(row[3].value).startswith("غير"):
                row[3].fill = amber

    wb.save(out)
    return verdict, blockers, warnings, disq


def _clause_no(clause):
    try:
        return int(str(clause).split(".")[0].strip())
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?")
    ap.add_argument("-o", "--out", default="Tender-Workbook.xlsx")
    ap.add_argument("--example", action="store_true", help="print a starter JSON")
    a = ap.parse_args()
    if a.example:
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))
        return
    if not a.input:
        ap.error("input JSON required (or --example)")
    d = load(a.input)
    verdict, blockers, warnings, disq = build(d, a.out)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Wrote {a.out}")
    print(f"Verdict: {verdict}  |  blockers: {len(blockers)}  |  warnings: {len(warnings)}  |  disqualification risks: {len(disq)}")
    for b in blockers:
        print("  BLOCKER:", b)
    for w in warnings:
        print("  WARN:", w)


if __name__ == "__main__":
    main()
