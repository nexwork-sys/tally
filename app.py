import os
import re
import json
import secrets
import string
from datetime import datetime, timezone
import streamlit as st
from dotenv import load_dotenv
from pymongo import MongoClient
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()

st.set_page_config(
    page_title="LedgerSync — TallyPrime Cloud Bridge",
    page_icon="▪",
    layout="centered",
    initial_sidebar_state="expanded",
)

# --- Light Minimalist SaaS Styling ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {
        --bg-canvas: #f8fafc;
        --bg-surface: #ffffff;
        --bg-subtle: #f1f5f9;
        --border-subtle: #e2e8f0;
        --border-hover: #cbd5e1;
        --text-primary: #0f172a;
        --text-secondary: #475569;
        --text-muted: #64748b;
    }

    html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: var(--bg-canvas) !important;
        background-image:
            radial-gradient(at 12% 0%, rgba(99, 102, 241, 0.09) 0px, transparent 48%),
            radial-gradient(at 88% 4%, rgba(14, 165, 233, 0.09) 0px, transparent 45%) !important;
        color: var(--text-primary) !important;
    }

    /* Hide default Streamlit branding */
    #MainMenu, footer, .stDeployButton {
        visibility: hidden !important;
        display: none !important;
    }
    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Force Sidebar Collapse & Expand Arrows to always be visible */
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapseButton"] {
        visibility: visible !important;
        opacity: 1 !important;
        background-color: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        border-radius: 8px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08) !important;
    }
    [data-testid="stSidebarCollapsedControl"] button,
    [data-testid="stExpandSidebarButton"] button,
    [data-testid="stSidebarCollapseButton"] button,
    button[data-testid="stBaseButton-headerNoPadding"] {
        background-color: #ffffff !important;
        color: #0f172a !important;
    }
    [data-testid="stSidebarCollapsedControl"] svg,
    [data-testid="stExpandSidebarButton"] svg,
    [data-testid="stSidebarCollapseButton"] svg,
    header[data-testid="stHeader"] svg {
        fill: #0f172a !important;
        color: #0f172a !important;
    }

    .block-container {
        max-width: 780px;
        padding-top: 2.5rem;
        padding-bottom: 4rem;
    }

    @keyframes fadeSlideUp {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }

    @keyframes pulseRing {
        0% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0.45); }
        70% { box-shadow: 0 0 0 6px rgba(245, 158, 11, 0); }
        100% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0); }
    }

    section[data-testid="stSidebar"] {
        background-color: #ffffff !important;
        border-right: 1px solid var(--border-subtle) !important;
    }
    section[data-testid="stSidebar"] * {
        color: var(--text-primary);
    }

    /* Fix Expander & Password Eye Button Styling */
    [data-testid="stExpander"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 10px !important;
    }
    [data-testid="stExpander"] details summary {
        background-color: #f8fafc !important;
        color: #0f172a !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
    }
    [data-testid="stExpander"] details summary:hover {
        background-color: #f1f5f9 !important;
    }
    [data-testid="stExpander"] svg {
        fill: #0f172a !important;
        color: #0f172a !important;
    }
    [data-testid="stTextInput"] button {
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        color: #475569 !important;
    }
    [data-testid="stTextInput"] button svg {
        fill: #475569 !important;
    }

    .app-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: #4338ca;
        background: linear-gradient(135deg, #eef2ff 0%, #e0f2fe 100%);
        border: 1px solid #c7d2fe;
        padding: 0.28rem 0.75rem;
        border-radius: 999px;
        margin-bottom: 0.75rem;
    }
    .app-title {
        font-size: 1.85rem;
        font-weight: 700;
        letter-spacing: -0.03em;
        color: #0f172a !important;
        margin: 0 0 0.4rem 0;
        line-height: 1.2;
    }
    .app-subtitle {
        font-size: 0.94rem;
        color: #475569 !important;
        margin-bottom: 1.85rem;
        line-height: 1.55;
    }

    [data-testid="stFileUploader"] section {
        background-color: #ffffff !important;
        border: 1.5px dashed #cbd5e1 !important;
        border-radius: 12px !important;
        padding: 1.6rem !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        transition: all 0.2s ease;
    }
    [data-testid="stFileUploader"] section:hover {
        border-color: #6366f1 !important;
        background-color: #fafaff !important;
    }
    [data-testid="stFileUploader"] small,
    [data-testid="stFileUploader"] span,
    [data-testid="stFileUploader"] p {
        color: #475569 !important;
    }

    /* Secondary Buttons */
    button[data-testid="stBaseButton-secondary"],
    .stButton > button {
        border-radius: 9px !important;
        font-weight: 600 !important;
        font-size: 0.84rem !important;
        padding: 0.48rem 0.9rem !important;
        border: 1px solid #cbd5e1 !important;
        background-color: #ffffff !important;
        color: #0f172a !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
        transition: all 0.18s ease;
    }
    button[data-testid="stBaseButton-secondary"]:hover,
    .stButton > button:hover {
        border-color: #94a3b8 !important;
        background-color: #f1f5f9 !important;
        color: #0f172a !important;
        transform: translateY(-1px);
    }

    /* Primary Indigo Buttons */
    button[data-testid="stBaseButton-primary"],
    button[data-testid="stBaseButton-primaryFormSubmit"],
    button[kind="primary"] {
        border-radius: 9px !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        padding: 0.55rem 1.15rem !important;
        background: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%) !important;
        color: #ffffff !important;
        border: none !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25) !important;
        transition: all 0.18s ease;
    }
    button[data-testid="stBaseButton-primary"] p,
    button[data-testid="stBaseButton-primaryFormSubmit"] p,
    button[kind="primary"] p {
        color: #ffffff !important;
    }
    button[data-testid="stBaseButton-primary"]:hover,
    button[data-testid="stBaseButton-primaryFormSubmit"]:hover,
    button[kind="primary"]:hover {
        background: linear-gradient(135deg, #4338ca 0%, #4f46e5 100%) !important;
        box-shadow: 0 6px 16px rgba(79, 70, 229, 0.35) !important;
        transform: translateY(-1px);
    }

    /* Forms & Inputs */
    [data-testid="stForm"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 14px !important;
        padding: 1.5rem !important;
        box-shadow: 0 4px 20px rgba(15, 23, 42, 0.04);
        animation: fadeSlideUp 0.35s ease forwards;
    }
    label p {
        color: #334155 !important;
        font-weight: 600 !important;
        font-size: 0.82rem !important;
    }
    input[type="text"], input[type="number"], input[type="password"] {
        background-color: #f8fafc !important;
        border: 1px solid #cbd5e1 !important;
        border-radius: 8px !important;
        color: #0f172a !important;
        font-size: 0.88rem !important;
    }
    input[type="text"]:focus, input[type="number"]:focus, input[type="password"]:focus {
        background-color: #ffffff !important;
        border-color: #4f46e5 !important;
        box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.12) !important;
    }

    .section-label {
        font-size: 0.76rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: #64748b !important;
        margin: 0.5rem 0 0.75rem 0;
    }
    .tx-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.85rem 1rem;
        margin-bottom: 0.5rem;
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 11px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
        animation: fadeSlideUp 0.3s ease forwards;
        transition: all 0.2s ease;
    }
    .tx-row:hover {
        border-color: #c7d2fe !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.07);
        transform: translateY(-1px);
    }
    .tx-supplier {
        font-size: 0.94rem;
        font-weight: 600;
        color: #0f172a !important;
    }
    .tx-meta {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        color: #64748b !important;
        margin-top: 0.2rem;
    }
    .tx-right {
        display: flex;
        align-items: center;
        gap: 0.9rem;
    }
    .tx-amount {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.92rem;
        font-weight: 600;
        color: #0f172a !important;
        font-variant-numeric: tabular-nums;
    }

    .badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 0.75rem;
        font-weight: 600;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        white-space: nowrap;
    }
    .badge-synced {
        background-color: #ecfdf5 !important;
        color: #059669 !important;
        border: 1px solid #a7f3d0 !important;
    }
    .badge-pending {
        background-color: #fffbeb !important;
        color: #d97706 !important;
        border: 1px solid #fde68a !important;
    }
    .badge-inactive {
        background-color: #fef2f2 !important;
        color: #dc2626 !important;
        border: 1px solid #fecaca !important;
    }
    .dot-live {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background-color: currentColor;
    }
    .dot-pulse {
        animation: pulseRing 1.8s infinite;
    }

    .ws-card {
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 10px;
        padding: 0.9rem;
        margin-top: 0.75rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }
    .ws-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 0.74rem;
        color: #059669 !important;
        font-weight: 600;
    }
    .ws-name {
        font-size: 0.94rem;
        font-weight: 700;
        color: #0f172a !important;
        margin-top: 0.3rem;
    }
    .stat-card {
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 11px;
        padding: 0.9rem 1rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
    }
    .stat-val {
        font-size: 1.4rem;
        font-weight: 700;
        color: #0f172a !important;
        letter-spacing: -0.02em;
    }
    .stat-lbl {
        font-size: 0.74rem;
        font-weight: 700;
        color: #64748b !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Database & Extraction Clients ---
@st.cache_resource
def get_db():
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        st.error("MONGO_URI environment variable is missing.")
        st.stop()
    client = MongoClient(mongo_uri)
    return client["tally_saas"]


db = get_db()
genai_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
ADMIN_SECRET = os.getenv("ADMIN_PASSWORD", "admin123")

if "admin_pass_input" not in st.session_state:
    st.session_state["admin_pass_input"] = ""


def exit_admin_mode():
    st.session_state["admin_pass_input"] = ""


class InvoiceData(BaseModel):
    supplier_name: str
    supplier_gstin: str
    invoice_no: str
    invoice_date: str
    taxable_value: float
    cgst: float
    sgst: float
    igst: float
    round_off: float
    grand_total: float


def clean_gstin(raw_gstin: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]", "", str(raw_gstin or "").upper())
    return cleaned if len(cleaned) == 15 else ""


def generate_key(prefix: str = "TLY") -> str:
    chars = string.ascii_uppercase + string.digits
    code = "".join(secrets.choice(chars) for _ in range(6))
    return f"{prefix}-{code}"


def format_tally_date(raw_date: str, edu_mode: bool) -> str:
    digits = "".join(ch for ch in str(raw_date or "") if ch.isdigit())
    if len(digits) != 8:
        digits = "20260401"
    if edu_mode:
        month = digits[4:6]
        if not ("01" <= month <= "12"):
            month = "04"
        fy_year = "2026" if int(month) >= 4 else "2027"
        return f"{fy_year}{month}01"
    return digits


def extract_invoice(file_bytes: bytes, mime_type: str) -> dict:
    prompt = """
    Extract GST purchase invoice fields accurately so that:
    taxable_value + cgst + sgst + igst + round_off = grand_total.

    - supplier_name: Legal or trade name of the seller / supplier (NOT the buyer)
    - supplier_gstin: 15-character GSTIN of the seller / supplier (empty string "" if not present)
    - invoice_no: Invoice or bill reference number
    - invoice_date: Date in YYYYMMDD format (default to 20260401 if unclear)
    - taxable_value: Total taxable base amount before GST
    - cgst: Total CGST amount (0 if IGST or exempt)
    - sgst: Total SGST amount (0 if IGST or exempt)
    - igst: Total IGST amount (0 if CGST/SGST or exempt)
    - round_off: Combined adjustment for round-off, discounts (must be NEGATIVE, e.g. -100.0), or extra charges/freight (POSITIVE), so that taxable_value + cgst + sgst + igst + round_off equals grand_total
    - grand_total: Final payable invoice total
    """
    response = genai_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=InvoiceData,
            temperature=0.1,
        ),
    )
    data = json.loads(response.text)
    data["supplier_gstin"] = clean_gstin(data.get("supplier_gstin", ""))

    # --- Automatic Math Balancer (Discounts & Round-Off Fix) ---
    taxable = float(data.get("taxable_value", 0) or 0)
    cgst = float(data.get("cgst", 0) or 0)
    sgst = float(data.get("sgst", 0) or 0)
    igst = float(data.get("igst", 0) or 0)
    round_off = float(data.get("round_off", 0) or 0)
    grand_total = float(data.get("grand_total", 0) or 0)

    expected_total = round(taxable + cgst + sgst + igst + round_off, 2)
    diff = round(grand_total - expected_total, 2)

    if diff != 0:
        data["round_off"] = round(round_off + diff, 2)

    return data


