# Vibe Coding 远程反馈闭环指南：解锁全自动分布式开发

## 引言

> Vibe Coding 开发者几乎都在本地使用 Vibe Coding Agent 应用 (Cursor, Antigravity)，但是由于很多端对端的部署场景都需要 GPU 以及分布式部署，所以导致本地的 Agent 应用无法形成完整的 Feedback Loop，也就无法彻底完全自动化的开发，违背了 Vibe Coding 精神。所以笔者记录一下如何使用 SSH Workflow 实现完整的 Feedback 闭环，彻底解放 Agent 能力。

## 核心挑战：SSH 环境与非交互式 Shell

在本地使用 Agent 操作远程服务器时，最常见的问题是：
1.  **环境变量缺失**：直接运行 `ssh user@host "python script.py"` 往往是不加载 `~/.bashrc` 的，导致 conda 环境、cuda 路径等丢失 (`command not found`)。
2.  **命令执行超时/挂起**：Agent 的 `run_command` 工具如果一次性发送复杂的 SSH 命令，可能无法正确捕获输出或处理交互。

## 解决方案：SSH 连接与指令分离 (Split Connection/Command Pattern)

为了不仅能跑通，还能让 Agent 稳定复现，我们制定了一个核心模式：**“先连接，后交互”**。

即把一个远程任务拆分为两个明确的步骤：
1.  **建立连接 (Connect)**：启动一个终端，仅运行 SSH 登录命令。
2.  **发送指令 (Execute)**：在已建立的 SSH 会话中，以 Standard Input 的形式发送具体的 Shell 命令（如 source 环境、运行脚本）。

---

## 实施指南 (Step-by-Step)

### 第一步：确立 Global Rule (GEMINI.md)

为了让 Agent 在未来的任务中自动遵守这个模式，我们需要在项目根目录或 `.gemini/` 下的 `GEMINI.md` 中写入以下规则：

```markdown
**SSH SEPARATION**:
- For all operations involving SSH, the SSH connection step must be a separate command.
- Commands to be executed on the remote server must be sent as input *after* the connection is established.
```

**作用**：这条规则强制 Agent 在生成 Workflow 或执行命令时，不使用 `ssh user@host "command"` 这种不稳定的一波流写法。

### 第二步：编写 Workflow (.agent/workflows/)

在 `.agent/workflows/` 目录下创建 `.md` 文件（例如 `remote_test.md`），明确指导 Agent 如何操作。

**错误示范 (不可靠)**：
```bash
# ❌ 不要这样做
ssh -p 12345 root@server "cd ~/project; python test.py"
```

**正确示范 (Vibe Coding Standard)**：
```markdown
1. Connect to Server
   - Open a terminal.
   - Run: `ssh -p 12345 root@server`

2. Run Environment & Script
   - In the connected session, run:
     ```bash
     source ~/.bashrc  # 关键：加载环境变量
     cd ~/project
     python test.py
     ```
```

### 第三步：Agent 执行与验证

当 Agent 遵循上述 Workflow 执行时，它会：
1.  调用 `run_command` 执行 `ssh ...`，并获得一个 `CommandID`。
2.  调用 `send_command_input` 将后续的命令发送给该 ID。
3.  通过日志文件（如 `cat log.txt`）读取远程端的执行结果，完成 Feedback Loop。

---

## 案例复现：Ray 分布式集群测试

我们以一个真实的 Ray 分布式训练测试为例：

1.  **任务**：在远程 8 卡 4090 服务器上启动 Ray 集群并运行 PyTorch 分布式测试。
2.  **Workflow 设计**：
    *   **Terminal 1**: 连接 -> `source ~/.bashrc` -> `ray start --head`
    *   **Terminal 2**: 连接 -> `source ~/.bashrc` -> `python test.py`
3.  **结果验证**：Agent 自动读取远程生成的 `ray_cluster_test.log`，看到 "SUCCESS" 后判定任务完成。

通过这种方式，本地的 Coding Agent 成功控制了远程的高性能算力，并根据远程的运行结果（Feedback）来验证代码的正确性，实现了真正的闭环开发。
