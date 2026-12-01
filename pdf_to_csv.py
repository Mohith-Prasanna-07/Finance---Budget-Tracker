"""pdf_to_csv.py - turn bank/card statement PDFs into CSVs the Budget Tracker can import.

Runs locally (no network). Needs:  pip install pypdf
Usage:   python pdf_to_csv.py [pdf_folder] [out_folder]
         (defaults: this folder, and a "csv-for-import" subfolder)

Recognised layouts (by file name / text):
  eStmt_*.pdf                    -> bofa_checking.csv   (Date, Description, Amount)   negative = money out
  *-list.pdf / *-list 1.pdf      -> chase_prime.csv     (Transaction Date, Description, Amount)  purchases negative
  *Discover it card statement*   -> discover.csv        (Trans. Date, Description, Amount, Category)  charges positive
  Apple Card Statement - *.pdf   -> apple_card.csv      (Transaction Date, Description, Amount (USD)) charges positive
Each card's purchases are checked against the statement's own "Purchases" total and printed at the end.
In the app: Import tab -> pick each CSV once; the column mapping is remembered per source.
"""
import sys, re, csv, os, glob, datetime as dt
from pypdf import PdfReader
here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else here
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, 'csv-for-import')
os.makedirs(out, exist_ok=True)
def text(path):
    return "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
money = lambda s: float(s.replace("$","").replace(",","").replace("+","").strip())
AMT = r"-?\$?[\d,]+\.\d\d"
rows = {"bofa":[], "chase":[], "discover":[], "apple":[]}
checks = []

def year_for(mm, end):            # statement spans a year boundary -> pick right year
    return end.year - (1 if mm > end.month else 0)

