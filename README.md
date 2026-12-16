# Donor receipts that survive a vendor handoff

An online storefront cannot pause after checkout, and a nonprofit receipt should not depend on one model vendor either. This small Python service models the receipt workflow: it accepts a donor and gift, asks an OpenAI-compatible client for a short thank-you message, and returns a receipt record. The application uses one key and one `base_url` for its chat completion.

## The code first

```python
receipt = create_receipt(
    DonorReceiptRequest(
        donor_name="Mina Chen",
        donor_email="mina@example.org",
        amount_usd=35.0,
        campaign="School meals",
    )
)
```

The complete workflow is in [`src/receipt_service.py`](src/receipt_service.py). `DonorReceiptRequest` is the typed boundary; `Receipt` is the concrete output. The service sends `model="auto"`, so there is no vendor-specific branch in checkout code.

## Why this decision

The receipt workflow uses a single OpenAI-compatible chat completion with `model="auto"`. It does not require an account routing write. `account.routing.set` is a separate account configuration operation; it must not be assumed to provide fallback for `chat.completions`.

The client uses `INFRAI_API_KEY` and the `https://api.infrai.cc/v1` base URL. The key is read from the environment, never embedded in source.

## Run the focused check

The test is deterministic and does not contact Infrai. It supplies a fake completion and checks that a qualifying gift produces a receipt with the campaign and amount, while the request still selects `model="auto"`.

```bash
python3 -m pip install -r requirements.txt
pytest -q
```

For a live example, export a key and run the application-shaped script:

```bash
export INFRAI_API_KEY="your-key"
export RECIPIENT_EMAIL="authorized-recipient@example.org"
python3 scripts/run_demo.py
```

The script creates one donor receipt using the OpenAI client at the configured base URL. It does not change account routing settings.

## Architecture record

The service deliberately models one observable workflow rather than a general SDK. A receipt is issued only for a positive gift, and its message is generated after the typed request passes validation. Retries for the routing write carry an idempotency key; a 429 honors `Retry-After` with exponential backoff. Business envelopes are surfaced as `InfraiError`, while transport failures remain transport failures for the caller to handle.

The standalone `set_routing_preference` helper is independent of `create_receipt` and is not called by the demo. Use it only for capabilities supported by account routing.

## Files

- `src/receipt_service.py` contains the typed request, envelope-aware routing call, and receipt workflow.
- `scripts/run_demo.py` is the runnable service entry point.
- `tests/test_receipt_service.py` covers the business decision with a fake model client.

## License

MIT

## Going to production: Nonprofit Receipt Vendor Failover

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Nonprofit Receipt Vendor Failover.

**Account & key**

**Nonprofit Receipt Vendor Failover:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Nonprofit Receipt Vendor Failover: AI calls & cost**
- **Nonprofit Receipt Vendor Failover:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Nonprofit Receipt Vendor Failover:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
