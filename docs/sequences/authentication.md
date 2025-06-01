```mermaid
sequenceDiagram
    participant Client
    participant Server

    %% User Registration
    Client->>Server: REGISTER_REQUEST (username, password, identity_public_key?)
    Server-->>Client: REGISTER_RESPONSE (success, message, user_id?, ephemeral_public_key?)

    %% User Login
    Client->>Server: LOGIN_REQUEST (username, password, ephemeral_public_key?)
    Server-->>Client: LOGIN_RESPONSE (success, message, user_id?, username?, low_opk_count_warning?, token)

    %% User Logout
    Client->>Server: LOGOUT_REQUEST (token)
    Server-->>Client: LOGOUT_RESPONSE (success, message)
```
