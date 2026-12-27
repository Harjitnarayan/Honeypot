from app.safety.validators import extract_regex_indicators, validate_upi_id


def test_validate_upi_id():
    assert validate_upi_id("fraud.demo@okaxis") is True
    assert validate_upi_id("merchant123@ybl") is True
    assert validate_upi_id("user@gmail.com") is False
    assert validate_upi_id("not-a-upi") is False


def test_extract_regex_indicators_multi_type():
    text = (
        "Send Rs 500 to demo.scam@okaxis or call +91 9876543210. "
        "Support: help@fake-shop.com, IFSC SBIN0001234, Acct 12345678901234, "
        "URL https://fake-shop.example/pay, Handle @seller_fast, "
        "ETH 0x71C7656EC7ab88b098defB751B7401B5f6d8976F"
    )
    items = extract_regex_indicators(text)
    by_type = {i.indicator_type: i.normalized_value for i in items}
    assert by_type["upi_id"] == "demo.scam@okaxis"
    assert by_type["phone"] == "+919876543210"
    assert by_type["email"] == "help@fake-shop.com"
    assert by_type["ifsc"] == "SBIN0001234"
    assert by_type["bank_account"] == "12345678901234"
    assert by_type["crypto_wallet"] == "0x71c7656ec7ab88b098defb751b7401b5f6d8976f"
    assert by_type["handle"] == "@seller_fast"
    assert "https://fake-shop.example/pay" in by_type["url"]
    assert all(i.evidence_tag == "observed" for i in items)
