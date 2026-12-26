"""PIN hashing, one-time codes and transcript screening. Small, pure helpers."""
import hashlib
import hmac
import secrets

PIN_ITERATIONS = 50_000


def hash_pin(staff_id: str, pin: str) -> str:
    """PBKDF2-SHA256 of the PIN, salted with the staff ID. The PIN itself is never stored."""
    digest = hashlib.pbkdf2_hmac("sha256", pin.strip().encode(), f"shiftsaver:{staff_id}".encode(), PIN_ITERATIONS)
    return digest.hex()


def pin_matches(staff_id: str, pin: str, pin_hash: str) -> bool:
    if not pin_hash or not pin:
        return False
    return hmac.compare_digest(hash_pin(staff_id, "".join(ch for ch in pin if ch.isdigit())), pin_hash)


def new_code(length: int = 6) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(length))


def suspicious_phrases(transcript: str, phrases: list[str]) -> list[str]:
    text = (transcript or "").lower()
    return [p for p in phrases if p in text]
