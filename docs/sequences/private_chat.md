```mermaid
sequenceDiagram
    participant SenderClient as Sender
    participant Server
    participant ReceiverClient as Receiver

    %% Send Private Chat Message (E2EE or Plaintext)
    SenderClient->>Server: SEND_PRIVATE_CHAT_MESSAGE_REQUEST (recipient_user_id, content: MessageContent, client_message_id?)
    Server-->>SenderClient: PRIVATE_CHAT_MESSAGE_SENT_ACK (status_message, server_message_id, client_message_id?, message_timestamp)
    Server->>ReceiverClient: RECEIVE_PRIVATE_CHAT_MESSAGE_NOTIFICATION (server_message_id, sender_user_id, sender_username, content: MessageContent, message_timestamp)

    %% Recall Private Chat Message
    SenderClient->>Server: RECALL_PRIVATE_CHAT_MESSAGE_REQUEST (recipient_user_id, server_message_id_to_recall, client_recall_request_id?)
    Server-->>SenderClient: PRIVATE_CHAT_MESSAGE_RECALLED_ACK (status_code, status_message, recalled_server_message_id, client_recall_request_id?)
    Server->>ReceiverClient: RECEIVE_PRIVATE_CHAT_MESSAGE_RECALL_NOTIFICATION (server_message_id_recalled, recalled_by_user_id, chat_partner_user_id, recall_timestamp)

```