# --- Sidebar: Workspace Authentication & Admin Access ---
url_key = str(st.query_params.get("key", "")).strip().upper()

with st.sidebar:
    st.markdown('<div class="section-label">Workspace Access</div>', unsafe_allow_html=True)
    license_key = st.text_input(
        "License Key",
        value=url_key,
        placeholder="Enter your license key",
        label_visibility="collapsed",
    ).strip().upper()

    client_doc = None
    if license_key:
        client_doc = db["clients"].find_one({"license_key": license_key, "status": "active"})

    if client_doc:
        st.markdown(
            f'<div class="ws-card">'
            f'<div class="ws-status"><span class="dot-live"></span> Connected</div>'
            f'<div class="ws-name">{client_doc.get("client_name", license_key)}</div>'
            f'<div class="tx-meta">Key: {license_key}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    elif license_key:
        st.markdown(
            '<div class="ws-card" style="border-color: #fecaca; background: #fef2f2;">'
            '<div style="color:#dc2626; font-size:0.8rem; font-weight:600;">Invalid or Inactive Key</div>'
            '<div class="tx-meta" style="color:#991b1b;">Check your license key or contact admin.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="ws-card">'
            '<div style="color:#475569; font-size:0.8rem; font-weight:600;">Workspace Locked</div>'
            '<div class="tx-meta">Enter your license key above to unlock.</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-label" style="margin-top:1.1rem;">Target Tally Company</div>', unsafe_allow_html=True)
    target_company = st.text_input(
        "Target Tally Company",
        value="",
        placeholder="Exact company name in Tally (optional)",
        help="Enter the exact company name open in TallyPrime (e.g. Test Automation). Leave blank to use the active company.",
        label_visibility="collapsed",
    ).strip()
    if target_company:
        st.caption(f"Routing strictly to: **{target_company}**")
    else:
        st.caption("Routing to active company in Tally.")

    st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)
    edu_mode = st.toggle(
        "Tally Educational Mode",
        value=True,
        help="Maps voucher dates into the active FY (2026-27) on the 1st of the month (YYYYMM01) so Tally Educational Mode accepts them.",
    )
    if edu_mode:
        st.caption("Dates auto-align to FY 2026-27 (1st of month).")

    st.markdown("<div style='height: 1.1rem;'></div>", unsafe_allow_html=True)
    is_admin = st.session_state["admin_pass_input"] == ADMIN_SECRET

    with st.expander("Admin Console", expanded=is_admin):
        st.text_input(
            "Master Password",
            type="password",
            key="admin_pass_input",
            placeholder="Enter admin password",
            label_visibility="collapsed",
        )
        is_admin = st.session_state["admin_pass_input"] == ADMIN_SECRET
        if st.session_state["admin_pass_input"] and not is_admin:
            st.caption("Incorrect password.")
        elif is_admin:
            st.button("← Exit Admin Mode", on_click=exit_admin_mode, use_container_width=True)


