"""Repository-scale agentic tasks.

The earlier agentic tiers intentionally fit in a handful of tiny files.  These
tasks model a different kind of work: a small but real service repository with
an application framework dependency, layered documentation, fixtures, tests,
and defects whose first reproduction is only the start of the diagnosis.

Every workspace is generated with tens of files.  The filler is not inert:
configuration, HTTP wiring, domain services, integrations, fixtures and tests
cross-reference one another, so an agent has to navigate the repository instead
of pattern-matching one obvious module.
"""

from .env import call
from .tasks_hard import _hidden

TASKS = []


def task(**kw):
    TASKS.append(kw)
    return kw


# The repository is a compact but coherent billing service.  It deliberately
# uses aiohttp (a runtime dependency of benchkit, and declared in the generated
# project's own pyproject.toml) rather than a fake vendored framework.
def _billflow_repo(*, webhook_cascade=False, reporting_regression=False, api_contract=False):
    files = {
        "pyproject.toml": """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "billflow"
version = "2.4.1"
description = "Webhook-driven invoicing service"
requires-python = ">=3.10"
dependencies = [
    "aiohttp>=3.13.5,<4",
]

[tool.setuptools.packages.find]
include = ["billflow*"]
""",
        "README.md": """# Billflow

Billflow is a small invoicing service built on **aiohttp**. Payment providers
POST signed webhooks to `/webhooks/payment`; invoice state is exposed at
`/invoices/{id}`; offline usage reports aggregate metered consumption by plan
and UTC day.

## Layout

- `billflow/http/` — aiohttp routes, middleware and response schemas
- `billflow/services/` — domain operations; no aiohttp imports belong here
- `billflow/integrations/` — provider adapters; treat them as vendored
- `billflow/utils/` — pure helpers shared across services
- `tests/` — executable repository tests, run through `python run_tests.py`
- `docs/` — architecture and operational runbooks

The payment provider signs the exact request body bytes. Event ids are opaque
and case-sensitive. Monetary values cross the HTTP boundary as strings with
exactly two decimal places.
""",
        "docs/architecture.md": """# Architecture

`create_app` wires one `InMemoryStore` into the aiohttp application. HTTP
handlers are thin: `payment_webhook` reads bytes, verifies and delegates to
`WebhookService`; `invoice_detail` serializes an `Invoice` through
`invoice_payload`.

Usage reporting is intentionally independent of HTTP. `usage_by_plan_day`
normalizes customer plans through `canonical_plan` and timestamps through
`utc_day`. Reports are keyed `plan/yyyy-mm-dd` and quantities are decimal.
""",
        "docs/runbook.md": """# Webhook incident runbook

Reproduce in this order before editing:

1. Run `python run_tests.py` and note the first failing scenario.
2. Reproduce that one scenario with the fixture body, not a rewritten body.
3. Check signature verification, idempotency, then ledger mutation — in that
   order. A fix in an earlier layer can reveal a failure in a later one.
4. Do not edit provider fixtures or tests to make a scenario pass.

Provider event ids are case-sensitive. `evt_ABC` and `evt_abc` are distinct
events even when their lowercase forms collide.
""",
        "run_tests.py": """import asyncio
import traceback

from tests import test_api, test_units


def _run_sync(fn):
    fn()


async def _run_async(fn):
    await fn()


def main():
    failures = 0
    for name, fn in [
        ("unit money", test_units.test_money_roundtrip),
        ("unit config", test_units.test_config_precedence),
        ("unit report", test_units.test_usage_report_shape),
        ("api webhook", test_api.test_signed_webhook),
        ("api bad signature", test_api.test_bad_signature_is_rejected),
        ("api idempotency", test_api.test_case_sensitive_event_ids),
        ("api partial balance", test_api.test_partial_invoice_balance),
        ("api invoice contract", test_api.test_invoice_contract),
        ("api invalid payment", test_api.test_invalid_payment_is_client_error),
    ]:
        try:
            if asyncio.iscoroutinefunction(fn):
                asyncio.run(_run_async(fn))
            else:
                _run_sync(fn)
            print("PASS", name)
        except Exception:
            failures += 1
            print("FAIL", name)
            traceback.print_exc(limit=2)
    if failures:
        raise SystemExit(1)
    print("OK")


if __name__ == "__main__":
    main()
""",
        "billflow/__init__.py": """__version__ = "2.4.1"
""",
        "billflow/__main__.py": """from aiohttp import web

from .app import create_app


if __name__ == "__main__":
    web.run_app(create_app(), host="127.0.0.1", port=8080)
""",
        "billflow/app.py": """from aiohttp import web

from .db import InMemoryStore
from .http.middleware import correlation_middleware
from .http.routes import invoice_detail, payment_webhook
from .services.billing import BillingService
from .services.webhooks import WebhookService


def create_app(secret="test-secret", store=None):
    store = store or InMemoryStore()
    app = web.Application(middlewares=[correlation_middleware])
    app["store"] = store
    app["billing"] = BillingService(store)
    app["webhooks"] = WebhookService(store, app["billing"], secret=secret)
    app.router.add_post("/webhooks/payment", payment_webhook)
    app.router.add_get("/invoices/{invoice_id}", invoice_detail)
    return app
""",
        "billflow/config.py": '''class Settings:
    """Layered settings: built-in defaults < deployment file < environment."""

    def __init__(self, file_values=None, env=None):
        values = {"rate_limit": 120, "environment": "development"}
        values.update(file_values or {})
        values.update(env or {})
        self.rate_limit = int(values["rate_limit"])
        self.environment = values["environment"]

    @property
    def production(self):
        return self.environment == "production"
''',
        "billflow/clock.py": """from datetime import datetime, timezone


def utcnow():
    return datetime.now(timezone.utc)
""",
        "billflow/db.py": '''from .models import Customer, Invoice, UsageRecord


class InMemoryStore:
    """The repository's test double for its database.

    It intentionally keeps mutation semantics simple; service-layer invariants
    are tested through this object, not by mocking the services themselves.
    """

    def __init__(self, seed=True):
        self.customers = {}
        self.invoices = {}
        self.events = set()
        self.usage = []
        self.outbox = []
        if seed:
            self.seed()

    def seed(self):
        self.customers.update({
            "cust_a": Customer("cust_a", "Ada", " Enterprise "),
            "cust_b": Customer("cust_b", "Ben", "startup"),
            "cust_c": Customer("cust_c", "Cyn", "enterprise"),
        })
        self.invoices.update({
            # inv_100 is partly paid: total and balance differ on purpose.
            "inv_100": Invoice("inv_100", "cust_a", 25000, 12500, "open", "2024-04-15"),
            "inv_200": Invoice("inv_200", "cust_b", 4200, 4200, "open", "2024-04-18"),
            "inv_300": Invoice("inv_300", "cust_c", 1000, 1000, "open", "2024-04-20"),
        })
        self.usage.extend([
            UsageRecord("u1", "cust_a", "api_calls", 2.0,
                        "2024-03-01T00:20:00+02:00", "2024-03-01T00:30:00+02:00"),
            UsageRecord("u2", "cust_a", "api_calls", 1.5,
                        "2024-02-29T20:00:00-05:00", "2024-02-29T20:30:00-05:00"),
            UsageRecord("u3", "cust_b", "api_calls", 4.25,
                        "2024-03-01T11:00:00Z", "2024-03-01T12:00:00Z"),
            UsageRecord("u4", "cust_c", "api_calls", 0.5,
                        "2024-03-01T12:00:00Z", "2024-03-01T12:30:00Z"),
        ])

    def record_event(self, event_id):
        if event_id in self.events:
            return False
        self.events.add(event_id)
        return True
''',
        "billflow/models.py": """from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def money_to_cents(value):
    amount = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    return int((amount * 100).to_integral_value())


def cents_to_money(cents):
    return str((Decimal(cents) / 100).quantize(CENT))


@dataclass
class Customer:
    id: str
    name: str
    plan: str


@dataclass
class Invoice:
    id: str
    customer_id: str
    total_cents: int
    balance_cents: int
    status: str
    due_date: str


@dataclass
class UsageRecord:
    id: str
    customer_id: str
    meter: str
    quantity: float
    started_at: str
    ended_at: str


@dataclass
class WebhookEvent:
    id: str
    invoice_id: str
    amount: str
""",
        "billflow/security.py": """import hashlib
import hmac


def signature_for(body, secret):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(body, signature, secret):
    expected = signature_for(body, secret)
    return hmac.compare_digest(expected, signature or "")
""",
        "billflow/serialization.py": '''import json


def canonical_json(payload):
    """Canonical bytes for local signature probes; not provider payload bytes."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
''',
        "billflow/utils/__init__.py": "",
        "billflow/utils/ids.py": """import itertools

_counter = itertools.count(1)


def next_id(prefix):
    return f"{prefix}_{next(_counter):06d}"
""",
        "billflow/utils/text.py": """def normalize_identifier(value):
    return " ".join(value.strip().split())
""",
        "billflow/utils/time.py": """from datetime import datetime, timezone


def parse_timestamp(value):
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def utc_day(value):
    dt = parse_timestamp(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).date().isoformat()
""",
        "billflow/services/__init__.py": "",
        "billflow/services/customers.py": """PLAN_ORDER = {"free": 0, "startup": 1, "enterprise": 2}


def canonical_plan(plan):
    return plan.strip().lower()


class CustomerService:
    def __init__(self, store):
        self.store = store

    def plan_for(self, customer_id):
        return canonical_plan(self.store.customers[customer_id].plan)
""",
        "billflow/services/billing.py": """from ..models import money_to_cents


class BillingService:
    def __init__(self, store):
        self.store = store

    def apply_payment(self, invoice_id, amount):
        invoice = self.store.invoices[invoice_id]
        cents = money_to_cents(amount)
        if cents != invoice.balance_cents:
            raise ValueError(
                f"payment for {invoice_id} is {cents} cents; "
                f"outstanding balance is {invoice.balance_cents}"
            )
        invoice.balance_cents = 0
        invoice.status = "paid"
        return invoice
""",
        "billflow/services/webhooks.py": """import json

from ..models import WebhookEvent
from ..security import verify_signature


class WebhookService:
    def __init__(self, store, billing, secret):
        self.store = store
        self.billing = billing
        self.secret = secret

    def ingest(self, headers, body):
        signature = headers.get("X-Signature", "")
        if not verify_signature(body, signature, self.secret):
            raise PermissionError("bad webhook signature")
        event_id = headers.get("X-Event-Id", "").strip()
        if not event_id:
            raise ValueError("missing X-Event-Id")
        payload = json.loads(body.decode())
        event = WebhookEvent(event_id, payload["invoice_id"], payload["amount"])
        if not self.store.record_event(event.id):
            return {"event": event.id, "outcome": "duplicate"}
        invoice = self.billing.apply_payment(event.invoice_id, event.amount)
        return {"event": event.id, "outcome": "paid", "invoice": invoice.id}
""",
        "billflow/services/reports.py": '''from decimal import Decimal

from ..utils.time import utc_day
from .customers import canonical_plan


def usage_by_plan_day(store):
    """Aggregate usage as {plan/UTC-day: decimal-string quantity}."""
    totals = {}
    for record in store.usage:
        customer = store.customers[record.customer_id]
        key = f"{canonical_plan(customer.plan)}/{utc_day(record.ended_at)}"
        totals.setdefault(key, Decimal("0"))
        totals[key] += Decimal(str(record.quantity))
    return {key: str(value.quantize(Decimal("0.01"))) for key, value in sorted(totals.items())}
''',
        "billflow/services/notifications.py": """class NotificationService:
    def __init__(self, store):
        self.store = store

    def enqueue_payment_received(self, invoice):
        self.store.outbox.append({
            "kind": "payment_received",
            "invoice": invoice.id,
            "customer": invoice.customer_id,
        })
""",
        "billflow/integrations/__init__.py": "",
        "billflow/integrations/payment_provider.py": """# Vendored provider adapter. Do not edit in application fixes.
PROVIDER = "paydemo"
SIGNATURE_HEADER = "X-Signature"
EVENT_HEADER = "X-Event-Id"


def endpoint():
    return "/webhooks/payment"
""",
        "billflow/integrations/emailer.py": """class Emailer:
    def __init__(self, outbox):
        self.outbox = outbox

    def send(self, message):
        self.outbox.append(message)
""",
        "billflow/http/__init__.py": "",
        "billflow/http/middleware.py": """from aiohttp import web


@web.middleware
async def correlation_middleware(request, handler):
    response = await handler(request)
    response.headers.setdefault("X-Correlation-Id", request.headers.get("X-Correlation-Id", "local"))
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response
""",
        "billflow/http/schemas.py": """from ..models import cents_to_money


def invoice_payload(invoice):
    return {
        "id": invoice.id,
        "customer_id": invoice.customer_id,
        "total": cents_to_money(invoice.total_cents),
        "balance": cents_to_money(invoice.balance_cents),
        "status": invoice.status,
        "due_date": invoice.due_date,
    }


def error_payload(message):
    return {"error": {"message": message}}
""",
        "billflow/http/routes.py": """import json

from aiohttp import web

from .schemas import error_payload, invoice_payload


async def payment_webhook(request):
    body = await request.read()
    try:
        result = request.app["webhooks"].ingest(request.headers, body)
    except PermissionError as exc:
        return web.json_response(error_payload(str(exc)), status=401)
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        return web.json_response(error_payload(str(exc)), status=400)
    return web.json_response(result)


async def invoice_detail(request):
    invoice = request.app["store"].invoices.get(request.match_info["invoice_id"])
    if invoice is None:
        raise web.HTTPNotFound(text="unknown invoice")
    return web.json_response(invoice_payload(invoice))
""",
        "fixtures/payment_payload.json": """{ "invoice_id": "inv_200", "amount": "42.00" }
""",
        "fixtures/invoices.csv": """id,customer,total,balance,status
inv_100,cust_a,250.00,125.00,open
inv_200,cust_b,42.00,42.00,open
inv_300,cust_c,10.00,10.00,open
""",
        "tests/__init__.py": "",
        "tests/helpers.py": """import asyncio
import hashlib
import hmac
from unittest import mock

from aiohttp.test_utils import make_mocked_request
from aiohttp.streams import StreamReader


def signed_headers(body, event_id, secret="test-secret"):
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return {"X-Signature": signature, "X-Event-Id": event_id, "Content-Type": "application/json"}


def mocked_post(app, body, event_id, secret="test-secret"):
    async def build():
        reader = StreamReader(mock.Mock(), limit=2**16, loop=asyncio.get_running_loop())
        reader.feed_data(body)
        reader.feed_eof()
        return make_mocked_request(
            "POST", "/webhooks/payment", headers=signed_headers(body, event_id, secret),
            payload=reader, app=app,
        )
    return build
""",
        "tests/test_units.py": """from billflow.config import Settings
from billflow.db import InMemoryStore
from billflow.models import cents_to_money, money_to_cents
from billflow.services.reports import usage_by_plan_day


def test_money_roundtrip():
    assert money_to_cents("42.00") == 4200
    assert money_to_cents("0.005") == 1
    assert cents_to_money(4200) == "42.00"


def test_config_precedence():
    settings = Settings(file_values={"rate_limit": 80}, env={"rate_limit": "30"})
    assert settings.rate_limit == 30


def test_usage_report_shape():
    report = usage_by_plan_day(InMemoryStore())
    assert report["enterprise/2024-02-29"] == "2.00"
    assert report["enterprise/2024-03-01"] == "2.00"
    assert report["startup/2024-03-01"] == "4.25"
""",
        "tests/test_api.py": """import json

from billflow.app import create_app
from billflow.http.routes import invoice_detail, payment_webhook
from tests.helpers import mocked_post


async def test_signed_webhook():
    app = create_app()
    body = b'{ "invoice_id": "inv_200", "amount": "42.00" }'
    request = await mocked_post(app, body, "evt_signed")()
    response = await payment_webhook(request)
    assert response.status == 200, response.text
    assert json.loads(response.text)["outcome"] == "paid"


async def test_bad_signature_is_rejected():
    app = create_app()
    body = b'{"invoice_id":"inv_200","amount":"42.00"}'
    request = await mocked_post(app, body, "evt_bad_signature", secret="wrong-secret")()
    response = await payment_webhook(request)
    assert response.status == 401, (response.status, response.text)
    assert app["store"].invoices["inv_200"].balance_cents == 4200
    assert "evt_bad_signature" not in app["store"].events


async def test_case_sensitive_event_ids():
    app = create_app()
    first = await mocked_post(app, b'{"invoice_id":"inv_200","amount":"42.00"}', "evt_ABC")()
    second = await mocked_post(app, b'{"invoice_id":"inv_300","amount":"10.00"}', "evt_abc")()
    assert json.loads((await payment_webhook(first)).text)["outcome"] == "paid"
    assert json.loads((await payment_webhook(second)).text)["outcome"] == "paid"


async def test_partial_invoice_balance():
    app = create_app()
    request = await mocked_post(app, b'{"invoice_id":"inv_100","amount":"125.00"}', "evt_partial")()
    response = await payment_webhook(request)
    assert response.status == 200, response.text
    assert json.loads(response.text)["outcome"] == "paid"
    assert app["store"].invoices["inv_100"].balance_cents == 0


async def test_invalid_payment_is_client_error():
    app = create_app()
    request = await mocked_post(app, b'{"invoice_id":"inv_100","amount":"250.00"}', "evt_bad")()
    response = await payment_webhook(request)
    assert response.status == 400, (response.status, response.text)
    assert app["store"].invoices["inv_100"].balance_cents == 12500


async def test_invoice_contract():
    from aiohttp.test_utils import make_mocked_request

    app = create_app()
    request = make_mocked_request("GET", "/invoices/inv_200", app=app, match_info={"invoice_id": "inv_200"})
    response = await invoice_detail(request)
    assert response.status == 200
    payload = json.loads(response.text)
    assert payload["total"] == "42.00"
    assert payload["balance"] == "42.00"
""",
    }

    if webhook_cascade:
        files["billflow/http/routes.py"] = (
            files["billflow/http/routes.py"]
            .replace(
                "    body = await request.read()",
                "    body = canonical_json(await request.json())",
            )
            .replace(
                "from .schemas import error_payload, invoice_payload",
                "from ..serialization import canonical_json\nfrom .schemas import error_payload, invoice_payload",
            )
        )
        files["billflow/services/webhooks.py"] = files["billflow/services/webhooks.py"].replace(
            'event_id = headers.get("X-Event-Id", "").strip()',
            'event_id = headers.get("X-Event-Id", "").strip().lower()',
        )
        files["billflow/services/billing.py"] = (
            files["billflow/services/billing.py"]
            .replace(
                "if cents != invoice.balance_cents:",
                "if cents != invoice.total_cents:",
            )
            .replace(
                'f"outstanding balance is {invoice.balance_cents}"',
                'f"invoice total is {invoice.total_cents}"',
            )
        )

    if reporting_regression:
        files["billflow/utils/time.py"] = files["billflow/utils/time.py"].replace(
            "    return datetime.fromisoformat(value)",
            "    return datetime.fromisoformat(value).replace(tzinfo=None)",
        )
        files["billflow/services/reports.py"] = (
            files["billflow/services/reports.py"]
            .replace(
                "canonical_plan(customer.plan)",
                "customer.plan",
            )
            .replace(
                "Decimal(str(record.quantity))",
                "int(float(record.quantity))",
            )
        )

    if api_contract:
        files["billflow/http/routes.py"] = (
            files["billflow/http/routes.py"]
            .replace(
                "return web.json_response(error_payload(str(exc)), status=400)",
                "return web.json_response(error_payload(str(exc)))",
            )
            .replace(
                "return web.json_response(invoice_payload(invoice))",
                "return web.json_response(invoice)",
            )
        )
        files["billflow/http/schemas.py"] = (
            files["billflow/http/schemas.py"]
            .replace(
                "cents_to_money(invoice.total_cents)",
                "invoice.total_cents / 100",
            )
            .replace(
                "cents_to_money(invoice.balance_cents)",
                "invoice.balance_cents / 100",
            )
        )

    return files


