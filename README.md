# 🏥 诊所智能预约挂号客服系统

用于诊所医生预约挂号场景。

## ✅ 功能特性

* 对话式预约挂号全流程交互

* 支持 5 位不同科室出诊医生的号源匹配

* 基于时间段的精细化号源选择

* 纯大模型智能路由（无正则匹配、无硬编码规则）

* 状态驱动的多轮对话设计

* Streamlit UI 可视化可点击选项交互

* SQLite 本地数据持久化存储

## 📁 项目结构

运行前先利用data/db.py创建表和保存数据

```
clinic-agent/

├── agents/

│   ├── booking_agent.py           # LangGraph 智能体及对话流程编排

│   └── save_langgraph_flow.py     # LangGraph 流程图导出工具

├── data/

│   └── db.py                      # SQLite 数据库操作封装，创建和保存数据表

├── services/

│   ├── booking_service.py         # 预约挂号业务逻辑实现

│   └── doctor_service.py          # 医生信息管理业务逻辑

├── ui/

│   └── chat_ui.py                 # Streamlit 前端UI组件

├── app.py                         # 项目主入口文件

├── requirements.txt               # Python 项目依赖

├── README.md                      # 项目说明文档

└── .env                           # 环境变量配置（存储DeepSeek API Key）
```

## 🚀 环境准备

### 1. 安装项目依赖

```
pip install -r requirements.txt
```

### 2. 配置环境变量

编辑项目根目录下的 `.env` 文件，填入 DeepSeek API 密钥：

```
DEEPSEEK_API=your_api_key_here
DEEPSEEK_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

### 3. 启动应用

```
streamlit run app.py
```

## 🏗️ 系统架构设计

> 📌 这张图展示了从用户在浏览器点击，到数据落盘的整体数据流向。

> 📌 双实线交互：用户与系统之间的真实消息流转（Streamlit 和 LangGraph 之间通过 interrupt 和 Command(resume=...) 来回拉扯）。 

> 📌 虚线调用：LangGraph 节点内部对 DeepSeek 的异步/同步 API 调用，这是整个系统的“大脑”。 

> 📌 底层支撑：只有当流程走到 completed_node 时，才会穿透到 Service 层，真正去 SQLite 里执行 INSERT 操作生成订单号。前面的对话全都是在内存（State）中流转的。
     

```mermaid
graph LR
    subgraph 前端展示层
        UI["🏥 Streamlit Web UI界面 + 可点击按钮"]
    end

    subgraph 核心控制层
        PM["进程消息<br>process_message"]
        AG["LangGraph 状态机"]
        MEM["MemorySaver"]
    end

    subgraph 决策与阻断层
        INT["interrupt()并等待UI输入"]
        RT["llm_router()路由与跑题拦截"]
        EXT["call_llm()信息提取(科室/时间)"]
    end

    subgraph 外部大模型
        DS["🧠 DeepSeek APIdeepseek-chat)"]
    end

    subgraph 数据与业务层
        SVC["Services<br>doctor_service / booking_service"]
        DB[(" SQLite 数据库doctors / customers / bookings ")]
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

## 🔄 运行机制

### 1. 核心架构说明

| 分层     | 核心组件                            | 功能说明                                  |
| ------ | ------------------------------- | ------------------------------------- |
| 前端展示层  | Streamlit Web UI                | 提供可视化交互界面，支持文字输入和按钮点击，承接阻断点返回的可选选项    |
| 核心控制层  | LangGraph 状态机 + MemorySaver     | 管理对话状态流转，通过 MemorySaver 保存会话快照，支持断点续聊 |
| 决策与阻断层 | interrupt/llm_router/call_llm | 实现对话阻断等待、意图路由判断、关键信息提取三大核心能力          |
| 外部大模型  | DeepSeek API                    | 提供自然语言理解能力，支撑意图识别、信息抽取、路由决策的智能逻辑      |
| 数据与业务层 | Services + SQLite               | 封装业务逻辑（医生匹配、预约创建）和数据操作，实现数据持久化        |

### 2. 对话流程（LangGraph 状态流转图）

> 📌 聚焦智能体内部状态流转，展示预约全流程的节点跳转与逻辑判断
 
> 📌 这张图详细展示了代码中的 interrupt（人机交互阻断点）和 llm_router（大模型条件路由）是如何协同工作的。 
 
> 📌 蓝色节点（✋ 阻断点）：代码中调用了 interrupt()，此时图会被“挂起”，把控制权交还给前端 UI，等待用户点击或输入。

> 📌 橙色虚线节点（🧠 路由）：代码中的 llm_router 函数，DeepSeek 会在这里判断用户刚才说的话属于哪条分支（包括识别“跑题”并拦截）。
 
