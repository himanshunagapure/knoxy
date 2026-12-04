# Responsiblities: 1. Convert a plaintext password into a secure Argon2id hash.
# 2. Verify a submitted password against an existing hash.

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Argon2 automatically generates a unique salt for each password.
password_hasher = PasswordHasher()

def hash_password(password: str) -> str:
    """
    Convert a plaintext password into an Argon2id hash.
    """
    if not password:
        raise ValueError("Password cannot be empty.")

    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """
    Verify a plaintext password against its stored hash.
    """
    if not plain_password or not hashed_password:
        return False

    try:
        return password_hasher.verify(
            hashed_password,
            plain_password,
        )
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False

# Example Use:
# p='MySecurePassword123' 
# h=hash_password(p) 
# print('Hash generated:', bool(h))
# print('Correct password:', verify_password(p, h))
# print('Wrong password:', verify_password('WrongPassword123', h))

# Output:
# Hash generated: True
# Correct password: True
# Wrong password: False