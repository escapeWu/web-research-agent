# Research Agent Web 架构图

## 1. 系统架构流程图

```mermaid
flowchart TB
    subgraph Frontend["前端 (React + Vite)"]
        UI[ChatContainer]
        Input[InputArea]
        MsgList[MessageList]
        Status[AgentStatus]
        SubPanel[SubagentPanel]

        subgraph Stores["Zustand Stores"]
            ChatStore[chatStore]
            AgentStore[agentStore]
        end

        subgraph Hooks["React Hooks"]
            UseChat[useChat]
            UseSSE[useSSE]
        end

        API[api.ts]
    end

    subgraph Backend["后端 (FastAPI)"]
        Main[main.py]

        subgraph Routes["API Routes"]
            ChatRoute["/api/chat/send"]
            StreamRoute["/api/chat/stream/{id}"]
            CmdRoute["/api/commands/list"]
        end

        subgraph Core["Core Components"]
            EventBus[EventBus]
            SessionMgr[SessionManager]
        end

        subgraph Agent["Agent Layer"]
            AgentMgr[AgentManager]
            Hooks_BE[RealtimeHooks]
        end
    end

    subgraph SDK["Claude Agent SDK"]
        Client[ClaudeSDKClient]
        SubAgents[Subagents]
    end

    %% Frontend 内部连接
    Input --> UseChat
    UseChat --> API
    UseChat --> ChatStore
    UseSSE --> ChatStore
    UseSSE --> AgentStore
    ChatStore --> MsgList
    AgentStore --> Status
    AgentStore --> SubPanel

    %% Frontend -> Backend
    API -->|POST /send| ChatRoute
    API -->|SSE| StreamRoute

    %% Backend 内部连接
    ChatRoute --> SessionMgr
    ChatRoute --> AgentMgr
    StreamRoute --> EventBus
    AgentMgr --> Hooks_BE
    Hooks_BE --> EventBus

    %% Backend -> SDK
    AgentMgr --> Client
    Client --> SubAgents
```

## 2. 数据流向图

```mermaid
flowchart LR
    subgraph User["用户"]
        Input["输入消息"]
    end

    subgraph FE["前端"]
        direction TB
        A1["POST /api/chat/send"]
        A2["获取 session_id"]
        A3["连接 SSE"]
        A4["接收事件流"]
        A5["更新 UI"]
    end

    subgraph BE["后端"]
        direction TB
        B1["创建 Session"]
        B2["启动 AgentManager"]
        B3["处理消息"]
        B4["发布事件到 EventBus"]
    end

    subgraph SDK["Claude SDK"]
        direction TB
        C1["ClaudeSDKClient"]
        C2["Spawn Subagents"]
        C3["Tool Execution"]
        C4["Stream Response"]
    end

    Input --> A1
    A1 --> B1
    B1 --> A2
    A2 --> A3
    B1 --> B2
    B2 --> B3
    B3 --> C1
    C1 --> C2
    C2 --> C3
    C3 --> C4
    C4 --> B4
    B4 --> A4
    A4 --> A5
```

## 3. SSE 事件流图

```mermaid
flowchart TB
    subgraph Events["SSE 事件类型"]
        E1[subagent_spawn]
        E2[tool_start]
        E3[tool_complete]
        E4[text_delta]
        E5[subagent_complete]
        E6[message_complete]
        E7[error]
    end

    subgraph Triggers["触发时机"]
        T1["Task 工具调用"]
        T2["PreToolUse Hook"]
        T3["PostToolUse Hook"]
        T4["TextBlock 接收"]
        T5["Task 完成"]
        T6["响应结束"]
        T7["异常发生"]
    end

    subgraph Actions["前端响应"]
        A1["添加到 activeSubagents"]
        A2["显示当前工具"]
        A3["清除当前工具"]
        A4["追加消息文本"]
        A5["标记 subagent 完成"]
        A6["结束流式显示"]
        A7["显示错误信息"]
    end

    T1 --> E1 --> A1
    T2 --> E2 --> A2
    T3 --> E3 --> A3
    T4 --> E4 --> A4
    T5 --> E5 --> A5
    T6 --> E6 --> A6
    T7 --> E7 --> A7
```

## 4. 组件层级图

