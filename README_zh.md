[English](README.md) | 简体中文

# call-control

call-control 是一个 Python 函数调用控制工具库，用于管理函数的重复调用、执行时机、执行频率及执行方式。

项目针对不同的函数调用场景提供独立的控制方法。

## 功能支持

| 功能 | 函数类型 | 实现方式 | 状态 |
|---|---|---|---|
| 后沿防抖（Trailing-edge Debounce） | 同步函数 | 多线程 | 已实现 |

其他调用控制方法将在后续版本中逐步提供。

## 安装

环境要求：

- Python ≥ 3.10
- 无第三方运行依赖

克隆仓库后，在项目根目录执行：

```bash
pip install .
```

如果需要修改源码并实时验证：

```bash
pip install -e .
```

## 使用方法

### 后沿防抖

在连续调用过程中不断重置等待时间，直到调用停止并达到指定等待时间后，仅执行最后一次调用。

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

输出：

```text
third
```

#### 接口说明

```python
recall(fn, wait_time)
```

| 参数 | 说明 |
|---|---|
| `fn` | 需要进行调用控制的同步函数 |
| `wait_time` | 防抖等待时间，单位为秒 |
| 返回值 | 包装后的函数 |

#### 使用限制

- 同一个包装函数目前仅支持单一调用线程。
- 原始函数在后台线程中执行，其返回值不会传递给调用方。
- 程序退出前，需要自行确保待执行任务已经完成。

## 测试

在项目根目录执行：

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
