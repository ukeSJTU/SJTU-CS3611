# TODO: remove line below upon completion of the module
# type: ignore

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from src.common.models import UserId

from .base import (
    CryptoProvider,
    Ed25519PublicKey,
    X25519PublicKey,
)
from .storage import KeyManager

# --- Data Structures for Signal Protocol ---


# TODO: we should use Pydantic models instead of dataclasses
@dataclass
class RatchetHeader:
    """Simple data structure for ratchet headers."""

    dh_ratchet_public_key: bytes
    message_number_in_chain: int
    previous_chain_length: int


# TODO: we should use Pydantic models instead of dataclasses
@dataclass
class PreKeyBundle:
    """Simple data structure for pre-key bundles."""

    user_id: UserId
    identity_key_public: Ed25519PublicKey
    signed_pre_key_public: X25519PublicKey
    signed_pre_key_id: int
    signed_pre_key_signature: bytes
    one_time_pre_key_public: Optional[X25519PublicKey] = None
    one_time_pre_key_id: Optional[int] = None


class DoubleRatchetSession:
    """Handles ongoing encrypted communication between two users."""

    def __init__(self, session_id: str, crypto: CryptoProvider):
        self.session_id = session_id
        self.crypto = crypto
        # ... ratchet state variables ...

    def encrypt_message(self, plaintext: str) -> Tuple[RatchetHeader, bytes]:
        """Encrypt a message using double ratchet."""
        pass

    def decrypt_message(self, header: RatchetHeader, ciphertext: bytes) -> str:
        """Decrypt a message using double ratchet."""
        pass


class SignalProtocolManager:
    """
    Main Signal protocol interface. Handles everything:
    - Key management
    - Session establishment (X3DH)
    - Message encryption/decryption
    - Session persistence
    """

    def __init__(
        self, user_id: UserId, key_manager: KeyManager, crypto: CryptoProvider
    ):
        self.user_id = user_id
        self.key_manager = key_manager
        self.crypto = crypto
        self.active_sessions: Dict[UserId, DoubleRatchetSession] = {}

        # Load or generate our keys
        self._ensure_our_keys()

    # === Key Management (was SignalKeyStore) ===
    def _ensure_our_keys(self) -> None:
        """Load existing keys or generate new ones."""
        pass

    def get_our_prekey_bundle(self) -> Dict[str, Any]:
        """Get our public key bundle for server upload."""
        pass

    # === Session Establishment (was X3DHProtocol) ===
    def _establish_session_as_initiator(
        self, recipient_bundle: PreKeyBundle
    ) -> DoubleRatchetSession:
        """Perform X3DH as initiator and create session."""
        pass

    def _establish_session_as_recipient(
        self,
        sender_identity_key: Ed25519PublicKey,
        sender_ephemeral_key: X25519PublicKey,
        our_spk_id: int,
        our_opk_id: Optional[int],
    ) -> DoubleRatchetSession:
        """Perform X3DH as recipient and create session."""
        pass

    # === Main API ===
    def encrypt_message(
        self,
        recipient_user_id: UserId,
        plaintext: str,
        recipient_bundle: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Encrypt a message. Creates session if needed.
        Returns MessageContent-like dict ready for protocol layer.
        """
        session = self.active_sessions.get(recipient_user_id)

        if session is None:
            if recipient_bundle is None:
                raise ValueError(
                    f"No session with {recipient_user_id} and no bundle provided"
                )

            # Parse bundle and establish session
            bundle = self._parse_bundle(recipient_bundle)
            session = self._establish_session_as_initiator(bundle)
            self.active_sessions[recipient_user_id] = session

            # Return prekey message
            return self._create_prekey_message(session, plaintext, bundle)
        else:
            # Return ratchet message
            return self._create_ratchet_message(session, plaintext)

    def decrypt_message(
        self, sender_user_id: UserId, message_content: Dict[str, Any]
    ) -> str:
        """Decrypt a received message. Creates session if needed."""
        msg_type = message_content["type"]

        if msg_type == "prekey":
            return self._decrypt_prekey_message(sender_user_id, message_content)
        elif msg_type == "ratchet":
            return self._decrypt_ratchet_message(sender_user_id, message_content)
        else:
            raise ValueError(f"Unknown message type: {msg_type}")
