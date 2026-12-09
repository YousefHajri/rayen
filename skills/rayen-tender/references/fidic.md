# FIDIC contracts — review method for Newtech bids

Use this guide when a tender or contract is based on FIDIC (عقود فيديك). FIDIC text is copyright. Quote clause numbers and paraphrase; never paste the Conditions into a deliverable. Every period below is the General-Conditions default. The **Particular Conditions (الشروط الخاصة)** and the **Contract Data / Appendix to Tender (بيانات العقد / ملحق العطاء)** of the actual contract govern. Contractual conclusions need the company's legal review.

## 1. Identify the form first

| Book | Who designs | Who administers | Typical use for Newtech |
|---|---|---|---|
| Red (Construction) | Employer | Engineer | Build-to-drawings fit-out, signage installed to the consultant's design |
| Yellow (Plant & Design-Build) | Contractor | Engineer | Design-and-build signage and wayfinding, LED display systems |
| Silver (EPC/Turnkey) | Contractor | Employer's Representative | Turnkey packages, where the Contractor carries most risks including unforeseeable conditions |

- **Edition matters:** 1999 has 20 clauses; claims and disputes are in clause 20, and Force Majeure is clause 19. 2017 has 21 clauses: claims are clause 20, disputes and the DAAB are clause 21, and Exceptional Events are clause 18. 2017 adds the Engineer's agreement/determination procedure (3.7), advance warning (8.4) and stricter notice formalities (1.3).
- **Record in `tender.json`:** `"contract": {"form": "FIDIC", "edition": 2017, "book": "Yellow"}`. If the documents say only "based on FIDIC", raise a Critical clarification: which book and edition, and are amendments listed in full?
- **Saudi context:** public tenders under the Government Tenders and Procurement Law use the government's unified contract, not FIDIC. FIDIC appears in private-sector and giga-project work, usually heavily amended. When the governing law is Saudi, Saudi law (including the Civil Transactions Law) can override how time bars, delay damages and penalties apply, so get legal review.
- **When Newtech is a subcontractor** under a main FIDIC contract:
  - Ask for the main-contract Particular Conditions.
  - Check that the subcontract is back-to-back. The FIDIC Subcontract (2011, Red-Book based) is the reference form.
  - Main contractors usually set shorter notice periods for subcontractors, so the Contractor can meet its own 28-day time bar. Log both periods.
  - Watch for pay-when-paid clauses.

## 2. Read in this order

1. **Contract Agreement and Letter of Acceptance:** contract documents and their order of precedence (1.5).
2. **Contract Data / Appendix to Tender:** capture every item in the `FIDIC-ContractData` sheet:
   - delay damages rate and cap
   - performance security
   - retention
   - advance payment
   - Defects Notification Period
   - Time for Completion
   - liability cap
   - insurances
   - law
   - DAAB
   - arbitration
   - currency
   - price adjustment
3. **Particular Conditions:** compare each amended sub-clause with the General-Conditions position. Enter each amendment in `contract.particular_conditions` with clause, change, effect, risk and response. Any HIGH or CRITICAL amendment without a response blocks readiness.
4. **Specifications, Employer's Requirements (Yellow/Silver), drawings and BOQ:** these follow the normal tender phases.

## 3. Clauses that decide price and risk for signage, LED and fit-out

| Topic | 2017 | 1999 | What to check |
|---|---|---|---|
| Design responsibility / fitness for purpose | 4.1, 5 | 4.1, 5 | Yellow/Silver: fitness for purpose goes beyond reasonable skill and care. Check design insurance cover. Consider a qualification. |
| Performance Security | 4.2 | 4.2 | Amount, form, expiry, and the 28-day delivery period |
| Unforeseeable physical conditions | 4.12 | 4.12 | Façade or substrate surprises. In Silver the Contractor normally bears them. |
| Engineer's instructions / determinations | 3.5, 3.7 | 3.3, 3.5 | Determination periods, and the notice of dissatisfaction time bar |
| Extension of Time | 8.5 | 8.4 | Employer approval delays and Employer-supplied items must be listed as EOT grounds |
| Delay damages | 8.8 | 8.7 | Rate, cap, sole remedy; amendments raising the cap |
| Variations | 13 | 13 | Who may instruct, valuation basis, any right to object |
| Payment and retention | 14.3–14.8 | 14.3–14.8 | Payment period, financing charges, retention release at Taking-Over |
| Limitation of liability | 1.15 | 17.6 | Total cap; exclusion of indirect loss kept? |
| Risk / care of the Works, indemnities | 17 | 17 | Care of the Works until Taking-Over; indemnities |
| Exceptional Events / Force Majeure | 18 | 19 | Notice within 14 days; relief limited |
| Insurance | 19 | 18 | Who insures the Works, Contractor's equipment, third parties, PI |
| Termination | 15, 16 | 15, 16 | Employer's termination for convenience; Contractor's suspension for non-payment |
| Claims | 20.2 | 20.1 | 28-day Notice of Claim, a time bar |
| Disputes | 21 (DAAB) | 20.2–20.8 (DAB) | Is a standing board appointed? Arbitration seat and rules |

## 4. Time bars and notice periods

`fidic.py` holds the defaults for each edition (`python3 scripts/fidic.py 2017 Yellow`). `tender.py` writes them to the `FIDIC-TimeBars` sheet:
- Put Particular-Conditions changes in `contract.time_bar_overrides`, for example `{"NC": {"days": 14, "source": "PC 20.2.1"}}`.
- Shortened periods are flagged.
- Events that lose entitlement are marked TIME BAR.

The essential ones:
- **2017:** Notice of Claim within 28 days; fully detailed Claim within 84 days; notice of dissatisfaction with a Determination within 28 days; Exceptional Event notice within 14 days; notice of dissatisfaction with a DAAB decision within 28 days.
- **1999:** notice of claim within 28 days; detailed claim within 42 days; Force Majeure notice within 14 days; notice of dissatisfaction with a DAB decision within 28 days.

After award, hand the time-bar sheet to the project team. It is the notice calendar. Under 2017 a notice must be identified as a notice under 1.3, or it may not count.

## 5. Red flags in Particular Conditions

- Time bars shortened, or "deemed waiver" added to more clauses.
- EOT limited to "Employer's delay only", or concurrent delay excluded.
- Delay-damages cap raised or removed; delay damages not the sole remedy.
- Fitness for purpose added to a Red Book; full design liability for Employer's concept.
- Payment period extended; pay-when-paid; set-off rights widened.
- Employer may terminate for convenience without loss of profit.
- No DAAB / DAB, or the dispute route goes straight to local courts.
- Liability cap removed; indirect-loss exclusion deleted.
- Variations valued "at no additional cost" when they come from Employer review comments.

Treat each one as a risk in the `Risks` sheet and a clarification in the `Clarifications` sheet. Then decide whether to accept and price it, qualify it, or ask about it. Never present a qualification as compliance with a mandatory requirement.
