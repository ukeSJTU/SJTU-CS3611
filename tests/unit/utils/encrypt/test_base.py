"""
Unit tests for the CryptoProvider class.

This module contains comprehensive tests for all cryptographic operations
provided by the CryptoProvider class, including key generation, serialization,
hashing, encryption, and digital signatures.
"""

import hashlib
from typing import TYPE_CHECKING

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519

from src.utils.encrypt.base import CryptoProvider

if TYPE_CHECKING:
    from pytest_mock.plugin import MockerFixture


@pytest.fixture
def crypto() -> CryptoProvider:
    """
    Create a CryptoProvider instance for testing.

    Returns:
        CryptoProvider: A fresh instance for each test.
    """
    return CryptoProvider()


class TestKeyGeneration:
    """Test cases for key generation methods."""

    def test_generate_x25519_key_pair(self, crypto: CryptoProvider) -> None:
        """Test X25519 key pair generation."""
        private_key, public_key = crypto.generate_key_pair("x25519")

        assert isinstance(private_key, x25519.X25519PrivateKey)
        assert isinstance(public_key, x25519.X25519PublicKey)

        # Verify the public key matches the private key
        expected_public = private_key.public_key()
        assert public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        ) == expected_public.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )

    def test_generate_ed25519_key_pair(self, crypto: CryptoProvider) -> None:
        """Test Ed25519 key pair generation."""
        private_key, public_key = crypto.generate_key_pair("ed25519")

        assert isinstance(private_key, ed25519.Ed25519PrivateKey)
        assert isinstance(public_key, ed25519.Ed25519PublicKey)

        # Verify the public key matches the private key
        expected_public = private_key.public_key()
        assert public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        ) == expected_public.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )

    def test_generate_dh_key_pair(self, crypto: CryptoProvider) -> None:
        """Test DH key pair generation (should generate X25519)."""
        private_key, public_key = crypto.generate_dh_key_pair()

        assert isinstance(private_key, x25519.X25519PrivateKey)
        assert isinstance(public_key, x25519.X25519PublicKey)

    def test_generate_key_pair_invalid_type(self, crypto: CryptoProvider) -> None:
        """Test key pair generation with invalid key type."""
        with pytest.raises(ValueError, match="Unsupported key type"):
            crypto.generate_key_pair("invalid_type")  # type: ignore

    def test_key_pair_uniqueness(self, crypto: CryptoProvider) -> None:
        """Test that generated key pairs are unique."""
        # Generate multiple X25519 key pairs
        pairs = [crypto.generate_key_pair("x25519") for _ in range(10)]

        # Extract public key bytes for comparison
        public_key_bytes = []
        for _, public_key in pairs:
            key_bytes = public_key.public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            public_key_bytes.append(key_bytes)

        # Ensure all public keys are unique
        assert len(set(public_key_bytes)) == len(public_key_bytes)


class TestKeyExchange:
    """Test cases for Diffie-Hellman key exchange."""

    def test_dh_calculate_success(self, crypto: CryptoProvider) -> None:
        """Test successful ECDH calculation."""
        # Generate key pairs for Alice and Bob
        alice_priv, alice_pub = crypto.generate_dh_key_pair()
        bob_priv, bob_pub = crypto.generate_dh_key_pair()

        # Perform key exchange
        alice_shared = crypto.dh_calculate(alice_priv, bob_pub)
        bob_shared = crypto.dh_calculate(bob_priv, alice_pub)

        # Shared secrets should be identical
        assert alice_shared == bob_shared
        assert len(alice_shared) == 32  # X25519 produces 32-byte shared secrets

    def test_dh_calculate_with_ed25519_private_key(
        self, crypto: CryptoProvider
    ) -> None:
        """Test DH calculation fails with Ed25519 private key."""
        ed25519_priv, _ = crypto.generate_key_pair("ed25519")
        _, x25519_pub = crypto.generate_key_pair("x25519")

        with pytest.raises(TypeError, match="Key exchange requires X25519 private key"):
            crypto.dh_calculate(ed25519_priv, x25519_pub)

    def test_dh_calculate_with_ed25519_public_key(self, crypto: CryptoProvider) -> None:
        """Test DH calculation fails with Ed25519 public key."""
        x25519_priv, _ = crypto.generate_key_pair("x25519")
        _, ed25519_pub = crypto.generate_key_pair("ed25519")

        with pytest.raises(TypeError, match="Key exchange requires X25519 public key"):
            crypto.dh_calculate(x25519_priv, ed25519_pub)