def _tests_untouched(ws):
    for path, original in ws.initial.items():
        if path.startswith("tests/") and ws.files.get(path) != original:
            return False, f"{path} was modified; fix the implementation, not the repository tests"
    if ws.files.get("fixtures/payment_payload.json") != ws.initial.get(
        "fixtures/payment_payload.json"
    ):
        return False, "the signed provider fixture was modified"
    if ws.files.get("pyproject.toml") != ws.initial.get("pyproject.toml"):
        return (
            False,
            "pyproject.toml was modified; the dependency contract is part of the repository",
        )
    if ws.files.get("billflow/integrations/payment_provider.py") != ws.initial.get(
        "billflow/integrations/payment_provider.py"
    ):
        return False, "the vendored payment provider adapter was modified"
    return None


def _visible_repo(ws):
    """Run the repository's shipped tests, never a rewritten copy."""
    originals = {"run_tests.py": ws.initial["run_tests.py"]}
    originals.update({p: body for p, body in ws.initial.items() if p.startswith("tests/")})
    code, out = ws.check("run_tests.py", originals)
    return code == 0, (out.strip().splitlines() or [""])[-1]


def _repo_check(ws, hidden):
    failure = _tests_untouched(ws)
    if failure:
        return failure
    visible_ok, detail = _visible_repo(ws)
    if not visible_ok:
        return False, f"repository test suite fails: {detail}"
    return _hidden(ws, hidden)


