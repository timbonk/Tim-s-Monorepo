class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Prevent Clickjacking
        response["X-Frame-Options"] = "DENY"

        # Content Security Policy (CSP)
        response["Content-Security-Policy"] = "; ".join([
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://us-assets.i.posthog.com https://widget.gigaml.com",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' https: data: blob:",
            "font-src 'self' data:",
            "frame-ancestors 'none'",
            "connect-src 'self' ws: wss: https://app.posthog.com *.s3.amazonaws.com *.s3.*.amazonaws.com",
            "media-src 'self' blob: *.s3.amazonaws.com *.s3.*.amazonaws.com",
            "worker-src 'self' blob: data:",
            "block-all-mixed-content"
        ])

        # Permissions Policy
        response["Permissions-Policy"] = ", ".join([
            "accelerometer=()",
            "camera=()",
            "geolocation=()",
            "gyroscope=()",
            "magnetometer=()",
            "microphone=(self)",
            "payment=()",
            "usb=()",
            "interest-cohort=()"
        ])

        # Security Headers
        response["X-Content-Type-Options"] = "nosniff"
        response["X-XSS-Protection"] = "1; mode=block"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"

        return response
