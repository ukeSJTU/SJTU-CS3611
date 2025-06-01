```mermaid
sequenceDiagram
    participant Client
    participant Server
    participant GroupMember
    participant SenderClient as Sender
    participant ReceiverClient as Receiver

    %% Create Group
    Client->>Server: CREATE_GROUP_REQUEST (group_name, group_description?)
    Server-->>Client: CREATE_GROUP_RESPONSE (success, message, group_id?, group_name?, group_description?)

    %% Update Group Information
    Client->>Server: UPDATE_GROUP_INFO_REQUEST (group_id, group_name?, group_description?)
    Server-->>Client: UPDATE_GROUP_INFO_RESPONSE (success, message, group_id?, group_name?, group_description?)
    Server->>GroupMember: GROUP_INFO_UPDATED_NOTIFICATION (group_id, updated_by_user_id, updated_by_username, new_group_name?, new_group_description?)

    %% Join Group
    Client->>Server: JOIN_GROUP_REQUEST (group_id)
    Server-->>Client: JOIN_GROUP_RESPONSE (success, message, group_id?, group_name?)
    Server->>GroupMember: USER_JOINED_GROUP_NOTIFICATION (group_id, joined_user_id, joined_username)

    %% Leave Group
    Client->>Server: LEAVE_GROUP_REQUEST (group_id)
    Server-->>Client: LEAVE_GROUP_RESPONSE (success, message, group_id?)
    Server->>GroupMember: USER_LEFT_GROUP_NOTIFICATION (group_id, left_user_id, left_username)

    %% Get User's Group List
    Client->>Server: GET_MY_GROUPS_REQUEST
    Server-->>Client: GET_MY_GROUPS_RESPONSE (success, groups[])

    %% Send Group Chat Message
    SenderClient->>Server: SEND_GROUP_CHAT_MESSAGE_REQUEST (group_id, content, client_message_id)
    Server-->>SenderClient: SEND_GROUP_CHAT_MESSAGE_ACK (status_message, server_message_id, client_message_id, message_server_timestamp)
    Server->>ReceiverClient: RECEIVE_GROUP_CHAT_MESSAGE_NOTIFICATION (group_id, server_message_id, sender_user_id, sender_username, content, message_timestamp)

    %% Recall Group Chat Message
    SenderClient->>Server: RECALL_GROUP_CHAT_MESSAGE_REQUEST (group_id, server_message_id_to_recall, client_recall_request_id?)
    Server-->>SenderClient: GROUP_CHAT_MESSAGE_RECALLED_ACK (status_code, status_message, recalled_server_message_id, client_recall_request_id?)
    Server->>ReceiverClient: GROUP_CHAT_MESSAGE_RECALL_NOTIFICATION (group_id, recalled_server_message_id, recalled_by_user_id, recall_timestamp)
```