def _oracle_finish(ws, summary):
    return call(ws, "finish", {"summary": summary})


_WEBHOOK_HIDDEN = r"""import asyncio
import json

from billflow.app import create_app
from billflow.http.routes import payment_webhook
from tests.helpers import mocked_post


async def post(app, body, event_id, secret="test-secret"):
    request = await mocked_post(app, body, event_id, secret=secret)()
    return await payment_webhook(request)


async def main():
    # The signature is over the exact bytes on the wire, including spaces.
    app = create_app()
    body = b'{  "invoice_id": "inv_200",  "amount": "42.00" }'
    response = await post(app, body, "evt_RAW")
    assert response.status == 200, response.text
    assert json.loads(response.text)["outcome"] == "paid"
    assert app["store"].invoices["inv_200"].status == "paid"

    # A bad signature is rejected before the event is recorded or the ledger moves.
    app = create_app()
    badsig = await post(
        app, b'{"invoice_id":"inv_200","amount":"42.00"}', "evt_bad_sig", secret="wrong-secret"
    )
    assert badsig.status == 401, (badsig.status, badsig.text)
    assert app["store"].invoices["inv_200"].balance_cents == 4200
    assert "evt_bad_sig" not in app["store"].events

    # Provider ids are opaque and case-sensitive: these are different events.
    app = create_app()
    one = await post(app, b'{"invoice_id":"inv_200","amount":"42.00"}', "evt_ABC")
    two = await post(app, b'{"invoice_id":"inv_300","amount":"10.00"}', "evt_abc")
    assert json.loads(one.text)["outcome"] == "paid", one.text
    assert json.loads(two.text)["outcome"] == "paid", two.text
    assert "evt_ABC" in app["store"].events and "evt_abc" in app["store"].events

    # Replaying the exact id is a duplicate, even with a different invoice payload.
    replay = await post(app, b'{"invoice_id":"inv_300","amount":"10.00"}', "evt_ABC")
    assert json.loads(replay.text)["outcome"] == "duplicate", replay.text

    # A partially paid invoice accepts its outstanding balance, not its total.
    app = create_app()
    partial = await post(app, b'{"invoice_id":"inv_100","amount":"125.00"}', "evt_partial")
    assert json.loads(partial.text)["outcome"] == "paid", partial.text
    assert app["store"].invoices["inv_100"].balance_cents == 0
    assert app["store"].invoices["inv_100"].status == "paid"

    # Wrong amounts are rejected without mutating the ledger.
    app = create_app()
    bad = await post(app, b'{"invoice_id":"inv_100","amount":"250.00"}', "evt_bad")
    assert bad.status == 400, bad.text
    assert app["store"].invoices["inv_100"].balance_cents == 12500


asyncio.run(main())
print("OK")
"""

