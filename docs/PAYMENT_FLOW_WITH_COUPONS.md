# Payment Flow with Coupon Codes - Visual Guide

## Complete Payment Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER JOURNEY                                 │
└─────────────────────────────────────────────────────────────────────┘

1. USER SELECTS PLAN
   ┌──────────────┐
   │ Upgrade Plan │
   │   Page       │
   └──────┬───────┘
          │
          ▼
   ┌──────────────┐
   │ Select Plan  │
   │ (Pro)        │
   └──────┬───────┘
          │
          ▼

2. PAYMENT MODAL OPENS
   ┌─────────────────────────────────────┐
   │ Upgrade to Pro - ₹3,999/month       │
   │                                     │
   │ ┌─────────────────────────────────┐ │
   │ │ Have a Coupon Code?             │ │
   │ │ ┌─────────────┬──────────────┐  │ │
   │ │ │ SUMMER2024  │ [Apply]      │  │ │
   │ │ └─────────────┴──────────────┘  │ │
   │ └─────────────────────────────────┘ │
   │                                     │
   │ Payment Method:                     │
   │ ○ Online Payment (Razorpay)         │
   │ ○ Manual Payment                    │
   │                                     │
   │ [Cancel]  [Confirm Upgrade]         │
   └─────────────────────────────────────┘
          │
          ▼

3. USER ENTERS COUPON & CLICKS APPLY
   ┌──────────────────────────────────────┐
   │ JavaScript AJAX Call                 │
   │ POST /api/v1/billing/coupons/validate/ │
   │ { code: "SUMMER2024", plan: "PRO" }  │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ Backend Validation (PromoService)    │
   │ • Check code exists & active         │
   │ • Check validity dates               │
   │ • Check plan eligibility             │
   │ • Check usage limits                 │
   │ • Calculate discount                 │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ Response: Discount Details           │
   │ {                                    │
   │   status: "ok",                      │
   │   discount_amount: "799.80",         │
   │   amount_before: "3999.00",          │
   │   amount_after: "3199.20"            │
   │ }                                    │
   └──────────────┬───────────────────────┘
                  │
                  ▼

4. DISCOUNT DISPLAYED
   ┌─────────────────────────────────────┐
   │ ✅ Coupon Applied!                   │
   │ Discount: ₹799                       │
   │ Original: ₹3,999                     │
   │ Final Amount: ₹3,200                 │
   │ [Remove]                             │
   └─────────────────────────────────────┘
          │
          ▼

5. USER CONFIRMS PAYMENT
   ┌──────────────────────────────────────┐
   │ JavaScript: Create Order             │
   │ POST /api/v1/payment/create-order/   │
   │ {                                    │
   │   plan_name: "PRO",                  │
   │   promo_code: "SUMMER2024"           │
   │ }                                    │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ Backend: Create Billing Intent       │
   │ • Validate coupon again (server)     │
   │ • Create PromoRedemption (APPLIED)   │
   │ • Create BillingOrderIntent          │
   │ • Create Razorpay order              │
   │ • Log COUPON_APPLIED event           │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ Response: Razorpay Order Details     │
   │ {                                    │
   │   order_id: "order_xyz123",          │
   │   amount: 319920,  (in paise)        │
   │   razorpay_key_id: "rzp_live_..."    │
   │ }                                    │
   └──────────────┬───────────────────────┘
                  │
                  ▼

6. RAZORPAY CHECKOUT OPENS
   ┌─────────────────────────────────────┐
   │ Razorpay Payment Gateway             │
   │                                     │
   │ Amount: ₹3,200                       │
   │                                     │
   │ [Card] [UPI] [NetBanking] [Wallet]  │
   │                                     │
   │ User completes payment...            │
   └─────────────────────────────────────┘
          │
          ▼

