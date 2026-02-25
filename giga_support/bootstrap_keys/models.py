import hashlib, os
from uuid import uuid4
from django.db import models
from django.utils import timezone
from django.conf import settings
from cryptography.fernet import Fernet, InvalidToken
from shared.utils.vault import get_secret


def _get_fernet() -> Fernet:
    key = get_secret("BOOTSTRAP_CRYPTO_KEY")
    if not key:
        raise RuntimeError("BOOTSTRAP_CRYPTO_KEY not configured")
    return Fernet(key.encode())


def encrypt_token(token: str) -> bytes:
    return _get_fernet().encrypt(token.encode())


def decrypt_token(ciphertext: bytes) -> str:
    try:
        return _get_fernet().decrypt(ciphertext).decode()
    except InvalidToken:
        return "<decryption-error>"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class BootstrapKey(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    org_id = models.CharField(max_length=64, db_index=True)
    token_ciphertext = models.BinaryField()
    token_hash = models.CharField(max_length=128, unique=True)
    expires_at = models.DateTimeField()
    consumed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)

    def save_plaintext(self, token: str, **kwargs):
        self.token_ciphertext = encrypt_token(token)
        self.token_hash = hash_token(token)
        super().save(**kwargs)

    def is_expired(self):
        return timezone.now() >= self.expires_at

    class Meta:
        indexes = [models.Index(fields=["org_id", "expires_at"])]
        ordering = ["-created_at"]
