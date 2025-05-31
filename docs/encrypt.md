## SSL/TLS 传输层安全

SSL (Secure Sockets Layer) 及其后续版本 TLS (Transport Layer Security) 是一种标准的网络安全协议，用于在客户端和服务器之间建立加密的通信链路。在我们的聊天系统中，SSL/TLS 主要负责保护整个网络连接的通道安全。

**主要作用：**

1.  **数据加密：** SSL/TLS 会对客户端与服务器之间传输的所有数据进行加密，包括消息头、消息体（即使消息体内部已经进行了端到端加密）以及其他控制信息。这可以防止网络窃听者（如在同一 Wi-Fi 网络中的恶意用户或网络运营商）直接读取通信内容。
2.  **身份认证（可选但推荐）：** 服务器通过出示数字证书向客户端证明其身份。客户端可以验证该证书的有效性，以确保它正在与预期的服务器通信，而不是一个冒名顶替者（防止中间人攻击）。虽然客户端证书认证在某些场景下也可用，但在典型的客户端-服务器模型中，主要是服务器向客户端认证。
3.  **数据完整性：** SSL/TLS 确保数据在传输过程中没有被篡改。任何对数据的修改都会被检测到。

**与端到端加密的关系：**

SSL/TLS 提供的是**传输层安全**，它保护的是数据在客户端和服务器之间的"管道"。而端到端加密（E2EE）保护的是消息内容本身，使得只有最终的发送方和接收方能够解密和阅读消息，即使是服务器也无法访问明文内容。

两者是互补的：

-   SSL/TLS 确保了从您的设备到服务器的连接是安全的，防止外部窃听。
-   端到端加密确保了即使服务器本身被攻破或有内部恶意行为者，您的消息内容仍然是保密的。

在我们的系统中，SSL/TLS 的支持是可选的，但强烈建议在生产环境中启用，以提供基础的网络通信安全保障。当启用时，所有通信（包括端到端加密的密钥交换过程和加密后的消息）都会在 SSL/TLS 加密的通道中传输。

---

TODO：下面的内容需要重新整理

## 端到端加密(应用层安全)

端到端加密（End-to-End Encryption，简称 E2EE）是一种加密通信系统，其中只有通信的端点用户可以读取消息。它可以防止潜在的窃听者——包括电信提供商、互联网提供商，甚至服务提供商（如本聊天系统的服务器）——解密对话。

**核心原则：**

-   **机密性：** 只有发送方和预期的接收方可以理解消息内容。
-   **身份验证：** 通信双方可以确认对方的身份。
-   **数据完整性：** 确保消息在传输过程中未被篡改（虽然 SSL/TLS 也提供此功能，E2EE 可以在应用层进一步保障）。

与 SSL/TLS 提供的传输层安全不同，E2EE 保护的是消息内容本身，即使服务器也无法访问明文。这两者是互补的，共同构成了深度防御。

**密钥协商机制：**

为了实现端到端加密，通信双方需要安全地协商出一个共享的对称密钥，用于加密和解密他们之间的消息。如果直接使用传统的非对称加密（公钥加密，私钥解密）来加密每一条消息，会面临公钥分发和管理的复杂性。

因此，我们采用基于 **Diffie-Hellman (DH) 密钥交换算法** 的思想来动态协商会话密钥。具体来说，我们将使用 **X25519** 曲线进行椭圆曲线 Diffie-Hellman (ECDH) 密钥交换。这种方法允许双方在不安全的信道上建立一个共享的秘密，而这个秘密本身从不被传输。

**我们系统中的密钥类型：**

1.  **身份密钥 (Identity Keys - IK):**

    -   每个用户在首次注册客户端时生成一对长期的 Ed25519 密钥对 (`ik_priv`, `ik_pub`)。
    -   `ik_priv` (私钥) 存储在用户本地设备上，必须妥善保管。
    -   `ik_pub` (公钥) 上传到服务器，并与用户身份关联，用于其他用户验证其身份。