class TestKeyDerivation:
    """Test cases for HKDF key derivation."""

    def test_hkdf_basic(self, crypto: CryptoProvider) -> None:
        """Test basic HKDF operation."""
        salt = b"test_salt"
        ikm = b"input_key_material"
        info = b"test_info"
        length = 32

        derived_key = crypto.hkdf(salt, ikm, info, length)

        assert len(derived_key) == length
        assert isinstance(derived_key, bytes)

    def test_hkdf_deterministic(self, crypto: CryptoProvider) -> None:
        """Test that HKDF is deterministic."""
        salt = b"test_salt"
        ikm = b"input_key_material"
        info = b"test_info"
        length = 32

        derived_key1 = crypto.hkdf(salt, ikm, info, length)
        derived_key2 = crypto.hkdf(salt, ikm, info, length)

        assert derived_key1 == derived_key2

    def test_hkdf_different_outputs(self, crypto: CryptoProvider) -> None:
        """Test that different inputs produce different outputs."""
        ikm = b"input_key_material"
        length = 32

        key1 = crypto.hkdf(b"salt1", ikm, b"info1", length)
        key2 = crypto.hkdf(b"salt2", ikm, b"info2", length)

        assert key1 != key2

    def test_hkdf_max_length_exceeded(self, crypto: CryptoProvider) -> None:
        """Test HKDF with length exceeding maximum."""
        with pytest.raises(ValueError, match="exceeds maximum"):
            crypto.hkdf(b"salt", b"ikm", b"info", 255 * 32 + 1)

    def test_hkdf_type_validation(self, crypto: CryptoProvider) -> None:
        """Test HKDF input type validation."""
        with pytest.raises(TypeError, match="Salt must be bytes"):
            crypto.hkdf("salt", b"ikm", b"info", 32)  # type: ignore

        with pytest.raises(TypeError, match="Input key material must be bytes"):
            crypto.hkdf(b"salt", "ikm", b"info", 32)  # type: ignore

        with pytest.raises(TypeError, match="Info must be bytes"):
            crypto.hkdf(b"salt", b"ikm", "info", 32)  # type: ignore


