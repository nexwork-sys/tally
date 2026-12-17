"""LedgerSync Connector: Tally wale PC par chalayein. Sirf Python chahiye (koi package nahi)."""
import json, re, time, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr, unescape

CFG = Path.home() / "ledgersync.json"
TALLY = "http://127.0.0.1:9000"

def call(url, data=None, headers={}):
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=60) as r:
        return r.read().decode("utf-8", "ignore")

def envelope(report, company, body):
    sv = f"<STATICVARIABLES><SVCURRENTCOMPANY>{escape(company)}</SVCURRENTCOMPANY></STATICVARIABLES>" if company else ""
    return (f"<ENVELOPE><HEADER><TALLYREQUEST>Import Data</TALLYREQUEST></HEADER><BODY><IMPORTDATA><REQUESTDESC><REPORTNAME>{report}</REPORTNAME>{sv}"
            f'</REQUESTDESC><REQUESTDATA><TALLYMESSAGE xmlns:UDF="TallyUDF">{body}</TALLYMESSAGE></REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>').encode()

def ledger(name, parent, extra=""):
    return f'<LEDGER NAME={quoteattr(name)} ACTION="Create"><NAME>{escape(name)}</NAME><PARENT>{escape(parent)}</PARENT>{extra}</LEDGER>'

def entry(name, amount):  # amount < 0 means debit
    return (f"<ALLLEDGERENTRIES.LIST><LEDGERNAME>{escape(name)}</LEDGERNAME><ISDEEMEDPOSITIVE>{'Yes' if amount < 0 else 'No'}</ISDEEMEDPOSITIVE>"
            f"<AMOUNT>{amount:.2f}</AMOUNT></ALLLEDGERENTRIES.LIST>")

def query(company, name, kind, fetch, extra="", formula="", dates=""):
    sv = "<SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>" + (f"<SVCURRENTCOMPANY>{escape(company)}</SVCURRENTCOMPANY>" if company else "")
    if dates:
        sv += f'<SVFROMDATE TYPE="Date">{dates}</SVFROMDATE><SVTODATE TYPE="Date">{dates}</SVTODATE>'
    return call(TALLY, (f"<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>{name}</ID></HEADER>"
        f'<BODY><DESC><STATICVARIABLES>{sv}</STATICVARIABLES><TDL><TDLMESSAGE><COLLECTION NAME="{name}"><TYPE>{kind}</TYPE><FETCH>{fetch}</FETCH>{extra}</COLLECTION>'
        f"{formula}</TDLMESSAGE></TDL></DESC></BODY></ENVELOPE>").encode())

def plain(s):
    return unescape(s, {"&quot;": '"', "&apos;": "'"}).strip().casefold()

def tag(xml, name):
    m = re.search(rf"<{name}(?: [^>]*)?>([^<]*)</{name}>", xml)
    return m.group(1).strip() if m else ""

def failure(res):
    return (tag(res, "LINEERROR") or "Tally ne entry accept nahi ki. Company, date aur ledger check karein.")[:300]

def same_voucher(b, co):
    # galat company ya galat voucher ko kabhi na chhedein
    res = query(co, "LSVch", "Voucher", "Reference, PartyLedgerName, MasterId", "<FILTERS>LSById</FILTERS>",
                f'<SYSTEM TYPE="Formulae" NAME="LSById">$MasterId = {int(b["vch_id"])}</SYSTEM>', b["synced_date"])
    return plain(tag(res, "REFERENCE")) == plain(escape(b["synced_ref"])) and plain(tag(res, "PARTYLEDGERNAME")) == plain(escape(b["synced_party"]))

