import os 
from .settings import *
from .settings import BASE_DIR

ALLOWED_HOSTS = [os.environ['WEBSITE_HOSTNAME']] if 'WEBSITE_HOSTNAME' in os.environ else []
ALLOWED_HOSTS += [ # Azure main and virtual network interfaces (for via SSH  + 'ip addr')
    '169.254.129.2',
    '169.254.129.3',
    '169.254.129.4',
    'backend.gigaml.com',
    'backend.gigaml.net',
    'backend-preview.gigaml.net',
    '.backend-preview.gigaml.net',
]

CSRF_TRUSTED_ORIGINS = ['https://' + os.environ['WEBSITE_HOSTNAME']] if 'WEBSITE_HOSTNAME' in os.environ else []
CSRF_TRUSTED_ORIGINS += [
    'https://backend.gigaml.com',
    'https://backend.gigaml.net',
    'https://backend-preview.gigaml.net',
    'https://*.backend-preview.gigaml.net',
]
DEBUG = False

STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Request body size limits (bytes)
DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.environ.get("DATA_UPLOAD_MAX_MEMORY_SIZE", str(100 * 1024 * 1024)))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.environ.get("FILE_UPLOAD_MAX_MEMORY_SIZE", str(100 * 1024 * 1024)))

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # Add whitenoise middleware after the security middleware
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'middleware.trace_id_header.TraceIDHeaderMiddleware',
    'middleware.request_logging.RequestLoggingMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django_otp.middleware.OTPMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'middleware.xss.XSSProtectionMiddleware',
    "middleware.security_headers.SecurityHeadersMiddleware",
]

# STOP - Any changes made here should be made in the Next.JS next.config.mjs file AND settings.py
# ------------------------------------------------------------------------

# Prevent Clickjacking
X_FRAME_OPTIONS = "DENY"

# Content Security Policy (CSP) - Should match Next.JS
# Restricts all content (scripts, styles, images, etc.) to only load from the same origin.
CSP_DEFAULT_SRC = ["'self'"]  

# Allows scripts from the same origin and specific external domains.
CSP_SCRIPT_SRC = ["'self'", "unsafe-inline", "unsafe-eval", "https://us-assets.i.posthog.com", "https://widget.gigaml.com"]  

# Allows styles from the same origin.
CSP_STYLE_SRC = ["'self'", "unsafe-inline"]  

# Allows images from the same origin, any HTTPS source, data URIs, and blob URLs.
CSP_IMG_SRC = ["'self'", "data:", "blob:", "https://lh3.googleusercontent.com", "*.googleusercontent.com", "gigaml-logo.s3.us-east-1.amazonaws.com", "*.s3.amazonaws.com", "*.s3.*.amazonaws.com"]  

# Allows fonts from the same origin and embedded fonts via data URIs.
CSP_FONT_SRC = ["'self'", "data:"]  

# Allows network requests (XHR, WebSockets, Fetch) from the same origin, any domain (*), and specific services.
CSP_CONNECT_SRC = ["'self'", "ws:", "wss:", "https://83908137.propelauthtest.com", "https://auth.gigaml.net", "https://auth.gigaml.com", "https://app.posthog.com", "*.s3.amazonaws.com", "*.s3.*.amazonaws.com", "https://*.azurewebsites.net", "https://api.gigaml.com"]  

# Allows media (audio, video) from the same origin, blob URLs, and specific external sources.
CSP_MEDIA_SRC = ["'self'", "blob:", "*.s3.amazonaws.com", "*.s3.*.amazonaws.com"]  

# Allows web workers and service workers from the same origin, blob URLs, and data URIs.
CSP_WORKER_SRC = ["'self'", "blob:", "data:"]  

# Blocks loading of any mixed (HTTP) content when the site is served over HTTPS.
CSP_BLOCK_ALL_MIXED_CONTENT = True  

# Referrer Policy  
# Sends the full URL as the referrer when navigating to the same origin,  
# but only sends the origin (not the full URL) when navigating to a different origin.  
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"  

