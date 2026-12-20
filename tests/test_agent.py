"""The agent loop, the tools and who-is-asking (fake model, offline)."""
from harness_demo.agent import build_agent
from harness_demo.run import final_answer, thread
from harness_demo.tools import calculator
from harness_demo.user_context import DEMO_USERS

PRANSHU, ALEX = DEMO_USERS["pranshu"], DEMO_USERS["alex"]


def ask(text, user=PRANSHU, agent=None):
    agent = agent or build_agent()
    return final_answer(agent, {"messages": [("user", text)]}, context=user)


def test_answers_from_company_docs():
    assert "24 days" in ask("How many days of annual leave do I get?")


def test_calculator_is_exact():
    assert calculator.invoke({"expression": "24 * 3 + 5"}) == "77"
    assert "77" in ask("How much is 24 * 3 + 5?")


def test_hr_only_docs_are_filtered_before_ranking():
    q = "What are the salary bands?"
    assert "salary" not in ask(q, PRANSHU).lower().split("found:", 1)[-1][:80]
    assert "band" in ask(q, ALEX).lower()


def test_small_talk_uses_no_tool():
    out = build_agent().invoke({"messages": [("user", "Hi there!")]},
                               thread(), context=PRANSHU)
    assert not any(m.type == "tool" for m in out["messages"])


def test_send_email_uses_smtp_when_configured(monkeypatch):
    import smtplib
    from types import SimpleNamespace

    from harness_demo.tools import OUTBOX, send_email

    sent = []

    class _FakeSMTP:
        def __init__(self, host, port, timeout=15):
            self.host, self.port = host, port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, pwd):
            sent.append(("login", user))

        def send_message(self, msg):
            sent.append(("send", msg["From"], msg["To"], msg["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USER", "bot@createhq.example")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    OUTBOX.clear()
    rt = SimpleNamespace(context=PRANSHU)
    out = send_email.func(to="hr@createhq.example", subject="Hi", body="Test", runtime=rt)
    assert "Email sent" in out and len(OUTBOX) == 1
    assert ("login", "bot@createhq.example") in sent
    assert ("send", "pranshu@createhq.example", "hr@createhq.example", "Hi") in sent
