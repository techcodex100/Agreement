import os
import re
import tempfile
from typing import Dict, Any, List
import pdfplumber
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(title="Agreement Extractor API")


def extract_text_lines(path: str) -> List[str]:
    """Extract text line by line from PDF."""
    lines = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                lines.extend(text.splitlines())
    return [l.strip() for l in lines if l.strip()]


def extract_fields(path: str) -> Dict[str, Any]:
    lines = extract_text_lines(path)
    data: Dict[str, Any] = {}

    for i, line in enumerate(lines):
        if "Contract No" in line:
            parts = re.split(r"Contract No:?", line)
            if len(parts) > 1:
                data["contract_no"] = parts[1].strip().split()[0]
            if "Date" in line:
                data["contract_date"] = line.split("Date:")[-1].strip()

        if line.lower().startswith("seller"):
            data["seller"] = lines[i + 1] if i + 1 < len(lines) else ""

        if line.lower().startswith("consignee"):
            data["consignee"] = lines[i + 1] if i + 1 < len(lines) else ""

        if "notify party" in line.lower():
            data["notify_parties"] = []
            j = i + 1
            while j < len(lines) and not lines[j].lower().startswith("product"):
                data["notify_parties"].append(lines[j])
                j += 1

        if line.lower().startswith("product"):
            if i + 1 < len(lines):
                parts = lines[i + 1].split()
                if len(parts) >= 3:
                    data["product"] = parts[0]
                    data["quantity"] = parts[1]
                    data["price"] = parts[2]
                    data["amount"] = parts[3] if len(parts) > 3 else ""

        if line.lower().startswith("packing"):
            data["packing"] = line.split(":")[-1].strip()
        if line.lower().startswith("loading port"):
            data["loading_port"] = line.split(":")[-1].strip()
        if line.lower().startswith("destination port"):
            data["destination_port"] = line.split(":")[-1].strip()
        if line.lower().startswith("shipment"):
            data["shipment"] = line.split(":")[-1].strip()
        if line.lower().startswith("seller’s bank") or line.lower().startswith("seller's bank"):
            data["seller_bank"] = line.split(":")[-1].strip()
        if line.lower().startswith("account no"):
            data["account_no"] = line.split(":")[-1].strip()
        if line.lower().startswith("documents"):
            data["documents"] = line.split(":")[-1].strip()
        if line.lower().startswith("payment terms"):
            data["payment_terms"] = line.split(":")[-1].strip()
        if line.lower().startswith("arbitration"):
            arb_lines = [line]
            j = i + 1
            while j < len(lines) and not lines[j].lower().startswith("terms & conditions"):
                arb_lines.append(lines[j])
                j += 1
            data["arbitration"] = " ".join(arb_lines)
        if line.lower().startswith("terms & conditions"):
            terms = [line]
            j = i + 1
            while j < len(lines) and not lines[j].lower().startswith("accepted"):
                terms.append(lines[j])
                j += 1
            data["terms_conditions"] = " ".join(terms)

    # --- Signatures / Acceptance ---
    if any("Accepted" in l for l in lines):
        data["accepted"] = True

    return data


@app.post("/extract_agreement")
async def extract_agreement(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files supported")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp_path = tmp.name
        tmp.write(await file.read())

    try:
        data = extract_fields(tmp_path)
        return JSONResponse(content={"success": True, "fields": data})
    finally:
        os.unlink(tmp_path)


@app.get("/")
def root():
    return {"info": "Upload an Agreement PDF at /extract_agreement"}
