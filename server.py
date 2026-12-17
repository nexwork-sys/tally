import os, re, json, time, hmac, base64, hashlib, secrets
from datetime import datetime, timezone
from pathlib import Path
from bson import ObjectId
from dotenv import load_dotenv
from fastapi import FastAPI, Header, Request, HTTPException, UploadFile, File, Body, Depends
from fastapi.responses import FileResponse
from pymongo import MongoClient, ReturnDocument

load_dotenv()
ROOT = Path(__file__).parent
db = MongoClient(os.environ["MONGO_URI"])["tally_saas"]
ADMIN = os.environ["ADMIN_PASSWORD"]
SECRET = os.environ["SECRET_KEY"].encode()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
PACKS = [{"bills": b, "price": p} for b, p in ((20, 1200), (50, 2750), (100, 5000), (250, 11250), (500, 20000))]
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
now = lambda: datetime.now(timezone.utc)
hits = {}

def limit(req, name, n, secs=900):
    ip = req.headers.get("cf-connecting-ip") or req.headers.get("x-forwarded-for", req.client.host).split(",")[0]
    for k in ((name, ip), (name, "*")):
        hits[k] = [t for t in hits.get(k, []) if t > time.time() - secs]
        if len(hits[k]) >= (n if k[1] != "*" else n * 20):
            raise HTTPException(429, "Bahut zyada koshish. Thodi der baad try karein.")
        hits[k].append(time.time())

def sign(sub):
    p = base64.urlsafe_b64encode(json.dumps([sub, time.time() + 43200]).encode()).decode()
    return p + "." + hmac.new(SECRET, p.encode(), hashlib.sha256).hexdigest()

def subject(req):
    try:
        p, s = req.headers["authorization"].removeprefix("Bearer ").split(".")
        assert hmac.compare_digest(s, hmac.new(SECRET, p.encode(), hashlib.sha256).hexdigest())
        sub, exp = json.loads(base64.urlsafe_b64decode(p))
        assert exp > time.time()
        return sub
    except Exception:
        raise HTTPException(401, "Dobara login karein.")

def active(key):
    c = db.clients.find_one({"license_key": key, "status": "active"})
    if not c:
        raise HTTPException(403, "License galat hai ya band hai. Admin se baat karein.")
    return c

def client(req: Request):
    return active(subject(req).removeprefix("c:"))

def admin(req: Request):
    if subject(req) != "admin":
        raise HTTPException(403, "Sirf admin.")

def agent(req: Request):
    limit(req, "agent", 600)
    return active(req.headers.get("x-license-key", "").strip().upper())

def out(d):
    return {k: str(v) if isinstance(v, (ObjectId, datetime)) else v for k, v in d.items() if k != "result"}

def oid(i):
    if not ObjectId.is_valid(i):
        raise HTTPException(404, "Nahi mila.")
    return ObjectId(i)

def text(b, k, n=200):
    return str(b.get(k) or "").strip()[:n]

def settings():
    return db.settings.find_one({"_id": "main"}) or {}

# ---------- public ----------
@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")

@app.get("/api/public")
def public():
    s = settings()
    return {"packs": s.get("packs", PACKS),
            "contact": {k: s.get(k) or os.getenv(k.upper(), "") for k in ("whatsapp", "instagram", "gmail")},
            "reviews": [out(r) for r in db.reviews.find({"status": "approved"}).limit(30)]}

@app.post("/api/request")
def new_request(req: Request, b: dict = Body()):
    limit(req, "request", 5)
    d = {k: text(b, k, 500) for k in ("name", "business", "phone", "email", "pack", "message")}
    if not d["name"] or not (d["phone"] or d["email"]):
        raise HTTPException(400, "Naam aur phone ya email zaroori hai.")
    db.requests.insert_one({**d, "status": "new", "created_at": now()})
    return {"ok": True}

