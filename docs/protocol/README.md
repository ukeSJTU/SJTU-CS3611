# Chat System Communication Protocol

Version: 1.0

## Protocol Version History

TODO: 在完成协议的功能实现后，添加版本历史

## 1. 通用消息格式与约定 (General Message Format & Conventions)

所有客户端 (Client) 与服务器 (Server) 之间的通信都遵循统一的帧结构和 JSON 负载结构。

### 1.1. 网络帧结构 (Network Frame Structure)

每条消息在 TCP 流中都带有头部，指明消息总长度：

| 字段       | 字节数   | 类型           | 描述                                                     |
| ---------- | -------- | -------------- | -------------------------------------------------------- |
| 消息总长度 | 4        | Unsigned Int   | 包括头部在内的整条消息的字节长度 (网络字节序 Big Endian) |
| JSON 负载  | 剩余字节 | String (UTF-8) | 实际的 JSON 格式的业务数据                               |

### 1.2. JSON 负载通用结构 (General JSON Payload Structure)

网络帧结构中的"JSON 负载"部分采用以下通用结构：

```json
{
    "message_id": "unique_uuid_string_for_this_message_envelope",
    "type": "MESSAGE_TYPE_STRING_IDENTIFIER",
    "timestamp": "iso_8601_datetime_string_utc",
    "token": "session_token_string_or_null",
    "correlation_id": "echoed_request_message_id_or_null",
    "payload": {
        // --- 特定消息类型的具体负载内容 ---
    }
}
```

**通用 JSON 字段说明:**

| 参数名           | 类型             | Optional?      | 描述                                                                                               | 示例                                               |
| ---------------- | ---------------- | -------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| `message_id`     | string (UUID)    | 否             | 此消息信封的唯一标识符。                                                                           | `"a1b2c3d4-e5f6-7890-1234-567890abcdef"`           |
| `type`           | string           | 否             | 消息类型的字符串标识符 (与头部中的消息类型 ID 对应，便于人类阅读和调试)。                          | `"LOGIN_REQUEST"`                                  |
| `timestamp`      | string (ISO8601) | 否             | 消息创建时的 UTC 时间戳。                                                                          | `"2025-05-15T15:30:00Z"`                           |
| `token`          | string           | 是 (可为 null) | 用户会话令牌。对于需要认证的请求，此字段必须提供。对于未认证请求（如注册、登录），此字段为`null`。 | `"valid_session_token_here"` 或 `null`             |
| `correlation_id` | string (UUID)    | 是 (可为 null) | 对于响应类型的消息，此字段应包含其对应的请求消息的`message_id`。对于请求或通知，此字段为`null`。   | `"a1b2c3d4-e5f6-7890-1234-567890abcdef"` 或 `null` |
| `payload`        | object           | 否             | 包含此消息类型特定数据的对象。其结构在后续各消息类型中详细定义。                                   | `{...}`                                            |

---

## Protocol Components

本协议分为以下主要组件，每个组件的详细定义在相应的文件中：

### 2. 用户认证与管理 (Authentication & User Management)

详见: [docs/protocol/authentication.md](./authentication.md)

### 5. 在线状态与心跳 (Presence & Heartbeat)

详见: [docs/protocols/presence.md](./presence.md)

<!-- ### 3. 一对一聊天 (Private Chat with Signal E2EE)

详见: [docs/protocols/private_chat.md](./protocols/private_chat.md)

### 4. 群组聊天 (Group Chat with MLS E2EE)

详见: [docs/protocols/group_chat_mls.md](./protocols/group_chat_mls.md)



### 6. 消息历史记录 (Message History)

详见: [docs/protocols/message_history.md](./protocols/message_history.md) -->

### 7. 通用错误响应 (General Error Response)

#### `ERROR_RESPONSE` (Server -> Client)

-   **消息类型 ID**: `999`
-   **JSON `type` 字符串**: `"ERROR_RESPONSE"`

```json
{
    "message_id": "se1r0q9p-q6o5-5n23-9879-rqponmlkjihg",
    "type": "ERROR_RESPONSE",
    "timestamp": "2025-05-15T12:00:00Z",
    "token": null,
    "correlation_id": "failed_request_message_id",
    "payload": {
        "error_code": 3002,
        "error_message": "Invalid username or password",
        "error_details": {
            "field": "password",
            "attempted_username": "user123"
        },
        "retry_after": null,
        "request_id": "req_abc123def456"
    }
}
```

**Payload 参数:**
| 参数名 | 类型 | Optional? | 描述 | 示例 |
| ---------------- | ------ | --------- | -------------------------------------------------------------------------------- | -------------------------------- |
| `error_code` | int | 否 | 标准化错误代码，参见 [error_codes.md](./error_codes.md)。 | `3002` |
| `error_message` | string | 否 | 人类可读的错误描述。 | `"Invalid username or password"` |
| `error_details` | object | 是 | 可选的详细错误信息对象，包含特定错误的额外信息。 | `{"field": "password"}` |
| `retry_after` | int | 是 | 建议客户端在多少秒后重试 (仅适用于临时错误，如速率限制)。 | `60` |
| `request_id` | string | 是 | 服务器内部请求跟踪 ID，用于调试和日志关联。 | `"req_abc123def456"` |

---

**附注:**

-   所有 `timestamp` 字段均使用 ISO 8601 格式的 UTC 时间，例如 `YYYY-MM-DDTHH:MM:SSZ`。
-   `message_id` 和 `correlation_id` 推荐使用 UUID v4 格式。
-   Pydantic 模型在实际代码中定义了这些`payload`的结构，并负责验证和序列化/反序列化。
-   消息类型 ID (如 `101`, `102`) 需要在代码中与 `MessageType` 枚举和 JSON 中的 `type` 字符串保持一致。