for f in sorted(glob.glob(os.path.join(src, "*.pdf"))):
    t = text(f); lines = [l.strip() for l in t.splitlines()]
    name = os.path.basename(f)
    # ---------- BofA checking ----------
    if name.startswith("eStmt"):
        sec = None; cur = None
        for l in lines:
            if l.startswith("Deposits and other additions"): sec="d"; continue
            if l.startswith("Withdrawals and other subtractions"): sec="w"; continue
            if l.startswith("Service fees"): sec="f"; continue
            if l.startswith("Total "): cur=None; continue
            m = re.match(r"(\d\d/\d\d/\d\d)\s+(.*)$", l)
            if sec and m:
                mm = re.match(r"(.*?)\s+(-?[\d,]+\.\d\d)$", m.group(2))
                d = dt.datetime.strptime(m.group(1), "%m/%d/%y").date()
                if mm: rows["bofa"].append([d, mm.group(1), money(mm.group(2))]); cur=None
                else: cur=[d, m.group(2)]
                continue
            if cur:
                mm = re.match(r"(.*?)\s*(-?[\d,]+\.\d\d)$", l)
                if mm and re.fullmatch(r"-?[\d,]+\.\d\d", l.strip()):
                    rows["bofa"].append([cur[0], re.sub(r"\s+"," ",cur[1]), money(l)]); cur=None
                elif re.match(r"(.*?)\s+(-?[\d,]+\.\d\d)$", l) and sec=="f":
                    pass
                else: cur[1] += " " + l
        # fee rows: description spans 2 lines then amount -> handled by cur
    # ---------- Chase ----------
    elif re.search(r"list( 1)?\.pdf$", name):
        m = re.search(r"Opening/Closing Date\s+(\d\d/\d\d/\d\d)\s*-\s*(\d\d/\d\d/\d\d)", t)
        end = dt.datetime.strptime(m.group(2), "%m/%d/%y").date()
        inside=False; tot=0; n0=len(rows["chase"])
        clines=[]
        for pg in PdfReader(f).pages:
            its=[]
            pg.extract_text(visitor_text=lambda tx,cm,tm,fd,fs: its.append((round(tm[5]),tm[4],tx.strip())) if tx.strip() else None)
            for y,x,tx in sorted(its,key=lambda i:(-i[0],i[1])): clines.append(tx)
        for l in clines:
            if l.startswith("ACCOUNT ACTIVITY"): inside=True; continue
            if inside and re.match(r"(2026\s+Totals|INTEREST CHARGES)", l): inside=False
            if not inside: continue
            m2 = re.match(r"(\d\d)/(\d\d)\s+(.*?)\s+(-?[\d,]+\.\d\d)$", l)
            if m2:
                d = dt.date(year_for(int(m2.group(1)), end), int(m2.group(1)), int(m2.group(2)))
                a = money(m2.group(4)); rows["chase"].append([d, m2.group(3), -a])  # Chase CSV: purchases negative
                tot += a
        pm = re.search(r"Purchases\s+\+\$([\d,\.]+)", t); 
        checks.append((name, "chase", round(sum(-r[2] for r in rows["chase"][n0:] if r[2]<0),2), pm.group(1) if pm else "?"))
    # ---------- Discover ----------
    elif name.startswith("2026") and "Discover" in name:
        m = re.search(r"(\d\d/\d\d/\d{4})\s*-\s*(\d\d/\d\d/\d{4})", t)
        end = dt.datetime.strptime(m.group(2), "%m/%d/%Y").date()
        n0=len(rows["discover"])
        for li,l in enumerate(lines):
            if re.match(r"\d\d/\d\d\s+\S", l) and not re.search(r"-?\$[\d,]+\.\d\d$", l):
                for nxt in lines[li+1:li+3]:           # wrapped row: amount on a following line
                    if re.search(r"-?\$[\d,]+\.\d\d$", nxt) and not re.match(r"\d\d/\d\d", nxt):
                        l = l + " " + nxt; break
            m2 = re.match(r"(\d\d)/(\d\d)\s+(.*?)\s+(-?\$[\d,]+\.\d\d)$", l)
            if m2 and "Cashback" not in l:
                d = dt.date(year_for(int(m2.group(1)), end), int(m2.group(1)), int(m2.group(2)))
                desc = m2.group(3); cat = ""
                cm = re.match(r"(.*?)\s+(Services|Merchandise|Supermarkets|Restaurants|Travel/Entertainment|Gasoline|Government Services|Medical Services|Education|Automotive|Home Improvement|Hotels|Airlines|Warehouse Clubs)$", desc)
                if cm: desc, cat = cm.group(1), cm.group(2)
                rows["discover"].append([d, desc, cat, money(m2.group(4))])
        pm = re.search(r"Purchases\s*\+?\$([\d,\.]+)", t)
        checks.append((name, "discover", round(sum(r[3] for r in rows["discover"][n0:] if r[3]>0),2), pm.group(1) if pm else "?"))
    # ---------- Apple Card ----------
    elif name.startswith("Apple Card"):
        n0 = len(rows["apple"])
        i = 0; grp = None; groups = []
        started = False
        for l in lines:
            if l == "Payments" : started=True; continue
            if not started: continue
            if re.match(r"Total (Daily Cash|charges)", l) or l.startswith("Total Daily Cash this"): break
            if re.fullmatch(r"\d\d/\d\d/\d{4}", l):
                grp = [dt.datetime.strptime(l, "%m/%d/%Y").date(), []]; groups.append(grp); continue
            if grp is not None: grp[1].append(l)
        for d, ls in groups:
            desc=[]; amts=[]; haspct=False; adj=False
            for l in ls:
                if l.startswith("Daily Cash Adjustment"): adj=True; continue   # reward clawed back on a return: a real charge
                if re.fullmatch(r"-?\d+%", l): haspct = haspct or not adj; continue
                if adj and re.fullmatch(r"-?\$[\d,]+\.\d\d", l.strip()):
                    rows["apple"].append([d, "Daily Cash Adjustment (reward reversed)", money(l)]); adj=False; continue
                if re.fullmatch(r"-?\$[\d,]+\.\d\d", l.strip()): amts.append(money(l)); continue
                if l.startswith("Total ") or l in ("Description","Amount","Date","Daily Cash","Transactions","Payments"): continue
                if len(desc)==0: desc.append(l)
            if not amts or not desc: continue
            a = amts[1] if (haspct and len(amts)>1) else amts[0]
            rows["apple"].append([d, desc[0], a])
        # check: net charges/returns must equal the statement's own "Total charges, credits and returns"
        am = re.search(r"Total charges, credits and returns\s*\$?([\d,\.]+)", t)
        checks.append((name, "apple", round(sum(r[2] for r in rows["apple"][n0:] if "ACH Deposit" not in r[1]),2), am.group(1) if am else "?"))

def uniq(rs):
    seen=set(); o=[]
    for r in rs:
        k=tuple(r)
        if k in seen and False: continue
        o.append(r)
    return sorted(o, key=lambda r:r[0])
def wr(fn, header, rs, fmt):
    with open(os.path.join(out, fn), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(header)
        for r in uniq(rs): w.writerow(fmt(r))
wr("bofa_checking.csv", ["Date","Description","Amount","Running Bal."], rows["bofa"], lambda r:[r[0].strftime("%m/%d/%Y"), r[1], f"{r[2]:.2f}", ""])
wr("chase_prime.csv", ["Transaction Date","Description","Amount"], rows["chase"], lambda r:[r[0].strftime("%m/%d/%Y"), r[1], f"{r[2]:.2f}"])
wr("discover.csv", ["Trans. Date","Description","Amount","Category"], rows["discover"], lambda r:[r[0].strftime("%m/%d/%Y"), r[1], f"{r[3]:.2f}", r[2]])
wr("apple_card.csv", ["Transaction Date","Description","Amount (USD)"], rows["apple"], lambda r:[r[0].strftime("%m/%d/%Y"), r[1], f"{r[2]:.2f}"])
for k,v in rows.items(): print(k, len(v))
for c in checks: print(c)
