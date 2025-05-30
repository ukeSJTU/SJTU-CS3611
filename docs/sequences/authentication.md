```mermaid
sequenceDiagram
    participant C1 as Client Alice
    participant S as Server
    participant C2 as Other Online Clients

    %% Phase 0: Client Login
    C1->>S: LoginRequest
    S->>C2: UserStatusUpdateNotification
    S->>C1: LoginResponse
    C1->>S: QueryUserStatusRequest
    S->>C1: QueryUserStatusResponse
```
