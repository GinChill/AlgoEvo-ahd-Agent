
# 笔记：父子进程通信与沙箱隔离（AlgoEvo Agent）

> **一句话心智模型**：父进程（`sandbox.py`）和子进程（`_RUNNER_SCRIPT`）住在两个独立的房间里，**内存不共享、也不写硬盘文件**。父进程只是假装成**键盘**（`stdin`）把 JSON 敲进去，再从**屏幕文字**（`stdout`）里把结果挑出来。

## 1. 两个进程到底怎么传数据？（Mermaid 时序图）

```mermaid
sequenceDiagram
    participant P as 父进程 (sandbox.py)
    participant IN as stdin (键盘通道)
    participant C as 子进程 (_RUNNER_SCRIPT)
    participant OUT as stdout (屏幕通道)

    P->>P: 1. json.dumps 打包 code + distance_matrix + start_city
    P->>IN: 2. input=payload 敲进子进程键盘
    IN->>C: sys.stdin.read() 读出并 json.loads() 变回字典
    Note over C: 3. exec(code) 把字符串变成函数<br/>外层循环调用 select_next_node
    C->>OUT: 4. print("debug...") 可能混入无关调试字
    C->>OUT: 5. print("__ALGOEVO_RESULT__:" + json结果)
    Note over C: 子进程退出，内存销毁
    OUT->>P: 6. capture_output=True 截进 proc.stdout
    P->>P: 倒序找暗号行，切掉前缀再 json.loads()
```

## 2. 4 种真实场景分别怎么走？（分支流程图）

```mermaid
flowchart LR
    Start["subprocess.run 启动子进程"] --> Run["exec(code) 运行 LLM 函数"]
    Run -->|"正常算完"| Clean["print(暗号 + ok:true JSON)"]
    Run -->|"顺手打了 print"| Noisy["多行 debug + 暗号行"]
    Run -->|"while True 死循环"| TO["超过 timeout 秒 → 强杀子进程"]
    Run -->|"语法错 / 返回非法城市"| Err["子进程 try/except 捕获"]

    Clean --> Parse["父进程倒序找 __ALGOEVO_RESULT__:"]
    Noisy --> Parse
    Parse --> ResOK["SandboxResult(ok=True, score=...)"]
    Err --> ErrOut["print(暗号 + ok:false + error)"] --> Parse2["父进程解析报错"] --> ResErr["SandboxResult(ok=False, error=...)"]
    TO --> Catch["父进程捕获 TimeoutExpired"] --> ResTO["SandboxResult(ok=False, error='执行超时')"]
```

## 3. `sandbox.py` 关键参数速查表

| 代码 / 参数                            | 人话解释                                     | 如果不写会怎样                                        |
| :------------------------------------- | :------------------------------------------- | :---------------------------------------------------- |
| `input=payload`                      | 把 JSON 字符串塞进子进程 `stdin`（键盘）   | 子进程 `sys.stdin.read()` 读不到数据                |
| `text=True`                          | 按普通字符串收发                             | 必须手动在 `str` 和 `bytes` 之间编解码            |
| `capture_output=True`                | 拦下子进程 `print()`，存进 `proc.stdout` | 文字直接弹到终端，父进程拿不到结果                    |
| `timeout=timeout_s`                  | 盯表，超时强杀子进程                         | 遇到 `while True` 会无限卡死                        |
| `"-I"`                               | Python 隔离模式启动                          | 可能受环境变量或用户 `site-packages` 干扰           |
| `reversed(proc.stdout.splitlines())` | 从最后一行倒着找暗号行并切片解析             | 一旦混入 `print("debug")`，直接 `JSONDecodeError` |

## 4. 关键易错点：暗号 `RESULT_MARKER` 的作用

假设 LLM 调试时输出了两行：

```text
debug: 正在挑下一个城市...
__ALGOEVO_RESULT__:{"ok": true, "score": 312.5}
```

- **直接 `json.loads(proc.stdout)`**：第 1 行中文不是合法 JSON，**当场崩溃报错**。
- **先找 `__ALGOEVO_RESULT__:` 前缀**：忽略前面所有调试文字，只切掉暗号后解析 `{"ok": true, "score": 312.5}`，**稳稳拿到得分**。

## 5. 沙箱三层隔离边界（面试必背）

| 层级                   | 方案                           | 比喻                       | 能防什么 / 防不住什么                                             |
| :--------------------- | :----------------------------- | :------------------------- | :---------------------------------------------------------------- |
| **MVP 本地开发** | `subprocess` + `timeout`   | 坐在隔壁桌干活             | 防死循环、防崩主进程；**不防** `os.remove` 删文件或连外网 |
| **普通线上服务** | **Docker 容器**          | 独立出租屋（共用大楼地基） | 断网、只读文件系统、限 CPU/内存；理论上怕**内核漏洞逃逸**   |
| **商业级多租户** | **Firecracker / gVisor** | 独立地基的小木屋           | 连操作系统内核都隔开，专门扛完全不可信代码                        |

> **注意**：`json.loads()` 只是把文字变回死数据，**不会**执行命令；真正的危险发生在子进程执行 `exec(code)` 那一刻，因为 `subprocess` 仍拥有当前电脑用户的权限。

## 6. 回顾自测（点击展开答案）

<details>
<summary>1. payload 是先写成硬盘上的 JSON 文件再传给子进程的吗？</summary>
不是。全程没有写硬盘文件，而是通过内存里的 <code>stdin</code> 通道（<code>input=payload</code>）直接传字符串。
</details>

<details>
<summary>2. 父进程为什么能忽略 LLM 自己打印的 debug 信息？</summary>
因为父进程用 <code>reversed(proc.stdout.splitlines())</code> 倒序只找以 <code>__ALGOEVO_RESULT__:</code> 开头的那一行，切掉前缀后只解析那一行 JSON。
</details>

<details>
<summary>3. 诱导 LLM 写出 <code>os.remove</code> 和“真的把文件删掉”分别是哪两个概念？</summary>
诱导 LLM 吐出恶意代码叫<b>提示词注入（Prompt Injection）</b>；沙箱没拦住导致恶意代码真执行了叫<b>任意代码执行（RCE）</b>。
</details>
