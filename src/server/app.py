import asyncio
import ssl
import time
from typing import Callable, Dict, List, Optional

from pydantic import BaseModel

from src.common.config import ServerConfig
from src.common.env import (
    DEFAULT_HEARTBEAT_CHECK_INTERVAL,
    DEFAULT_HEARTBEAT_TIMEOUT,
    DEFAULT_MAX_MESSAGE_SIZE,
)
from src.common.errors import ErrorCode
from src.common.exceptions import NetworkError, ProtocolError
from src.common.logger import logger
from src.common.models import UserId
from src.common.network import (
    async_recv_all,
    pack_message_envelope,
    parse_json_payload_to_envelope,
    read_header_async,
)
from src.server.communication import ClientCommunicator, IClientCommunicator
from src.server.database import get_storage_service
from src.server.database.storage import IStorage
from src.server.handlers import MESSAGE_HANDLER_MAP, HandlerContext
from src.server.session import ClientSessionInfo, SessionManager
from src.utils.protocol import MessageType
from src.utils.protocol.messages import BaseMessageEnvelope
from src.utils.protocol.payloads import ErrorResponsePayload


class ChatServerApplication:
    """
    Main server application class that handles connections,
    routes messages, and manages server state.
    """

    def __init__(self, config: ServerConfig):
        """
        Initialize the Chat Server Application.

        Args:
            config: Server configuration object
        """
        self._config = config
        self._storage: IStorage = self._initialize_storage(config)
        self._session_manager: SessionManager = SessionManager()

        # Load message handlers from handlers.py
        self._handler_map: Dict[MessageType, Callable] = MESSAGE_HANDLER_MAP

        # Server state
        self._server: Optional[asyncio.AbstractServer] = None
        self._heartbeat_task: Optional[asyncio.Task] = None

        pass

    def _initialize_storage(self, config: ServerConfig) -> IStorage:
        """Initialize the appropriate storage backend based on configuration."""

        # Check if Redis is configured
        redis_url = getattr(config.storage, "redis_url", None)
        if redis_url:
            logger.info(
                f"Attempting to initialize Redis-cached storage with URL: {redis_url}"
            )
            try:
                # Use the factory function from the database module
                storage = get_storage_service(config.storage.sqlite_db_path, redis_url)
                return storage
            except Exception as e:
                logger.warning(
                    f"Failed to set up Redis connection: {str(e)}. Falling back to direct database access."
                )
        else:
            logger.info("Redis URL not set, using direct database access.")

        # Return default implementation
        return get_storage_service(config.storage.sqlite_db_path)

    async def _create_communicator_for_session(
        self, session: ClientSessionInfo
    ) -> IClientCommunicator:
        """
        Creates a communicator instance for a specific client session.

        Args:
            session: The client session to create a communicator for

        Returns:
            An IClientCommunicator instance tied to this session
        """

        # These functions will be injected into the communicator
        async def send_to_current_client(
            message_type: MessageType, payload: BaseModel
        ) -> None:
            await self._send_to_client(session, message_type, payload)

        async def send_to_listed_users(
            recipient_user_ids: List[UserId],
            message_type: MessageType,
            payload: BaseModel,
        ) -> None:
            for user_id in recipient_user_ids:
                recipient_session = self._session_manager.get_session_by_user_id(
                    user_id
                )
                if recipient_session:
                    await self._send_to_client(recipient_session, message_type, payload)

        async def propagate_user_status(  # type: ignore
            message_type: MessageType, status_payload: BaseModel
        ) -> None:
            # This would typically broadcast to all authenticated users
            # For now, we'll send to all authenticated sessions
            for target_session in self._session_manager.get_all_sessions():
                if target_session.user_id:  # Only send to authenticated users
                    await self._send_to_client(
                        target_session, message_type, status_payload
                    )

        # Create and return a communicator with the injected functions
        return ClientCommunicator(
            send_to_current_client_func=send_to_current_client,
            send_to_listed_users_func=send_to_listed_users,
            # propagate_user_status_func=propagate_user_status,
        )

    async def _send_to_client(
        self, session: ClientSessionInfo, msg_type: MessageType, payload: BaseModel
    ) -> bool:
        """
        Helper to construct and send a message envelope to a client.

        Args:
            session: The client session to send to
            msg_type: Type of message to send
            payload: Message payload object

        Returns:
            True if message was sent successfully, False otherwise
        """
        try:
            # Construct the full envelope before packing
            message_envelope = BaseMessageEnvelope(
                type=msg_type, payload=payload.model_dump()
            )

            packed_data = pack_message_envelope(message_envelope)

            if session and session.writer and not session.writer.is_closing():
                session.writer.write(bytes(packed_data))
                await session.writer.drain()
                logger.debug(f"Sent {msg_type.value} to {session.peername}")
                return True
            else:
                logger.warning(
                    f"Cannot send {msg_type.value}: writer for {session.peername if session else 'unknown'} is closed or invalid."
                )
                return False
        except Exception as e:
            logger.error(
                f"Error sending message {msg_type.value} to {session.peername if session else 'unknown'}: {e}"
            )
            return False

    async def _handle_client_message(
        self, session: ClientSessionInfo, received_envelope: BaseMessageEnvelope
    ) -> None:
        """
        Process a received message envelope by routing it to the appropriate handler.

        Args:
            session: The client session that sent the message
            received_envelope: The parsed message envelope
        """
        # Log received message details
        logger.info(
            f"Received from {session.peername} ({session.username or 'anonymous'}):"
        )
        logger.info(f"  Type: {received_envelope.type}")
        logger.info(f"  Message ID: {received_envelope.message_id}")

        if received_envelope.correlation_id:
            logger.info(f"  Correlation ID: {received_envelope.correlation_id}")

        if received_envelope.token:
            logger.info(
                f"  Token: {'*' * len(received_envelope.token) if received_envelope.token else 'None'}"
            )  # Mask token

        logger.info(f"  Payload: {received_envelope.payload}")

        # Look up the handler for this message type
        handler = self._handler_map.get(received_envelope.type)

        logger.info(f"Handler for {received_envelope.type.value}: {handler}")

        if handler:
            try:
                # Create communicator for this session
                communicator = await self._create_communicator_for_session(session)

                logger.info(f"Communicator created for {session}: {communicator}")

                # Create handler context with all dependencies
                context = HandlerContext(
                    storage=self._storage,
                    session_manager=self._session_manager,
                    current_session=session,
                    communicator=communicator,
                )

                logger.info(f"Context created for {session}: {context}")

                # Call the handler with the payload and context
                # Note: The payload passed to handlers should be a validated Pydantic model
                # This conversion will be implemented in a more robust way
                payload = received_envelope.payload

                logger.info(f"Payload: {payload}")

                logger.info(f"Calling handler for {received_envelope.type.value}")
                await handler(payload, context)
                logger.info(f"Handler for {received_envelope.type.value} completed")

            except Exception as e:
                logger.error(
                    f"Error processing message type {received_envelope.type.value} from {session.peername}: {e}",
                    exc_info=True,
                )
                # Send error response to client
                error_payload = ErrorResponsePayload(
                    error_code=ErrorCode.UNEXPECTED_PARSING_ERROR,
                    error_message=f"Server error processing request: {str(e)}",
                )
                await self._send_to_client(
                    session, MessageType.ERROR_RESPONSE, error_payload
                )
        else:
            logger.warning(
                f"No handler for message type {received_envelope.type.value} from {session.peername}"
            )
            # Send error response to client
            error_payload = ErrorResponsePayload(
                error_code=ErrorCode.UNSUPPORTED_MESSAGE_TYPE,
                error_message=f"Unknown message type: {received_envelope.type.value}",
            )
            await self._send_to_client(
                session, MessageType.ERROR_RESPONSE, error_payload
            )

    async def _handle_new_connection(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """
        Handle a new client connection by processing messages until the connection closes.

        Args:
            reader: StreamReader for this connection
            writer: StreamWriter for this connection
        """
        session = self._session_manager.add_session(writer)
        logger.info(f"New connection from {session.peername}")

        try:
            while True:
                # Read message header
                json_payload_length = await read_header_async(reader)

                if json_payload_length is None:
                    if writer.is_closing():
                        logger.info(
                            f"Connection with {session.peername} closed by server (writer closing)."
                        )
                    else:
                        logger.info(
                            f"Connection with {session.peername} closed by client (EOF on header read)."
                        )
                    break  # Client disconnected

                # Check message size limit
                max_payload_size = DEFAULT_MAX_MESSAGE_SIZE
                if json_payload_length > max_payload_size:
                    logger.error(
                        f"Payload too large from {session.peername}: {json_payload_length} bytes. Closing connection."
                    )
                    # Send error response if possible
                    error_payload = ErrorResponsePayload(
                        error_code=ErrorCode.MESSAGE_TOO_LARGE,
                        error_message=f"Message too large: {json_payload_length} bytes (max: {max_payload_size} bytes)",
                    )
                    await self._send_to_client(
                        session, MessageType.ERROR_RESPONSE, error_payload
                    )
                    break

                # Read message payload
                json_payload_bytes = await async_recv_all(reader, json_payload_length)

                if json_payload_bytes is None:
                    logger.info(
                        f"Connection with {session.peername} closed by client (EOF on payload read)."
                    )
                    break  # Client disconnected

                try:
                    # Parse and validate the received message
                    parsed_envelope = parse_json_payload_to_envelope(json_payload_bytes)

                    # Update heartbeat timestamp
                    self._session_manager.update_heartbeat(writer)

                    # Process the message
                    await self._handle_client_message(session, parsed_envelope)

                except ProtocolError as e:
                    logger.error(
                        f"Protocol error from {session.peername}: {e}. Closing connection."
                    )
                    # Send error response to client
                    error_payload = ErrorResponsePayload(
                        error_code=ErrorCode.UNEXPECTED_PARSING_ERROR,
                        error_message=f"Protocol error: {str(e)}",
                    )
                    await self._send_to_client(
                        session, MessageType.ERROR_RESPONSE, error_payload
                    )
                    break  # Close connection on protocol error

                except Exception as e:
                    logger.error(
                        f"Unexpected error processing message from {session.peername}: {e}",
                        exc_info=True,
                    )
                    # Send error response to client
                    error_payload = ErrorResponsePayload(
                        error_code=ErrorCode.UNKNOWN_ERROR,
                        error_message="Server error processing message",
                    )
                    await self._send_to_client(
                        session, MessageType.ERROR_RESPONSE, error_payload
                    )

        except NetworkError as e:
            logger.warning(
                f"Network error with {session.peername}: {e}. Connection likely closed."
            )
        except ConnectionResetError:
            logger.warning(f"Connection reset by {session.peername}.")
        except Exception as e:
            logger.error(
                f"Unhandled exception in connection handler for {session.peername}: {e}",
                exc_info=True,
            )
        finally:
            # Clean up when connection ends
            await self._handle_client_disconnect(session)

    async def _handle_client_disconnect(self, session: ClientSessionInfo) -> None:
        """
        Clean up resources and notify other users when a client disconnects.

        Args:
            session: The client session that disconnected
        """
        logger.info(f"Cleaning up connection for {session.peername}")

        # Remove session from session manager first to prevent new operations
        self._session_manager.remove_session(session.writer)

        # Notify other users if this user was logged in
        if session.user_id and session.username:
            try:
                # Create a communicator to notify other users
                _communicator = await self._create_communicator_for_session(session)

                # Broadcast offline status to other users
                # TODO: Implement this
                # await communicator.broadcast_user_status_update(
                #     updated_user_id=session.user_id,
                #     updated_username=session.username,
                #     is_online=False,
                # )

                logger.info(
                    f"User {session.username} ({session.user_id}) from {session.peername} is now considered offline."
                )
            except Exception as e:
                logger.error(f"Failed to process user offline notification: {e}")

        # Close the connection if not already closed
        try:
            if not session.writer.is_closing():
                session.writer.close()

            # Try to drain even if closing, as there might be pending data
            try:
                await asyncio.wait_for(session.writer.drain(), timeout=2.0)
            except asyncio.TimeoutError:
                logger.warning(f"Timeout while draining writer for {session.peername}")
            except ConnectionError as e:
                logger.debug(f"Connection already closed while draining: {e}")

            # Wait for the writer to close with a timeout
            try:
                await asyncio.wait_for(session.writer.wait_closed(), timeout=2.0)
            except asyncio.TimeoutError:
                logger.warning(
                    f"Timeout while waiting for connection to close for {session.peername}"
                )
            except ConnectionError as e:
                logger.debug(f"Connection error while waiting for close: {e}")

        except Exception as e:
            logger.warning(f"Unexpected error during connection cleanup: {str(e)}")

        # Clean up any additional resources related to this session
        # self._clean_up_session_resources(session)

        logger.info(f"Connection with {session.peername} finally closed.")

    async def _check_heartbeats_periodically(self) -> None:
        """
        Periodically check for timed out client connections and disconnect them.
        """
        # Use the configured values or defaults
        heartbeat_timeout = getattr(
            self._config.heartbeat, "timeout_seconds", DEFAULT_HEARTBEAT_TIMEOUT
        )
        check_interval = getattr(
            self._config.heartbeat,
            "check_interval_seconds",
            DEFAULT_HEARTBEAT_CHECK_INTERVAL,
        )

        while True:
            try:
                await asyncio.sleep(check_interval)
                now = time.time()

                # Gather list of timed out sessions
                timed_out_sessions = []
                for session in self._session_manager.get_all_sessions():
                    if now - session.last_heartbeat_time > heartbeat_timeout:
                        logger.warning(
                            f"Session {session.peername} (User: {session.username or 'N/A'}) timed out due to no heartbeat."
                        )
                        timed_out_sessions.append(session)

                # Close timed out connections
                for session in timed_out_sessions:
                    if not session.writer.is_closing():
                        # Just close the writer - the main connection handler will detect
                        # the closed connection and perform cleanup
                        session.writer.close()
                        logger.info(
                            f"Closed timed-out connection for {session.peername}"
                        )

            except asyncio.CancelledError:
                logger.info("Heartbeat check task cancelled.")
                break

            except Exception as e:
                logger.error(f"Error in heartbeat check task: {e}", exc_info=True)
                # Continue running despite errors

    async def start(self) -> None:
        """
        Start the server and begin accepting client connections.
        """
        host = self._config.server_host
        port = self._config.server_port
        tls_config = self._config.tls

        ssl_context: Optional[ssl.SSLContext] = None

        if tls_config.enabled:
            if not tls_config.cert_file or not tls_config.key_file:
                logger.error(
                    "TLS is enabled, but cert_file or key_file is not configured."
                )
                # Potentially raise an error or exit
                return

            logger.info(
                f"TLS enabled. Loading cert from: {tls_config.cert_file}, key from: {tls_config.key_file}"
            )
            try:
                ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ssl_context.load_cert_chain(tls_config.cert_file, tls_config.key_file)
                # You can set other SSLContext options here if needed (e.g., ciphers)
            except ssl.SSLError as e:
                logger.error(f"Failed to create SSL context or load certificates: {e}")
                # Potentially raise an error or exit
                return
            except FileNotFoundError as e:
                logger.error(
                    f"TLS cert_file or key_file not found. Please check paths in config. {e}"
                )
                return

        # Initialize the storage system
        await self._storage.initialize()
        logger.info("Storage system initialized.")

        # Start the server
        self._server = await asyncio.start_server(
            self._handle_new_connection, host, port, ssl=ssl_context
        )

        addr = (
            self._server.sockets[0].getsockname()
            if self._server.sockets
            else (host, port)
        )
        logger.info(f"Server started, listening on {addr[0]}:{addr[1]}")

        # Start heartbeat check task if configured
        if getattr(self._config.heartbeat, "timeout_seconds", 0) > 0:
            self._heartbeat_task = asyncio.create_task(
                self._check_heartbeats_periodically()
            )
            logger.info("Heartbeat check task started.")

        # Wait for server to terminate
        async with self._server:
            await self._server.serve_forever()

    async def stop(self) -> None:
        """
        Gracefully stop the server and all related tasks.
        """
        logger.info("Server shutdown initiated.")

        # Close the server
        if self._server and self._server.is_serving():
            self._server.close()
            await self._server.wait_closed()
            logger.info("Server stopped accepting new connections.")

        # Cancel the heartbeat task
        if self._heartbeat_task and not self._heartbeat_task.done():
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                logger.info("Heartbeat task cancelled.")

        # Close the storage connection
        await self._storage.close()
        logger.info("Storage connections closed.")

        logger.info("Server shutdown complete.")

    async def run_application(self) -> None:
        """
        Run the server application until interrupted.
        """
        logger.info("Chat Server Application starting...")
        try:
            await self.start()
        except asyncio.CancelledError:
            logger.info(
                "Application run was cancelled - this is expected during shutdown"
            )
        except Exception as e:
            logger.critical(f"Server failed to start or run: {e}", exc_info=True)
        finally:
            await self.stop()
            logger.info("Chat Server Application stopped.")
