# Whisper Application Architecture

This document outlines the architecture of the Whisper application, split into client-side and server-side components.

## Client-Side Architecture

```mermaid
classDiagram
    class ClientCore {
        -ClientConfig _client_config
        -ApplicationState app_state
        -ConnectionManager connection_manager
        -SignalProtocolManager signal_manager
        -AuthService auth_service
        -PresenceService presence_service
        -PrivateChatService private_chat_service
        -GroupChatService group_chat_service
        +connect(host, port) bool
        +disconnect() void
        +is_connected() bool
        -_dispatch_message(message) void
    }

    class ApplicationState {
        -bool _authenticated
        -UserId _user_id
        -string _username
        -string _auth_token
        -Dict _private_chats
        -Dict _group_chats
        -Dict _messages_by_server_message_id
        -Dict _messages_by_client_message_id
        -List _notification_callbacks
        +is_authenticated() bool
        +set_authenticated(authenticated, user_id, username, token) void
        +get_auth_info() Dict
        +update_user_status(user_status) void
        +get_private_chat_id_for_peer(peer_user_id) PrivateChatID
        +add_private_message(message, is_sent) void
        +add_notification_listener(callback) void
    }

    class ConnectionManager {
        -ClientConfig _client_config
        -ApplicationState app_state
        -NetworkManager network_manager
        -bool _is_connected
        -threading.Thread _heartbeat_thread
        +set_client_core_dispatcher(dispatcher) void
        +connect(host, port) bool
        +disconnect() void
        +send_message(message) bool
        +is_connected() bool
        -_handle_received_payload_bytes(bytes) void
    }

    class NetworkManager {
        -string _server_host
        -int _server_port
        -TLSClientConfig _tls_config
        -socket.socket _socket
        -bool _is_connected
        -threading.Thread _sender_thread
        -threading.Thread _listener_thread
        -queue.Queue _send_queue
        +connect() bool
        +disconnect() void
        +queue_send_data(data) void
        +is_connected() bool
        -_sender_loop() void
        -_listener_loop() void
    }

    class BaseService {
        #ConnectionManager _connection_manager
        #ApplicationState _app_state
        +is_connected() bool
        +is_authenticated() bool
    }

    ClientCore o-- ApplicationState : has
    ClientCore o-- ConnectionManager : has
    ConnectionManager o-- NetworkManager : has
    ConnectionManager o-- ApplicationState : references
    BaseService <|-- AuthService
    BaseService <|-- PresenceService
    BaseService <|-- PrivateChatService
    BaseService <|-- GroupChatService
    ClientCore o-- BaseService : has service instances
```

## Server-Side Architecture

```mermaid
classDiagram
    class ChatServerApplication {
        -ServerConfig _config
        -IStorage _storage
        -SessionManager _session_manager
        -Dict _handler_map
        -asyncio.AbstractServer _server
        +_initialize_storage(config) IStorage
        +_create_communicator_for_session(session) IClientCommunicator
        +_send_to_client(session, msg_type, payload) bool
        +_handle_client_message(session, received_envelope) void
        +_handle_new_connection(reader, writer) void
        +_handle_client_disconnect(session) void
        +start() void
        +stop() void
        +run_application() void
    }

    class IStorage {
        <<interface>>
        +initialize() void
        +close() void
        +create_user(username, password, b64_identity_public_key) User
        +get_user_by_username(username) User
        +get_user_by_user_id(user_id) User
        +verify_user_credentials(username, password) User
        +create_user_session(user_id, token) UserSession
        +get_session_by_token(token) UserSession
        +create_private_chat_message(sender_user_id, recipient_user_id, content, message_id) PrivateChatMessage
        +get_private_chat_messages_between_users(user_id1, user_id2, limit, offset, before_timestamp) List~PrivateChatMessage~
        +create_group(group_name, creator_user_id, group_description) Group
        +get_group_members(group_id) List~GroupMember~
    }

    class DatabaseStorageService {
        -string db_path
        -aiosqlite.Connection _db
        +initialize() void
        +close() void
        +create_user(username, password, b64_identity_public_key) User
        +get_user_by_username(username) User
        +get_user_by_user_id(user_id) User
        +verify_user_credentials(username, password) User
        +create_user_session(user_id, token) UserSession
        +get_session_by_token(token) UserSession
        +create_private_chat_message(sender_user_id, recipient_user_id, content, message_id) PrivateChatMessage
        +get_private_chat_messages_between_users(user_id1, user_id2, limit, offset, before_timestamp) List~PrivateChatMessage~
        +create_group(group_name, creator_user_id, group_description) Group
        +get_group_members(group_id) List~GroupMember~
    }

    class SessionManager {
        -Dict _sessions_by_writer
        -Dict _sessions_by_user_id
        +add_session(writer) ClientSessionInfo
        +remove_session(writer) ClientSessionInfo
        +get_session_by_writer(writer) ClientSessionInfo
        +authenticate_session(writer, user_id, username) bool
        +deauthenticate_session(writer) bool
        +get_session_by_user_id(user_id) ClientSessionInfo
        +get_all_sessions() List~ClientSessionInfo~
        +update_heartbeat(writer) void
    }

    class ClientSessionInfo {
        +asyncio.StreamWriter writer
        +Tuple peername
        +string user_id
        +string username
        +float last_heartbeat_time
        +datetime last_seen
        +bool is_authenticated
        +UserStatus status
    }

    class IClientCommunicator {
        <<interface>>
        +send_response(message_type, payload) void
        +broadcast_to_specific_users(recipient_user_ids, message_type, payload) void
    }

    class ClientCommunicator {
        -Callable _send_to_current_client_func
        -Callable _send_to_listed_users_func
        +send_response(message_type, payload) void
        +broadcast_to_specific_users(recipient_user_ids, message_type, payload) void
    }

    IStorage <|.. DatabaseStorageService : implements
    IClientCommunicator <|.. ClientCommunicator : implements
    ChatServerApplication o-- IStorage : has
    ChatServerApplication o-- SessionManager : has
    ChatServerApplication ..> ClientCommunicator : creates
    SessionManager o-- ClientSessionInfo : manages
    ChatServerApplication ..> IClientCommunicator : creates and uses
```
