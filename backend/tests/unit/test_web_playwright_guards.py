from app.connectors.web_playwright import detect_blocking_gate, is_url_allowed


def test_detect_blocking_gate_captcha():
    reason = detect_blocking_gate("Please verify you are human to continue.", has_password_input=False)
    assert reason is not None
    assert "CAPTCHA" in reason


def test_detect_blocking_gate_login_wall():
    reason = detect_blocking_gate("Sign in to your account", has_password_input=True)
    assert reason is not None
    assert "Login" in reason


def test_detect_blocking_gate_rate_limit():
    reason = detect_blocking_gate("OK", has_password_input=False, http_status=429)
    assert reason is not None
    assert "Rate limit" in reason


def test_detect_blocking_gate_clear():
    assert detect_blocking_gate("Welcome to our store! Ask us anything.", has_password_input=False) is None


def test_url_allowlist_enforcement():
    assert is_url_allowed("http://localhost:8080/shop-a", {"localhost", "127.0.0.1"}) is True
    assert is_url_allowed("file:///e:/honeypot/test-sites/shop-a-spa/index.html", {"localhost"}) is True
    assert is_url_allowed("https://evil-external-site.example", {"localhost", "127.0.0.1"}) is False
