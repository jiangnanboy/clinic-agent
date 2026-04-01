```mermaid
---
config:
  flowchart:
    curve: linear
---
graph LR
    subgraph 前端展示层
        UI["🏥 Streamlit Web UI<br>聊天界面 + 可点击按钮"]
    end

    subgraph 核心控制层
        PM["进程消息<br>process_message"]
        AG["LangGraph 状态机<br>booking_graph"]
        MEM["MemorySaver<br>会话记忆"]
    end

    subgraph 决策与阻断层
        INT["interrupt()<br>暂停并等待UI输入"]
        RT["llm_router()<br>意图路由与跑题拦截"]
        EXT["call_llm()<br>信息提取(科室/时间)"]
    end

    subgraph 外部大模型
        DS["🧠 DeepSeek API<br>(deepseek-chat)"]
    end

    subgraph 数据与业务层
        SVC["Services<br>doctor_service / booking_service"]
        DB[(" SQLite 数据库<br>doctors / customers / bookings ")]
    end

    %% 交互流向
    UI -- "用户输入/点击" --> PM
    PM -- "更新 State / Resume" --> AG
    AG -- "读取/保存快照" --> MEM
    AG -- "遇到阻断点" --> INT
    INT -- "返回选项给" --> UI
    
    AG -- "需要判断意图" --> RT
    AG -- "需要提取实体" --> EXT
    RT -. "Prompt 请求" .-> DS
    EXT -. "Prompt 请求" .-> DS
    
    AG -- "调用业务逻辑" --> SVC
    SVC -- "CRUD 操作" --> DB
```