@app.post("/api/review")
def new_review(req: Request, b: dict = Body()):
    limit(req, "review", 3)
    if not text(b, "name") or not text(b, "text"):
        raise HTTPException(400, "Naam aur review likhein.")
    db.reviews.insert_one({"name": text(b, "name", 60), "text": text(b, "text", 500),
                           "rating": min(5, max(1, int(b.get("rating") or 5))), "status": "pending"})
    return {"ok": True}

@app.post("/api/login")
def login(req: Request, b: dict = Body()):
    limit(req, "login", 10)
    if b.get("password"):
        if not hmac.compare_digest(str(b["password"]).encode(), ADMIN.encode()):
            raise HTTPException(401, "Galat password.")
        return {"token": sign("admin")}
    key = text(b, "key").upper()
    active(key)
    return {"token": sign("c:" + key)}

# ---------- client ----------
@app.get("/api/me")
def me(c=Depends(client)):
    bills = db.invoices.find({"license_key": c["license_key"]}).sort("created_at", -1).limit(100)
    return {"name": c.get("client_name"), "key": c["license_key"], "credits": c.get("credits", 0), "online": time.time() - c.get("seen", 0) < 90, "tally_ok": c.get("tally_ok", False), "bills": [out(x) for x in bills]}

def read_bill(data, mime):
    from google import genai
    from google.genai import types
    prompt = """Extract this GST purchase invoice as JSON with keys supplier_name (seller, not buyer), supplier_gstin,
invoice_no, invoice_date (YYYYMMDD), taxable_value, cgst, sgst, igst, round_off, grand_total (numbers).
round_off covers discounts (negative) and freight (positive) so that taxable_value+cgst+sgst+igst+round_off=grand_total."""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"]) ; r = client.models.generate_content(
        model=MODEL, contents=[types.Part.from_bytes(data=data, mime_type=mime), prompt],
        config=types.GenerateContentConfig(response_mime_type="application/json")) 
    d = json.loads(r.text)
    n = {k: float(d.get(k) or 0) for k in ("taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total")}
    if n["grand_total"] <= 0:
        raise ValueError("total not found")
    n["round_off"] = round(n["grand_total"] - n["taxable_value"] - n["cgst"] - n["sgst"] - n["igst"], 2)
    return {**{k: str(d.get(k) or "") for k in ("supplier_name", "supplier_gstin", "invoice_no", "invoice_date")}, **n}

@app.post("/api/extract")
def extract(req: Request, file: UploadFile = File(), c=Depends(client)):
    limit(req, "extract", 100)
    data = file.file.read(10_000_001)
    mime = file.content_type
    if len(data) > 10_000_000 or mime not in ("application/pdf", "image/jpeg", "image/png"):
        raise HTTPException(400, "PDF, JPG ya PNG (10 MB tak) upload karein.")
    key, digest = c["license_key"], hashlib.sha256(data).hexdigest()
    old = db.reads.find_one({"license_key": key, "hash": digest})
    if old:
        return old["result"]  # same file again: free
    # Credit pehle atomically kato, fail ho to wapas
    if not db.clients.find_one_and_update({"_id": c["_id"], "credits": {"$gte": 1}}, {"$inc": {"credits": -1}}):
        raise HTTPException(402, "Bill credits khatam. Recharge request bhejein.")
    try:
        result = read_bill(data, mime)
    except Exception as e:
        db.clients.update_one({"_id": c["_id"]}, {"$inc": {"credits": 1}})
        print("extract failed:", e)
        raise HTTPException(502, str(e)[:250] + chr(32) + "Bill padh nahi paye. Credit nahi kata.")
    db.reads.insert_one({"license_key": key, "hash": digest, "result": result})
    return result