2.  **临时密钥 (Ephemeral Keys - EK):**
    -   每次用户登录或开始一个新的会话时，客户端会生成一对一次性的 X25519 密钥对 (`ek_priv`, `ek_pub`)。
    -   `ek_priv` (私钥) 仅在当前会话期间保留在客户端内存中。
    -   `ek_pub` (公钥) 上传到服务器，并与用户当前会话关联。

**逻辑流程 (基于在线用户场景):**

以下流程描述了用户 Alice 如何与用户 Bob 建立一个端到端加密的会话并发起第一条消息：

1.  **用户注册与密钥上传 (一次性操作):**

    -   Alice 在她的设备上安装客户端应用。
    -   客户端为 Alice 生成她的身份密钥对 (`ikA_priv`, `ikA_pub`)。`ikA_priv` 安全地存储在本地。
    -   Alice 通过 `UPLOAD_IDENTITY_PUBLIC_KEY_REQUEST` 消息将她的 `ikA_pub` 上传到服务器。
    -   Bob 完成类似的操作，上传了他的 `ikB_pub`。

2.  **用户登录与临时密钥上传 (每次会话):**

    -   Alice 登录她的账户。
    -   客户端为 Alice 的当前会话生成一对临时密钥 (`ekA_priv`, `ekA_pub`)。`ekA_priv` 存储在内存中。
    -   Alice 通过 `UPLOAD_EPHEMERAL_PUBLIC_KEY_REQUEST` 消息将她的 `ekA_pub` 上传到服务器。服务器存储此密钥，关联到 Alice 的当前在线状态。
    -   Bob 登录时也完成类似操作，上传了他的 `ekB_pub`。

3.  **Alice 发起与 Bob 的加密通信:**
    a. **获取 Bob 的公钥:**
    _ Alice 的客户端向服务器发送 `GET_USER_PUBLIC_KEY_REQUEST`，请求 Bob 的公钥。
    _ 服务器响应 `GET_USER_PUBLIC_KEY_RESPONSE`，其中包含 Bob 的身份公钥 (`ikB_pub`) 和他当前的临时公钥 (`ekB_pub`)。 \* _(假设 Bob 当前在线且已上传其 `ekB_pub`。如果 `ekB_pub` 不可用，则此在线模型的加密会话无法建立。)_
    b. **Alice 计算共享密钥 `S_session`:**
    Alice 现在拥有：
    _ 她自己的私钥: `ikA_priv`, `ekA_priv`
    _ Bob 的公钥: `ikB_pub`, `ekB_pub`
    她执行四次 X25519 Diffie-Hellman 运算：
    _ `dh1 = X25519(ikA_priv, ikB_pub)`
    _ `dh2 = X25519(ekA_priv, ikB_pub)`
    _ `dh3 = X25519(ikA_priv, ekB_pub)`
    _ `dh4 = X25519(ekA_priv, ekB_pub)`
    然后，Alice 将这四个共享秘密值（`dh1, dh2, dh3, dh4`）按照预定义的顺序组合起来（例如，简单拼接）形成一个主密钥材料 `key_material_A`。
    最后，使用密钥派生函数 (KDF)，例如 HKDF (HMAC-based Key Derivation Function)，从 `key_material_A`派生出对称会话密钥 `S_session`：
    `S_session = HKDF(salt=None, input_key_material=key_material_A, info=b"chat-e2ee-session-key-v1", length=32)` (例如，用于 AES-256 的 32 字节密钥)
    c. **Alice 加密并发送消息:**
    _ Alice 使用 `S_session` 和对称加密算法 (如 AES-GCM) 加密她的消息内容，得到密文 `ciphertext`。
    _ Alice 构建 `SEND_PRIVATE_MESSAGE_REQUEST`，其中包含：
    _ `recipient_user_id`: Bob 的用户 ID
    _ `content`: `ciphertext`
    _ `sender_identity_public_key`: Alice 的 `ikA_pub` (Base64 编码)
    _ `sender_ephemeral_public_key`: Alice 的 `ekA_pub` (Base64 编码) \* Alice 将此请求发送到服务器。