7. PAYMENT SUCCESSFUL
   ┌──────────────────────────────────────┐
   │ Razorpay → Webhook                   │
   │ POST /api/v1/payment/webhook/        │
   │ {                                    │
   │   event: "payment.captured",         │
   │   payment_id: "pay_abc123",          │
   │   order_id: "order_xyz123",          │
   │   amount: 319920                     │
   │ }                                    │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ Webhook Processing                   │
   │ 1. Verify signature                  │
   │ 2. Check idempotency                 │
   │ 3. Load BillingOrderIntent           │
   │ 4. Validate amount matches           │
   │ 5. Create BillingTransaction         │
   │ 6. Update intent → PAID              │
   │ 7. Mark coupon → REDEEMED            │
   │ 8. Activate subscription             │
   │ 9. Log ledger events                 │
   │ 10. Send emails ← NEW!               │
   └──────────────┬───────────────────────┘
                  │
                  ▼

8. EMAIL NOTIFICATIONS SENT
   ┌──────────────────────────────────────┐
   │ EmailService.send_payment_receipt()  │
   │ ┌────────────────────────────────┐   │
   │ │ Payment Receipt Email          │   │
   │ │ • Institute name               │   │
   │ │ • Plan: Pro                    │   │
   │ │ • Original: ₹3,999             │   │
   │ │ • Coupon: SUMMER2024           │   │
   │ │ • Discount: -₹799              │   │
   │ │ • Paid: ₹3,200                 │   │
   │ │ • Payment ID: pay_abc123       │   │
   │ │ • Valid: 01 Jan - 31 Jan       │   │
   │ └────────────────────────────────┘   │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ EmailService.send_subscription_      │
   │              activated()             │
   │ ┌────────────────────────────────┐   │
   │ │ Subscription Activated Email   │   │
   │ │ • Plan activated: Pro          │   │
   │ │ • Features unlocked            │   │
   │ │ • Validity period              │   │
   │ └────────────────────────────────┘   │
   └──────────────┬───────────────────────┘
                  │
                  ▼

9. USER RECEIVES CONFIRMATION
   ┌─────────────────────────────────────┐
   │ ✉️ Email Inbox                       │
   │                                     │
   │ 📧 Payment Receipt - Pro Plan        │
   │    Amount Paid: ₹3,200              │
   │    (Saved ₹799 with SUMMER2024)     │
   │                                     │
   │ 📧 Subscription Activated            │
   │    Your Pro plan is now active!     │
   └─────────────────────────────────────┘
          │
          ▼
   ┌─────────────────────────────────────┐
   │ 🎉 SUCCESS!                          │
   │ Plan activated, emails sent          │
   └─────────────────────────────────────┘
```

## Database State Changes

```
BEFORE PAYMENT:
┌─────────────────────────────────────────────────────────────┐
│ PromoRedemption                                             │
│ • status: APPLIED                                           │
│ • billing_reference_id: ""                                  │
├─────────────────────────────────────────────────────────────┤
│ BillingOrderIntent                                          │
│ • status: ORDER_CREATED                                     │
│ • razorpay_order_id: "order_xyz123"                         │
│ • razorpay_payment_id: ""                                   │
│ • promo_code: "SUMMER2024"                                  │
│ • discount_amount: 799.80                                   │
│ • payable_amount: 3199.20                                   │
├─────────────────────────────────────────────────────────────┤
│ Subscription                                                │
│ • status: PENDING_VERIFICATION                              │
│ • is_active: False                                          │
└─────────────────────────────────────────────────────────────┘