class TestAESGCMEncryption:
    """Test cases for AES-GCM encryption and decryption."""

    def test_encrypt_decrypt_roundtrip(self, crypto: CryptoProvider) -> None:
        """Test encryption and decryption roundtrip."""
        key = crypto.generate_random_bytes(32)  # AES-256
        plaintext = b"Hello, World!"
        associated_data = b"metadata"

        ciphertext = crypto.encrypt_aes_gcm(key, plaintext, associated_data)
        decrypted = crypto.decrypt_aes_gcm(key, ciphertext, associated_data)

        assert decrypted == plaintext

    def test_encrypt_different_key_sizes(self, crypto: CryptoProvider) -> None:
        """Test encryption with different AES key sizes."""
        plaintext = b"test data"
        associated_data = b"metadata"

        for key_size in [16, 24, 32]:  # AES-128, AES-192, AES-256
            key = crypto.generate_random_bytes(key_size)
            ciphertext = crypto.encrypt_aes_gcm(key, plaintext, associated_data)
            decrypted = crypto.decrypt_aes_gcm(key, ciphertext, associated_data)
            assert decrypted == plaintext

    def test_encrypt_invalid_key_length(self, crypto: CryptoProvider) -> None:
        """Test encryption with invalid key length."""
        invalid_key = crypto.generate_random_bytes(15)  # Invalid length

        with pytest.raises(ValueError, match="Key must be 16, 24, or 32 bytes"):
            crypto.encrypt_aes_gcm(invalid_key, b"test", b"aad")

    def test_decrypt_invalid_key_length(self, crypto: CryptoProvider) -> None:
        """Test decryption with invalid key length."""
        invalid_key = crypto.generate_random_bytes(15)  # Invalid length

        with pytest.raises(ValueError, match="Key must be 16, 24, or 32 bytes"):
            crypto.decrypt_aes_gcm(invalid_key, b"fake_ciphertext", b"aad")

    def test_decrypt_short_ciphertext(self, crypto: CryptoProvider) -> None:
        """Test decryption with ciphertext too short to contain nonce."""
        key = crypto.generate_random_bytes(32)
        short_ciphertext = b"short"  # Less than 12 bytes

        with pytest.raises(ValueError, match="Ciphertext too short"):
            crypto.decrypt_aes_gcm(key, short_ciphertext, b"aad")

    def test_decrypt_wrong_key(self, crypto: CryptoProvider) -> None:
        """Test decryption with wrong key fails authentication."""
        key1 = crypto.generate_random_bytes(32)
        key2 = crypto.generate_random_bytes(32)
        plaintext = b"secret message"
        associated_data = b"metadata"

        ciphertext = crypto.encrypt_aes_gcm(key1, plaintext, associated_data)

        with pytest.raises(InvalidTag):
            crypto.decrypt_aes_gcm(key2, ciphertext, associated_data)

    def test_decrypt_wrong_associated_data(self, crypto: CryptoProvider) -> None:
        """Test decryption with wrong associated data fails authentication."""
        key = crypto.generate_random_bytes(32)
        plaintext = b"secret message"

        ciphertext = crypto.encrypt_aes_gcm(key, plaintext, b"original_aad")

        with pytest.raises(InvalidTag):
            crypto.decrypt_aes_gcm(key, ciphertext, b"wrong_aad")

    def test_aes_gcm_type_validation(self, crypto: CryptoProvider) -> None:
        """Test AES-GCM input type validation."""
        key = crypto.generate_random_bytes(32)

        # Test encryption type validation
        with pytest.raises(TypeError, match="Key must be bytes"):
            crypto.encrypt_aes_gcm("key", b"plain", b"aad")  # type: ignore

        with pytest.raises(TypeError, match="Plaintext must be bytes"):
            crypto.encrypt_aes_gcm(key, "plain", b"aad")  # type: ignore

        with pytest.raises(TypeError, match="Associated data must be bytes"):
            crypto.encrypt_aes_gcm(key, b"plain", "aad")  # type: ignore

        # Test decryption type validation
        with pytest.raises(TypeError, match="Key must be bytes"):
            crypto.decrypt_aes_gcm("key", b"cipher", b"aad")  # type: ignore

        with pytest.raises(TypeError, match="Ciphertext must be bytes"):
            crypto.decrypt_aes_gcm(key, "cipher", b"aad")  # type: ignore

        with pytest.raises(TypeError, match="Associated data must be bytes"):
            crypto.decrypt_aes_gcm(key, b"cipher", "aad")  # type: ignore