# Prevent MIME Sniffing  
# Instructs the browser not to guess the content type, preventing MIME-type sniffing attacks.  
SECURE_CONTENT_TYPE_NOSNIFF = True  

# Cross-Site Scripting (XSS) Protection  
# Enables the browser's built-in XSS protection to block reflected XSS attacks.  
SECURE_BROWSER_XSS_FILTER = True  

# Add cache control for preflight requests
CORS_PREFLIGHT_MAX_AGE = 86400  # 24 hours in seconds

# ------------------------------------------------------------------------

# # Redirect all HTTP requests to HTTPS  
# SECURE_SSL_REDIRECT = True  

# # Ensures cookies are only sent over HTTPS, preventing them from being intercepted over HTTP  
# SESSION_COOKIE_SECURE = True  

# # Prevents CSRF token from being sent over an insecure HTTP connection  
# CSRF_COOKIE_SECURE = True  

# # Enforces HTTPS by telling browsers to only use HTTPS for the next 1 year  
# SECURE_HSTS_SECONDS = 31536000  # 1 year  

# # Applies the HSTS rule to all subdomains as well  
# SECURE_HSTS_INCLUDE_SUBDOMAINS = True  

# # Allows the domain to be included in Chrome's HSTS preload list, enforcing HTTPS before a connection is even made  
# SECURE_HSTS_PRELOAD = True  



conn_str = os.environ['AZURE_POSTGRESQL_CONNECTIONSTRING']
conn_str_params = {pair.split('=')[0]: pair.split('=')[1] for pair in conn_str.split(' ')}
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': conn_str_params['dbname'],
        'HOST': conn_str_params['host'],
        'USER': conn_str_params['user'],
        'PASSWORD': conn_str_params['password'],
        'PORT': conn_str_params.get('port', '5432'),
        'CONN_MAX_AGE': 600,  # Keep connections alive for 10 minutes
        'DISABLE_SERVER_SIDE_CURSORS': True,  # Required for PgBouncer transaction pooling mode
        'OPTIONS': {
            'connect_timeout': 10,
        }
    }
}

CORS_ALLOWED_ORIGINS = [
    "https://platform.gigaml.co",
    "https://www.platform.gigaml.co",
    "https://gigaml.com",
    "https://framer.com",
    "https://formal-position-591300.framer.app",
    "https://hotel-cloud-3-0-452ddf6a1f6959fd07e865e.webflow.io",
    "https://engage.cloudbeds.com",
    "https://console.gigaml.co",
    "https://platform-frontend-livid.vercel.app",
    "https://platform-frontend-git-dev-giga-ml.vercel.app",
    "https://console.gigaml.com",
    "https://console.giga.ai",
    "https://support-frontend-git-dev-giga-ml.vercel.app",   
    "https://workflows-git-dev-giga-ml.vercel.app",
    "https://workflows-git-main-giga-ml.vercel.app",
    "https://voice-demo-git-livekit-new-giga-ml.vercel.app",
    "https://demo.gigaml.com",
    "https://voice-demo-git-hindi-voice-giga-ml.vercel.app",
    "https://console.gigaml.net"
]


CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^https:\/\/.*\.giga-ml\.vercel\.app$",
]

#allow localhost for dev env 
if os.environ.get('ENV', 'prod') == 'dev' or os.environ.get('ENV', 'prod') == 'preview':
    CORS_ALLOWED_ORIGINS.append("http://localhost:3000")
    CORS_ALLOWED_ORIGIN_REGEXES.append(r"^http:\/\/localhost:\d+$")
    CORS_ALLOWED_ORIGIN_REGEXES.append(r"^https:\/\/.*-giga-ml\.vercel\.app$")
elif os.environ.get('ENV', 'prod') == 'prod':
    CORS_ALLOWED_ORIGIN_REGEXES.append(r"^https:\/\/.*-giga-ml\.vercel\.app$")

# Optimize CORS settings (prevents unncessary additional requests when authentication is required)
CORS_ALLOW_CREDENTIALS = True