from django.contrib import admin
from .models import BootstrapKey, decrypt_token


@admin.register(BootstrapKey)
class BootstrapKeyAdmin(admin.ModelAdmin):
    list_display = (
        "org_id",
        "expires_at",
        "consumed",
        "created_at",
    )
    list_filter = ("org_id", "consumed")
    search_fields = ("org_id", "token_hash")
    readonly_fields = ("token_hash", "created_at", "token_preview")
    fieldsets = (
        (None, {"fields": ("org_id", "consumed", "expires_at", "metadata")}),
        (
            "Token",
            {
                "fields": ("token_hash", "token_preview"),
                "description": "Token preview shows the first 6 + last 4 chars. Full plaintext never stored.",
            },
        ),
        ("Timestamps", {"fields": ("created_at",)}),
    )

    actions = ["generate_bootstrap_tokens"]

    def token_preview(self, obj):
        try:
            plaintext = decrypt_token(obj.token_ciphertext)
            return f"{plaintext[:6]}…{plaintext[-4:]}"
        except Exception:
            return "<unavailable>"

    token_preview.short_description = "Token preview"

    def generate_bootstrap_tokens(self, request, queryset):
        """Admin action that generates plaintext tokens for selected rows
        that have no ciphertext yet. Displays them in a single admin message.
        """
        import secrets

        tokens_created = []
        for bk in queryset:
            if bk.token_ciphertext:
                continue  # skip existing
            token = secrets.token_urlsafe(32)
            bk.save_plaintext(token)
            tokens_created.append((bk.org_id, token))

        if tokens_created:
            msg = "\n".join([f"Org {org}: {tok}" for org, tok in tokens_created])
            self.message_user(
                request, f"Generated tokens (copy now, shown once):\n{msg}"
            )
        else:
            self.message_user(request, "No tokens generated (rows already had tokens)")

    generate_bootstrap_tokens.short_description = (
        "Generate plaintext token for selected keys"
    )