# ==============================================================================
# ADMIN CONSOLE VIEW
# ==============================================================================
if is_admin:
    top_l, top_r = st.columns([3.5, 1.3])
    top_l.markdown('<div class="app-pill">Master Control</div>', unsafe_allow_html=True)
    top_r.button("← Back to App", on_click=exit_admin_mode, use_container_width=True)

    st.markdown('<h1 class="app-title">License & Tenant Management</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="app-subtitle">Provision new client workspaces, monitor voucher volume, or suspend access in real time.</p>',
        unsafe_allow_html=True,
    )

    all_clients = list(db["clients"].find().sort("_id", -1))
    total_vouchers = db["invoices"].count_documents({})
    active_count = sum(1 for c in all_clients if c.get("status") == "active")

    s1, s2, s3 = st.columns(3)
    s1.markdown(
        f'<div class="stat-card"><div class="stat-lbl">Total Clients</div><div class="stat-val">{len(all_clients)}</div></div>',
        unsafe_allow_html=True,
    )
    s2.markdown(
        f'<div class="stat-card"><div class="stat-lbl">Active Licenses</div><div class="stat-val" style="color:#059669 !important;">{active_count}</div></div>',
        unsafe_allow_html=True,
    )
    s3.markdown(
        f'<div class="stat-card"><div class="stat-lbl">Vouchers Processed</div><div class="stat-val" style="color:#4f46e5 !important;">{total_vouchers}</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-label" style="margin-top:1.75rem;">Provision New License</div>', unsafe_allow_html=True)
    with st.form("create_client_form", clear_on_submit=True):
        c_col1, c_col2 = st.columns([2, 1])
        new_client_name = c_col1.text_input("Business / Client Name", placeholder="e.g. Sharma Hardware Pvt Ltd")
        new_license_key = c_col2.text_input("License Key", value=generate_key())
        create_btn = st.form_submit_button("Create Active License", type="primary", use_container_width=True)

        if create_btn:
            clean_name = new_client_name.strip()
            clean_key = new_license_key.strip().upper()
            if not clean_name or not clean_key:
                st.error("Both Business Name and License Key are required.")
            elif db["clients"].find_one({"license_key": clean_key}):
                st.error(f"License key '{clean_key}' already exists.")
            else:
                db["clients"].insert_one(
                    {
                        "license_key": clean_key,
                        "client_name": clean_name,
                        "status": "active",
                        "created_at": datetime.now(timezone.utc),
                    }
                )
                st.success(f"Provisioned {clean_name} ({clean_key}) — Direct link: ?key={clean_key}")
                st.rerun()

    st.markdown('<div class="section-label" style="margin-top:1.75rem;">Registered Workspaces</div>', unsafe_allow_html=True)
    for c in all_clients:
        ckey = c.get("license_key", "")
        cname = c.get("client_name", "Unnamed")
        cstatus = c.get("status", "inactive")
        bill_count = db["invoices"].count_documents({"license_key": ckey})
        is_act = cstatus == "active"

        badge_cls = "badge-synced" if is_act else "badge-inactive"
        badge_lbl = "Active" if is_act else "Suspended"

        row_col, act_col = st.columns([3.5, 1.3], vertical_alignment="center")
        row_col.markdown(
            f'<div class="tx-row" style="margin-bottom:0.4rem;">'
            f'<div><div class="tx-supplier">{cname}</div>'
            f'<div class="tx-meta">KEY: {ckey} · {bill_count} vouchers</div></div>'
            f'<span class="badge {badge_cls}"><span class="dot-live"></span>{badge_lbl}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        btn_label = "Suspend" if is_act else "Activate"
        if act_col.button(btn_label, key=f"toggle_{ckey}", use_container_width=True):
            new_status = "inactive" if is_act else "active"
            db["clients"].update_one({"_id": c["_id"]}, {"$set": {"status": new_status}})
            st.rerun()

    st.stop()


# ==============================================================================
# CLIENT WORKSPACE VIEW
# ==============================================================================
st.markdown('<div class="app-pill">TallyPrime Cloud Bridge</div>', unsafe_allow_html=True)
st.markdown('<h1 class="app-title">Purchase Voucher Ingestion</h1>', unsafe_allow_html=True)
st.markdown(
    '<p class="app-subtitle">Upload supplier invoices from any device. Verified entries are queued and posted automatically to your local TallyPrime ledger.</p>',
    unsafe_allow_html=True,
)

if not client_doc:
    st.markdown(
        '<div class="ws-card" style="padding:1.25rem; margin-top:0.5rem;">'
        '<div style="font-weight:700; font-size:0.95rem; color:#0f172a;">Workspace Locked</div>'
        '<div class="tx-meta" style="margin-top:0.3rem;">Enter your assigned License Key in the left sidebar (or open your direct client link) to upload and sync vouchers.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.stop()

uploaded_file = st.file_uploader(
    "Upload Invoice (PDF, PNG, JPG)",
    type=["pdf", "jpg", "jpeg", "png"],
    label_visibility="collapsed",
)

# Clear stale extraction form whenever a new file is selected or removed
current_file_sig = f"{uploaded_file.name}_{uploaded_file.size}" if uploaded_file else None
if st.session_state.get("last_file_sig") != current_file_sig:
    st.session_state["last_file_sig"] = current_file_sig
    st.session_state.pop("extracted_bill", None)

if uploaded_file:
    if st.button("Extract Invoice Fields", type="primary", use_container_width=True):
        with st.spinner("Parsing document structure..."):
            try:
                st.session_state["extracted_bill"] = extract_invoice(
                    uploaded_file.getvalue(), uploaded_file.type
                )
            except Exception as e:
                st.error(f"Extraction failed: {e}")

if "extracted_bill" in st.session_state:
    bill = st.session_state["extracted_bill"]

    hdr_l, hdr_r = st.columns([4.5, 1], vertical_alignment="center")
    hdr_l.markdown('<div class="section-label" style="margin-top:1.5rem;">Verify Ledger Entry</div>', unsafe_allow_html=True)
    if hdr_r.button("Discard", use_container_width=True):
        st.session_state.pop("extracted_bill", None)
        st.rerun()

    default_date = format_tally_date(bill.get("invoice_date", "20260401"), edu_mode)

    calc_sum = round(
        float(bill["taxable_value"])
        + float(bill["cgst"])
        + float(bill["sgst"])
        + float(bill.get("igst", 0))
        + float(bill["round_off"]),
        2,
    )
    diff_val = round(float(bill["grand_total"]) - calc_sum, 2)
    gst_status = f"GSTIN: {bill['supplier_gstin']}" if bill.get("supplier_gstin") else "Unregistered Supplier"
    if abs(diff_val) < 0.01:
        st.caption(f"Ledger Balanced: Debit = Credit (₹{float(bill['grand_total']):,.2f}) · {gst_status}")
    else:
        st.warning(f"Balance difference of ₹{diff_val:,.2f} detected — verify Round Off before committing.")

    with st.form("verify_form"):
        col1, col2 = st.columns([2, 1])
        supplier = col1.text_input("Supplier Ledger Name", value=bill["supplier_name"])
        supplier_gstin = col2.text_input(
            "Supplier GSTIN (Optional)",
            value=bill.get("supplier_gstin", ""),
            max_chars=15,
            placeholder="15-digit GSTIN",
        )

        c1, c2, c3 = st.columns(3)
        inv_no = c1.text_input("Invoice Number", value=bill["invoice_no"])
        tally_date = c2.text_input("Voucher Date (YYYYMMDD)", value=default_date)
        taxable = c3.number_input("Taxable Value", value=float(bill["taxable_value"]), step=1.0)

        g1, g2, g3 = st.columns(3)
        cgst = g1.number_input("CGST", value=float(bill["cgst"]), step=1.0)
        sgst = g2.number_input("SGST", value=float(bill["sgst"]), step=1.0)
        igst = g3.number_input("IGST", value=float(bill.get("igst", 0.0)), step=1.0)

        t1, t2 = st.columns(2)
        round_off = t1.number_input("Round Off / Discount", value=float(bill["round_off"]), step=0.01)
        grand_total = t2.number_input("Grand Total", value=float(bill["grand_total"]), step=1.0)

        allow_duplicate = st.checkbox("Allow duplicate invoice number if already queued/synced", value=False)
        submitted = st.form_submit_button("Commit to Sync Queue", type="primary", use_container_width=True)

        if submitted:
            clean_supplier = supplier.strip()
            clean_inv = inv_no.strip()
            raw_gstin = supplier_gstin.strip().upper()
            valid_gstin = clean_gstin(raw_gstin)
            final_date = format_tally_date(tally_date, edu_mode)

            if not clean_supplier:
                st.error("Supplier Ledger Name cannot be empty.")
            elif raw_gstin and not valid_gstin:
                st.error("Supplier GSTIN must be exactly 15 alphanumeric characters (or leave blank if unregistered).")
            elif grand_total <= 0:
                st.error("Grand Total must be greater than zero.")
            else:
                existing_dup = None
                if clean_inv and clean_inv.upper() != "NA" and not allow_duplicate:
                    existing_dup = db["invoices"].find_one(
                        {
                            "license_key": license_key,
                            "invoice_no": clean_inv,
                            "supplier_name": {"$regex": f"^{re.escape(clean_supplier)}$", "$options": "i"},
                        }
                    )

                if existing_dup:
                    st.error(
                        f"Duplicate Blocked: Invoice #{clean_inv} from '{clean_supplier}' is already {existing_dup.get('status', 'queued')}. Tick the checkbox above to force queue."
                    )
                else:
                    db["invoices"].insert_one(
                        {
                            "license_key": license_key,
                            "target_company": target_company,
                            "supplier_name": clean_supplier,
                            "supplier_gstin": valid_gstin,
                            "invoice_no": clean_inv or "NA",
                            "tally_date": final_date,
                            "taxable_value": taxable,
                            "cgst": cgst,
                            "sgst": sgst,
                            "igst": igst,
                            "round_off": round_off,
                            "grand_total": grand_total,
                            "status": "pending",
                            "created_at": datetime.now(timezone.utc),
                        }
                    )
                    st.session_state.pop("extracted_bill", None)
                    st.rerun()

st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
head_col, btn_col = st.columns([5, 1])
head_col.markdown('<div class="section-label">Sync Activity</div>', unsafe_allow_html=True)
if btn_col.button("Refresh", use_container_width=True):
    st.rerun()

recent_bills = list(
    db["invoices"].find({"license_key": license_key}).sort("created_at", -1).limit(10)
)

if recent_bills:
    for b in recent_bills:
        bill_id = str(b["_id"])
        is_synced = b.get("status") == "synced"
        badge_cls = "badge-synced" if is_synced else "badge-pending"
        dot_cls = "dot-live" if is_synced else "dot-live dot-pulse"
        status_text = "Synced" if is_synced else "Queued"
        amount_fmt = f"₹{float(b.get('grand_total', 0)):,.2f}"
        comp_tag = f" · {b['target_company']}" if b.get("target_company") else ""
        gstin_tag = f" · {b['supplier_gstin']}" if b.get("supplier_gstin") else ""

        row_html = (
            f'<div class="tx-row">'
            f'<div><div class="tx-supplier">{b.get("supplier_name", "Unknown")}</div>'
            f'<div class="tx-meta">INV #{b.get("invoice_no", "—")} · {b.get("tally_date", "")}{gstin_tag}{comp_tag}</div></div>'
            f'<div class="tx-right"><div class="tx-amount">{amount_fmt}</div>'
            f'<span class="badge {badge_cls}"><span class="{dot_cls}"></span>{status_text}</span></div>'
            f'</div>'
        )

        if is_synced:
            st.markdown(row_html, unsafe_allow_html=True)
        else:
            c_card, c_del = st.columns([5.2, 1], vertical_alignment="center")
            c_card.markdown(row_html, unsafe_allow_html=True)
            if c_del.button("Delete", key=f"del_{bill_id}", use_container_width=True):
                db["invoices"].delete_one({"_id": b["_id"]})
                st.rerun()
else:
    st.markdown(
        '<div class="tx-row"><div class="tx-meta">No vouchers queued yet. Upload an invoice above to begin.</div></div>',
        unsafe_allow_html=True,
    )