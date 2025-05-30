"""
Session Management Module.

This module provides session management functionality for client connections.
It includes classes for tracking client session information and managing the
lifecycle of active client sessions.

Classes:
    ClientSessionInfo: Data class storing information about a client session.
    SessionManager: Manages active client sessions and their authentication state.
"""

import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from src.common.logger import logger
from src.common.models import UserStatus


@dataclass
class ClientSessionInfo:
    """
    Client session information container.

    Stores connection details, authentication state, and user information
    for a connected client.

    Attributes:
        writer: The asyncio StreamWriter for sending data to the client.
        peername: A tuple containing the client's IP address and port.
        user_id: The unique identifier of the authenticated user (UUID string).
        username: The display name of the authenticated user.
        last_heartbeat_time: Timestamp of the last received client heartbeat.
        is_authenticated: Flag indicating whether the client has authenticated.
    """

    writer: asyncio.StreamWriter
    peername: Tuple[str, int]  # (host, port)
    user_id: Optional[str] = None  # UUID as string, populated after login
    username: Optional[str] = None  # Populated after login
    last_heartbeat_time: float = field(default_factory=time.time)
    last_seen: Optional[datetime] = None  # Last time user was active
    is_authenticated: bool = False  # Flag to track authentication state
    status: Optional[UserStatus] = UserStatus.UNKNOWN


