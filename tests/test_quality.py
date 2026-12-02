from statute.quality import classify, text_hash

U = "https://www.legislation.gov.uk"


def test_operative_revocation_is_law():
    # Day 8: 1,155 passages like this were wrongly blocked as "editorial" by the Day 7 regex.
    c = "Revocation\n3. The Proceeds of Crime Act 2002 (Investigative Powers of Prosecutors: Code of Practice) Order 2021 is revoked."
    assert classify(f"{U}/uksi/2024/542/article/3/made", c)["kind"] == "law"


def test_repealed_text_with_editorial_markers():
    c = "Transitional provisions\nF133. . . . . . . . . . . . .\nTextual Amendments\nF1 Regulations revoked (2.4.2023)"
    assert classify(f"{U}/nisr/2022/236/regulation/33", c)["kind"] == "repealed"


def test_not_law_parts():
    assert classify(f"{U}/ssi/2023/146/earlier-orders/made", "NOTE AS TO EARLIER COMMENCEMENT")["kind"] == "not_law"
    assert classify(f"{U}/ssi/2024/214/pdfs/ssi_20240214_en.pdf", "S C O T T I S H")["kind"] == "not_law"
    assert classify(f"{U}/wsi/2021/361/signature", "Signed by authority")["kind"] == "not_law"


def test_prospective_is_flagged_but_still_law():
    r = classify(f"{U}/asp/2024/5/schedule/paragraph/6", "Prospective\nAdoptions with a Foreign Element ...")
    assert r == {"kind": "law", "why": None, "prospective": True}


def test_duplicate_text_same_hash():
    assert text_hash("A  thing\nmust be done.") == text_hash("A thing must be done.")