> 📌 紫色节点（⚙️ 自动）：select_doctor_node 是唯一没有阻断的节点，拿到科室后直接查库分配医生，然后顺滑走到选日期。

```mermaid
graph TD
    %% 定义节点
    Start((开始)) --> Greeting
    
    %% 阶段1: 问候
    Greeting["👋 打招呼与引导✋ 阻断点: 询问是否预约"] --> Router1{"🧠 LLM 路由判断"}
    Router1 -- "用户闲聊/无明确意图" --> Greeting
    Router1 -- "明确想预约" --> SelectSpec
    Router1 -- "明确拒绝" --> Cancelled
    
    %% 阶段2: 选科室
    SelectSpec["🏥 选择科室>✋ 阻断点: 展示科室列表"] --> Router2{"🧠 LLM 意图与信息提取"}
    Router2 -- "跑题拦截" --> SelectSpec
    Router2 -- "未识别出科室" --> SelectSpec
    Router2 -- "成功提取科室" --> SelectDoc
    
    %% 阶段3: 匹配医生 (无阻断，自动流转)
    SelectDoc["👨‍⚕️ 匹配医生 自动查库匹配"] --> SelectDate
    
    %% 阶段4: 选日期
    SelectDate["📅 选择日期>✋ 阻断点: 今天/明天"] --> Router3{"🧠 LLM 意图与信息提取"}
    Router3 -- "跑题拦截/未识别" --> SelectDate
    Router3 -- "成功提取日期" --> SelectSlot
    
    %% 阶段5: 选时间段
    SelectSlot["⏰ 选择时间段✋ 阻断点: 展示24H时间列表"] --> Router4{"🧠 LLM 意图与信息提取"}
    Router4 -- "跑题拦截/未识别" --> SelectSlot
    Router4 -- "成功提取时间" --> Confirm
    
    %% 阶段6: 确认
    Confirm["✔️ 核对与确认 阻断点: 确认/改期/取消"] --> Router5{"🧠 LLM 路由判断"}
    Router5 -- "未听清/不确定" --> Confirm
    Router5 -- "想改时间" --> SelectSlot
    Router5 -- "取消预约" --> Cancelled
    Router5 -- "确认预约" --> CollectDetails
    
    %% 阶段7: 收集信息与结束
    CollectDetails["📝 收集患者信息阻断点: 姓名 + 手机号"] --> Completed
    Completed["🎉 完成预约写入数据库生成预约号"] --> End((结束))
    Cancelled["❌ 取消预约"] --> End

    %% 样式定义
    classDef interrupt fill:#e1f5fe,stroke:#01579b,stroke-width:2px;
    classDef router fill:#fff3e0,stroke:#e65100,stroke-width:2px,stroke-dasharray: 5 5;
    classDef endNode fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px;
    classDef autoNode fill:#f3e5f5,stroke:#4a148c,stroke-width:1px;

    class Greeting,SelectSpec,SelectDate,SelectSlot,Confirm,CollectDetails interrupt;
    class Router1,Router2,Router3,Router4,Router5 router;
    class Completed,Cancelled,End endNode;
    class SelectDoc autoNode;
```

### 3. 基于大模型的路由

本系统基于 DeepSeek 大模型实现核心智能处理：

* **意图分类**：识别用户挂号、取消、闲聊等核心意图

* **信息抽取**：从自然语言中提取科室、时间等关键信息

* **状态流转**：根据对话上下文自动决策对话下一阶段

全程**无正则表达式、无硬编码规则**，所有逻辑由大模型自主处理。

## 🗄️ 数据库表结构

以下是data/db.py创建的表

### doctors（医生信息表）

* `doctor_id`：医生 ID

* `doctor_name`：医生姓名

* `speciality`：所属科室

* `office_timing`：出诊时间段

### customers（患者信息表）

* `customer_id`：患者 ID

* `name`：患者姓名

* `phone`：患者手机号

### bookings（预约记录表）

* `booking_id`：预约号

* `doctor_id`：关联医生 ID

* `customer_id`：关联患者 ID

* `appointment_date`：就诊日期

* `appointment_time`：就诊时间

* `status`：预约状态

## 💬 对话示例
<img src="imgs/clinic1.png" alt="对话示例" width="600" style="object-fit: cover;">

<img src="imgs/clinic2.png" alt="对话示例" width="600" style="object-fit: cover;">

<img src="imgs/clinic3.png" alt="对话示例" width="600" style="object-fit: cover;">

## 🛠️ 技术栈

* **LangGraph**：智能体流程编排 + 对话状态管理

* **DeepSeek**：大语言模型，负责意图识别、信息抽取、路由决策

* **Streamlit**：Web 可视化交互界面，支持可点击按钮交互

* **SQLite**：轻量级本地数据库，实现预约数据持久化

```
```