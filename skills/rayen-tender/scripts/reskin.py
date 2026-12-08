#!/usr/bin/env python3
"""RAYEN tender — re-skin a technical proposal into an approved past proposal's look.

Takes the content of a draft DOCX (e.g. produced by proposal.py) and rebuilds it
inside a previously approved proposal DOCX (the "template"), keeping the
template's page setup, letterhead header/footer, fonts, heading colours,
arrow/bullet indicators and table style. Tender-specific facts (portal data,
text fixes, extra review notes) come from an optional JSON config.

Usage:
    reskin.py TEMPLATE.docx DRAFT.docx -o OUT.docx [--config reskin.json]
    reskin.py --example > reskin.json

Mapping (draft -> template prototype):
    Heading 1        -> main heading   (anchor "المقدمة", else first red/outline-0 paragraph)
    Heading 2        -> sub heading    (anchor "الخدمات"; inside the safety section the
                                        "الهيكل التنظيمي" brown variant)
    List Bullet      -> bullet paragraph with the template's own numbering
    all-bold Normal  -> red emphasis paragraph
    Normal           -> body paragraph
    tables           -> template's first table style (header fill, borders);
                        Gantt tables get the template's phase colours
    "project info" table -> arrow (➢) label + value lines, like the template

Yellow-highlighted runs (TO BE CONFIRMED) stay highlighted. Headings are kept with the
paragraph that follows them.

"illustrations" (config) points to an approved-illustrations manifest (illustrations.json in a
local library folder): each picture group is inserted before its anchor heading, and equipment
photos fill a new column in the equipment table. Anchors that are not found are reported.
"""
import argparse, copy, json, os, re, sys

EXAMPLE = {
    "cover": {
        "title": "العرض الفني لمشروع",
        "lines": [
            {"text": "اسم المشروع", "color": "C00000", "size": 48},
            {"text": "مقدَّم إلى: الجهة الحكومية", "size": 36},
            {"text": "رقم المنافسة: 00/2026    الرقم المرجعي للمنافسة: ( 000000000000 )", "size": 32},
            {"text": "مقدَّم من: شركة نيوتك", "size": 32},
        ],
    },
    "info_section": "معلومات المشروع",
    "info_prepend": [["رقم المنافسة", "00/2026"], ["الرقم المرجعي", "000000000000"], ["نوع المنافسة", "منافسة عامة"]],
    "info_append": [["طريقة تقديم العروض", "ملف واحد للعرض الفني والمالي معاً عبر منصة اعتماد"]],
    "replace": [["04/07/1448", "04/07/1448هـ (13/12/2026م)"]],
    "rewrite": [{"startswith": "تنسيق PDF بثلاثة مرفقات", "text": "طريقة تقديم العروض"}],
    "notes": ["آخر موعد لتقديم العروض: ..."],
    "margins": {"top": 1650, "bottom": 1450},
    "safety_heading": "خطة السلامة",
    "anchors": {},
    "illustrations": "D:/etimad/مكتبة الرسومات التوضيحية/illustrations.json",
}

DEFAULT_ANCHORS = {
    "cover": ["العرض الفني لمشروع", "العرض الفني"],
    "h1": ["المقدمة"],
    "body": ["نتقدم نحن", "تتقدم شركة"],
    "arrow": ["معلومات المشروع"],
    "h2": ["الخدمات"],
    "h2s": ["الهيكل التنظيمي لمسئولي", "الهيكل التنظيمي"],
    "red": ["خطة الأمن والسلامة"],
    "bul": ["في مجال طباعة"],
}
GANTT = ["E2EFD9", "FBE4D5", "FFF2CC", "DEEAF6", "92D050", "8EAADB", "DBDBDB", "B4C6E7"]
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("template", nargs="?")
    ap.add_argument("draft", nargs="?")
    ap.add_argument("-o", "--out")
    ap.add_argument("--config")
    ap.add_argument("--example", action="store_true", help="print an example config JSON")
    a = ap.parse_args()
    if a.example:
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))
        return
    if not (a.template and a.draft and a.out):
        ap.error("TEMPLATE, DRAFT and -o OUT are required")
    cfg = json.load(open(a.config, encoding="utf-8")) if a.config else {}
    n_tbc, missing = reskin(a.template, a.draft, a.out, cfg)
    print(f"Wrote {a.out}")
    print(f"TO BE CONFIRMED left: {n_tbc}")
    for m in missing or []:
        print("  illustration not placed —", m)