AFTER PAYMENT:
┌─────────────────────────────────────────────────────────────┐
│ PromoRedemption                                             │
│ • status: REDEEMED ✓                                        │
│ • billing_reference_id: "pay_abc123" ✓                      │
├─────────────────────────────────────────────────────────────┤
│ BillingOrderIntent                                          │
│ • status: PAID ✓                                            │
│ • razorpay_order_id: "order_xyz123"                         │
│ • razorpay_payment_id: "pay_abc123" ✓                       │
│ • promo_code: "SUMMER2024"                                  │
│ • discount_amount: 799.80                                   │
│ • payable_amount: 3199.20                                   │
├─────────────────────────────────────────────────────────────┤
│ BillingTransaction (NEW)                                    │
│ • status: SUCCESS ✓                                         │
│ • amount: 3199.20                                           │
│ • reference_id: "pay_abc123"                                │
├─────────────────────────────────────────────────────────────┤
│ Subscription                                                │
│ • status: ACTIVE ✓                                          │
│ • is_active: True ✓                                         │
│ • payment_reference: "pay_abc123" ✓                         │
├─────────────────────────────────────────────────────────────┤
│ BillingEventLedger (NEW ENTRIES)                            │
│ • PAYMENT_CAPTURED                                          │
│ • COUPON_REDEEMED                                           │
│ • SUBSCRIPTION_ACTIVATED                                    │
└─────────────────────────────────────────────────────────────┘
```

## Error Handling Flow

```
IF COUPON VALIDATION FAILS:
┌──────────────────────────────────────┐
│ User enters invalid coupon           │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ Backend returns error                │
│ { status: "error",                   │
│   code: "expired",                   │
│   message: "Coupon has expired" }    │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ Frontend shows error message         │
│ ❌ Coupon has expired                │
└──────────────────────────────────────┘

IF PAYMENT FAILS:
┌──────────────────────────────────────┐
│ Razorpay payment fails               │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ Webhook: payment.failed              │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ Update intent → FAILED               │
│ Update subscription → SUSPENDED      │
│ Send payment_failed email            │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ User receives failure email          │
│ Coupon remains APPLIED (can retry)   │
└──────────────────────────────────────┘

IF EMAIL FAILS:
┌──────────────────────────────────────┐
│ Email service throws exception       │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ Exception caught in try-except       │
│ Error logged to communications log   │
│ Webhook continues successfully       │
└──────────────┬───────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│ Payment still processed              │
│ Subscription still activated         │
│ Admin can resend email manually      │
└──────────────────────────────────────┘
```

## Key Integration Points

### 1. Frontend → Backend (Validation)
```javascript
// upgrade_plan.html
fetch('/api/v1/billing/coupons/validate/', {
    method: 'POST',
    body: JSON.stringify({
        code: couponCode,
        plan_name: planName
    })
})
```

### 2. Frontend → Backend (Order Creation)
```javascript
// upgrade_plan.html
fetch('/api/v1/payment/create-order/', {
    method: 'POST',
    body: JSON.stringify({
        plan_name: planName,
        promo_code: appliedCoupon.code  // ← Coupon included
    })
})
```

### 3. Backend → Razorpay (Order Creation)
```python
# payment_views.py
client.order.create(data={
    "amount": amount_paise,  # Discounted amount
    "notes": {
        "promo_code": promo_code,
        "promo_discount_rupees": str(discount_rupees)
    }
})
```

### 4. Razorpay → Backend (Webhook)
```python
# payment_views.py
@api_view(['POST'])
def payment_webhook(request):
    # Verify signature
    # Process payment
    # Mark coupon as REDEEMED
    # Send emails ← NEW!
```

### 5. Backend → Email Service
```python
# payment_views.py (in webhook)
EmailService.send_payment_receipt(
    institute=institute,
    subscription=subscription,
    billing_intent=intent,
    user_email=institute.contact_email
)
```

## Security Checkpoints

```
1. Frontend Validation (UX only)
   └─ Shows immediate feedback
   
2. Server Validation (create-order)
   └─ Validates coupon eligibility
   └─ Creates APPLIED redemption
   └─ Calculates discount
   
3. Razorpay Order Creation
   └─ Uses discounted amount
   └─ Stores coupon in notes
   
4. Webhook Signature Verification
   └─ Validates webhook authenticity
   
5. Intent Amount Validation
   └─ Ensures payment matches intent
   
6. Coupon Redemption Finalization
   └─ Marks as REDEEMED
   └─ Increments usage counters
   
7. Audit Logging
   └─ Records all events
```

## Summary

This visual guide shows the complete flow from user entering a coupon code to receiving email confirmation. The system ensures:

✅ **Real-time validation** - Users see discount immediately
✅ **Server-side security** - All validation happens on backend
✅ **Atomic transactions** - Database consistency guaranteed
✅ **Automated emails** - Receipts sent automatically
✅ **Error resilience** - Email failures don't block payments
✅ **Complete audit trail** - All events logged

The integration is seamless and production-ready!