```mermaid
flowchart TB
    subgraph App["App.tsx"]
        Header["Header"]
        Main["Main Content"]
    end

    subgraph HeaderComponents["Header 组件"]
        Logo["Logo + Title"]
        AgentStatus["AgentStatus"]
    end

    subgraph MainComponents["主内容区"]
        ChatContainer["ChatContainer"]
    end

    subgraph ChatChildren["ChatContainer 子组件"]
        MessageList["MessageList"]
        ErrorDisplay["Error Display"]
        InputArea["InputArea"]
        SubagentPanel["SubagentPanel"]
    end

    subgraph MessageChildren["MessageList 子组件"]
        MessageItem["MessageItem"]
        MarkdownRenderer["MarkdownRenderer"]
    end

    subgraph InputChildren["InputArea 子组件"]
        Textarea["Textarea"]
        SendButton["Send Button"]
        CommandSelector["CommandSelector"]
    end

    subgraph PanelChildren["SubagentPanel 子组件"]
        CurrentTool["Current Tool"]
        SubagentCard["SubagentCard"]
    end

    App --> Header
    App --> Main
    Header --> HeaderComponents
    Main --> MainComponents
    ChatContainer --> ChatChildren
    MessageList --> MessageChildren
    InputArea --> InputChildren
    SubagentPanel --> PanelChildren
```

---

## 5. 用户交互时序图

```mermaid
sequenceDiagram
    autonumber
    participant U as 用户
    participant UI as React UI
    participant Store as Zustand Store
    participant API as API Client
    participant BE as FastAPI Backend
    participant SM as SessionManager
    participant EB as EventBus
    participant AM as AgentManager
    participant SDK as Claude SDK
    participant SA as Subagents

    U->>UI: 输入研究请求
    UI->>Store: addMessage(user)
    UI->>Store: addMessage(assistant, streaming)
    UI->>API: POST /api/chat/send
    API->>BE: HTTP Request
    BE->>SM: createSession()
    SM-->>BE: session_id
    BE->>AM: process_message(session_id, message)
    BE-->>API: {session_id, status}
    API-->>UI: ChatResponse
    UI->>API: GET /api/chat/stream/{session_id}

    rect rgb(40, 40, 60)
        Note over AM,SA: 异步处理开始
        AM->>SDK: ClaudeSDKClient.query()

        loop 流式响应
            SDK->>AM: AssistantMessage

            alt TextBlock
                AM->>EB: publish(TextDeltaEvent)
                EB-->>UI: SSE: text_delta
                UI->>Store: appendToMessage()
            else ToolUseBlock (Task)
                AM->>EB: publish(SubagentSpawnEvent)
                EB-->>UI: SSE: subagent_spawn
                UI->>Store: addSubagent()
                SDK->>SA: Spawn Subagent

                loop Subagent 工具调用
                    SA->>AM: PreToolUse Hook
                    AM->>EB: publish(ToolStartEvent)
                    EB-->>UI: SSE: tool_start
                    UI->>Store: setCurrentTool()

                    SA->>SA: Execute Tool

                    SA->>AM: PostToolUse Hook
                    AM->>EB: publish(ToolCompleteEvent)
                    EB-->>UI: SSE: tool_complete
                    UI->>Store: clearCurrentTool()
                end

                SA-->>SDK: Subagent Complete
                AM->>EB: publish(SubagentCompleteEvent)
                EB-->>UI: SSE: subagent_complete
                UI->>Store: completeSubagent()
            end
        end

        AM->>EB: publish(MessageCompleteEvent)
        EB-->>UI: SSE: message_complete
    end

    UI->>Store: setProcessing(false)
    UI->>U: 显示完整响应
```

## 6. 后端处理时序图

```mermaid
sequenceDiagram
    autonumber
    participant Client as HTTP Client
    participant FastAPI as FastAPI App
    participant ChatRoute as Chat Router
    participant SM as SessionManager
    participant EB as EventBus
    participant AM as AgentManager
    participant RH as RealtimeHooks
    participant SDK as ClaudeSDKClient

    Client->>FastAPI: POST /api/chat/send
    FastAPI->>ChatRoute: route handler
    ChatRoute->>SM: create_session()
    SM-->>ChatRoute: Session

    ChatRoute->>AM: asyncio.create_task(process_message)
    ChatRoute-->>Client: {session_id, status: "processing"}

    Client->>FastAPI: GET /api/chat/stream/{session_id}
    FastAPI->>EB: event_generator(session_id)

    rect rgb(40, 60, 40)
        Note over AM,SDK: 后台任务执行
        AM->>RH: 创建 RealtimeHooks
        AM->>SDK: 初始化 ClaudeSDKClient
        AM->>SDK: query(prompt)

        loop receive_response()
            SDK-->>AM: AssistantMessage
            AM->>RH: process message

            alt TextBlock
                RH->>EB: publish(TextDeltaEvent)
            else Task ToolUseBlock
                RH->>SM: register_subagent()
                RH->>EB: publish(SubagentSpawnEvent)
            end
        end

        AM->>SM: finalize_response()
        AM->>EB: publish(MessageCompleteEvent)
        AM->>SM: update_status(COMPLETED)
    end

    EB-->>Client: SSE Events Stream
```