@app.post("/api/commit")
def commit(b: dict = Body(), c=Depends(client)):
    try:
        n = {k: round(float(b.get(k) or 0), 2) for k in ("taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total")}
    except ValueError:
        raise HTTPException(400, "Amount galat hai.")
    if abs(n["grand_total"] - sum(v for k, v in n.items() if k != "grand_total")) >= 0.01 or n["grand_total"] <= 0:
        raise HTTPException(400, "Voucher balance nahi ho raha. Round off check karein.")
    supplier, inv, date = text(b, "supplier_name"), text(b, "invoice_no") or "NA", re.sub(r"\D", "", text(b, "invoice_date"))
    gstin = re.sub(r"[^A-Z0-9]", "", text(b, "supplier_gstin").upper())
    try:
        datetime.strptime(date, "%Y%m%d")
    except ValueError:
        raise HTTPException(400, "Date YYYYMMDD mein likhein.")
    if not supplier or (gstin and len(gstin) != 15):
        raise HTTPException(400, "Supplier naam ya GSTIN check karein.")
    if b.get("edu"):
        date = date[:6] + "01"
    key = c["license_key"]
    old = db.invoices.find_one({"_id": oid(b["id"]), "license_key": key}) if b.get("id") else None
    if b.get("id") and not old:
        raise HTTPException(404, "Bill nahi mila.")
    if old and old["status"] == "synced" and not old.get("vch_id"):
        raise HTTPException(400, "Ye purana voucher hai, ise Tally mein hi badlein.")
    dup = {"license_key": key, "invoice_no": inv, "supplier_name": {"$regex": f"^{re.escape(supplier)}$", "$options": "i"}}
    if old:
        dup["_id"] = {"$ne": old["_id"]}
    if inv != "NA" and not b.get("allow_duplicate") and db.invoices.find_one(dup):
        raise HTTPException(409, "Duplicate: ye invoice pehle se list mein hai.")
    d = {"target_company": text(b, "target_company"), "supplier_name": supplier, "supplier_gstin": gstin,
         "invoice_no": inv, "tally_date": date, **n, "status": "pending" if b.get("push") else "draft", "op": "", "error": ""}
    if not old:
        db.invoices.insert_one({"license_key": key, **d, "rev": 1, "created_at": now()})
        return {"ok": True}
    if old.get("vch_id"):
        d["target_company"] = old.get("target_company", "")  # voucher usi company mein rahega
    if not db.invoices.update_one({"_id": old["_id"], "status": {"$ne": "sending"}}, {"$set": d, "$inc": {"rev": 1}}).matched_count:
        raise HTTPException(409, "Ye bill abhi Tally ja raha hai. Thodi der baad try karein.")
    return {"ok": True}

@app.post("/api/bill/{i}/{action}")
def bill_action(i: str, action: str, c=Depends(client)):
    q = {"_id": oid(i), "license_key": c["license_key"]}
    x = db.invoices.find_one(q)
    if not x:
        raise HTTPException(404, "Bill nahi mila.")
    if x["status"] == "sending":
        raise HTTPException(409, "Ye bill abhi Tally ja raha hai. Thodi der baad try karein.")
    q["status"] = x["status"]
    if action == "push" and x["status"] != "synced":
        db.invoices.update_one(q, {"$set": {"status": "pending", "error": ""}})
    elif action == "delete" and x.get("vch_id"):
        db.invoices.update_one(q, {"$set": {"status": "pending", "op": "delete", "error": ""}, "$inc": {"rev": 1}})
    elif action in ("delete", "forget"):
        db.invoices.delete_one(q)
    return {"ok": True}

@app.post("/api/recharge")
def recharge(b: dict = Body(), c=Depends(client)):
    db.requests.insert_one({"name": c.get("client_name"), "key": c["license_key"], "pack": text(b, "pack"),
                            "message": "Recharge request", "status": "new", "created_at": now()})
    return {"ok": True}

# ---------- admin ----------
@app.get("/api/admin", dependencies=[Depends(admin)])
def overview():
    count = {x["_id"]: x["n"] for x in db.invoices.aggregate([{"$group": {"_id": "$license_key", "n": {"$sum": 1}}}])}
    return {"clients": [{**out(c), "bills": count.get(c["license_key"], 0)} for c in db.clients.find().sort("_id", -1)],
            "requests": [out(r) for r in db.requests.find().sort("_id", -1).limit(100)],
            **{k: v for k, v in public().items() if k != "reviews"},
            "reviews": [out(r) for r in db.reviews.find().sort("_id", -1).limit(100)]}