4.  **Bob 接收并解密 Alice 的消息:**
    a. 服务器通过 `RECEIVE_PRIVATE_MESSAGE_NOTIFICATION` 将消息转发给 Bob 的客户端。此通知中包含 Alice 发送的 `ciphertext`、`ikA_pub` 和 `ekA_pub`。
    b. **Bob 计算共享密钥 `S_session`:**
    Bob 现在拥有：
    _ 他自己的私钥: `ikB_priv`, `ekB_priv` (已在他登录时生成并加载)
    _ Alice 的公钥 (从消息中获得): `ikA_pub`, `ekA_pub`
    Bob 执行与 Alice 相同的四次 X25519 Diffie-Hellman 运算：
    _ `dh1_bob = X25519(ikB_priv, ikA_pub)`
    _ `dh2_bob = X25519(ekB_priv, ikA_pub)`
    _ `dh3_bob = X25519(ikB_priv, ekA_pub)`
    _ `dh4_bob = X25519(ekB_priv, ekA_pub)`
    由于 DH 密钥交换的性质，Bob 计算得到的 `dh1_bob, dh2_bob, dh3_bob, dh4_bob` 将分别与 Alice 计算得到的 `dh1, dh2, dh3, dh4` 完全相同。
    Bob 按照与 Alice 相同的预定义顺序组合这些值，得到 `key_material_B` (这将与 `key_material_A` 相同)。
    Bob 使用相同的 HKDF 参数派生出会话密钥：
    `S_session_bob = HKDF(salt=None, input_key_material=key_material_B, info=b"chat-e2ee-session-key-v1", length=32)`
    因此，`S_session_bob` 将与 Alice 计算的 `S_session` 完全相同。
    c. **Bob 解密消息:**
    Bob 使用他计算得到的 `S_session_bob` 和相同的对称解密算法解密 `ciphertext`，得到原始消息。

5.  **后续通信:**
    -   Alice 和 Bob 现在共享同一个会话密钥 `S_session`。
    -   他们之间在此会话中的所有后续消息都将使用此 `S_session` 进行加密和解密。
    -   根据 `protocol.md`，后续的 `SEND_PRIVATE_MESSAGE_REQUEST` 仍会包含发送方的 `ik_pub` 和 `ek_pub`。这确保了接收方始终可以验证发送方密钥或在需要时重新协商（尽管在此简化模型中，`S_session` 在 `ek` 改变前保持不变）。

**安全特性:**

-   **前向保密 (Forward Secrecy) - 有限的:** 如果一个会话的 `ek_priv` 被泄露，它不会危及过去或未来的会话（因为它们使用不同的 `ek`）。如果长期 `ik_priv` 也被泄露，攻击者可以冒充用户或解密他们能够获取到的、使用该 `ik_priv` 计算出的 DH 结果的消息。真正的完美前向保密通常需要更复杂的棘轮机制（如 Double Ratchet），这超出了当前版本的范围。
-   **身份验证:** 通过 `ik` 的参与，双方可以（在一定程度上，信任服务器正确传递 `ik_pub` 的前提下）相信他们正在与预期的用户通信。
-   **机密性:** 只有拥有相应私钥的 Alice 和 Bob 能够计算出共享密钥 `S_session`，从而解密消息。

**当前版本的局限性:**

-   **在线要求:** 此基本流程假设通信双方（至少在会话建立时）都在线，以便交换最新的 `ek_pub`。对于离线消息传递，需要更复杂的预共享密钥包（prekey bundles）机制。
-   **无棘轮机制:** 会话密钥 `S_session` 在当前会话期间（只要 `ek` 不变）是固定的。没有实现消息间的密钥更新（棘轮）。
-   **群聊加密:** 此设计仅针对一对一私聊。群组的端到端加密更为复杂，需要单独设计。
