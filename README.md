# 🧾 AI Invoice-to-TallyPrime Automation

An automated accounting pipeline that extracts structured GST invoice data from images and PDFs using **Google Gemini Vision** and posts balanced Purchase Vouchers directly into **TallyPrime** via its local HTTP/XML server.

## ✨ Key Features
- **Multi-Format OCR:** Extracts Supplier Name, GSTIN, Invoice Number, Date, Taxable Value, and CGST/SGST from JPG, PNG, and PDF bills.
- **Auto-Ledger Creation:** Automatically creates missing Sundry Creditor ledgers in TallyPrime before posting vouchers.
- **Smart GST & Round-Off Balancing:** Calculates positive/negative paise round-off automatically so Debit and Credit totals match to the exact paisa.
- **Human-in-the-Loop Verification:** Split-screen Streamlit UI to preview the original bill side-by-side and edit fields before pushing to Tally.
- **Duplicate Invoice Protection:** Tracks pushed invoices locally to prevent accidental duplicate entries.

## 🛠️ Tech Stack
- **Frontend:** Streamlit
- **AI / Vision:** Google Gemini API (`google-genai`)
- **ERP Integration:** TallyPrime XML over HTTP (`localhost:9000`)
- **Validation & Utils:** Python, Pydantic, Pillow, `python-dotenv`

## 🚀 Setup & Usage

1. **Clone the repository:**
   ```bash
   git clone https://github.com/igayaan00/AI-INVOICE-TO-TALLYPRIME.git
cd AI-INVOICE-TO-TALLYPRIME
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Create a `.env` file in the root directory and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

4. **Configure TallyPrime:**
   Open TallyPrime > `F1 (Help)` > `Settings` > `Connectivity` > `Client/Server Configuration` > Set **TallyPrime acts as** to `Both` and **Port** to `9000`.

5. **Run the app:**
   ```bash
   python -m streamlit run app.py
   ```

## SaaS UI (new)
The `ui/` folder has the new website design (landing, pricing, login, client workspace, billing,
admin console with suspend, plan pricing and review approval). Designed & developed by Nexwork Tech.
It is a design preview only and is not yet connected to `app.py` or the database.