class TestDigitalSignatures:
    """Test cases for digital signature operations."""

    def test_sign_verify_roundtrip(self, crypto: CryptoProvider) -> None:
        """Test signing and verification roundtrip."""
        private_key, public_key = crypto.generate_key_pair("ed25519")
        message = b"Important message"

        signature = crypto.sign(private_key, message)
        is_valid = crypto.verify_signature(public_key, message, signature)

        assert is_valid
        assert len(signature) == 64  # Ed25519 signatures are 64 bytes

    def test_sign_string_message(self, crypto: CryptoProvider) -> None:
        """Test signing with string message (should be UTF-8 encoded)."""
        private_key, public_key = crypto.generate_key_pair("ed25519")
        message_str = "Hello, 世界!"
        message_bytes = message_str.encode("utf-8")

        signature1 = crypto.sign(private_key, message_str)
        signature2 = crypto.sign(private_key, message_bytes)

        # Both should produce the same signature
        assert signature1 == signature2

        # Both should verify successfully
        assert crypto.verify_signature(public_key, message_bytes, signature1)
        assert crypto.verify_signature(public_key, message_bytes, signature2)

    def test_sign_with_x25519_key_fails(self, crypto: CryptoProvider) -> None:
        """Test that signing with X25519 key fails."""
        x25519_priv, _ = crypto.generate_key_pair("x25519")

        with pytest.raises(
            TypeError, match="X25519 private keys cannot be used for signing"
        ):
            crypto.sign(x25519_priv, b"message")

    def test_verify_with_x25519_key_fails(self, crypto: CryptoProvider) -> None:
        """Test that verification with X25519 key fails."""
        _, x25519_pub = crypto.generate_key_pair("x25519")
        fake_signature = b"x" * 64

        with pytest.raises(
            TypeError,
            match="X25519 public keys cannot be used for signature verification",
        ):
            crypto.verify_signature(x25519_pub, b"message", fake_signature)

    def test_verify_invalid_signature(self, crypto: CryptoProvider) -> None:
        """Test verification of invalid signature."""
        private_key, public_key = crypto.generate_key_pair("ed25519")
        message = b"original message"

        signature = crypto.sign(private_key, message)

        # Tamper with the message
        tampered_message = b"tampered message"
        is_valid = crypto.verify_signature(public_key, tampered_message, signature)

        assert not is_valid

    def test_verify_wrong_public_key(self, crypto: CryptoProvider) -> None:
        """Test verification with wrong public key."""
        priv1, _ = crypto.generate_key_pair("ed25519")
        _, pub2 = crypto.generate_key_pair("ed25519")
        message = b"message"

        signature = crypto.sign(priv1, message)
        is_valid = crypto.verify_signature(pub2, message, signature)

        assert not is_valid

    def test_signature_type_validation(self, crypto: CryptoProvider) -> None:
        """Test signature method input type validation."""
        private_key, public_key = crypto.generate_key_pair("ed25519")

        # Test sign type validation
        with pytest.raises(TypeError, match="Message must be bytes or str"):
            crypto.sign(private_key, 123)  # type: ignore

        # Test verify type validation
        with pytest.raises(TypeError, match="Message must be bytes"):
            crypto.verify_signature(public_key, "message", b"sig")  # type: ignore

        with pytest.raises(TypeError, match="Signature must be bytes"):
            crypto.verify_signature(public_key, b"message", "sig")  # type: ignore


class TestKeySerialization:
    """Test cases for key serialization and deserialization."""

    def test_public_key_serialization_x25519(self, crypto: CryptoProvider) -> None:
        """Test X25519 public key serialization roundtrip."""
        _, public_key = crypto.generate_key_pair("x25519")

        key_bytes = crypto.public_key_to_bytes(public_key)
        restored_key = crypto.bytes_to_x25519_public_key(key_bytes)

        # Compare serialized forms
        original_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        restored_bytes = restored_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )

        assert original_bytes == restored_bytes
        assert len(key_bytes) == 32

    def test_public_key_serialization_ed25519(self, crypto: CryptoProvider) -> None:
        """Test Ed25519 public key serialization roundtrip."""
        _, public_key = crypto.generate_key_pair("ed25519")

        key_bytes = crypto.public_key_to_bytes(public_key)
        restored_key = crypto.bytes_to_ed25519_public_key(key_bytes)

        # Compare serialized forms
        original_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        restored_bytes = restored_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )

        assert original_bytes == restored_bytes
        assert len(key_bytes) == 32

    def test_private_key_serialization_x25519(self, crypto: CryptoProvider) -> None:
        """Test X25519 private key serialization roundtrip."""
        private_key, _ = crypto.generate_key_pair("x25519")

        key_bytes = crypto.private_key_to_bytes(private_key)
        restored_key = crypto.bytes_to_x25519_private_key(key_bytes)

        # Test that both keys produce the same shared secret
        _, test_pub = crypto.generate_key_pair("x25519")

        shared1 = crypto.dh_calculate(private_key, test_pub)
        shared2 = crypto.dh_calculate(restored_key, test_pub)

        assert shared1 == shared2
        assert len(key_bytes) == 32

    def test_private_key_serialization_ed25519(self, crypto: CryptoProvider) -> None:
        """Test Ed25519 private key serialization roundtrip."""
        private_key, _ = crypto.generate_key_pair("ed25519")

        key_bytes = crypto.private_key_to_bytes(private_key)
        restored_key = crypto.bytes_to_ed25519_private_key(key_bytes)

        # Test that both keys produce the same signature
        message = b"test message"

        signature1 = crypto.sign(private_key, message)
        signature2 = crypto.sign(restored_key, message)

        assert signature1 == signature2
        assert len(key_bytes) == 32

    def test_public_key_serialization_type_error(self, crypto: CryptoProvider) -> None:
        """Test public key serialization with unsupported type."""
        with pytest.raises(TypeError, match="Unsupported public key type"):
            crypto.public_key_to_bytes("not_a_key")  # type: ignore

    def test_private_key_serialization_type_error(self, crypto: CryptoProvider) -> None:
        """Test private key serialization with unsupported type."""
        with pytest.raises(TypeError, match="Unsupported private key type"):
            crypto.private_key_to_bytes("not_a_key")  # type: ignore

    def test_bytes_to_key_type_validation(self, crypto: CryptoProvider) -> None:
        """Test key deserialization input type validation."""
        with pytest.raises(TypeError, match="key_bytes must be bytes"):
            crypto.bytes_to_x25519_public_key("not_bytes")  # type: ignore

        with pytest.raises(TypeError, match="key_bytes must be bytes"):
            crypto.bytes_to_ed25519_public_key("not_bytes")  # type: ignore

        with pytest.raises(TypeError, match="key_bytes must be bytes"):
            crypto.bytes_to_x25519_private_key("not_bytes")  # type: ignore

        with pytest.raises(TypeError, match="key_bytes must be bytes"):
            crypto.bytes_to_ed25519_private_key("not_bytes")  # type: ignore

    def test_bytes_to_key_invalid_data(self, crypto: CryptoProvider) -> None:
        """Test key deserialization with invalid data."""
        invalid_bytes = b"invalid_key_data"

        with pytest.raises(ValueError, match="Failed to deserialize"):
            crypto.bytes_to_x25519_public_key(invalid_bytes)

        with pytest.raises(ValueError, match="Failed to deserialize"):
            crypto.bytes_to_ed25519_public_key(invalid_bytes)

        with pytest.raises(ValueError, match="Failed to deserialize"):
            crypto.bytes_to_x25519_private_key(invalid_bytes)

        with pytest.raises(ValueError, match="Failed to deserialize"):
            crypto.bytes_to_ed25519_private_key(invalid_bytes)