@app.post("/api/admin/{what}", dependencies=[Depends(admin)])
def admin_action(what: str, b: dict = Body()):
    if what == "client":
        name, credits = text(b, "name"), max(0, int(b.get("credits") or 0))
        if not name:
            raise HTTPException(400, "Business naam likhein.")
        h = secrets.token_hex(5).upper()
        key = f"TLY-{h[:5]}-{h[5:]}"
        db.clients.insert_one({"license_key": key, "client_name": name, "status": "active", "credits": credits, "created_at": now()})
        if b.get("request"):
            db.requests.update_one({"_id": oid(b["request"])}, {"$set": {"status": "done", "key": key}})
        return {"key": key}
    if what == "credits":
        db.clients.update_one({"_id": oid(b.get("id"))}, {"$inc": {"credits": int(b.get("add") or 0)}})
    elif what == "status":
        db.clients.update_one({"_id": oid(b.get("id"))}, {"$set": {"status": "active" if b.get("on") else "inactive"}})
    elif what == "request":
        db.requests.update_one({"_id": oid(b.get("id"))}, {"$set": {"status": "done"}})
    elif what == "review":
        q = {"_id": oid(b.get("id"))}
        if b.get("delete"):
            db.reviews.delete_one(q)
        else:
            db.reviews.update_one(q, {"$set": {"status": "approved" if b.get("on") else "pending"}})
    elif what == "settings":
        packs = [{"bills": int(p["bills"]), "price": int(p["price"])} for p in b.get("packs", []) if int(p["bills"]) > 0]
        db.settings.update_one({"_id": "main"}, {"$set": {"packs": packs or PACKS, **{k: text(b, k) for k in ("whatsapp", "instagram", "gmail")}}}, upsert=True)
    return {"ok": True}

# ---------- Tally connector ----------
@app.get("/api/agent/pending")
def pending(c=Depends(agent), x_agent: str = Header(""), x_tally: str = Header("")):
    if x_agent != "2":
        raise HTTPException(426, "Purana connector hai. Website se naya download karein.")
    db.clients.update_one({"_id": c["_id"]}, {"$set": {"seen": time.time(), "tally_ok": x_tally == "ok"}})
    if x_tally != "ok":
        return []
    jobs = []
    while len(jobs) < 10:
        x = db.invoices.find_one_and_update(
            {"license_key": c["license_key"], "$or": [{"status": "pending"}, {"status": "sending", "sent_at": {"$lt": time.time() - 180}}]},
            {"$set": {"status": "sending", "sent_at": time.time()}}, return_document=ReturnDocument.AFTER)
        if not x:
            break
        jobs.append(out(x))
    return jobs

@app.post("/api/agent/result")
def result(b: dict = Body(), c=Depends(agent)):
    q = {"_id": oid(b.get("id")), "license_key": c["license_key"]}
    x = db.invoices.find_one(q)
    if not x or x.get("rev", 0) != b.get("rev", 0):
        return {"ok": True}
    if b.get("ok") and x.get("op") == "delete":
        db.invoices.delete_one(q)
        return {"ok": True}
    d = {"status": "synced" if b.get("ok") else "error", "error": text(b, "error", 300), "synced_at": now()}
    if b.get("ok"):
        d.update(vch_id=text(b, "vch_id", 20), synced_ref=x["invoice_no"], synced_party=x["supplier_name"], synced_date=x["tally_date"])
    db.invoices.update_one(q, {"$set": d})
    return {"ok": True}

@app.get("/connector")
def connector():
    exe = ROOT / "static/LedgerSyncConnector2.exe"
    f = exe if exe.exists() else ROOT / "static/connector.zip"
    return FileResponse(f, filename=f.name)
