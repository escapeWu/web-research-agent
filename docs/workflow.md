# Research Agent 工作流程

## 流程图

```mermaid
flowchart TB
    subgraph Init["🚀 初始化阶段"]
        A[加载环境变量] --> B[检查 API Key]
        B --> C[创建会话目录和记录器]
        C --> D[加载 Prompt 文件]
        D --> E[初始化 SubagentTracker]
    end

    subgraph Agents["🤖 专业代理定义"]
        R["📚 Researcher<br/>研究员"]
        DA["📊 Data-Analyst<br/>数据分析师"]
        RW["📝 Report-Writer<br/>报告撰写者"]
    end

    subgraph AgentDetails["代理能力详情"]
        R --> R1["工具: WebSearch, Write<br/>模型: haiku<br/>输出: files/research_notes/"]
        DA --> DA1["工具: Glob, Read, Bash, Write<br/>模型: haiku<br/>输出: files/charts/, files/data/"]
        RW --> RW1["工具: Skill, Write, Glob, Read, Bash<br/>模型: haiku<br/>输出: files/reports/ (PDF)"]
    end

    subgraph MainLoop["🔄 主交互循环"]
        F[用户输入] --> G{输入检查}
        G -->|exit/quit| H[结束会话]
        G -->|有效输入| I[写入记录]
        I --> J[发送给 Lead Agent]
        J --> K[流式接收响应]
        K --> L[处理 Assistant 消息]
        L --> F
    end

    subgraph Hooks["🪝 Hook 系统"]
        PreHook["PreToolUse Hook<br/>工具调用前追踪"]
        PostHook["PostToolUse Hook<br/>工具调用后追踪"]
    end

    subgraph Workflow["📋 研究工作流程"]
        W1["1️⃣ Lead Agent<br/>接收用户研究主题"] --> W2["2️⃣ Researcher<br/>网络搜索收集资料"]
        W2 --> W3["3️⃣ Data-Analyst<br/>分析数据生成图表"]
        W3 --> W4["4️⃣ Report-Writer<br/>整合生成 PDF 报告"]
    end

    Init --> MainLoop
    MainLoop --> Agents
    Agents --> Workflow
    Hooks -.->|监控| MainLoop

    style R fill:#e1f5fe
    style DA fill:#fff3e0
    style RW fill:#e8f5e9
    style W1 fill:#f3e5f5
    style W2 fill:#e1f5fe
    style W3 fill:#fff3e0
    style W4 fill:#e8f5e9
```

## 工作流程说明

| 阶段 | 代理 | 职责 | 输入 | 输出 |
|------|------|------|------|------|
| 1 | **Lead Agent** | 协调整体流程，分配任务给子代理 | 用户问题 | 任务分配 |
| 2 | **Researcher** | 网络搜索，收集研究资料 | 研究主题 | `files/research_notes/` |
| 3 | **Data-Analyst** | 提取数据，生成可视化图表 | 研究笔记 | `files/charts/` + `files/data/` |
| 4 | **Report-Writer** | 整合所有资料，生成 PDF 报告 | 笔记+图表+数据 | `files/reports/*.pdf` |

## 核心配置

- **权限模式**: `bypassPermissions` (绑过权限检查)
- **Lead Agent 工具**: 仅 `Task` (用于调度子代理)
- **模型**: 所有代理均使用 `haiku`
- **Hook 系统**: 追踪所有工具调用的前后状态

## 文件结构

```
research-agent/
├── research_agent/
│   ├── agent.py          # 主入口
│   ├── prompts/          # Prompt 文件
│   │   ├── lead_agent.txt
│   │   ├── researcher.txt
│   │   ├── data_analyst.txt
│   │   └── report_writer.txt
│   └── utils/
│       ├── subagent_tracker.py
│       ├── transcript.py
│       └── message_handler.py
└── files/                # 输出目录
    ├── research_notes/   # 研究笔记
    ├── charts/           # 数据图表
    ├── data/             # 数据摘要
    └── reports/          # PDF 报告
```
