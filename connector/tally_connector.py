"""LedgerSync Connector: Tally wale PC par chalayein. Sirf Python chahiye (koi package nahi)."""
import json, time, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

CFG = Path.home() / "ledgersync.json"
TALLY = "http://localhost:9000"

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

def push(b):
    s, co, gst = b["supplier_name"], b.get("target_company", ""), b.get("supplier_gstin", "")
    masters = ledger(s, "Sundry Creditors", "<ISBILLWISEON>Yes</ISBILLWISEON>" + (f"<PARTYGSTIN>{escape(gst)}</PARTYGSTIN>" if gst else ""))
    masters += ledger("Purchase", "Purchase Accounts") + "".join(ledger(t, "Duties & Taxes") for t in ("CGST", "SGST", "IGST")) + ledger("Round Off", "Indirect Expenses")
    call(TALLY, envelope("All Masters", co, masters))
    lines = entry(s, b["grand_total"]) + entry("Purchase", -b["taxable_value"])
    lines += "".join(entry(n, -b[k]) for n, k in (("CGST", "cgst"), ("SGST", "sgst"), ("IGST", "igst"), ("Round Off", "round_off")) if b.get(k))
    res = call(TALLY, envelope("Vouchers", co,
        f'<VOUCHER VCHTYPE="Purchase" ACTION="Create" OBJVIEW="Accounting Voucher View"><DATE>{b["tally_date"]}</DATE><VOUCHERTYPENAME>Purchase</VOUCHERTYPENAME>'
        f'<REFERENCE>{escape(b["invoice_no"])}</REFERENCE><PARTYLEDGERNAME>{escape(s)}</PARTYLEDGERNAME><PERSISTEDVIEW>Accounting Voucher View</PERSISTEDVIEW>{lines}</VOUCHER>'))
    if "<CREATED>1</CREATED>" in res and "<LINEERROR>" not in res:
        return True, ""
    return False, (res.split("<LINEERROR>")[-1].split("</LINEERROR>")[0] if "<LINEERROR>" in res else "Tally ne voucher nahi banaya")[:300]

def main():
    cfg = json.loads(CFG.read_text()) if CFG.exists() else {}
    if not cfg.get("key"):
        cfg = {"url": input("Website link (https://...onrender.com): ").strip().rstrip("/"), "key": input("License key: ").strip().upper()}
        CFG.write_text(json.dumps(cfg))
    if not cfg["url"].startswith("https://"):
        CFG.unlink()
        raise SystemExit("Link https:// se shuru hona chahiye. Dobara chalayein.")
    h = {"x-license-key": cfg["key"], "content-type": "application/json"}
    done = cfg.setdefault("done", {})  # bhej diye gaye bills, taaki dobara entry na ho
    print("Connector chalu hai. TallyPrime khula rakhein.")
    while True:
        try:
            for b in json.loads(call(cfg["url"] + "/api/agent/pending", headers=h)):
                if b["_id"] not in done:
                    try:
                        done[b["_id"]] = push(b)
                    except TimeoutError:
                        done[b["_id"]] = (False, "Tally timeout: retry se pehle Tally mein check karein")
                    CFG.write_text(json.dumps(cfg))
                ok, err = done[b["_id"]]
                call(cfg["url"] + "/api/agent/result", json.dumps({"id": b["_id"], "ok": ok, "error": err}).encode(), h)
                if not ok:
                    done.pop(b["_id"])
                    CFG.write_text(json.dumps(cfg))
                print(b["invoice_no"], "synced" if ok else "error: " + err)
        except Exception as e:
            print("Intezaar:", e)
        time.sleep(10)

if __name__ == "__main__":
    main()
