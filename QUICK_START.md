# 🚀 Coupon System - Quick Start Guide

## For Developers

### 1. Test the System (5 minutes)

```bash
# 1. Start development server
python manage.py runserver

# 2. Open browser
http://localhost:8000/subscription/upgrade/

# 3. Click "Upgrade to Pro"

# 4. Enter test coupon: TEST123

# 5. Click "Apply" and verify discount shows
```

### 2. Create Test Coupons (2 minutes)

```python
# Run in Django shell: python manage.py shell

from promotions.models import PromoOffer, PromoCode
from django.utils import timezone
from datetime import timedelta

# Create 20% off offer
offer = PromoOffer.objects.create(
    name="20% Off Test",
    discount_type="PERCENT",
    percent_off=20,
    is_active=True,
    allowed_plan_names=["PRO"],
    starts_at=timezone.now(),
    ends_at=timezone.now() + timedelta(days=30)
)

# Generate 5 codes
PromoCode.create_bulk(offer=offer, count=5)

# Print codes
for code in PromoCode.objects.filter(offer=offer):
    print(f"Code: {code.code}")
```

### 3. Configure Email (3 minutes)

```python
# In settings.py or .env

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-app-password'
DEFAULT_FROM_EMAIL = 'noreply@yourdomain.com'

# For testing, use console backend:
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
```

### 4. Test Email (1 minute)

```python
# Run in Django shell

from communications.email_service import EmailService
from institutes.models import Institute, Subscription, BillingOrderIntent

institute = Institute.objects.first()
subscription = institute.current_subscription
intent = BillingOrderIntent.objects.filter(institute=institute).first()

# Test receipt email
EmailService.send_payment_receipt(
    institute=institute,
    subscription=subscription,
    billing_intent=intent,
    user_email='test@example.com'
)
```

## For Users

### How to Use a Coupon (30 seconds)

1. Go to **Subscription** → **Upgrade Plan**
2. Click **Upgrade** on your desired plan
3. Enter your coupon code in the **"Have a Coupon Code?"** field
4. Click **Apply**
5. Verify discount is shown
6. Click **Confirm Upgrade**
7. Complete payment

**Done!** You'll receive an email receipt with your discount.

## For SuperAdmins

### Create a Campaign (2 minutes)

1. Log in as SuperAdmin
2. Go to Promotions Dashboard
3. Click "Create Campaign"
4. Fill in:
   - Name: "Summer Sale 2024"
   - Start/End dates
   - Active: ✓
5. Save

### Create an Offer (3 minutes)

1. From Promotions Dashboard
2. Click "Create Offer"
3. Fill in:
   - Name: "20% Off Pro Plan"
   - Discount Type: Percentage
   - Percent Off: 20
   - Allowed Plans: PRO
   - Start/End dates
4. Save

### Generate Codes (1 minute)

1. Find your offer in dashboard
2. Click "Generate Codes"
3. Enter count: 100
4. Click Generate
5. Codes are ready to distribute!

## API Quick Reference

### Validate Coupon
```bash
curl -X POST http://localhost:8000/api/v1/billing/coupons/validate/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"code":"SUMMER2024","plan_name":"PRO"}'
```

### Create Order with Coupon
```bash
curl -X POST http://localhost:8000/api/v1/payment/create-order/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"plan_name":"PRO","promo_code":"SUMMER2024"}'
```

## Troubleshooting

### Coupon Not Working?
```python
# Check if code exists and is active
from promotions.models import PromoCode
code = PromoCode.objects.filter(code='YOUR_CODE').first()
print(f"Active: {code.is_active if code else 'NOT FOUND'}")
print(f"Offer Active: {code.offer.is_active if code else 'N/A'}")
```

### Email Not Sending?
```python
# Test SMTP connection
from django.core.mail import send_mail
send_mail('Test', 'Test message', 'from@example.com', ['to@example.com'])
```

### Check Recent Redemptions
```python
from promotions.models import PromoRedemption
recent = PromoRedemption.objects.all()[:5]
for r in recent:
    print(f"{r.promo_code.code} - {r.status} - {r.institute.name}")
```

## File Locations

```
src/
├── templates/
│   ├── upgrade_plan.html          ← Coupon input UI
│   └── emails/
│       ├── payment_receipt.html   ← Receipt template
│       ├── subscription_activated.html
│       └── payment_failed.html
├── communications/
│   └── email_service.py           ← Email service
├── api/v1/
│   └── payment_views.py           ← Payment + email integration
└── promotions/
    ├── models.py                  ← Coupon models
    └── services.py                ← Validation logic

docs/
├── COUPON_SYSTEM.md               ← Full documentation
├── COUPON_USER_GUIDE.md           ← User guide
└── PAYMENT_FLOW_WITH_COUPONS.md   ← Flow diagrams
```

## Key Commands

```bash
# Run server
python manage.py runserver

# Django shell
python manage.py shell

# Create superuser
python manage.py createsuperuser

# Apply migrations
python manage.py migrate

# Collect static files
python manage.py collectstatic

# Check for errors
python manage.py check
```

## Important URLs

- **Upgrade Plan**: `/subscription/upgrade/`
- **Promo Dashboard**: `/promotions/` (SuperAdmin only)
- **API Docs**: `/api/v1/`
- **Admin Panel**: `/admin/`

## Environment Variables

```bash
# .env file
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
RAZORPAY_KEY_ID=rzp_test_...
RAZORPAY_KEY_SECRET=...
RAZORPAY_WEBHOOK_SECRET=...
```

## Testing Checklist

- [ ] Coupon input appears
- [ ] Validation works
- [ ] Discount displays correctly
- [ ] Payment completes
- [ ] Email received
- [ ] Coupon marked as redeemed

## Need Help?

1. **Documentation**: Check `docs/COUPON_SYSTEM.md`
2. **User Guide**: Share `docs/COUPON_USER_GUIDE.md`
3. **Setup**: Follow `SETUP_CHECKLIST.md`
4. **Logs**: Check `logs/communications.log`

## Quick Tips

💡 **Tip 1**: Use console email backend for development
💡 **Tip 2**: Create test coupons with short expiry for testing
💡 **Tip 3**: Check PromoAuditLog for validation failures
💡 **Tip 4**: Use Razorpay test mode for development
💡 **Tip 5**: Monitor BillingEventLedger for payment flow

---

**Ready to go!** 🎉

For detailed information, see:
- [Complete Documentation](docs/COUPON_SYSTEM.md)
- [Implementation Summary](COUPON_IMPLEMENTATION_SUMMARY.md)
- [Setup Checklist](SETUP_CHECKLIST.md)