def reskin(template, draft, out, cfg):
    import docx
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from docx.table import Table

    tpl = docx.Document(template)
    src = docx.Document(draft)
    body = tpl.element.body
    tbody = list(body.iterchildren())
    tparas = [el for el in tbody if el.tag == qn("w:p") and "".join(el.itertext()).strip()]

    # ---------- prototype discovery ----------
    def ptext(el):
        return "".join(el.itertext()).strip()

    def rinfo(el):
        r = el.find(".//" + qn("w:r") + "/" + qn("w:rPr"))
        if r is None:
            return None, False
        c = r.find(qn("w:color"))
        return (c.get(qn("w:val")) if c is not None else None), r.find(qn("w:b")) is not None

    def has_num(el):
        return el.find(".//" + qn("w:numPr")) is not None

    anchors = {k: list(cfg.get("anchors", {}).get(k, [])) + v for k, v in DEFAULT_ANCHORS.items()}

    def by_anchor(kind):
        for a in anchors[kind]:
            for el in tparas:
                if ptext(el).startswith(a):
                    return el
        return None

    REDS = {"C00000", "FF0000", "EE0000"}

    def first(pred):
        for el in tparas:
            if pred(el):
                return el
        return None

    def pick(*cands):
        for c in cands:
            if c is not None:
                return c
        return None

    P = {}
    P["body"] = pick(by_anchor("body"), first(lambda e: not has_num(e) and not rinfo(e)[1] and len(ptext(e)) > 60), tparas[0])
    P["h1"] = pick(by_anchor("h1"), first(lambda e: e.find(".//" + qn("w:outlineLvl")) is not None),
                   first(lambda e: rinfo(e)[0] in REDS and rinfo(e)[1] and len(ptext(e)) < 60), P["body"])
    P["bul"] = pick(by_anchor("bul"), first(lambda e: has_num(e) and len(ptext(e)) > 15), P["body"])
    P["arrow"] = pick(by_anchor("arrow"), first(has_num), P["bul"])
    P["h2"] = pick(by_anchor("h2"), first(lambda e: rinfo(e)[1] and rinfo(e)[0] not in REDS and rinfo(e)[0] and len(ptext(e)) < 60), P["h1"])
    P["h2s"] = pick(by_anchor("h2s"), P["h2"])
    P["red"] = pick(by_anchor("red"), first(lambda e: rinfo(e)[0] in REDS and rinfo(e)[1]), P["h1"])
    P["cover"] = pick(by_anchor("cover"), tparas[0])
    P = {k: copy.deepcopy(v) for k, v in P.items()}
    tbls = [el for el in tbody if el.tag == qn("w:tbl")]
    TBL0 = copy.deepcopy(tbls[0]) if tbls else None
    head_fill = "C00000"
    if TBL0 is not None:
        shd = TBL0.find(".//" + qn("w:tr") + "//" + qn("w:shd"))
        if shd is not None and shd.get(qn("w:fill")) not in (None, "auto", "FFFFFF"):
            head_fill = shd.get(qn("w:fill"))

    # ---------- wipe template body, keep page setup / letterhead ----------
    sect = body.find(qn("w:sectPr"))
    for el in list(body):
        if el is not sect:
            body.remove(el)
    m = cfg.get("margins", {"top": 1650, "bottom": 1450})
    pgmar = sect.find(qn("w:pgMar"))
    if pgmar is not None:
        for k in ("top", "bottom", "left", "right"):
            if k in m:
                pgmar.set(qn("w:" + k), str(m[k]))
    sect_w = int(sect.find(qn("w:pgSz")).get(qn("w:w"))) if sect.find(qn("w:pgSz")) is not None else 11907
    TOTAL_W = sect_w - (int(pgmar.get(qn("w:left"), 720)) + int(pgmar.get(qn("w:right"), 720)) if pgmar is not None else 1440)

    SPACERS = []

    def add(el):
        # drop a post-table spacer if the next paragraph starts a new page anyway
        if el.tag == qn("w:p") and el.find(".//" + qn("w:pageBreakBefore")) is not None:
            prev = sect.getprevious()
            if prev is not None and any(prev is s for s in SPACERS):
                body.remove(prev)
        sect.addprevious(el)
        return el

    # ---------- text fixes from config ----------
    replace = cfg.get("replace", [])
    rewrite = cfg.get("rewrite", [])

    def fix(t):
        for rw in rewrite:
            if ("startswith" in rw and t.startswith(rw["startswith"])) or \
               ("equals" in rw and t == rw["equals"]) or \
               ("contains" in rw and rw["contains"] in t):
                if "text" in rw:
                    return rw["text"]
                if "append" in rw:
                    return t + rw["append"]
        for old, new in replace:
            if old in t and new not in t:
                t = t.replace(old, new)
        return t

    # ---------- builders ----------
    def proto_rpr(proto):
        r = proto.find(".//" + qn("w:r"))
        rpr = r.find(qn("w:rPr")) if r is not None else None
        if rpr is None:
            ppr_r = proto.find(qn("w:pPr") + "/" + qn("w:rPr"))
            rpr = ppr_r if ppr_r is not None else proto.makeelement(qn("w:rPr"), {})
        rpr = copy.deepcopy(rpr)
        rpr.tag = qn("w:rPr")
        for e in list(rpr):
            if e.tag in (qn("w:lang"), qn("w:noProof"), qn("w:highlight")):
                rpr.remove(e)
        f = rpr.find(qn("w:rFonts"))
        if f is not None and f.get(qn("w:hint")):
            del f.attrib[qn("w:hint")]
        return rpr

    def ensure_ppr(p):
        ppr = p.find(qn("w:pPr"))
        if ppr is None:
            ppr = p.makeelement(qn("w:pPr"), {}); p.insert(0, ppr)
        return ppr

    def ppr_child(ppr, tag):
        e = ppr.find(qn(tag))
        if e is None:
            e = ppr.makeelement(qn(tag), {})
            rp = ppr.find(qn("w:rPr"))
            (rp.addprevious(e) if rp is not None else ppr.append(e))
        return e

    def sized(rpr, size):
        for t in ("w:sz", "w:szCs"):
            e = rpr.find(qn(t))
            if e is None:
                e = rpr.makeelement(qn(t), {}); rpr.append(e)
            e.set(qn("w:val"), str(size))

    def run(p, rpr, text):
        r = p.makeelement(qn("w:r"), {}); r.append(rpr)
        t = r.makeelement(qn("w:t"), {}); t.text = text; t.set(XML_SPACE, "preserve")
        r.append(t); p.append(r)

    def make_p(kind, runs, color=None, size=None, center=False, pb=False, ind_right=None):
        p = copy.deepcopy(P[kind])
        for ch in list(p):
            if ch.tag != qn("w:pPr"):
                p.remove(ch)
        ppr = ensure_ppr(p)
        if pb:
            ppr_child(ppr, "w:pageBreakBefore")
        if center:
            ppr_child(ppr, "w:jc").set(qn("w:val"), "center")
        if ind_right is not None:
            ind = ppr_child(ppr, "w:ind"); ind.attrib.clear(); ind.set(qn("w:right"), str(ind_right))
        if kind in ("h1", "h2", "h2s", "red", "arrow"):
            ppr_child(ppr, "w:keepNext")
        base = proto_rpr(P[kind])
        for text, bold, hl in runs:
            rpr = copy.deepcopy(base)
            if color:
                c = rpr.find(qn("w:color"))
                if c is None:
                    c = rpr.makeelement(qn("w:color"), {}); rpr.insert(1 if len(rpr) else 0, c)
                c.attrib.clear(); c.set(qn("w:val"), color)
            if size:
                sized(rpr, size)
            if bold and rpr.find(qn("w:b")) is None:
                rpr.insert(1 if len(rpr) else 0, rpr.makeelement(qn("w:b"), {}))
                rpr.insert(2 if len(rpr) > 1 else 1, rpr.makeelement(qn("w:bCs"), {}))
            if hl:
                h = rpr.makeelement(qn("w:highlight"), {qn("w:val"): "yellow"})
                sz = rpr.find(qn("w:sz"))
                (sz.addprevious(h) if sz is not None else rpr.append(h))
            run(p, rpr, text)
        return add(p)

    def runs_of(par):
        out_ = [(r.text, bool(r.bold), r.font.highlight_color is not None) for r in par.runs if r.text]
        if out_:
            joined = "".join(x[0] for x in out_)
            fixed = fix(joined)
            if fixed != joined:
                out_ = [(fixed, out_[0][1], any(x[2] for x in out_))]
        return out_

    def cell_par(txt, hl, header, center, size):
        p = copy.deepcopy(P["body"])
        for ch in list(p):
            if ch.tag != qn("w:pPr"):
                p.remove(ch)
        ppr = ensure_ppr(p)
        for e in list(ppr):
            if e.tag in (qn("w:tabs"), qn("w:ind"), qn("w:spacing"), qn("w:jc"), qn("w:numPr"), qn("w:pStyle")):
                ppr.remove(e)
        ppr_child(ppr, "w:spacing").attrib.update({qn("w:after"): "0", qn("w:line"): "240", qn("w:lineRule"): "auto"})
        if center:
            ppr_child(ppr, "w:jc").set(qn("w:val"), "center")
        rpr = proto_rpr(P["body"]); sized(rpr, size)
        if header:
            for e in list(rpr):
                if e.tag == qn("w:color"):
                    rpr.remove(e)
            rpr.insert(1 if len(rpr) else 0, rpr.makeelement(qn("w:color"), {qn("w:val"): "FFFFFF"}))
            rpr.insert(1, rpr.makeelement(qn("w:bCs"), {})); rpr.insert(1, rpr.makeelement(qn("w:b"), {}))
        if hl:
            rpr.find(qn("w:sz")).addprevious(rpr.makeelement(qn("w:highlight"), {qn("w:val"): "yellow"}))
        run(p, rpr, txt)
        return p

    def make_table(st, gantt=False):
        rows, ncol = st.rows, len(st.columns)
        if TBL0 is not None:
            t = copy.deepcopy(TBL0)
            for ch in list(t):
                if ch.tag != qn("w:tblPr"):
                    t.remove(ch)
            tblPr = t.find(qn("w:tblPr"))
        else:
            t = body.makeelement(qn("w:tbl"), {}); tblPr = t.makeelement(qn("w:tblPr"), {}); t.append(tblPr)
            tblPr.append(tblPr.makeelement(qn("w:bidiVisual"), {}))
            bd = tblPr.makeelement(qn("w:tblBorders"), {})
            for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
                bd.append(bd.makeelement(qn("w:" + side), {qn("w:val"): "single", qn("w:sz"): "8", qn("w:space"): "0", qn("w:color"): head_fill}))
            tblPr.append(bd)
        for e in tblPr.findall(qn("w:tblInd")):
            tblPr.remove(e)
        tw = tblPr.find(qn("w:tblW"))
        if tw is None:
            tw = tblPr.makeelement(qn("w:tblW"), {}); tblPr.append(tw)
        tw.set(qn("w:w"), str(TOTAL_W)); tw.set(qn("w:type"), "dxa")
        if gantt:
            first_w = int(TOTAL_W * 0.25)
            widths = [first_w] + [int((TOTAL_W - first_w) / (ncol - 1))] * (ncol - 1)
        else:
            lens = [max(4, min(40, max(len(r.cells[i].text) for r in rows))) for i in range(ncol)]
            widths = [int(TOTAL_W * l / sum(lens)) for l in lens]
        grid = t.makeelement(qn("w:tblGrid"), {})
        for w in widths:
            grid.append(grid.makeelement(qn("w:gridCol"), {qn("w:w"): str(w)}))
        t.append(grid)
        hsz, bsz = (24, 22) if ncol >= 5 else (30, 28)
        for ri, row in enumerate(rows):
            tr = t.makeelement(qn("w:tr"), {})
            if ri == 0:
                trpr = tr.makeelement(qn("w:trPr"), {}); trpr.append(trpr.makeelement(qn("w:tblHeader"), {})); tr.append(trpr)
            seen = []          # keep the lxml proxies alive so `is` works for merged cells
            for ci, cell in enumerate(row.cells):
                if any(cell._tc is x for x in seen):
                    continue
                seen.append(cell._tc)
                tc = tr.makeelement(qn("w:tc"), {}); tcpr = tc.makeelement(qn("w:tcPr"), {})
                tcpr.append(tcpr.makeelement(qn("w:tcW"), {qn("w:w"): str(widths[ci]), qn("w:type"): "dxa"}))
                shd = cell._tc.find(".//" + qn("w:shd"))
                src_fill = shd.get(qn("w:fill")) if shd is not None else None
                fill = None
                if ri == 0:
                    fill = head_fill
                elif gantt:
                    col = GANTT[(ri - 1) % len(GANTT)]
                    fill = col if (ci == 0 or (src_fill and src_fill not in ("FFFFFF", "auto"))) else "F9F9F9"
                elif src_fill and src_fill not in ("FFFFFF", "auto"):
                    fill = src_fill            # keep status indicators coloured in the draft
                if fill:
                    tcpr.append(tcpr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): fill}))
                tcpr.append(tcpr.makeelement(qn("w:vAlign"), {qn("w:val"): "center"}))
                tc.append(tcpr)
                paras = cell.paragraphs or []
                items = [(fix(pp.text), any(r.font.highlight_color is not None for r in pp.runs)) for pp in paras] or [("", False)]
                for txt, hl in items:
                    tc.append(cell_par(txt, hl, ri == 0, ri == 0 or gantt or len(txt) < 14, hsz if ri == 0 else bsz))
                tr.append(tc)
            t.append(tr)
        add(t)
        sp = copy.deepcopy(P["body"])
        for ch in list(sp):
            if ch.tag != qn("w:pPr"):
                sp.remove(ch)
        SPACERS.append(add(sp))

    # ---------- cover ----------
    cv = cfg.get("cover", {})
    hfont = cfg.get("heading_font")          # e.g. "DIN Next LT Arabic" on the cover and main headings

    def set_font(p, font):
        for rf in p.iter(qn("w:rFonts")):
            for a in ("ascii", "hAnsi", "cs", "eastAsia"):
                rf.set(qn("w:" + a), font)

    def cover_p(text, color=None, size=None):
        p = make_p("cover", [(text, False, False)] if text else [], color=color, size=size, center=True)
        if cv.get("line"):
            sp = ppr_child(ensure_ppr(p), "w:spacing"); sp.attrib.clear()
            sp.set(qn("w:line"), str(cv["line"])); sp.set(qn("w:lineRule"), "auto")
        if hfont:
            set_font(p, hfont)
        return p

    for _ in range(int(cv.get("top_space", 0))):
        cover_p("")
    cover_p(cv.get("title", "العرض الفني لمشروع"))
    for ln in cv.get("lines", []):
        if ln.get("space_before"):
            cover_p("")
        cover_p(ln["text"], ln.get("color"), ln.get("size"))

    # ---------- body ----------
    info_title = cfg.get("info_section", "معلومات المشروع")
    safety_title = cfg.get("safety_heading", "خطة السلامة")
    started = bool(cfg.get("keep_draft_cover"))
    safety = in_info = False
    pending_pb = True
    for el in src.element.body.iterchildren():
        if el.tag == qn("w:p"):
            par = Paragraph(el, src)
            style, text = par.style.name, par.text.strip()
            if not started:
                if style == "Heading 1":
                    started = True
                else:
                    continue
            if not text:
                if any(b.get(qn("w:type")) == "page" for b in el.iter(qn("w:br"))):
                    pending_pb = True
                continue
            pb = pending_pb or bool(par.paragraph_format.page_break_before)
            pending_pb = False
            if style == "Heading 1":
                safety = text.startswith(safety_title)
                in_info = text.startswith(info_title)
                h = make_p("h1", [(fix(text), False, False)], pb=pb)
                if hfont:
                    set_font(h, hfont)
            elif style.startswith("Heading"):
                make_p("h2s" if safety else "h2", [(fix(text), False, False)], pb=pb)
            elif style.startswith("List"):
                make_p("bul", runs_of(par), pb=pb)
            else:
                runs = runs_of(par)
                if runs and all(b for _, b, _ in runs):
                    make_p("red", [(t, False, h) for t, _, h in runs], pb=pb)
                else:
                    make_p("body", runs, pb=pb)
        elif el.tag == qn("w:tbl") and started:
            st = Table(el, src)
            if in_info and len(st.columns) == 2:
                rows = [(r.cells[0].text.strip(), r.cells[1].text.strip()) for r in st.rows[1:]]
                info = [tuple(x) for x in cfg.get("info_prepend", [])] + rows + [tuple(x) for x in cfg.get("info_append", [])]
                for k, v in info:
                    make_p("arrow", [(k, False, False)])
                    v = fix(v)
                    make_p("body", [(v, False, "TO BE CONFIRMED" in v)], ind_right=360)
                in_info = False
                continue
            hdr = [c.text.strip() for c in st.rows[0].cells]
            is_gantt = len(hdr) >= 4 and all(re.fullmatch(r"[^\d\s]{0,2}\d{1,3}(-\d{1,3})?", h.strip("‪‬")) for h in hdr[1:])
            make_table(st, gantt=is_gantt)

    for note in cfg.get("notes", []):
        make_p("bul", [(note, False, False)])

    missing = insert_illustrations(tpl, body, cfg, make_p) if cfg.get("illustrations") else []

    n_tbc = sum(t.text.count("TO BE CONFIRMED") for t in body.iter(qn("w:t")) if t.text and "موضعاً بعلامة" not in t.text)
    for t in body.iter(qn("w:t")):
        if t.text and "موضعاً بعلامة TO BE CONFIRMED" in t.text:
            t.text = re.sub(r"^\d+", str(n_tbc), t.text)

    # drop template body images that are no longer referenced
    used = set(re.findall(r'r:(?:embed|id|link)="([^"]+)"', tpl.element.xml))
    for rid, rel in list(tpl.part.rels.items()):
        if rel.reltype.endswith("/image") and rid not in used:
            del tpl.part.rels[rid]
    if cfg.get("title"):
        tpl.core_properties.title = cfg["title"]
    tpl.save(out)
    return n_tbc, missing