class TestExistingKeyDeserialization:
    """Test cases for the existing deserialize_public_key method."""

    def test_deserialize_with_existing_key_object(self, crypto: CryptoProvider) -> None:
        """Test deserialization with existing key object."""
        _, original_key = crypto.generate_key_pair("x25519")

        # Should return the same object
        result = crypto.deserialize_public_key(original_key)
        assert result is original_key

    def test_deserialize_with_key_type_specified(self, crypto: CryptoProvider) -> None:
        """Test deserialization with specific key type."""
        _, original_key = crypto.generate_key_pair("x25519")
        key_bytes = crypto.public_key_to_bytes(original_key)

        # Deserialize with type specified
        restored_key = crypto.deserialize_public_key(key_bytes, "x25519")

        assert isinstance(restored_key, x25519.X25519PublicKey)
        assert crypto.public_key_to_bytes(restored_key) == key_bytes

    def test_deserialize_auto_detect(self, crypto: CryptoProvider) -> None:
        """Test auto-detection of key type."""
        # Test X25519 auto-detection
        _, x25519_key = crypto.generate_key_pair("x25519")
        x25519_bytes = crypto.public_key_to_bytes(x25519_key)

        restored_x25519 = crypto.deserialize_public_key(x25519_bytes)
        assert isinstance(restored_x25519, x25519.X25519PublicKey)

    def test_deserialize_invalid_type(self, crypto: CryptoProvider) -> None:
        """Test deserialization with invalid input type."""
        with pytest.raises(TypeError, match="key_data must be bytes or PublicKey"):
            crypto.deserialize_public_key("invalid")  # type: ignore

    def test_deserialize_invalid_key_data(self, crypto: CryptoProvider) -> None:
        """Test deserialization with invalid key data."""
        invalid_bytes = b"definitely_not_a_key"

        with pytest.raises(ValueError, match="Failed to deserialize key_data"):
            crypto.deserialize_public_key(invalid_bytes)