class SessionManager:
    """
    Manages active client sessions.

    Keeps track of all connected clients and their authentication state,
    allowing for session lookup by connection or by user ID.

    This class is used by server/app.py to manage session lifecycle
    and is passed to request handlers as part of their context.
    """

    def __init__(self) -> None:
        """
        Initialize a new session manager.

        Creates empty dictionaries for tracking sessions by connection
        and by user ID.
        """
        self._sessions_by_writer: Dict[asyncio.StreamWriter, ClientSessionInfo] = {}
        self._sessions_by_user_id: Dict[
            str, ClientSessionInfo
        ] = {}  # For quick lookup of logged-in users
        logger.info("SessionManager initialized.")

    def add_session(self, writer: asyncio.StreamWriter) -> ClientSessionInfo:
        """
        Add a new client session.

        Creates and registers a new session for a client that has connected
        to the server but not yet authenticated.

        Args:
            writer: The asyncio StreamWriter associated with the client connection.

        Returns:
            ClientSessionInfo: The newly created session information.
        """
        peername = writer.get_extra_info("peername", ("unknown_host", 0))
        session = ClientSessionInfo(writer=writer, peername=peername)
        self._sessions_by_writer[writer] = session
        logger.info(
            f"Client session added for {peername}. Total sessions: {len(self._sessions_by_writer)}"
        )
        return session

    def remove_session(
        self, writer: asyncio.StreamWriter
    ) -> Optional[ClientSessionInfo]:
        """
        Remove a client session.

        Removes a session when a client disconnects or needs to be
        forcibly disconnected.

        Args:
            writer: The asyncio StreamWriter to identify the session to remove.

        Returns:
            Optional[ClientSessionInfo]: The removed session information, or None if
                the session was not found.
        """
        session = self._sessions_by_writer.pop(writer, None)
        if session:
            logger.info(f"Client session removed for {session.peername}.")
            if session.user_id and session.user_id in self._sessions_by_user_id:
                # Ensure it's the same session being removed if multiple devices are allowed later
                if self._sessions_by_user_id[session.user_id].writer == writer:
                    del self._sessions_by_user_id[session.user_id]
                    logger.info(
                        f"Logged-in user session removed for user_id: {session.user_id}"
                    )
        else:
            logger.warning("Attempted to remove a non-existent session by writer.")
        logger.info(f"Total sessions remaining: {len(self._sessions_by_writer)}")
        return session

    def get_session_by_writer(
        self, writer: asyncio.StreamWriter
    ) -> Optional[ClientSessionInfo]:
        """
        Look up a session by its StreamWriter.

        Retrieves the session information for a client based on its connection.

        Args:
            writer: The asyncio StreamWriter identifying the client connection.

        Returns:
            Optional[ClientSessionInfo]: The session information, or None if
                no session exists for the given writer.
        """
        return self._sessions_by_writer.get(writer)

    def authenticate_session(
        self, writer: asyncio.StreamWriter, user_id: str, username: str
    ) -> bool:
        """
        Mark a session as authenticated.

        Updates a session with user information after successful authentication
        and makes it available for lookup by user ID.

        Args:
            writer: The asyncio StreamWriter identifying the client connection.
            user_id: The unique identifier for the authenticated user.
            username: The display name for the authenticated user.

        Returns:
            bool: True if the session was found and authenticated, False otherwise.
        """
        session = self.get_session_by_writer(writer)
        if session:
            session.user_id = user_id
            session.username = username
            session.is_authenticated = True
            self._sessions_by_user_id[user_id] = session  # Map user_id to this session
            session.status = UserStatus.ONLINE
            session.last_seen = datetime.now()
            logger.info(
                f"Session for {session.peername} authenticated as user '{username}' (ID: {user_id})."
            )
            return True
        logger.warning("Failed to authenticate session: Writer not found.")
        return False

    def deauthenticate_session(self, writer: asyncio.StreamWriter) -> bool:
        """
        Mark a session as deauthenticated.

        Clears user-specific information from a session and removes it
        from the user ID-based lookup.

        Args:
            writer: The asyncio StreamWriter identifying the client connection.

        Returns:
            bool: True if the session was found and deauthenticated, False otherwise.
        """
        session = self.get_session_by_writer(writer)
        if session and session.is_authenticated and session.user_id:
            user_id = session.user_id
            session.user_id = None
            session.username = None
            session.is_authenticated = False
            session.status = UserStatus.OFFLINE
            session.last_seen = datetime.now()
            logger.info(
                f"Session for {session.peername} deauthenticated as user '{session.username}' (ID: {user_id})."
            )
            # Remove from user_id lookup only if this specific session was mapped
            if (
                user_id in self._sessions_by_user_id
                and self._sessions_by_user_id[user_id].writer == writer
            ):
                del self._sessions_by_user_id[user_id]
                logger.info(
                    f"Session for {session.peername} (User ID: {user_id}) deauthenticated and removed from user ID lookup."
                )
            else:
                logger.info(
                    f"Session for {session.peername} (User ID: {user_id}) deauthenticated. User ID was not in lookup or mapped to a different session."
                )
            return True
        elif session:
            logger.warning(
                f"Attempted to deauthenticate a session that was not authenticated or had no user_id: {session.peername}"
            )
            return False
        else:
            logger.warning("Failed to deauthenticate session: Writer not found.")
            return False

    def get_session_by_user_id(self, user_id: str) -> Optional[ClientSessionInfo]:
        """
        Look up a session by user ID.

        Retrieves the session information for an authenticated user.

        Args:
            user_id: The unique identifier of the user to look up.

        Returns:
            Optional[ClientSessionInfo]: The session information, or None if
                no authenticated session exists for the given user ID.
        """
        return self._sessions_by_user_id.get(user_id)

    def get_all_sessions(self) -> List[ClientSessionInfo]:
        """
        Get all active sessions.

        Returns a list of all client sessions, both authenticated and unauthenticated.

        Returns:
            List[ClientSessionInfo]: A list of all active session information objects.
        """
        return list(self._sessions_by_writer.values())

    def update_heartbeat(self, writer: asyncio.StreamWriter) -> None:
        """
        Update the heartbeat timestamp for a session.

        Records the current time as the last heartbeat time for the specified session,
        which can be used to detect inactive clients.

        Args:
            writer: The asyncio StreamWriter identifying the client connection.
        """
        session = self.get_session_by_writer(writer)
        if session:
            session.last_heartbeat_time = time.time()
            logger.trace(f"Heartbeat updated for session {session.peername}")
