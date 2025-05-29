# Chat Application Error Codes

This document provides a comprehensive list of error codes used throughout the chat application. Each error code belongs to a specific category and helps with debugging and client-side error handling.

## Error Code Categories

The application uses a structured error code system with the following ranges:

-   **1000-1999**: Protocol Errors (Message format and protocol errors)
-   **2000-2999**: Network Errors (Connection and transport errors)
-   **3000-3999**: Authentication Errors (Login and authentication errors)
-   **4000-4999**: Business Logic Errors (Application logic and rule violations)
-   **5000-5999**: Storage Errors (Data persistence and storage errors)

## Protocol Errors (1000-1999)

| Code | Description                   |
| ---- | ----------------------------- |
| 1000 | Unknown error occurred        |
| 1001 | Invalid message header format |
| 1002 | Invalid JSON format           |
| 1003 | Message validation failed     |
| 1004 | Unexpected parsing error      |
| 1010 | Unsupported message type      |
| 1020 | Message too large             |
| 1030 | Protocol version mismatch     |

## Network Errors (2000-2999)

| Code | Description             |
| ---- | ----------------------- |
| 2001 | General network error   |
| 2002 | Connection timeout      |
| 2003 | Connection reset/closed |
| 2004 | Host unreachable        |
| 2005 | Network unreachable     |
| 2010 | Send failure            |
| 2020 | Receive failure         |
| 2030 | Connection refused      |

## Authentication Errors (3000-3999)

| Code | Description                  |
| ---- | ---------------------------- |
| 3001 | General authentication error |
| 3002 | Invalid credentials          |
| 3003 | User not found               |
| 3004 | Account locked/disabled      |
| 3010 | Session expired              |
| 3020 | Token invalid                |
| 3030 | Insufficient permissions     |

## Business Logic Errors (4000-4999)

| Code | Description                  |
| ---- | ---------------------------- |
| 4001 | General business logic error |
| 4002 | Resource not found           |
| 4003 | Resource already exists      |
| 4010 | Username already taken       |
| 4020 | Group not found              |
| 4030 | User not in group            |
| 4040 | Message delivery failed      |
| 4050 | Rate limit exceeded          |

## Storage Errors (5000-5999)

| Code | Description               |
| ---- | ------------------------- |
| 5001 | General storage error     |
| 5002 | Database connection error |
| 5003 | Query execution error     |
| 5010 | Data not found            |
| 5020 | Data integrity error      |
| 5030 | Storage full              |
| 5040 | Serialization error       |

## Usage Guidelines

### For Developers

1. **Choose the appropriate category**: Select error codes from the correct range based on the type of error
2. **Use specific codes when possible**: Prefer specific error codes over general ones (e.g., use 3002 "Invalid credentials" instead of 3001 "General authentication error")
3. **Consistent error handling**: Use the `get_error_message()` function to retrieve standard error messages
4. **Custom messages**: Provide custom error messages when the standard message isn't sufficient

### For Client Applications

1. **Error code ranges**: Handle errors by category using the error code ranges
2. **Fallback handling**: Always have fallback handling for unknown error codes
3. **User-friendly messages**: Convert error codes to user-friendly messages appropriate for your UI
4. **Retry logic**: Implement appropriate retry logic based on error types (e.g., retry network errors but not authentication errors)