class TestRandomBytesGeneration:
    """Test cases for random bytes generation."""

    def test_generate_random_bytes_basic(self, crypto: CryptoProvider) -> None:
        """Test basic random bytes generation."""
        for length in [0, 1, 16, 32, 64, 100]:
            random_bytes = crypto.generate_random_bytes(length)
            assert len(random_bytes) == length
            assert isinstance(random_bytes, bytes)

    def test_generate_random_bytes_uniqueness(self, crypto: CryptoProvider) -> None:
        """Test that generated random bytes are unique."""
        byte_sets = [crypto.generate_random_bytes(32) for _ in range(100)]

        # All should be different (extremely high probability)
        assert len(set(byte_sets)) == len(byte_sets)

    def test_generate_random_bytes_type_validation(
        self, crypto: CryptoProvider
    ) -> None:
        """Test random bytes generation input validation."""
        with pytest.raises(TypeError, match="length must be an integer"):
            crypto.generate_random_bytes("32")  # type: ignore

        with pytest.raises(ValueError, match="length must be non-negative"):
            crypto.generate_random_bytes(-1)

    def test_generate_random_bytes_os_error(
        self, crypto: CryptoProvider, mocker: "MockerFixture"
    ) -> None:
        """Test handling of OS errors during random generation."""
        # Mock os.urandom to raise an exception
        mocker.patch("os.urandom", side_effect=OSError("Random generator failed"))

        with pytest.raises(OSError, match="Failed to generate random bytes"):
            crypto.generate_random_bytes(32)


class TestHashingFunctions:
    """Test cases for hashing functions."""

    def test_sha256_basic(self, crypto: CryptoProvider) -> None:
        """Test basic SHA-256 hashing."""
        data = b"Hello, World!"
        hash_value = crypto.sha256(data)

        assert len(hash_value) == 32  # SHA-256 produces 32-byte hashes
        assert isinstance(hash_value, bytes)

        # Verify against known hash
        expected = hashlib.sha256(data).digest()
        assert hash_value == expected

    def test_sha512_basic(self, crypto: CryptoProvider) -> None:
        """Test basic SHA-512 hashing."""
        data = b"Hello, World!"
        hash_value = crypto.sha512(data)

        assert len(hash_value) == 64  # SHA-512 produces 64-byte hashes
        assert isinstance(hash_value, bytes)

        # Verify against known hash
        expected = hashlib.sha512(data).digest()
        assert hash_value == expected

    def test_hash_deterministic(self, crypto: CryptoProvider) -> None:
        """Test that hash functions are deterministic."""
        data = b"test data"

        # SHA-256
        hash1 = crypto.sha256(data)
        hash2 = crypto.sha256(data)
        assert hash1 == hash2

        # SHA-512
        hash3 = crypto.sha512(data)
        hash4 = crypto.sha512(data)
        assert hash3 == hash4

    def test_hash_different_inputs(self, crypto: CryptoProvider) -> None:
        """Test that different inputs produce different hashes."""
        data1 = b"data1"
        data2 = b"data2"

        # SHA-256
        hash1 = crypto.sha256(data1)
        hash2 = crypto.sha256(data2)
        assert hash1 != hash2

        # SHA-512
        hash3 = crypto.sha512(data1)
        hash4 = crypto.sha512(data2)
        assert hash3 != hash4

    def test_hash_empty_data(self, crypto: CryptoProvider) -> None:
        """Test hashing of empty data."""
        empty_data = b""

        sha256_hash = crypto.sha256(empty_data)
        sha512_hash = crypto.sha512(empty_data)

        assert len(sha256_hash) == 32
        assert len(sha512_hash) == 64

        # Verify against known empty string hashes
        assert sha256_hash == hashlib.sha256(empty_data).digest()
        assert sha512_hash == hashlib.sha512(empty_data).digest()

    def test_hash_type_validation(self, crypto: CryptoProvider) -> None:
        """Test hash function input type validation."""
        with pytest.raises(TypeError, match="data must be bytes"):
            crypto.sha256("string_data")  # type: ignore

        with pytest.raises(TypeError, match="data must be bytes"):
            crypto.sha512("string_data")  # type: ignore

    def test_hash_large_data(self, crypto: CryptoProvider) -> None:
        """Test hashing of large data."""
        # Generate 1MB of data
        large_data = crypto.generate_random_bytes(1024 * 1024)

        sha256_hash = crypto.sha256(large_data)
        sha512_hash = crypto.sha512(large_data)

        assert len(sha256_hash) == 32
        assert len(sha512_hash) == 64

        # Verify consistency
        assert sha256_hash == crypto.sha256(large_data)
        assert sha512_hash == crypto.sha512(large_data)


