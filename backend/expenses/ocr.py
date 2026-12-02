
import re
import os
from datetime import datetime

import cv2
import numpy as np
import pytesseract
from PIL import Image
from dateutil import parser as dateparser


# ---------- Tesseract Configuration ----------

WIN_TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

if os.path.exists(WIN_TESS):
    pytesseract.pytesseract.tesseract_cmd = WIN_TESS


# ---------- Regex Patterns ----------

MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"

DATE_PATTERNS = [
    r"\b\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}\b",
    r"\b\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}\b",
    rf"\b\d{{1,2}}[\s\-]?{MONTHS}[\s,\-]*\d{{2,4}}\b",
    rf"\b{MONTHS}\.?\s+\d{{1,2}},?\s+\d{{2,4}}\b",
]

VENDOR_SKIP = re.compile(
    r"receipt|invoice|tax|gst|gstin|vat|tel|phone|ph[:.]|mobile|date|bill|cash memo|"
    r"welcome|thank|www\.|http|@|order|table|cashier|qty|item",
    re.I,
)

TOTAL_LABELS = [
    "grand total",
    "net payable",
    "total amount",
    "amount due",
    "balance due",
    "net amount",
    "total",
    "amount",
]

TOTAL_EXCLUDE = re.compile(
    r"sub\s*-?\s*total|tax|gst|cgst|sgst|vat|change|cash|tender|discount",
    re.I
)

AMOUNT_RE = re.compile(
    r"(?<![\d.])(\d{1,3}(?:,\d{2,3})*\.\d{1,2}|\d+\.\d{1,2})(?![\d])"
)


# ---------- Image Preprocessing ----------

def load_gray(path):
    img = np.array(Image.open(path).convert("RGB"))

    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)

    h, w = gray.shape

    scale = 2 if max(h, w) < 2000 else 1

    if scale > 1:
        gray = cv2.resize(
            gray,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC
        )

    return gray


def variants(gray):
    """Generate multiple preprocessing versions of the receipt."""

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    ).apply(gray)

    blur = cv2.GaussianBlur(clahe, (3, 3), 0)

    otsu = cv2.threshold(
        blur,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )[1]

    adaptive = cv2.adaptiveThreshold(
        blur,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        51,
        15
    )

    return [clahe, otsu, adaptive]


# ---------- OCR Processing ----------

def ocr(img, psm):

    data = pytesseract.image_to_data(
        img,
        config=f"--oem 3 --psm {psm}",
        output_type=pytesseract.Output.DICT
    )

    confs = []

    for text, conf in zip(data["text"], data["conf"]):
        if text.strip() and float(conf) >= 0:
            confs.append(float(conf))

    text = pytesseract.image_to_string(
        img,
        config=f"--oem 3 --psm {psm}"
    )

    confidence = np.mean(confs) if confs else 0

    return text, confidence


# ---------- Field Extractors ----------

def parse_date(text):

    for pattern in DATE_PATTERNS:

        for match in re.finditer(pattern, text, re.I):

            raw = match.group()

            try:
                d = dateparser.parse(
                    raw,
                    dayfirst=True,
                    fuzzy=True
                )

            except (ValueError, OverflowError):
                continue

            if d and 2000 <= d.year <= datetime.now().year + 1:
                return d.strftime("%Y-%m-%d")

    return None


def parse_amount(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    for label in TOTAL_LABELS:

        for i, line in enumerate(lines):

            low = line.lower()

            if label in low and not TOTAL_EXCLUDE.search(
                low.replace(label, "")
            ):

                nums = AMOUNT_RE.findall(line)

                if not nums and i + 1 < len(lines):
                    nums = AMOUNT_RE.findall(lines[i + 1])

                if nums:
                    return float(nums[-1].replace(",", ""))

    # Fallback: largest decimal amount
    all_nums = [
        float(n.replace(",", ""))
        for n in AMOUNT_RE.findall(text)
    ]

    return max(all_nums) if all_nums else None


def parse_vendor(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ][:10]

    best = None
    best_score = 0

    for i, line in enumerate(lines):

        clean = re.sub(
            r"^[^A-Za-z0-9]+|[^A-Za-z0-9.&')]+$",
            "",
            line
        )

        letters = sum(c.isalpha() for c in clean)

        if letters < 3 or VENDOR_SKIP.search(clean):
            continue

        digit_ratio = (
            sum(c.isdigit() for c in clean) / max(len(clean), 1)
        )

        if digit_ratio > 0.25:
            continue

        score = letters / max(len(clean), 1)

        score += 0.4 if clean.isupper() else 0

        score -= i * 0.08

        if score > best_score:

            best = clean.title() if clean.isupper() else clean

            best_score = score

    return best


# ---------- Main Extraction Function ----------

def extract_receipt_data(image_path):

    gray = load_gray(image_path)

    # Crop header for better vendor extraction
    top = gray[:int(gray.shape[0] * 0.25)]

    results = []

    # Multiple preprocessing versions and OCR modes
    for variant in variants(gray):

        for psm in (6, 4):

            results.append(ocr(variant, psm))

    # Sort by OCR confidence
    results.sort(
        key=lambda result: result[1],
        reverse=True
    )

    # OCR on receipt header
    top_text, _ = ocr(variants(top)[0], 6)

    texts = [
        text
        for text, confidence in results
    ]

    # Extract vendor
    vendor = parse_vendor(top_text) or next(
        (
            v for v in (parse_vendor(t) for t in texts)
            if v
        ),
        None
    )

    # Extract date
    date = next(
        (
            d for d in (parse_date(t) for t in texts)
            if d
        ),
        None
    )

    # Extract amount
    amount = next(
        (
            a for a in (parse_amount(t) for t in texts)
            if a is not None
        ),
        None
    )

    # Best OCR result
    raw_text = results[0][0]

    confidence = results[0][1]

    # Determine whether manual verification is required
    needs_review = (
        vendor is None
        or date is None
        or amount is None
        or confidence < 60
    )

    return {
        "vendor": vendor,
        "date": date,
        "amount": amount,
        "raw_text": raw_text,
        "confidence": round(float(confidence), 2),
        "needs_review": needs_review
    }
