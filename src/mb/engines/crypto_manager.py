import hashlib

class _FallbackCrypto:
    def sign(self, b: bytes) -> str:
        return hashlib.sha256(b).hexdigest()
    def verify(self, b: bytes, sig: str) -> bool:
        return hashlib.sha256(b).hexdigest() == sig

crypto_manager = _FallbackCrypto()
