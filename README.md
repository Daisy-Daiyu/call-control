English | [简体中文](README_zh.md)

# call-control

call-control is a Python function call control library for managing repeated calls, execution timing, execution frequency, and execution behavior.

The library provides independent control methods for different function call scenarios.

## Supported Features

| Feature | Function Type | Implementation | Status |
|---|---|---|---|
| Trailing-edge Debounce | Synchronous | Multithreading | Implemented |

Additional call control methods will be introduced in future versions.

## Installation

Requirements:

- Python ≥ 3.10
- No third-party runtime dependencies

After cloning the repository, run the following command from the project root:

```bash
pip install .
```

For source changes to take effect without reinstalling:

```bash
pip install -e .
```

## Usage

### Trailing-edge Debounce

Each successive call resets the waiting period. Once calls stop and the specified waiting period has elapsed, only the last call is executed.

```python
from call_control import recall
import time


def save(value):
    print(value)


save_later = recall(save, 1)

save_later("first")
save_later("second")
save_later("third")

time.sleep(2)
```

Output:

```text
third
```

#### Interface

```python
recall(fn, wait_time)
```

| Parameter | Description |
|---|---|
| `fn` | The synchronous function whose calls will be controlled |
| `wait_time` | The debounce waiting period, in seconds |
| Return value | The wrapped function |

#### Limitations

- Each wrapped function currently supports calls from a single calling thread only.
- The original function runs in a background thread. Its return value is not passed back to the caller.
- Before the program exits, you must ensure that any pending work has completed.

## Testing

Run from the project root:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