## 7. Subagent 生命周期时序图

```mermaid
sequenceDiagram
    autonumber
    participant Lead as Lead Agent
    participant SDK as Claude SDK
    participant RH as RealtimeHooks
    participant EB as EventBus
    participant R1 as Researcher-1
    participant R2 as Researcher-2
    participant DA as Data-Analyst
    participant RW as Report-Writer

    Lead->>SDK: Task(researcher, "topic A")
    SDK->>RH: PreToolUse(Task)
    RH->>EB: SubagentSpawnEvent(RESEARCHER-1)
    SDK->>R1: Spawn

    Lead->>SDK: Task(researcher, "topic B")
    SDK->>RH: PreToolUse(Task)
    RH->>EB: SubagentSpawnEvent(RESEARCHER-2)
    SDK->>R2: Spawn

    par 并行研究
        R1->>R1: WebSearch, Write
        R2->>R2: WebSearch, Write
    end

    R1-->>SDK: Complete
    RH->>EB: SubagentCompleteEvent(RESEARCHER-1)
    R2-->>SDK: Complete
    RH->>EB: SubagentCompleteEvent(RESEARCHER-2)

    Lead->>SDK: Task(data-analyst)
    SDK->>RH: PreToolUse(Task)
    RH->>EB: SubagentSpawnEvent(DATA-ANALYST-1)
    SDK->>DA: Spawn

    DA->>DA: Read, Bash(matplotlib), Write
    DA-->>SDK: Complete
    RH->>EB: SubagentCompleteEvent(DATA-ANALYST-1)

    Lead->>SDK: Task(report-writer)
    SDK->>RH: PreToolUse(Task)
    RH->>EB: SubagentSpawnEvent(REPORT-WRITER-1)
    SDK->>RW: Spawn

    RW->>RW: Read, Bash(reportlab), Write
    RW-->>SDK: Complete
    RH->>EB: SubagentCompleteEvent(REPORT-WRITER-1)

    Lead-->>SDK: 研究完成
```

## 8. 前端状态管理流图

```mermaid
flowchart TB
    subgraph UserActions["用户操作"]
        Send["发送消息"]
        Cancel["取消请求"]
    end

    subgraph SSEEvents["SSE 事件"]
        TextDelta["text_delta"]
        SubSpawn["subagent_spawn"]
        SubComplete["subagent_complete"]
        ToolStart["tool_start"]
        ToolComplete["tool_complete"]
        MsgComplete["message_complete"]
        Error["error"]
    end

    subgraph ChatStore["chatStore 状态"]
        Messages["messages[]"]
        SessionId["sessionId"]
        IsProcessing["isProcessing"]
        ErrState["error"]
    end

    subgraph AgentStore["agentStore 状态"]
        ActiveSubs["activeSubagents[]"]
        CurrentTool["currentTool"]
        Status["status"]
    end

    subgraph UIComponents["UI 更新"]
        MsgList["MessageList 渲染"]
        StatusBar["AgentStatus 更新"]
        SubPanel["SubagentPanel 更新"]
        ErrDisplay["Error 显示"]
    end

    %% 用户操作
    Send --> Messages
    Send --> IsProcessing
    Cancel --> IsProcessing
    Cancel --> Status

    %% SSE 事件到 Store
    TextDelta --> Messages
    SubSpawn --> ActiveSubs
    SubComplete --> ActiveSubs
    ToolStart --> CurrentTool
    ToolComplete --> CurrentTool
    MsgComplete --> IsProcessing
    MsgComplete --> Status
    Error --> ErrState
    Error --> Status

    %% Store 到 UI
    Messages --> MsgList
    ActiveSubs --> SubPanel
    CurrentTool --> StatusBar
    CurrentTool --> SubPanel
    Status --> StatusBar
    ErrState --> ErrDisplay
```
