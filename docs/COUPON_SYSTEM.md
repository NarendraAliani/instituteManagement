# Coupon Code System Documentation

## Overview

The IMS platform includes a comprehensive enterprise-grade coupon/promo code system for subscription payments. This document explains how to use and manage coupon codes.

## Features

### Discount Types
1. **Percentage Discount** - Reduces the price by a percentage (e.g., 20% off)
2. **Flat Amount Discount** - Reduces the price by a fixed amount (e.g., ₹500 off)
3. **Trial Extension** - Extends the free trial period by a number of days

### Restrictions & Eligibility
- **Plan-specific** - Restrict coupons to specific subscription plans (Basic, Pro, Enterprise)
- **Institute-specific** - Target specific institutes or make globally available
- **First purchase only** - Limit to new customers
- **Upgrade only** - Limit to existing customers upgrading their plan
- **Time-based** - Set start and end dates for campaigns
- **Minimum purchase amount** - Require a minimum order value

### Usage Limits
- **Per-code limit** - Maximum redemptions per individual code
- **Per-offer limit** - Maximum redemptions across all codes in an offer
- **Per-institute limit** - Maximum redemptions per institute

## User Flow

### For Institute Users (During Payment)

1. **Navigate to Upgrade Plan**
   - Go to Subscription → Upgrade Plan
   - Select desired plan (Basic, Pro, or Enterprise)

2. **Enter Coupon Code**
   - In the upgrade modal, find the "Have a Coupon Code?" section
   - Enter your coupon code (case-insensitive)
   - Click "Apply" button

3. **Validation**
   - System validates the coupon in real-time
   - Shows discount amount and final price
   - Displays error if coupon is invalid or expired

4. **Complete Payment**
   - Proceed with payment using Razorpay or manual payment
   - Coupon discount is automatically applied to the order
   - Payment receipt shows original price, discount, and final amount

5. **Receive Confirmation**
   - Email receipt sent automatically after successful payment
   - Receipt includes coupon code used and discount amount
   - Subscription activation email sent separately

### For SuperAdmins (Managing Coupons)

#### Creating a Campaign

1. Navigate to Promotions Dashboard (SuperAdmin only)
2. Create a new campaign:
   - Name: Campaign identifier
   - Description: Campaign details
   - Start/End dates: Campaign validity period
   - Active status: Enable/disable campaign

#### Creating an Offer

1. From Promotions Dashboard, create a new offer:
   - **Name**: Offer identifier
   - **Campaign**: Link to campaign (optional)
   - **Discount Type**: PERCENT, FLAT, or TRIAL_EXTEND_DAYS
   - **Discount Value**: Percentage, amount, or days
   - **Currency**: INR (default)
   - **Minimum Purchase**: Optional minimum amount
   - **Allowed Plans**: Comma-separated plan names (BASIC, PRO, ENTERPRISE)
   - **Start/End Dates**: Offer validity period
   - **Usage Limits**: Set max redemptions
   - **Restrictions**: First purchase only, upgrade only, etc.

2. Save the offer

#### Generating Codes

1. From Promotions Dashboard, find your offer
2. Click "Generate Codes"
3. Enter number of codes to generate (1-5000)
4. System generates unique, random codes
5. Codes are automatically linked to the offer

#### Bulk Code Generation

Codes are generated using a secure random algorithm:
- 10 characters by default
- Uppercase letters and numbers only
- Excludes ambiguous characters (O, 0, I, 1)
- Example: `ABCD1234EF`

#### Viewing Analytics

Navigate to `/api/v1/billing/coupons/analytics/` (SuperAdmin only) to view:
- Total redemptions per offer
- Revenue impact
- Usage by institute
- Redemption timeline

## API Endpoints

### Validate Coupon
```http
POST /api/v1/billing/coupons/validate/
Content-Type: application/json
Authorization: Bearer <token>

{
  "code": "SUMMER2024",
  "plan_name": "PRO"
}
```

**Response (Success):**
```json
{
  "status": "ok",
  "code": "SUMMER2024",
  "discount_type": "PERCENT",
  "discount_amount": "799.80",
  "amount_before": "3999.00",
  "amount_after": "3199.20",
  "trial_extend_days": 0
}
```

**Response (Error):**
```json
{
  "status": "error",
  "code": "expired",
  "message": "Promo code has expired or is not yet active."
}
```

### Apply Coupon (Pre-checkout)
```http
POST /api/v1/billing/coupons/apply/
Content-Type: application/json
Authorization: Bearer <token>

{
  "code": "SUMMER2024",
  "plan_name": "PRO"
}
```

Creates a redemption record in APPLIED status.

### Create Payment Order (with Coupon)
```http
POST /api/v1/payment/create-order/
Content-Type: application/json
Authorization: Bearer <token>

{
  "plan_name": "PRO",
  "promo_code": "SUMMER2024"
}
```