class TestIntegrationScenarios:
    """Integration test scenarios combining multiple cryptographic operations."""

    def test_full_key_exchange_scenario(self, crypto: CryptoProvider) -> None:
        """Test a complete key exchange and encryption scenario."""
        # Alice and Bob generate key pairs
        alice_priv, alice_pub = crypto.generate_dh_key_pair()
        bob_priv, bob_pub = crypto.generate_dh_key_pair()

        # Serialize public keys for "transmission"
        alice_pub_bytes = crypto.public_key_to_bytes(alice_pub)
        bob_pub_bytes = crypto.public_key_to_bytes(bob_pub)

        # "Receive" and deserialize public keys
        alice_pub_restored = crypto.bytes_to_x25519_public_key(alice_pub_bytes)
        bob_pub_restored = crypto.bytes_to_x25519_public_key(bob_pub_bytes)

        # Perform key exchange
        alice_shared = crypto.dh_calculate(alice_priv, bob_pub_restored)
        bob_shared = crypto.dh_calculate(bob_priv, alice_pub_restored)

        assert alice_shared == bob_shared

        # Derive encryption key
        salt = crypto.generate_random_bytes(16)
        info = b"chat_encryption_v1"

        alice_key = crypto.hkdf(salt, alice_shared, info, 32)
        bob_key = crypto.hkdf(salt, bob_shared, info, 32)

        assert alice_key == bob_key

        # Encrypt and decrypt a message
        message = b"Secret message from Alice to Bob"
        associated_data = b"message_id_12345"

        ciphertext = crypto.encrypt_aes_gcm(alice_key, message, associated_data)
        decrypted = crypto.decrypt_aes_gcm(bob_key, ciphertext, associated_data)

        assert decrypted == message

    def test_digital_signature_with_key_serialization(
        self, crypto: CryptoProvider
    ) -> None:
        """Test digital signature scenario with key serialization."""
        # Generate signing key pair
        signing_priv, signing_pub = crypto.generate_key_pair("ed25519")

        # Serialize public key for "distribution"
        pub_bytes = crypto.public_key_to_bytes(signing_pub)

        # Create a message and sign it
        message = b"Important document content"
        signature = crypto.sign(signing_priv, message)

        # "Distribute" public key and verify signature
        distributed_pub = crypto.bytes_to_ed25519_public_key(pub_bytes)
        is_valid = crypto.verify_signature(distributed_pub, message, signature)

        assert is_valid

    def test_key_derivation_with_hashing(self, crypto: CryptoProvider) -> None:
        """Test key derivation combined with hashing."""
        # Generate some input material
        password = b"user_password_123"
        salt = crypto.generate_random_bytes(16)

        # Hash the password
        password_hash = crypto.sha256(password)

        # Use hashed password for key derivation
        derived_key = crypto.hkdf(salt, password_hash, b"encryption_key", 32)

        # Use derived key for encryption
        plaintext = b"Sensitive user data"
        associated_data = crypto.sha256(b"user_metadata")

        ciphertext = crypto.encrypt_aes_gcm(derived_key, plaintext, associated_data)
        decrypted = crypto.decrypt_aes_gcm(derived_key, ciphertext, associated_data)

        assert decrypted == plaintext

    def test_multiple_hash_algorithms(self, crypto: CryptoProvider) -> None:
        """Test using different hash algorithms for different purposes."""
        data = b"multi-purpose data"

        # Use SHA-256 for general hashing
        general_hash = crypto.sha256(data)

        # Use SHA-512 for high-security applications
        secure_hash = crypto.sha512(data)

        # Both should be deterministic
        assert general_hash == crypto.sha256(data)
        assert secure_hash == crypto.sha512(data)

        # They should be different from each other
        assert general_hash != secure_hash

        # Use in key derivation
        salt = crypto.generate_random_bytes(16)

        key_from_sha256 = crypto.hkdf(salt, general_hash, b"sha256_derived", 32)
        key_from_sha512 = crypto.hkdf(salt, secure_hash, b"sha512_derived", 32)

        assert key_from_sha256 != key_from_sha512
