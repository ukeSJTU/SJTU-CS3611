```mermaid
sequenceDiagram
    participant Client
    participant Server
    participant OtherClient

    %% Heartbeat
    Client->>Server: HEARTBEAT_REQUEST (client_timestamp)
    Server-->>Client: HEARTBEAT_RESPONSE (server_timestamp)

    %% User Status Update Notification (e.g. on login/logout)
    Server->>OtherClient: USER_STATUS_UPDATE_NOTIFICATION (content: UserStatusInfo)

    %% Query User Status
    Client->>Server: QUERY_USER_STATUS_REQUEST (target_user_ids[]?)
    Server-->>Client: QUERY_USER_STATUS_RESPONSE (results: UserStatusInfo[])

```