Server validates coupon and creates Razorpay order with discounted amount.

## Database Models

### PromoCampaign
- Global campaign container
- Groups multiple offers
- Has start/end dates and active status

### PromoOffer
- Defines discount rules and eligibility
- Links to campaign
- Contains all business logic

### PromoCode
- Individual redeemable code strings
- Links to offer
- Has own max redemptions limit

### PromoRedemption
- Tracks redemption lifecycle
- States: APPLIED → REDEEMED
- Tenant-scoped (per institute)

### PromoAuditLog
- Immutable audit trail
- Tracks all validation and redemption events
- Includes IP address and user info

## Email Notifications

### Payment Receipt Email
Sent automatically after successful payment:
- Institute name and plan details
- Payment ID and order ID
- Original amount, discount, and final amount
- Coupon code used (if applicable)
- Subscription validity dates

### Subscription Activated Email
Sent after payment confirmation:
- Plan name and features
- Validity period
- Access instructions

### Payment Failed Email
Sent if payment fails:
- Failure reason
- Retry instructions
- Support contact

## Security Features

1. **Server-side Validation**
   - All coupon validation happens on the server
   - Client cannot manipulate discount amounts
   - Webhook validates against canonical BillingOrderIntent

2. **Idempotency Protection**
   - Webhook events are deduplicated
   - Prevents double-redemption
   - Uses event key hashing

3. **Concurrency Safety**
   - Atomic counters for usage limits
   - SELECT FOR UPDATE on critical operations
   - Race condition protection

4. **Audit Trail**
   - All validation attempts logged
   - Redemption history preserved
   - IP address tracking

5. **Tenant Isolation**
   - Row-level security (RLS)
   - Institute-scoped queries
   - Prevents cross-tenant access

## Error Codes

| Code | Message | Meaning |
|------|---------|---------|
| `invalid_code` | Invalid promo code | Code format is invalid |
| `not_found` | Promo code is not active | Code doesn't exist or is inactive |
| `expired` | Promo code has expired | Outside validity window |
| `not_eligible` | Not available for this institute | Institute not in allowed list |
| `plan_not_eligible` | Not valid for this plan | Plan not in allowed list |
| `min_amount` | Doesn't meet minimum | Purchase amount too low |
| `not_first_purchase` | Only valid for first purchase | Institute has previous payments |
| `upgrade_only` | Only valid for upgrades | Institute must have active subscription |
| `usage_limit` | Usage limit reached | Max redemptions exceeded |
| `duplicate` | Already redeemed | Institute already used this code |

## Testing

### Test Coupon Creation

1. Create a test offer:
   - Name: "Test 20% Off"
   - Discount Type: PERCENT
   - Percent Off: 20
   - Allowed Plans: PRO
   - No usage limits

2. Generate 10 test codes

3. Test validation:
   ```bash
   curl -X POST http://localhost:8000/api/v1/billing/coupons/validate/ \
     -H "Authorization: Bearer <token>" \
     -H "Content-Type: application/json" \
     -d '{"code":"TEST123","plan_name":"PRO"}'
   ```

4. Test payment flow:
   - Use Razorpay test mode
   - Apply coupon during checkout
   - Complete test payment
   - Verify email receipt

### Test Scenarios

1. **Valid Coupon**: Should apply discount
2. **Expired Coupon**: Should reject with error
3. **Wrong Plan**: Should reject if plan not allowed
4. **Usage Limit**: Should reject after limit reached
5. **Duplicate**: Should reject if already redeemed
6. **Invalid Code**: Should reject with error

## Troubleshooting

### Coupon Not Applying
- Check if coupon is active
- Verify plan eligibility
- Check validity dates
- Verify usage limits not exceeded

### Email Not Received
- Check institute contact_email is set
- Verify SMTP settings in Django settings
- Check email logs in communications app
- Verify email service is not failing silently

### Discount Amount Wrong
- Server calculates discount, not client
- Check offer discount_type and value
- Verify min_purchase_amount requirements
- Check for rounding issues (uses Decimal)

### Webhook Not Processing
- Verify Razorpay webhook secret is configured
- Check webhook signature validation
- Review BillingWebhookEvent for duplicates
- Check BillingEventLedger for processing logs

## Best Practices

1. **Always test in test mode first**
2. **Set reasonable usage limits**
3. **Use time-based restrictions**
4. **Monitor redemption analytics**
5. **Keep audit logs for compliance**
6. **Use descriptive campaign names**
7. **Document coupon distribution channels**
8. **Review expired campaigns regularly**

## Future Enhancements

Potential improvements:
- Stackable coupons (currently not supported)
- Referral code system
- Automatic coupon application based on user segments
- Coupon code import from CSV
- Advanced analytics dashboard
- A/B testing for offers
- Dynamic pricing based on usage
