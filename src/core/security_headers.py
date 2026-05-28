"""
core/security_headers.py — Security response headers middleware.

Adds headers that Django's SecurityMiddleware doesn't cover:
  - Content-Security-Policy
  - Permissions-Policy
  - X-XSS-Protection (legacy browsers)
  - Server header suppression (version disclosure)

Register AFTER SecurityMiddleware in MIDDLEWARE:
    'core.security_headers.SecurityHeadersMiddleware',

CSP is intentionally permissive for the CDN-heavy Bootstrap/DataTables stack.
Tighten nonce-based CSP in a future iteration once inline scripts are removed.
"""

from django.conf import settings


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # ── Content-Security-Policy ───────────────────────────────────────
        # Allows the CDNs this project already uses (Bootstrap, FontAwesome,
        # jQuery, DataTables, Chart.js, SweetAlert2, Google Fonts, Razorpay).
        # 'unsafe-inline' is required while inline <script> blocks exist in
        # templates. Remove it once scripts are moved to external files.
        csp_parts = [
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' "
            "https://cdn.jsdelivr.net https://code.jquery.com "
            "https://cdn.datatables.net https://cdnjs.cloudflare.com "
            "https://checkout.razorpay.com",
            "style-src 'self' 'unsafe-inline' "
            "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
            "https://fonts.googleapis.com https://cdn.datatables.net",
            "font-src 'self' https://fonts.gstatic.com "
            "https://cdnjs.cloudflare.com",
            "img-src 'self' data: https://i.pravatar.cc "
            "https://ui-avatars.com https://cdn.jsdelivr.net",
            "connect-src 'self' https://api.razorpay.com",
            "frame-src https://api.razorpay.com",
            "object-src 'none'",
            "base-uri 'self'",
            "form-action 'self'",
        ]
        response["Content-Security-Policy"] = "; ".join(csp_parts)

        # ── Permissions-Policy ────────────────────────────────────────────
        # Restrict browser features not needed by this application.
        # payment=(self) allows Razorpay checkout on same origin.
        response["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), "
            "payment=(self), usb=(), magnetometer=(), gyroscope=()"
        )

        # ── X-XSS-Protection ─────────────────────────────────────────────
        # Modern browsers ignore this in favour of CSP, but legacy scanners
        # and older browsers still check for it.
        response["X-XSS-Protection"] = "1; mode=block"

        # ── Server header suppression ─────────────────────────────────────
        # Django's dev server (WSGIServer/0.2 CPython/3.12.0) leaks version
        # info. Replace with a generic value. In production Nginx/Gunicorn
        # should suppress this at the proxy layer, but defence-in-depth here.
        response["Server"] = "EduSuite"

        return response
