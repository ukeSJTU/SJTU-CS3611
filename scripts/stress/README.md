# Whisper Stress Testing Framework

This directory contains a comprehensive stress testing framework for the Whisper application. The framework allows you to test various aspects of the application under different load conditions.

## Features

-   Multiple test scenarios (login, private chat, group chat)
-   Configurable test parameters (number of clients, message rates, etc.)
-   Automatic server management (optional)
-   Detailed performance metrics and reporting
-   Parameter sweep analysis for performance optimization

## Quick Start

Run a basic login stress test with 10 concurrent clients:

```bash
python scripts/stress/start.py login --num_clients=10
```

Run a test with automatic server management (starts and stops the server for you):

```bash
python scripts/stress/start.py login --num_clients=10 --manage_server
```

## Available Scenarios

-   `login`: Tests concurrent user logins
-   `private_chat`: Tests private messaging between users
-   `group_chat`: Tests group chat messaging

## Common Parameters

| Parameter        | Description                  | Default                 |
| ---------------- | ---------------------------- | ----------------------- |
| `--num_clients`  | Number of concurrent clients | 10                      |
| `--server_host`  | Server hostname or IP        | From config             |
| `--server_port`  | Server port                  | From config             |
| `--config_file`  | Path to client config file   | Default path            |
| `--test_db_path` | Path to test database        | ./stress_test.db        |
| `--report_file`  | File to save JSON report     | stress_test_report.json |
| `--log_level`    | Logging level                | INFO                    |

## Server Management

By default, the stress test assumes the server is already running. To have the test script manage the server:

```bash
python scripts/stress/start.py <scenario> --manage_server [options]
```

Server management options:

| Parameter              | Description           | Default            |
| ---------------------- | --------------------- | ------------------ |
| `--server_config_file` | Path to server config | Default path       |
| `--server_script`      | Path to server script | src/server/main.py |

## Scenario-Specific Parameters

### Login Scenario

```bash
python scripts/stress/start.py login --num_clients=20 --login_timeout_sec=10 --hold_connection_sec=5
```

| Parameter               | Description                             | Default |
| ----------------------- | --------------------------------------- | ------- |
| `--login_timeout_sec`   | Timeout for login attempts              | 15      |
| `--hold_connection_sec` | How long to hold connection after login | 10      |

### Private Chat Scenario

```bash
python scripts/stress/start.py private_chat --num_clients=20 --messages_per_client=10 --message_interval_sec=0.5
```

| Parameter                | Description                      | Default |
| ------------------------ | -------------------------------- | ------- |
| `--messages_per_client`  | Messages each client should send | 5       |
| `--message_interval_sec` | Interval between messages        | 1.0     |
| `--duration_sec`         | Duration for the test            | 30      |

### Group Chat Scenario

```bash
python scripts/stress/start.py group_chat --num_clients=30 --groups_per_test=5 --messages_per_client=8
```

| Parameter                | Description                      | Default |
| ------------------------ | -------------------------------- | ------- |
| `--groups_per_test`      | Number of groups to create       | 2       |
| `--messages_per_client`  | Messages each client should send | 5       |
| `--message_interval_sec` | Interval between messages        | 1.0     |

## Parameter Sweep Analysis

For more advanced performance testing, use the parameter sweep analyzer:

```bash
python scripts/stress/parameter_sweep.py --scenario=login --param=num_clients --values=10,20,30,40,50 --manage_server
```

This will run the specified scenario multiple times with different parameter values and generate a comprehensive analysis report with performance metrics and visualizations.

## Example Workflows

### Basic Load Testing

```bash
# Start with a small number of clients
python scripts/stress/start.py login --num_clients=5 --manage_server

# Increase to medium load
python scripts/stress/start.py login --num_clients=20 --manage_server

# Test heavy load
python scripts/stress/start.py login --num_clients=50 --manage_server
```

### Message Throughput Testing

```bash
# Test with different message rates
python scripts/stress/start.py private_chat --num_clients=10 --messages_per_client=20 --message_interval_sec=0.1 --manage_server
```

### Full System Test

```bash
# First test login capabilities
python scripts/stress/start.py login --num_clients=30 --manage_server

# Then test private messaging
python scripts/stress/start.py private_chat --num_clients=30 --manage_server

# Finally test group chat
python scripts/stress/start.py group_chat --num_clients=30 --groups_per_test=5 --manage_server
```

## Interpreting Results

After each test run, a JSON report is generated with detailed metrics including:

-   Success rates for connections, logins, and messages
-   Latency statistics (average, median, p95)
-   Throughput measurements (messages per second)
-   Error breakdowns

The report is displayed in the console and saved to the specified report file.

```bash
python scripts/stress/start.py login --num_clients=10 --server_host=localhost --server_port=12345
```