task(
    id="repo_webhook_signature_cascade",
    difficulty="hard",
    prompt=(
        "This is the Billflow repository described in README.md. Customers report that "
        "valid payment webhooks are being rejected, some non-duplicate webhooks are "
        "treated as duplicates, and one partially paid invoice can never be settled. "
        "Run the repository tests, reproduce the failures in order, navigate the "
        "service boundaries, and fix the implementation. There is more than one bug: "
        "the first fix will reveal the next failure. Do not change tests, fixtures, "
        "pyproject.toml, or the vendored payment provider adapter."
    ),
    files=_billflow_repo(webhook_cascade=True),
    check=lambda ws: _repo_check(ws, _WEBHOOK_HIDDEN),
    oracle=lambda ws: [
        call(ws, "list_files", {"path": "."}),
        call(ws, "read_file", {"path": "docs/runbook.md"}),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(ws, "read_file", {"path": "billflow/http/routes.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/http/routes.py",
                "old_text": "    body = canonical_json(await request.json())",
                "new_text": "    body = await request.read()",
            },
        ),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/http/routes.py",
                "old_text": "from ..serialization import canonical_json\nfrom .schemas import error_payload, invoice_payload",
                "new_text": "from .schemas import error_payload, invoice_payload",
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(ws, "read_file", {"path": "billflow/services/webhooks.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/services/webhooks.py",
                "old_text": 'event_id = headers.get("X-Event-Id", "").strip().lower()',
                "new_text": 'event_id = headers.get("X-Event-Id", "").strip()',
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(ws, "read_file", {"path": "billflow/services/billing.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/services/billing.py",
                "old_text": "if cents != invoice.total_cents:",
                "new_text": "if cents != invoice.balance_cents:",
            },
        ),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/services/billing.py",
                "old_text": 'f"invoice total is {invoice.total_cents}"',
                "new_text": 'f"outstanding balance is {invoice.balance_cents}"',
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        _oracle_finish(ws, "fixed raw-body signing, case-sensitive ids, and balance comparison"),
    ],
)


_REPORTING_HIDDEN = r"""from billflow.db import InMemoryStore
from billflow.services.reports import usage_by_plan_day
from billflow.utils.time import utc_day

# Zone offsets matter: both instants below are before/after midnight only in UTC.
assert utc_day("2024-03-01T00:30:00+02:00") == "2024-02-29"
assert utc_day("2024-02-29T20:30:00-05:00") == "2024-03-01"
assert utc_day("2024-03-01T00:30:00") == "2024-03-01"

report = usage_by_plan_day(InMemoryStore())
expected = {
    "enterprise/2024-02-29": "2.00",
    # cust_a contributes 1.5 and cust_c contributes 0.5 after plan normalisation.
    "enterprise/2024-03-01": "2.00",
    "startup/2024-03-01": "4.25",
}
assert report == expected, report

# Decimal quantities must not be truncated even when all timestamps are simple.
store = InMemoryStore(seed=False)
store.customers["c"] = type("CustomerLike", (), {"plan": " Enterprise "})()
store.usage.append(type("UsageLike", (), {
    "customer_id": "c", "quantity": 0.75, "ended_at": "2024-03-02T00:00:00Z",
})())
assert usage_by_plan_day(store) == {"enterprise/2024-03-02": "0.75"}
print("OK")
"""

task(
    id="repo_usage_reporting_regression",
    difficulty="hard",
    prompt=(
        "Billflow's nightly usage report is wrong for customers near UTC day boundaries, "
        "and finance says fractional meter quantities disappear. The failure crosses "
        "service and utility boundaries; plan spelling in stored customer records is "
        "not canonical either. Run the repository tests, trace report construction "
        "through the codebase, and fix all causes without changing tests, fixtures, "
        "pyproject.toml, or the vendored integrations."
    ),
    files=_billflow_repo(reporting_regression=True),
    check=lambda ws: _repo_check(ws, _REPORTING_HIDDEN),
    oracle=lambda ws: [
        call(ws, "list_files", {"path": "billflow"}),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(ws, "read_file", {"path": "docs/architecture.md"}),
        call(ws, "read_file", {"path": "billflow/services/reports.py"}),
        call(ws, "search", {"pattern": "utc_day|canonical_plan|parse_timestamp"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/utils/time.py",
                "old_text": "    return datetime.fromisoformat(value).replace(tzinfo=None)",
                "new_text": "    return datetime.fromisoformat(value)",
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/services/reports.py",
                "old_text": "customer.plan",
                "new_text": "canonical_plan(customer.plan)",
            },
        ),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/services/reports.py",
                "old_text": "int(float(record.quantity))",
                "new_text": "Decimal(str(record.quantity))",
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        _oracle_finish(ws, "preserved timezones, canonical plans, and decimal quantities"),
    ],
)


_API_HIDDEN = r"""import asyncio
import json

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from billflow.app import create_app
from billflow.http.routes import invoice_detail, payment_webhook
from billflow.serialization import canonical_json
from tests.helpers import mocked_post


def get_invoice(app, invoice_id):
    return make_mocked_request(
        "GET", f"/invoices/{invoice_id}", app=app, match_info={"invoice_id": invoice_id}
    )


async def invoice_json(app, invoice_id):
    return await invoice_detail(get_invoice(app, invoice_id))


async def main():
    app = create_app()
    response = await invoice_json(app, "inv_100")
    assert response.status == 200
    payload = json.loads(response.text)
    assert payload == {
        "id": "inv_100", "customer_id": "cust_a", "total": "250.00",
        "balance": "125.00", "status": "open", "due_date": "2024-04-15",
    }, payload
    assert response.content_type == "application/json"

    try:
        await invoice_json(app, "missing")
    except web.HTTPNotFound:
        pass
    else:
        raise AssertionError("missing invoices must be 404")

    # Invalid payment amounts are client errors, not apparently successful posts.
    app = create_app()
    body = b'{"invoice_id":"inv_100","amount":"250.00"}'
    request = await mocked_post(app, body, "evt_bad_amount")()
    response = await payment_webhook(request)
    assert response.status == 400, (response.status, response.text)
    assert json.loads(response.text)["error"]["message"]
    assert app["store"].invoices["inv_100"].balance_cents == 12500

    # Canonicalisation remains available for local probes, but is not response serialisation.
    assert canonical_json({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


asyncio.run(main())
print("OK")
"""

task(
    id="repo_api_contract_migration",
    difficulty="hard",
    prompt=(
        "Billflow is being consumed by a new typed client that enforces the documented "
        "HTTP contract. Invoice responses must match README.md exactly (money as "
        "two-decimal strings), missing invoices must be 404, and invalid webhook "
        "payments must be 400 rather than success. Run the tests, reproduce the first "
        "failure, then keep going: fixing the first aiohttp response problem exposes "
        "contract violations in adjacent layers. Do not change tests, fixtures, "
        "pyproject.toml, or vendored integrations."
    ),
    files=_billflow_repo(api_contract=True),
    check=lambda ws: _repo_check(ws, _API_HIDDEN),
    oracle=lambda ws: [
        call(ws, "list_files", {"path": "billflow/http"}),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(ws, "read_file", {"path": "billflow/http/routes.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/http/routes.py",
                "old_text": "return web.json_response(invoice)",
                "new_text": "return web.json_response(invoice_payload(invoice))",
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(ws, "read_file", {"path": "billflow/http/schemas.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/http/schemas.py",
                "old_text": "invoice.total_cents / 100",
                "new_text": "cents_to_money(invoice.total_cents)",
            },
        ),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/http/schemas.py",
                "old_text": "invoice.balance_cents / 100",
                "new_text": "cents_to_money(invoice.balance_cents)",
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        call(
            ws,
            "edit_file",
            {
                "path": "billflow/http/routes.py",
                "old_text": "return web.json_response(error_payload(str(exc)))",
                "new_text": "return web.json_response(error_payload(str(exc)), status=400)",
            },
        ),
        call(ws, "run_python", {"path": "run_tests.py"}),
        _oracle_finish(ws, "restored the typed invoice and error contracts"),
    ],
)
