import pytesseract
import re
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def extract_receipt_data(text):

    # Extract date
    date_pattern = r'\d{1,2}[/-]\d{1,2}[/-]\d{4}'
    date_match = re.search(date_pattern, text)

    date = date_match.group() if date_match else None

    # Extract total amount
    amount_pattern = r'(?:GRAND\s+TOTAL|TOTAL|AMOUNT)\s*:?\s*[$₹]?\s*(\d+(?:\.\d{2})?)'

    amount_match = re.search(
        amount_pattern,
        text,
        re.IGNORECASE
    )

    amount = float(amount_match.group(1)) if amount_match else None

    # Extract vendor
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    vendor = lines[0] if lines else None

    return {
        "vendor": vendor,
        "date": date,
        "amount": amount
    }

image = Image.open("reciept.png")

text = pytesseract.image_to_string(image)

print("----- RAW OCR TEXT -----")
print(text)

data = extract_receipt_data(text)

print("\n----- EXTRACTED DATA -----")
print(data)