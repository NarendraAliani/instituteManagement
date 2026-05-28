# Coupon System Setup Checklist

## Pre-Deployment Checklist

### 1. Email Configuration ✉️

**Django Settings** (`src/config/settings.py` or environment variables):

```python
# Email Backend
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

# SMTP Configuration
EMAIL_HOST = 'smtp.gmail.com'  # Your SMTP server
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@example.com'
EMAIL_HOST_PASSWORD = 'your-app-password'  # Use app password for Gmail
DEFAULT_FROM_EMAIL = 'noreply@yourdomain.com'

# For development/testing, you can use console backend:
# EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
```

**Test Email Configuration**:
```bash
python manage.py shell
>>> from django.core.mail import send_mail
>>> send_mail('Test', 'Test message', 'from@example.com', ['to@example.com'])
```

### 2. Institute Configuration 🏢

Each institute must have:
- [ ] `contact_email` set (for receiving receipts)
- [ ] `razorpay_key_id` configured
- [ ] `razorpay_key_secret` configured
- [ ] `razorpay_webhook_secret` configured
- [ ] `is_online_payment_enabled` = True

**Check via Django shell**:
```python
from institutes.models import Institute
institute = Institute.objects.first()
print(f"Email: {institute.contact_email}")
print(f"Razorpay configured: {bool(institute.razorpay_key_id)}")
```

### 3. Database Migrations 🗄️

Ensure all migrations are applied:
```bash
python manage.py makemigrations
python manage.py migrate
```

Check for pending migrations:
```bash
python manage.py showmigrations
```

### 4. Static Files 📦

Collect static files (for production):
```bash
python manage.py collectstatic --noinput
```

### 5. Razorpay Webhook Configuration 🔗

**In Razorpay Dashboard**:
1. Go to Settings → Webhooks
2. Add webhook URL: `https://yourdomain.com/api/v1/payment/webhook/`
3. Select events:
   - `payment.captured`
   - `payment.failed`
4. Set webhook secret
5. Save the secret in your institute settings

**Test webhook locally** (using ngrok):
```bash
ngrok http 8000
# Use ngrok URL in Razorpay webhook settings
```

### 6. Create Test Coupons 🎫

**Via Django Admin or Shell**:
```python
from promotions.models import PromoCampaign, PromoOffer, PromoCode
from institutes.models import Subscription
from django.utils import timezone
from datetime import timedelta

# Create campaign
campaign = PromoCampaign.objects.create(
    name="Test Campaign",
    is_active=True,
    starts_at=timezone.now(),
    ends_at=timezone.now() + timedelta(days=30)
)

# Create offer (20% off)
offer = PromoOffer.objects.create(
    campaign=campaign,
    name="20% Off Pro Plan",
    discount_type="PERCENT",
    percent_off=20,
    is_active=True,
    allowed_plan_names=["PRO"],
    starts_at=timezone.now(),
    ends_at=timezone.now() + timedelta(days=30)
)

# Generate codes
PromoCode.create_bulk(offer=offer, count=10, length=10)

# View generated codes
codes = PromoCode.objects.filter(offer=offer)
for code in codes:
    print(code.code)
```

### 7. Testing Checklist 🧪

#### Frontend Testing
- [ ] Coupon input field appears in upgrade modal
- [ ] Apply button works
- [ ] Validation shows success/error messages
- [ ] Discount amount displays correctly
- [ ] Remove button clears coupon
- [ ] Payment proceeds with discounted amount

#### Backend Testing
- [ ] Coupon validation API works
- [ ] Invalid coupons are rejected
- [ ] Expired coupons are rejected
- [ ] Usage limits are enforced
- [ ] Order creation includes coupon
- [ ] Webhook processes payment correctly
- [ ] Coupon marked as REDEEMED after payment

#### Email Testing
- [ ] Payment receipt email sent
- [ ] Subscription activated email sent
- [ ] Emails contain correct information
- [ ] Discount shown in receipt
- [ ] Emails sent to correct address
- [ ] Email logs show no errors

#### Edge Case Testing
- [ ] Payment fails after coupon applied (coupon remains APPLIED)
- [ ] Duplicate webhook (idempotency works)
- [ ] Concurrent redemptions (no race conditions)
- [ ] Email failure doesn't block payment
- [ ] Invalid email address handled gracefully

### 8. Monitoring & Logging 📊

