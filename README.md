# Stripe FX Payout Variance Reconciler (STRIPE)

Automates multi-currency payout reconciliation by matching Stripe balance transactions against bank deposits, calculating exact FX conversion variances, intermediary banking fees, and automatic general ledger journal entries.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/stripe/stripe-fx-payout-variance-reconciler
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/stripe/stripe-fx-payout-variance-reconciler/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/stripe/stripe-fx-payout-variance-reconciler`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/stripe-fx-payout-variance-reconciler/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
