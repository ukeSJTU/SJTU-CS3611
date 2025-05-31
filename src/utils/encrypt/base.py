"""
Cryptographic primitives module.

This module provides a unified interface for cryptographic operations
including key generation, Diffie-Hellman key exchange, HKDF key derivation,
AES-GCM encryption/decryption, digital signatures, key serialization,
and common cryptographic utilities.
"""

import hashlib
import hmac
import os
from typing import Literal, Optional, Tuple, Union

import nacl._sodium
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from src.common.logger import logger

# Define key types more precisely
X25519PrivateKey = x25519.X25519PrivateKey
X25519PublicKey = x25519.X25519PublicKey
Ed25519PrivateKey = ed25519.Ed25519PrivateKey
Ed25519PublicKey = ed25519.Ed25519PublicKey

PrivateKey = Union[X25519PrivateKey, Ed25519PrivateKey]
PublicKey = Union[X25519PublicKey, Ed25519PublicKey]

# Type aliases for key generation
KeyType = Literal["x25519", "ed25519"]
KeyPair = Tuple[PrivateKey, PublicKey]


class CryptoProvider:
    """
    A cryptographic operations provider that encapsulates all underlying mathematical operations.

    This class provides a unified interface for various cryptographic primitives
    including key generation, key exchange, key derivation, encryption, and digital signatures.
    It supports both X25519 (for key exchange) and Ed25519 (for signatures) elliptic curves.

    Example:
        >>> crypto = CryptoProvider()
        >>> private_key, public_key = crypto.generate_dh_key_pair("x25519")
        >>> shared_secret = crypto.dh_calculate(private_key, peer_public_key)
        >>> derived_key = crypto.hkdf(b"salt", shared_secret, b"info", 32)
    """

    def _generate_x25519_key_pair(self) -> Tuple[X25519PrivateKey, X25519PublicKey]:
        """
        Generate an X25519 key pair for Diffie-Hellman key exchange.

        X25519 is designed for high-speed elliptic curve Diffie-Hellman (ECDH)
        key agreement and is widely used in modern cryptographic protocols.

        Returns:
            Tuple[X25519PrivateKey, X25519PublicKey]: A tuple containing the private
                and public key objects for X25519 operations.

        Note:
            X25519 keys should only be used for key exchange, not for signatures.
        """
        logger.debug("Generating X25519 key pair for key exchange")
        private_key = x25519.X25519PrivateKey.generate()
        public_key = private_key.public_key()

        # Log public key for debugging (safe to log)
        public_key_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        logger.debug(f"Generated X25519 public key: {public_key_bytes.hex()[:16]}...")

        return private_key, public_key

    def _generate_ed25519_key_pair(self) -> Tuple[Ed25519PrivateKey, Ed25519PublicKey]:
        """
        Generate an Ed25519 key pair for digital signatures.

        Ed25519 is a high-speed, high-security elliptic curve signature scheme
        that provides excellent security properties and performance.

        Returns:
            Tuple[Ed25519PrivateKey, Ed25519PublicKey]: A tuple containing the private
                and public key objects for Ed25519 operations.

        Note:
            Ed25519 keys should only be used for signatures, not for key exchange.
        """
        logger.debug("Generating Ed25519 key pair for digital signatures")
        private_key = ed25519.Ed25519PrivateKey.generate()
        public_key = private_key.public_key()

        # Log public key for debugging (safe to log)
        public_key_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        logger.debug(f"Generated Ed25519 public key: {public_key_bytes.hex()[:16]}...")

        return private_key, public_key

    def generate_key_pair(self, key_type: KeyType = "x25519") -> KeyPair:
        """
        Generate a key pair for cryptographic operations.

        This method supports generating key pairs for different elliptic curves
        depending on the intended use case. X25519 is recommended for key exchange
        operations, while Ed25519 is recommended for digital signatures.

        Args:
            key_type: The type of key pair to generate. Supported values:
                - "x25519": Generate X25519 keys for Diffie-Hellman key exchange
                - "ed25519": Generate Ed25519 keys for digital signatures

        Returns:
            KeyPair: A tuple containing (private_key, public_key) of the specified type.

        Raises:
            ValueError: If an unsupported key_type is provided.

        Example:
            >>> crypto = CryptoProvider()
            >>> x25519_priv, x25519_pub = crypto.generate_key_pair("x25519")
            >>> ed25519_priv, ed25519_pub = crypto.generate_key_pair("ed25519")
        """
        logger.debug(f"Generating {key_type} key pair")

        if key_type == "x25519":
            return self._generate_x25519_key_pair()
        elif key_type == "ed25519":
            return self._generate_ed25519_key_pair()
        else:
            logger.error(f"Unsupported key type requested: {key_type}")
            raise ValueError(
                f"Unsupported key type: {key_type}. Supported types: 'x25519', 'ed25519'"
            )

    def generate_dh_key_pair(self) -> KeyPair:
        """
        Generate a key pair for Diffie-Hellman key exchange.

        This method generates an X25519 key pair for Diffie-Hellman key exchange.
        """
        logger.debug("Generating DH key pair (X25519)")
        return self.generate_key_pair("x25519")

    def dh_calculate(
        self, my_private_key: PrivateKey, their_public_key: PublicKey
    ) -> bytes:
        """
        Perform Elliptic Curve Diffie-Hellman (ECDH) key exchange.

        This method computes a shared secret between two parties using their
        respective private and public keys. The shared secret can then be used
        for symmetric encryption or further key derivation.

        Args:
            my_private_key: Your private key for the key exchange. Must be an X25519
                private key as Ed25519 keys don't support key exchange.
            their_public_key: The peer's public key for the key exchange. Must be
                an X25519 public key compatible with your private key.

        Returns:
            bytes: The computed shared secret as raw bytes. This should typically
                be passed through a key derivation function (like HKDF) before use.

        Raises:
            TypeError: If the key types are incompatible or don't support key exchange.
            ValueError: If the key exchange operation fails.

        Security Note:
            The raw shared secret should never be used directly as an encryption key.
            Always use a key derivation function like HKDF to derive actual keys.

        Example:
            >>> alice_priv, alice_pub = crypto.generate_dh_key_pair("x25519")
            >>> bob_priv, bob_pub = crypto.generate_dh_key_pair("x25519")
            >>> alice_shared = crypto.dh_calculate(alice_priv, bob_pub)
            >>> bob_shared = crypto.dh_calculate(bob_priv, alice_pub)
            >>> assert alice_shared == bob_shared  # Both parties get the same secret
        """
        logger.debug("Performing ECDH key exchange")

        # Check that we have X25519 keys for key exchange
        if not isinstance(my_private_key, x25519.X25519PrivateKey):
            logger.error(f"Invalid private key type for DH: {type(my_private_key)}")
            raise TypeError(
                f"Key exchange requires X25519 private key, got {type(my_private_key)}. "
                "Ed25519 keys are for signatures only."
            )

        if not isinstance(their_public_key, x25519.X25519PublicKey):
            logger.error(f"Invalid public key type for DH: {type(their_public_key)}")
            raise TypeError(
                f"Key exchange requires X25519 public key, got {type(their_public_key)}. "
                "Ed25519 keys are for signatures only."
            )

        # Log peer public key for debugging
        peer_key_bytes = their_public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        logger.debug(f"DH with peer public key: {peer_key_bytes.hex()[:16]}...")

        try:
            # Perform the Diffie-Hellman calculation
            shared_key = my_private_key.exchange(their_public_key)
            logger.debug(
                f"DH exchange successful, shared secret length: {len(shared_key)} bytes"
            )
            logger.debug(f"Shared secret preview: {shared_key.hex()[:16]}...")
            return shared_key
        except Exception as e:
            logger.error(f"DH key exchange failed: {e}")
            raise ValueError(f"Key exchange failed: {e}")

    def hkdf(
        self, salt: bytes, input_key_material: bytes, info: bytes, length: int
    ) -> bytes:
        """
        HMAC-based Key Derivation Function (HKDF) as defined in RFC 5869.

        HKDF is a key derivation function that takes some source of initial
        keying material and derives one or more cryptographically strong
        secret keys from it. It consists of two phases: Extract and Expand.

        Args:
            salt: A non-secret random value. If not provided or empty, a string
                of zeros of the hash length is used. Should be at least as long
                as the hash output (32 bytes for SHA-256).
            input_key_material: The input keying material (IKM) from which to
                derive the key. This is typically a shared secret from key exchange.
            info: Optional context and application specific information. This can
                be used to derive different keys for different purposes from the
                same IKM.
            length: The desired length of the output key material in bytes.
                Must be <= 255 * hash_length (8160 bytes for SHA-256).

        Returns:
            bytes: The derived key material of the specified length.

        Raises:
            ValueError: If the requested length is too large (> 255 * 32 bytes).
            TypeError: If any of the input parameters are not bytes.

        Security Notes:
            - Use a random salt when possible to ensure different outputs for the same IKM
            - The info parameter should include context about the intended use
            - Different info values will produce different outputs

        Example:
            >>> shared_secret = crypto.dh_calculate(my_priv, their_pub)
            >>> encryption_key = crypto.hkdf(
            ...     salt=b"encryption_salt",
            ...     input_key_material=shared_secret,
            ...     info=b"chat_app_encryption_v1",
            ...     length=32
            ... )
        """
        if not isinstance(salt, bytes):
            raise TypeError("Salt must be bytes")
        if not isinstance(input_key_material, bytes):
            raise TypeError("Input key material must be bytes")
        if not isinstance(info, bytes):
            raise TypeError("Info must be bytes")

        logger.debug(
            f"HKDF key derivation: salt_len={len(salt)}, ikm_len={len(input_key_material)}, "
            f"info={info.decode('utf-8', errors='replace')}, length={length}"
        )

        if length > 255 * 32:  # SHA-256 hash length is 32 bytes
            logger.error(f"HKDF length too large: {length} > {255 * 32}")
            raise ValueError(
                f"Requested length {length} exceeds maximum of {255 * 32} bytes"
            )

        # Extract phase: compute pseudorandom key (PRK)
        prk = hmac.new(salt, input_key_material, hashlib.sha256).digest()
        logger.debug(f"HKDF extract phase complete, PRK length: {len(prk)}")

        # Expand phase: expand PRK to desired length
        t = b""
        okm = b""
        iterations = (length // 32) + (1 if length % 32 else 0)
        logger.debug(f"HKDF expand phase: {iterations} iterations needed")

        for i in range(1, iterations + 1):
            t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
            okm += t

        result = okm[:length]
        logger.debug(f"HKDF complete, derived key preview: {result.hex()[:16]}...")
        return result

    def encrypt_aes_gcm(
        self, key: bytes, plaintext: bytes, associated_data: bytes
    ) -> bytes:
        """
        Encrypt data using AES-GCM (Galois/Counter Mode) authenticated encryption.

        AES-GCM provides both confidentiality and authenticity. It encrypts the
        plaintext and computes an authentication tag over both the ciphertext
        and associated data.

        Args:
            key: The encryption key. Must be exactly 16, 24, or 32 bytes for
                AES-128, AES-192, or AES-256 respectively.
            plaintext: The data to encrypt. Can be of any length.
            associated_data: Additional data to authenticate but not encrypt.
                This is included in the authentication tag computation but
                remains in plaintext.

        Returns:
            bytes: The encrypted data with the format: nonce (12 bytes) + ciphertext + tag.
                The nonce is randomly generated and prepended to the ciphertext for
                use during decryption.

        Raises:
            ValueError: If the key length is invalid.
            TypeError: If any parameter is not bytes.

        Security Notes:
            - A random 96-bit (12-byte) nonce is generated for each encryption
            - Never reuse the same key+nonce combination
            - The associated data is authenticated but not encrypted

        Example:
            >>> key = crypto.hkdf(b"salt", shared_secret, b"encryption", 32)
            >>> encrypted = crypto.encrypt_aes_gcm(
            ...     key=key,
            ...     plaintext=b"Hello, World!",
            ...     associated_data=b"message_id_123"
            ... )
        """
        logger.debug(
            f"AES-GCM encryption: key_len={len(key)}, plaintext_len={len(plaintext)}, "
            f"aad_len={len(associated_data)}"
        )

        if not isinstance(key, bytes):
            raise TypeError("Key must be bytes")
        if not isinstance(plaintext, bytes):
            raise TypeError("Plaintext must be bytes")
        if not isinstance(associated_data, bytes):
            raise TypeError("Associated data must be bytes")

        if len(key) not in (16, 24, 32):
            logger.error(f"Invalid AES key length: {len(key)}")
            raise ValueError(f"Key must be 16, 24, or 32 bytes, got {len(key)}")

        aesgcm = AESGCM(key)
        nonce = self.generate_random_bytes(12)  # 96-bit nonce for GCM
        logger.debug(f"Generated nonce: {nonce.hex()}")

        ciphertext = aesgcm.encrypt(nonce, plaintext, associated_data)
        result = nonce + ciphertext  # Prepend nonce for decryption

        logger.debug(f"AES-GCM encryption complete, total length: {len(result)} bytes")
        return result

    def decrypt_aes_gcm(
        self, key: bytes, ciphertext: bytes, associated_data: bytes
    ) -> bytes:
        """
        Decrypt data using AES-GCM authenticated encryption.

        This method decrypts data that was encrypted with encrypt_aes_gcm.
        It verifies both the authenticity and integrity of the ciphertext
        and associated data before returning the plaintext.

        Args:
            key: The decryption key. Must be the same key used for encryption.
            ciphertext: The encrypted data including the nonce, as returned by
                encrypt_aes_gcm. Format: nonce (12 bytes) + ciphertext + tag.
            associated_data: The same associated data that was used during
                encryption. Must match exactly for successful decryption.

        Returns:
            bytes: The decrypted plaintext data.

        Raises:
            ValueError: If the ciphertext is too short to contain a valid nonce,
                or if the key length is invalid.
            TypeError: If any parameter is not bytes.
            cryptography.exceptions.InvalidTag: If authentication fails (wrong key,
                tampered data, or mismatched associated data).

        Security Notes:
            - Authentication failure indicates either wrong key or data tampering
            - Always handle authentication failures appropriately in your application
            - The associated data must match exactly what was used during encryption

        Example:
            >>> try:
            ...     plaintext = crypto.decrypt_aes_gcm(
            ...         key=key,
            ...         ciphertext=encrypted_data,
            ...         associated_data=b"message_id_123"
            ...     )
            ... except InvalidTag:
            ...     print("Authentication failed - wrong key or tampered data")
        """
        logger.debug(
            f"AES-GCM decryption: key_len={len(key)}, ciphertext_len={len(ciphertext)}, "
            f"aad_len={len(associated_data)}"
        )

        if not isinstance(key, bytes):
            raise TypeError("Key must be bytes")
        if not isinstance(ciphertext, bytes):
            raise TypeError("Ciphertext must be bytes")
        if not isinstance(associated_data, bytes):
            raise TypeError("Associated data must be bytes")

        if len(key) not in (16, 24, 32):
            logger.error(f"Invalid AES key length: {len(key)}")
            raise ValueError(f"Key must be 16, 24, or 32 bytes, got {len(key)}")

        if len(ciphertext) < 12:
            logger.error(f"Ciphertext too short: {len(ciphertext)} < 12")
            raise ValueError("Ciphertext too short to contain valid nonce")

        aesgcm = AESGCM(key)
        nonce = ciphertext[:12]  # First 12 bytes are the nonce
        actual_ciphertext = ciphertext[12:]  # The rest is ciphertext + tag

        logger.debug(f"Extracted nonce: {nonce.hex()}")
        logger.debug(f"Actual ciphertext length: {len(actual_ciphertext)}")

        try:
            plaintext = aesgcm.decrypt(nonce, actual_ciphertext, associated_data)
            logger.debug(
                f"AES-GCM decryption successful, plaintext length: {len(plaintext)}"
            )
            return plaintext
        except Exception as e:
            logger.error(f"AES-GCM decryption failed: {e}")
            raise

    def sign(self, private_key: PrivateKey, message: Union[bytes, str]) -> bytes:
        """
        Sign a message using a private key.

        This method creates a digital signature for a message using the provided
        private key. The signature can later be verified using the corresponding
        public key to ensure message authenticity and integrity.

        Args:
            private_key: The private key to use for signing. Must be an Ed25519
                private key for digital signatures.
            message: The message to sign. Can be of any length.

        Returns:
            bytes: The digital signature for the message.

        Raises:
            TypeError: If the private key type doesn't support signing.
            ValueError: If the signing operation fails.

        Example:
            >>> signing_priv, signing_pub = crypto.generate_key_pair("ed25519")
            >>> signature = crypto.sign(signing_priv, b"Hello, World!")
            >>> is_valid = crypto.verify_signature(signing_pub, b"Hello, World!", signature)
        """
        if isinstance(message, str):
            message = message.encode("utf-8")
        elif not isinstance(message, bytes):
            raise TypeError("Message must be bytes or str")

        logger.debug(
            f"Signing message of length {len(message)} with {type(private_key).__name__}"
        )

        # Use the provided private key if it's Ed25519
        if isinstance(private_key, ed25519.Ed25519PrivateKey):
            logger.debug("Using provided Ed25519 private key for signing")
            try:
                signature = private_key.sign(message)
                logger.debug(
                    f"Signature created successfully, length: {len(signature)}"
                )
                return signature
            except Exception as e:
                logger.error(f"Ed25519 signing failed: {e}")
                raise ValueError(f"Signing operation failed: {e}")
        elif isinstance(private_key, x25519.X25519PrivateKey):
            # X25519 keys cannot be used for signing
            logger.error("Attempted to sign with X25519 key (not supported)")
            raise TypeError(
                "X25519 private keys cannot be used for signing. "
                "Use Ed25519 keys for digital signatures."
            )
        else:
            logger.error(
                f"Unsupported private key type for signing: {type(private_key)}"
            )
            raise TypeError(
                f"Unsupported private key type: {type(private_key)}. "
                "Only Ed25519 private keys are supported for signing."
            )

    def verify_signature(
        self, public_key: PublicKey, message: bytes, signature: bytes
    ) -> bool:
        """
        Verify a digital signature using a public key.

        This method verifies that a signature was created by the holder of the
        corresponding private key for the given message. It ensures both
        authenticity (the signature came from the key holder) and integrity
        (the message hasn't been modified).

        Args:
            public_key: The public key corresponding to the private key that
                created the signature.
            message: The original message that was signed. Must match exactly
                what was signed.
            signature: The signature to verify, as returned by the sign method.

        Returns:
            bool: True if the signature is valid for the given message and public key,
                False otherwise.

        Raises:
            TypeError: If any parameter is not the expected type.

        Security Notes:
            - Always check the return value - False indicates invalid signature
            - Invalid signatures may indicate tampering or wrong keys
            - The message must match exactly what was originally signed

        Example:
            >>> is_valid = crypto.verify_signature(
            ...     public_key=signer_public_key,
            ...     message=b"Hello, World!",
            ...     signature=received_signature
            ... )
            >>> if is_valid:
            ...     print("Signature is valid")
            ... else:
            ...     print("Invalid signature - don't trust this message")
        """
        if not isinstance(message, bytes):
            raise TypeError("Message must be bytes")
        if not isinstance(signature, bytes):
            raise TypeError("Signature must be bytes")

        logger.debug(
            f"Verifying signature: message_len={len(message)}, "
            f"signature_len={len(signature)}, key_type={type(public_key).__name__}"
        )

        if isinstance(public_key, x25519.X25519PublicKey):
            # X25519 keys don't support signature verification
            logger.error(
                "Attempted to verify signature with X25519 key (not supported)"
            )
            raise TypeError(
                "X25519 public keys cannot be used for signature verification. "
                "Use Ed25519 keys for digital signatures."
            )
        elif isinstance(public_key, ed25519.Ed25519PublicKey):
            logger.debug("Verifying with Ed25519 public key")
            try:
                public_key.verify(signature, message)
                logger.debug("Ed25519 signature verification successful")
                return True
            except Exception as e:
                logger.debug(f"Signature verification failed: {e}")
                return False
        else:
            logger.error(
                f"Unsupported public key type for verification: {type(public_key)}"
            )
            raise TypeError(f"Unsupported public key type: {type(public_key)}")

    def deserialize_public_key(
        self, key_data: Union[bytes, PublicKey], key_type: Optional[KeyType] = None
    ) -> PublicKey:
        """
        Deserialize a public key from its byte representation or return existing key.

        This method handles deserialization of public keys from various formats,
        including raw bytes and existing key objects. It supports both X25519
        and Ed25519 key types.

        Args:
            key_data: The key data to deserialize. Can be:
                - bytes: Raw key bytes to deserialize
                - PublicKey: An existing key object (returned as-is)
            key_type: The type of key to deserialize when key_data is bytes.
                If None, attempts to auto-detect (tries X25519 first).

        Returns:
            PublicKey: The deserialized public key object.

        Raises:
            TypeError: If key_data is not a supported type.
            ValueError: If the key_data cannot be deserialized as the specified type.

        Example:
            >>> # Deserialize X25519 key from bytes
            >>> x25519_key = crypto.deserialize_public_key(raw_bytes, "x25519")
            >>>
            >>> # Auto-detect key type
            >>> key = crypto.deserialize_public_key(raw_bytes)
            >>>
            >>> # Pass through existing key
            >>> same_key = crypto.deserialize_public_key(existing_key)
        """
        # If it's already a public key object, return it
        if isinstance(key_data, (x25519.X25519PublicKey, ed25519.Ed25519PublicKey)):
            logger.debug(
                f"Key data is already a {type(key_data).__name__}, returning as-is"
            )
            return key_data

        if not isinstance(key_data, bytes):
            raise TypeError(
                f"key_data must be bytes or PublicKey, got {type(key_data)}"
            )

        # if len(key_data) > 32 and key_data[0] == 0x30:
        #     logger.debug("Detected DER format, extracting raw key")
        #     try:
        #         public_key = serialization.load_der_public_key(key_data)
        #         key_data = public_key.public_bytes(
        #             encoding=serialization.Encoding.Raw,
        #             format=serialization.PublicFormat.Raw,
        #         )
        #     except Exception as e:
        #         logger.error(f"Failed to deserialize as DER: {e}")
        #         raise ValueError(f"Failed to deserialize as DER public key: {e}")

        logger.debug(
            f"Deserializing public key: data_len={len(key_data)}, "
            f"specified_type={key_type}"
        )

        # If key_type is specified, try that specific type
        if key_type == "x25519":
            try:
                key = x25519.X25519PublicKey.from_public_bytes(key_data)
                logger.debug("Successfully deserialized as X25519 public key")
                return key
            except Exception as e:
                logger.error(f"Failed to deserialize as X25519: {e}")
                raise ValueError(f"Failed to deserialize as X25519 public key: {e}")
        elif key_type == "ed25519":
            try:
                key = ed25519.Ed25519PublicKey.from_public_bytes(key_data)
                logger.debug("Successfully deserialized as Ed25519 public key")
                return key
            except Exception as e:
                logger.error(f"Failed to deserialize as Ed25519: {e}")
                raise ValueError(f"Failed to deserialize as Ed25519 public key: {e}")

        # Auto-detect: try X25519 first, then Ed25519
        logger.debug("Auto-detecting key type...")
        try:
            key = x25519.X25519PublicKey.from_public_bytes(key_data)
            logger.debug("Auto-detected as X25519 public key")
            return key
        except Exception:
            try:
                key = ed25519.Ed25519PublicKey.from_public_bytes(key_data)
                logger.debug("Auto-detected as Ed25519 public key")
                return key
            except Exception as e:
                logger.error(f"Failed to auto-detect key type: {e}")
                raise ValueError(
                    f"Failed to deserialize key_data as either X25519 or Ed25519: {e}. "
                    "Ensure the key_data is valid and specify key_type if known."
                )

    def public_key_to_bytes(self, public_key: PublicKey) -> bytes:
        """
        Serialize a public key to its raw byte representation.

        This method converts a public key object to its raw byte format,
        which can be stored or transmitted and later deserialized back
        to a key object.

        Args:
            public_key: The public key to serialize. Supports both X25519
                and Ed25519 public keys.

        Returns:
            bytes: The raw byte representation of the public key.
                X25519 and Ed25519 keys both produce 32-byte outputs.

        Raises:
            TypeError: If the public key type is not supported.
            ValueError: If the serialization operation fails.

        Example:
            >>> _, public_key = crypto.generate_key_pair("x25519")
            >>> key_bytes = crypto.public_key_to_bytes(public_key)
            >>> restored_key = crypto.bytes_to_x25519_public_key(key_bytes)
        """
        logger.debug(f"Serializing {type(public_key).__name__} public key to bytes")

        if isinstance(public_key, (x25519.X25519PublicKey, ed25519.Ed25519PublicKey)):
            try:
                key_bytes = public_key.public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw,
                )
                logger.debug(f"Public key serialized to {len(key_bytes)} bytes")
                return key_bytes
            except Exception as e:
                logger.error(f"Public key serialization failed: {e}")
                raise ValueError(f"Failed to serialize public key: {e}")
        else:
            logger.error(f"Unsupported public key type: {type(public_key)}")
            raise TypeError(
                f"Unsupported public key type: {type(public_key)}. "
                "Supported types: X25519PublicKey, Ed25519PublicKey"
            )

    def bytes_to_x25519_public_key(self, key_bytes: bytes) -> X25519PublicKey:
        """
        Deserialize raw bytes to an X25519 public key.

        This method converts raw bytes back to an X25519 public key object
        for use in cryptographic operations like key exchange.

        Args:
            key_bytes: The raw byte representation of an X25519 public key.
                Must be exactly 32 bytes.

        Returns:
            X25519PublicKey: The deserialized X25519 public key object.

        Raises:
            TypeError: If key_bytes is not bytes.
            ValueError: If the bytes cannot be deserialized as an X25519 public key.

        Example:
            >>> key_bytes = crypto.public_key_to_bytes(x25519_public_key)
            >>> restored_key = crypto.bytes_to_x25519_public_key(key_bytes)
        """
        if not isinstance(key_bytes, bytes):
            raise TypeError("key_bytes must be bytes")

        logger.debug(f"Deserializing {len(key_bytes)} bytes to X25519 public key")

        try:
            public_key = x25519.X25519PublicKey.from_public_bytes(key_bytes)
            logger.debug("Successfully deserialized X25519 public key")
            return public_key
        except Exception as e:
            logger.error(f"X25519 public key deserialization failed: {e}")
            raise ValueError(f"Failed to deserialize X25519 public key: {e}")

    def bytes_to_ed25519_public_key(self, key_bytes: bytes) -> Ed25519PublicKey:
        """
        Deserialize raw bytes to an Ed25519 public key.

        This method converts raw bytes back to an Ed25519 public key object
        for use in cryptographic operations like signature verification.

        Args:
            key_bytes: The raw byte representation of an Ed25519 public key.
                Must be exactly 32 bytes.

        Returns:
            Ed25519PublicKey: The deserialized Ed25519 public key object.

        Raises:
            TypeError: If key_bytes is not bytes.
            ValueError: If the bytes cannot be deserialized as an Ed25519 public key.

        Example:
            >>> key_bytes = crypto.public_key_to_bytes(ed25519_public_key)
            >>> restored_key = crypto.bytes_to_ed25519_public_key(key_bytes)
        """
        if not isinstance(key_bytes, bytes):
            raise TypeError("key_bytes must be bytes")

        logger.debug(f"Deserializing {len(key_bytes)} bytes to Ed25519 public key")

        try:
            public_key = ed25519.Ed25519PublicKey.from_public_bytes(key_bytes)
            logger.debug("Successfully deserialized Ed25519 public key")
            return public_key
        except Exception as e:
            logger.error(f"Ed25519 public key deserialization failed: {e}")
            raise ValueError(f"Failed to deserialize Ed25519 public key: {e}")

    def private_key_to_bytes(self, private_key: PrivateKey) -> bytes:
        """
        Serialize a private key to its raw byte representation.

        WARNING: Private key serialization should be used with extreme caution.
        Serialized private keys should only be used for local secure storage
        or migration purposes and must be protected with encryption. Never
        transmit or store unencrypted private keys.

        Args:
            private_key: The private key to serialize. Supports both X25519
                and Ed25519 private keys.

        Returns:
            bytes: The raw byte representation of the private key.
                Both X25519 and Ed25519 private keys produce 32-byte outputs.

        Raises:
            TypeError: If the private key type is not supported.
            ValueError: If the serialization operation fails.

        Security Warning:
            The returned bytes contain sensitive cryptographic material.
            Ensure proper handling:
            - Encrypt before storage
            - Clear from memory after use
            - Never log or transmit unencrypted
            - Use secure deletion when possible

        Example:
            >>> private_key, _ = crypto.generate_key_pair("x25519")
            >>> key_bytes = crypto.private_key_to_bytes(private_key)
            >>> # IMPORTANT: Encrypt key_bytes before storage
            >>> restored_key = crypto.bytes_to_x25519_private_key(key_bytes)
        """
        logger.warning("Serializing private key to bytes - ensure secure handling!")
        logger.debug(f"Serializing {type(private_key).__name__} private key to bytes")

        if isinstance(
            private_key, (x25519.X25519PrivateKey, ed25519.Ed25519PrivateKey)
        ):
            try:
                key_bytes = private_key.private_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PrivateFormat.Raw,
                    encryption_algorithm=serialization.NoEncryption(),
                )
                logger.debug(f"Private key serialized to {len(key_bytes)} bytes")
                logger.warning("Private key bytes are unencrypted - handle securely!")
                return key_bytes
            except Exception as e:
                logger.error(f"Private key serialization failed: {e}")
                raise ValueError(f"Failed to serialize private key: {e}")
        else:
            logger.error(f"Unsupported private key type: {type(private_key)}")
            raise TypeError(
                f"Unsupported private key type: {type(private_key)}. "
                "Supported types: X25519PrivateKey, Ed25519PrivateKey"
            )

    def bytes_to_x25519_private_key(self, key_bytes: bytes) -> X25519PrivateKey:
        """
        Deserialize raw bytes to an X25519 private key.

        This method converts raw bytes back to an X25519 private key object
        for use in cryptographic operations like key exchange.

        Args:
            key_bytes: The raw byte representation of an X25519 private key.
                Must be exactly 32 bytes.

        Returns:
            X25519PrivateKey: The deserialized X25519 private key object.

        Raises:
            TypeError: If key_bytes is not bytes.
            ValueError: If the bytes cannot be deserialized as an X25519 private key.

        Security Warning:
            This method handles sensitive cryptographic material. Ensure
            the input bytes are from a trusted source and clear them from
            memory after use when possible.

        Example:
            >>> # Assuming key_bytes contains encrypted private key data
            >>> # that has been decrypted
            >>> restored_key = crypto.bytes_to_x25519_private_key(key_bytes)
        """
        if not isinstance(key_bytes, bytes):
            raise TypeError("key_bytes must be bytes")

        logger.warning(
            "Deserializing X25519 private key from bytes - sensitive operation!"
        )
        logger.debug(f"Deserializing {len(key_bytes)} bytes to X25519 private key")

        try:
            private_key = x25519.X25519PrivateKey.from_private_bytes(key_bytes)
            logger.debug("Successfully deserialized X25519 private key")
            return private_key
        except Exception as e:
            logger.error(f"X25519 private key deserialization failed: {e}")
            raise ValueError(f"Failed to deserialize X25519 private key: {e}")

    def bytes_to_ed25519_private_key(self, key_bytes: bytes) -> Ed25519PrivateKey:
        """
        Deserialize raw bytes to an Ed25519 private key.

        This method converts raw bytes back to an Ed25519 private key object
        for use in cryptographic operations like digital signing.

        Args:
            key_bytes: The raw byte representation of an Ed25519 private key.
                Must be exactly 32 bytes.

        Returns:
            Ed25519PrivateKey: The deserialized Ed25519 private key object.

        Raises:
            TypeError: If key_bytes is not bytes.
            ValueError: If the bytes cannot be deserialized as an Ed25519 private key.

        Security Warning:
            This method handles sensitive cryptographic material. Ensure
            the input bytes are from a trusted source and clear them from
            memory after use when possible.

        Example:
            >>> # Assuming key_bytes contains encrypted private key data
            >>> # that has been decrypted
            >>> restored_key = crypto.bytes_to_ed25519_private_key(key_bytes)
        """
        if not isinstance(key_bytes, bytes):
            raise TypeError("key_bytes must be bytes")

        logger.warning(
            "Deserializing Ed25519 private key from bytes - sensitive operation!"
        )
        logger.debug(f"Deserializing {len(key_bytes)} bytes to Ed25519 private key")

        try:
            private_key = ed25519.Ed25519PrivateKey.from_private_bytes(key_bytes)
            logger.debug("Successfully deserialized Ed25519 private key")
            return private_key
        except Exception as e:
            logger.error(f"Ed25519 private key deserialization failed: {e}")
            raise ValueError(f"Failed to deserialize Ed25519 private key: {e}")

    def generate_random_bytes(self, length: int) -> bytes:
        """
        Generate cryptographically secure random bytes.

        This method encapsulates os.urandom() to provide a secure source
        of randomness for cryptographic operations. The generated bytes
        are suitable for use as keys, nonces, salts, and other cryptographic
        values that require unpredictability.

        Args:
            length: The number of random bytes to generate. Must be >= 0.

        Returns:
            bytes: The generated random bytes of the specified length.

        Raises:
            ValueError: If length is negative.
            TypeError: If length is not an integer.
            OSError: If the system's random number generator fails.

        Example:
            >>> # Generate a 32-byte key
            >>> key = crypto.generate_random_bytes(32)
            >>> # Generate a 12-byte nonce for AES-GCM
            >>> nonce = crypto.generate_random_bytes(12)
            >>> # Generate a salt for key derivation
            >>> salt = crypto.generate_random_bytes(16)
        """
        if not isinstance(length, int):
            raise TypeError("length must be an integer")
        if length < 0:
            raise ValueError("length must be non-negative")

        logger.debug(f"Generating {length} random bytes")

        try:
            random_bytes = os.urandom(length)
            logger.debug(f"Successfully generated {len(random_bytes)} random bytes")
            return random_bytes
        except Exception as e:
            logger.error(f"Random bytes generation failed: {e}")
            raise OSError(f"Failed to generate random bytes: {e}")

    def sha256(self, data: bytes) -> bytes:
        """
        Compute SHA-256 hash of the input data.

        SHA-256 is a cryptographic hash function that produces a 256-bit
        (32-byte) hash value. It's widely used for integrity verification,
        digital signatures, and other cryptographic applications.

        Args:
            data: The data to hash. Must be bytes.

        Returns:
            bytes: The SHA-256 hash digest (32 bytes).

        Raises:
            TypeError: If data is not bytes.

        Example:
            >>> message = b"Hello, World!"
            >>> hash_value = crypto.sha256(message)
            >>> print(hash_value.hex())
        """
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")

        logger.debug(f"Computing SHA-256 hash of {len(data)} bytes")

        hash_value = hashlib.sha256(data).digest()
        logger.debug(f"SHA-256 hash computed: {hash_value.hex()[:16]}...")
        return hash_value

    def sha512(self, data: bytes) -> bytes:
        """
        Compute SHA-512 hash of the input data.

        SHA-512 is a cryptographic hash function that produces a 512-bit
        (64-byte) hash value. It provides higher security than SHA-256
        and is recommended for applications requiring maximum security.

        Args:
            data: The data to hash. Must be bytes.

        Returns:
            bytes: The SHA-512 hash digest (64 bytes).

        Raises:
            TypeError: If data is not bytes.

        Example:
            >>> message = b"Hello, World!"
            >>> hash_value = crypto.sha512(message)
            >>> print(hash_value.hex())
        """
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")

        logger.debug(f"Computing SHA-512 hash of {len(data)} bytes")

        hash_value = hashlib.sha512(data).digest()
        logger.debug(f"SHA-512 hash computed: {hash_value.hex()[:16]}...")
        return hash_value

    def ed25519_to_x25519_pubkey(
        self, ed25519_public_key: Ed25519PublicKey
    ) -> X25519PublicKey:
        """
        Convert an Ed25519 public key to an X25519 public key using PyNaCl's libsodium functions.
        """

        # Perform type validation
        if not isinstance(ed25519_public_key, Ed25519PublicKey):
            raise TypeError("ed25519_public_key must be an Ed25519PublicKey")

        # 获取Ed25519公钥的原始字节
        ed25519_bytes = ed25519_public_key.public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )

        # Use libsodium's conversion function
        x25519_bytes = nacl._sodium.ffi.new("unsigned char[]", 32)

        ret = nacl._sodium.lib.crypto_sign_ed25519_pk_to_curve25519(
            x25519_bytes, ed25519_bytes
        )

        if ret != 0:
            raise RuntimeError("Ed25519 to X25519 conversion failed")

        # Convert to bytes
        x25519_raw_bytes = bytes(nacl._sodium.ffi.buffer(x25519_bytes, 32))

        return X25519PublicKey.from_public_bytes(x25519_raw_bytes)