def _key(s):
    """Loose text key: no spaces, colons, dashes, tatweel or bidi marks; Latin lower-cased, umlauts folded."""
    s = s.lower().replace("ü", "u").replace("ö", "o").replace("ä", "a")
    return re.sub(r"[\s:：\-—–_ـ()‎‏‪-‮]", "", s)


def insert_illustrations(doc, body, cfg, make_p):
    """Insert approved illustrations from a library manifest (illustrations.json).

    Each item goes before the first top-level paragraph whose text starts with item["before"];
    equipment photos fill a new column in the table that lists the equipment.
    Returns the anchors / files that were not found (reported, never fatal)."""
    from docx.shared import Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.table import Table as DTable, _Cell
    from docx.oxml.ns import qn
    man_path = os.path.expandvars(cfg["illustrations"])
    lib = os.path.dirname(os.path.abspath(man_path))
    man = json.load(open(man_path, encoding="utf-8"))
    missing = []
    tops = [el for el in body.iterchildren() if el.tag == qn("w:p")]

    def text_of(el):
        return "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()

    def pic(path, width=None, height=None):
        par = doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        kw = {"width": Cm(width)} if width else {"height": Cm(height)}
        par.add_run().add_picture(path, **kw)
        return par._p

    for item in man.get("items", []):
        k = _key(item["before"])
        anchor = next((el for el in tops if _key(text_of(el)).startswith(k)), None)
        if anchor is None:
            missing.append("anchor: " + item["before"]); continue
        els = []
        if item.get("heading"):
            els.append(make_p("h2", [(item["heading"], False, False)]))
        for name, w in item.get("images", []):
            f = os.path.join(lib, name)
            if os.path.exists(f):
                els.append(pic(f, width=w))
            else:
                missing.append("file: " + name)
        for el in els:
            anchor.addprevious(el)

    # equipment photos column
    eq_dir = os.path.join(lib, man.get("equipment_dir", ""))
    if man.get("equipment_dir") and os.path.isdir(eq_dir):
        photos = {_key(os.path.splitext(n)[0]): os.path.join(eq_dir, n) for n in os.listdir(eq_dir)}
        for tbl_el in body.iterchildren(qn("w:tbl")):
            t = DTable(tbl_el, doc)
            rows = t.rows
            hits = [any(_key(c.text) in photos for c in r.cells) for r in rows[1:]]
            if not rows or not any(hits):
                continue
            grid = tbl_el.find(qn("w:tblGrid"))
            cols = grid.findall(qn("w:gridCol"))
            new_w = 2300
            total = sum(int(c.get(qn("w:w"))) for c in cols)
            for c in cols:
                c.set(qn("w:w"), str(int(int(c.get(qn("w:w"))) * (total - new_w) / total)))
            gc = copy.deepcopy(cols[-1]); gc.set(qn("w:w"), str(new_w)); grid.append(gc)
            for ri, row in enumerate(rows):
                tcs = row._tr.findall(qn("w:tc"))
                for tc, gcol in zip(tcs, cols):
                    w = tc.find(qn("w:tcPr") + "/" + qn("w:tcW"))
                    if w is not None:
                        w.set(qn("w:w"), gcol.get(qn("w:w"))); w.set(qn("w:type"), "dxa")
                last = tcs[-1]
                tc = copy.deepcopy(last)
                w = tc.find(qn("w:tcPr") + "/" + qn("w:tcW"))
                if w is not None:
                    w.set(qn("w:w"), str(new_w)); w.set(qn("w:type"), "dxa")
                ps = tc.findall(qn("w:p"))
                for p_ in ps[1:]:
                    tc.remove(p_)
                for r_ in ps[0].findall(qn("w:r")):
                    ps[0].remove(r_)
                row._tr.append(tc)
                par = _Cell(tc, t).paragraphs[0]
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if ri == 0:
                    hr = copy.deepcopy(last.find(".//" + qn("w:r")))
                    hr.find(qn("w:t")).text = man.get("equipment_header", "صورة المعدة")
                    par._p.append(hr)
                else:
                    f = next((photos[_key(c.text)] for c in row.cells if _key(c.text) in photos), None)
                    if f:
                        par.add_run().add_picture(f, height=Cm(man.get("equipment_height_cm", 1.5)))
                    else:
                        missing.append("equipment photo: " + row.cells[1].text.strip())
            break
    return missing


if __name__ == "__main__":
    main()