**Enable logging** in Django settings:
```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': 'logs/communications.log',
        },
    },
    'loggers': {
        'communications': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}
```

**Monitor these logs**:
- Email sending success/failure
- Coupon validation attempts
- Payment webhook processing
- Redemption events

### 9. Security Checklist 🔒

- [ ] Webhook signature verification enabled
- [ ] HTTPS enabled in production
- [ ] Razorpay secrets stored securely (encrypted)
- [ ] CSRF protection enabled
- [ ] Rate limiting on coupon validation endpoint
- [ ] Audit logs enabled
- [ ] Row-level security (RLS) active

### 10. Documentation 📚

- [ ] User guide shared with institutes
- [ ] Technical documentation reviewed
- [ ] Support team trained on coupon system
- [ ] FAQ prepared for common issues

## Deployment Steps

### Development Environment

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Apply migrations**:
   ```bash
   python manage.py migrate
   ```

3. **Create superuser** (if needed):
   ```bash
   python manage.py createsuperuser
   ```

4. **Run development server**:
   ```bash
   python manage.py runserver
   ```

5. **Test coupon flow**:
   - Create test coupons
   - Test validation
   - Test payment (use Razorpay test mode)
   - Verify emails (console backend)

### Production Environment

1. **Backup database**:
   ```bash
   python manage.py dumpdata > backup.json
   ```

2. **Pull latest code**:
   ```bash
   git pull origin main
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Apply migrations**:
   ```bash
   python manage.py migrate
   ```

5. **Collect static files**:
   ```bash
   python manage.py collectstatic --noinput
   ```

6. **Restart application**:
   ```bash
   # For systemd
   sudo systemctl restart gunicorn
   
   # For Docker
   docker-compose restart web
   ```

7. **Verify deployment**:
   - Check application is running
   - Test coupon validation
   - Test payment flow
   - Verify emails are sent

## Post-Deployment Verification

### Smoke Tests

1. **Health Check**:
   ```bash
   curl https://yourdomain.com/api/health/
   ```

2. **Coupon Validation**:
   ```bash
   curl -X POST https://yourdomain.com/api/v1/billing/coupons/validate/ \
     -H "Authorization: Bearer <token>" \
     -H "Content-Type: application/json" \
     -d '{"code":"TEST123","plan_name":"PRO"}'
   ```

3. **Create Test Order**:
   - Log in as test user
   - Navigate to upgrade plan
   - Apply test coupon
   - Verify discount shown
   - Cancel (don't complete payment)

4. **Check Logs**:
   ```bash
   tail -f logs/communications.log
   tail -f logs/django.log
   ```

### Monitoring

Monitor these metrics:
- Coupon validation success rate
- Payment success rate with coupons
- Email delivery rate
- Webhook processing time
- Error rates

## Rollback Plan

If issues occur:

1. **Disable coupons temporarily**:
   ```python
   # In Django shell
   from promotions.models import PromoOffer
   PromoOffer.objects.all().update(is_active=False)
   ```

2. **Revert code changes**:
   ```bash
   git revert <commit-hash>
   git push origin main
   ```

3. **Restore database** (if needed):
   ```bash
   python manage.py loaddata backup.json
   ```

4. **Restart application**

## Support Contacts

- **Technical Issues**: dev-team@yourdomain.com
- **Payment Issues**: finance@yourdomain.com
- **User Support**: support@yourdomain.com

## Additional Resources

- [Coupon System Documentation](docs/COUPON_SYSTEM.md)
- [User Guide](docs/COUPON_USER_GUIDE.md)
- [Payment Flow Diagram](docs/PAYMENT_FLOW_WITH_COUPONS.md)
- [Implementation Summary](COUPON_IMPLEMENTATION_SUMMARY.md)

---

## Quick Reference Commands

```bash
# Create test coupon
python manage.py shell < scripts/create_test_coupon.py

# Test email
python manage.py shell -c "from communications.email_service import EmailService; print('Email service loaded')"

# Check migrations
python manage.py showmigrations promotions

# View recent coupons
python manage.py shell -c "from promotions.models import PromoCode; print(PromoCode.objects.all()[:5])"

# Check webhook events
python manage.py shell -c "from institutes.models import BillingWebhookEvent; print(BillingWebhookEvent.objects.all()[:5])"
```

---

**Status**: Ready for deployment ✅

Last updated: [Current Date]