def push(b):
    s, co, gst, vid = b["supplier_name"], b.get("target_company", ""), b.get("supplier_gstin", ""), b.get("vch_id", "")
    if vid and not same_voucher(b, co):
        return False, "Tally mein ye voucher match nahi hua. Sahi company kholein ya haath se check karein.", ""
    head = f' DATE="{b["synced_date"]}" TAGNAME="MASTERID" TAGVALUE="{int(vid)}"' if vid else ""
    if b.get("op") == "delete":
        res = call(TALLY, envelope("Vouchers", co, f'<VOUCHER{head} VCHTYPE="Purchase" ACTION="Delete"><VOUCHERTYPENAME>Purchase</VOUCHERTYPENAME></VOUCHER>'))
        return (True, "", vid) if tag(res, "DELETED") == "1" else (False, failure(res), "")
    have = {plain(n) for n in re.findall(r'<LEDGER NAME="([^"]*)"', query(co, "LSLed", "Ledger", "Name"))}
    want = [(s, "Sundry Creditors", "<ISBILLWISEON>Yes</ISBILLWISEON>" + (f"<PARTYGSTIN>{escape(gst)}</PARTYGSTIN>" if gst else "")),
            ("Purchase", "Purchase Accounts", ""), ("CGST", "Duties &amp; Taxes", ""), ("SGST", "Duties &amp; Taxes", ""),
            ("IGST", "Duties &amp; Taxes", ""), ("Round Off", "Indirect Expenses", "")]
    # sirf jo ledger nahi hai wahi banayein, purane ledger overwrite na hon
    masters = "".join(ledger(n, unescape(p), x) for n, p, x in want if plain(escape(n)) not in have)
    if masters:
        call(TALLY, envelope("All Masters", co, masters))
    lines = entry(s, b["grand_total"]) + entry("Purchase", -b["taxable_value"])
    lines += "".join(entry(n, -b[k]) for n, k in (("CGST", "cgst"), ("SGST", "sgst"), ("IGST", "igst"), ("Round Off", "round_off")) if b.get(k))
    res = call(TALLY, envelope("Vouchers", co,
        f'<VOUCHER{head} VCHTYPE="Purchase" ACTION="{"Alter" if vid else "Create"}" OBJVIEW="Accounting Voucher View"><DATE>{b["tally_date"]}</DATE><VOUCHERTYPENAME>Purchase</VOUCHERTYPENAME>'
        f'<REFERENCE>{escape(b["invoice_no"])}</REFERENCE><PARTYLEDGERNAME>{escape(s)}</PARTYLEDGERNAME><PERSISTEDVIEW>Accounting Voucher View</PERSISTEDVIEW>{lines}</VOUCHER>'))
    if tag(res, "ALTERED" if vid else "CREATED") == "1" and "<LINEERROR>" not in res:
        return True, "", vid or tag(res, "LASTVCHID")
    return False, failure(res), ""

def tally_up():
    try:
        call(TALLY)
        return True
    except Exception:
        return False

def setup():
    while True:
        url = input("Website link (https://...onrender.com): ").strip().split("#")[0].rstrip("/")
        key = input("License key: ").strip().upper()
        if url.startswith("https://"):
            try:
                call(url + "/api/login", json.dumps({"key": key}).encode(), {"content-type": "application/json"})
                return {"url": url, "key": key}
            except Exception as e:
                print("Nahi juda:", e)
        print("Link ya key galat hai, dobara daalein.")

def main():
    cfg = json.loads(CFG.read_text()) if CFG.exists() else {}
    if not cfg.get("key"):
        cfg = setup()
        CFG.write_text(json.dumps(cfg))
    h = {"x-license-key": cfg["key"], "content-type": "application/json", "x-agent": "2"}
    done = cfg.setdefault("done", {})  # ho chuke kaam, taaki dobara entry na ho
    print(f"Connector chalu hai. Setting badalni ho to ye file delete karein: {CFG}")
    last = None
    while True:
        try:
            up = tally_up()
            if up != last:
                print("Tally juda hua hai." if up else "Tally nahi mila: TallyPrime kholein, port 9000 ON karein.")
                last = up
            h["x-tally"] = "ok" if up else "off"
            for b in json.loads(call(cfg["url"] + "/api/agent/pending", headers=h)):
                job = f'{b["_id"]}:{b.get("rev", 0)}'
                if job not in done:
                    try:
                        r = push(b)
                    except TimeoutError:
                        r = (False, "Tally timeout: retry se pehle Tally mein check karein", "")
                    except Exception as e:
                        r = (False, f"Tally error: {e}", "")
                    done[job] = r
                    CFG.write_text(json.dumps(cfg))
                ok, err, vid = done[job]
                call(cfg["url"] + "/api/agent/result", json.dumps({"id": b["_id"], "rev": b.get("rev", 0), "ok": ok, "error": err, "vch_id": vid}).encode(), h)
                if not ok:
                    done.pop(job)
                    CFG.write_text(json.dumps(cfg))
                print(b["invoice_no"], "ho gaya" if ok else "error: " + err)
        except Exception as e:
            print("Intezaar:", e)
        time.sleep(10)

if __name__ == "__main__":
    main()
