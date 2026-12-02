import re



def extract_amount_candidates(text):
    candidates = []

    positive_keywords = [
        "grand total",
        "total for",
        "total amount",
        "amount due",
        "balance due",
        "total"
    ]

    negative_keywords = [
        "saving",
        "discount",
        "each",
        "subtotal",
        "sub total",
        "gst",
        "tax",
        "change",
        "tip"
    ]

    amount_pattern = r'(?<!\w)(?:\$|₹)?\s*\d+\.\d{2}(?!\w)'

    # Process each line separately
    for line in text.splitlines():

        for match in re.finditer(amount_pattern, line):

            amount_text = match.group()

            amount_match = re.search(r'\d+\.\d{2}', amount_text)
            amount = float(amount_match.group())

            context = line.lower()
            score = 0

            # Positive scoring
            for keyword in positive_keywords:
                if keyword in context:
                    score += 5

            # Negative scoring
            for keyword in negative_keywords:
                if keyword in context:
                    score -= 5

            candidates.append({
                "amount": amount,
                "context": line.strip(),
                "score": score
            })

    return candidates


def extract_total(text):
    candidates = extract_amount_candidates(text)

    if not candidates:
        return {
            "amount": None,
            "confidence": 0,
            "matched_label": None,
            "needs_review": True
        }

    # Highest scoring candidate
    best_candidate = max(candidates, key=lambda x: x["score"])

    return {
        "amount": best_candidate["amount"],
        "confidence": 0.95 if best_candidate["score"] >= 10 else 0.60,
        "matched_label": best_candidate["context"],
        "needs_review": best_candidate["score"] < 5
    }
if __name__ == "__main__":

    sample_text = """
    Item price $6.90
    Subtotal $6.50
    Total for 2 items $8.00
    Total Savings $6.90
    """

    result = extract_total(sample_text)

    print("\nFINAL RESULT:")
    print(result)