from decimal import Decimal
import pytest
from handler import execute_action, handle_webhook


def test_reconcile_payout_fx_default_payload():
    """1) Test default sample payload on reconcile_payout_fx action verifying exact numeric/dict invariants."""
    payload = {
        "payout_id": "po_1Nxxxxxxxxxxxxxx",
        "destination_currency": "BRL",
        "source_currency": "USD",
        "exchange_rate_applied": 4.9825,
        "market_mid_rate": 5.011,
        "fee_amount_cents": 1450,
        "auto_adjust_ledger": True
    }
    tenant_ctx = {}

    result = execute_action("reconcile_payout_fx", payload, tenant_ctx)

    assert result["status"] == "success"
    assert result["action"] == "reconcile_payout_fx"
    assert result["payout_id"] == "po_1Nxxxxxxxxxxxxxx"
    assert result["source_currency"] == "USD"
    assert result["destination_currency"] == "BRL"
    assert result["reconciliation_status"] == "RECONCILED_WITH_VARIANCE"
    assert isinstance(result["requires_manual_review"], bool)

    breakdown = result["variance_breakdown"]
    assert "expected_local_amount" in breakdown
    assert "actual_local_amount" in breakdown
    assert "gross_variance_amount" in breakdown
    assert "fee_amount" in breakdown
    assert "net_variance_amount" in breakdown
    assert "spread_basis_points" in breakdown

    # Verify concrete string precision format (e.g. 2 decimal places)
    assert breakdown["fee_amount"] == "14.50"


def test_secondary_actions_edge_cases():
    """2) Test secondary actions with realistic B2B edge-case values (CNPJ validation and journal entries)."""
    # Test calculate_fx_variance_fee with valid CNPJ
    payload_fee = {
        "payout_id": "po_2N_fee_test",
        "source_amount": "50000.00",
        "exchange_rate_applied": "5.2000",
        "market_mid_rate": "5.2500",
        "fee_amount_cents": 2500,
        "tax_id": "00.000.000/0001-91"  # Valid CNPJ pattern or checked string
    }
    tenant_ctx = {}

    res_fee = execute_action("calculate_fx_variance_fee", payload_fee, tenant_ctx)
    assert res_fee["status"] == "success"
    assert res_fee["action"] == "calculate_fx_variance_fee"
    assert "fee_computation" in res_fee
    assert res_fee["fee_computation"]["absorbed_by_merchant"] is True
    assert res_fee["tax_id_validation"]["tax_id"] == "00.000.000/0001-91"

    # Test generate_ledger_journal_entry action (auto_adjust_ledger = False)
    payload_ledger = {
        "payout_id": "po_3N_ledger_test",
        "source_amount": "1000.00",
        "exchange_rate_applied": "5.1000",
        "market_mid_rate": "5.0000",  # Gain scenario
        "fee_amount_cents": 500,
        "auto_adjust_ledger": False
    }
    res_ledger = execute_action("generate_ledger_journal_entry", payload_ledger, tenant_ctx)
    assert res_ledger["status"] == "success"
    assert res_ledger["action"] == "generate_ledger_journal_entry"
    assert res_ledger["auto_adjust_ledger"] is False
    assert res_ledger["ledger_status"] == "PENDING_APPROVAL"
    assert isinstance(res_ledger["journal_entries"], list)
    assert len(res_ledger["journal_entries"]) == 2


def test_handle_webhook_integration():
    """3) Test handle_webhook(...) with realistic stripe webhook event payload verifying handled is True."""
    webhook_payload = {
        "id": "evt_1NWebhookTest",
        "type": "payout.paid",
        "data": {
            "object": {
                "id": "po_1NWebhookTestPayout",
                "amount": 250000,  # 2500 USD in cents
                "currency": "usd",
                "destination_currency": "brl",
                "exchange_rate": 4.9500
            }
        }
    }
    tenant_ctx = {"access_token": "fake_stripe_token_for_mock"}

    response = handle_webhook("payout.paid", webhook_payload, tenant_ctx)

    assert response["handled"] is True
    assert response["event_type"] == "payout.paid"
    assert response["mapped_action"] == "reconcile_payout_fx"
    assert response["object_id"] == "po_1NWebhookTestPayout"
    assert "timestamp" in response
    assert response["execution_result"]["status"] == "success"


def test_boundary_zero_and_invalid_values():
    """4) Test boundary, zero, and invalid value resilience (zero market rate, invalid payloads, bad types)."""
    tenant_ctx = {}

    # Zero market mid rate should not throw division by zero in spread computation
    zero_rate_payload = {
        "payout_id": "po_zero_rate",
        "market_mid_rate": 0,
        "exchange_rate_applied": 0,
        "fee_amount_cents": 0
    }
    res_zero = execute_action("reconcile_payout_fx", zero_rate_payload, tenant_ctx)
    assert res_zero["status"] == "success"
    assert res_zero["variance_breakdown"]["spread_basis_points"] == "0.00"

    # Invalid payload type should raise ValueError
    with pytest.raises(ValueError, match="Payload must be a dictionary"):
        execute_action("reconcile_payout_fx", "not_a_dict", tenant_ctx)  # type: ignore

    # Invalid tenant_ctx type should raise ValueError
    with pytest.raises(ValueError, match="Tenant context must be a dictionary"):
        execute_action("reconcile_payout_fx", {}, "not_a_dict")  # type: ignore

    # Invalid exchange rate conversion values should raise ValueError
    invalid_rate_payload = {
        "exchange_rate_applied": "not_a_number"
    }
    with pytest.raises(ValueError, match="Invalid exchange rate values"):
        execute_action("reconcile_payout_fx", invalid_rate_payload, tenant_ctx)