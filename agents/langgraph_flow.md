```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD
    %% 定义节点
    Start((开始)) --> Greeting
    
    %% 阶段1: 问候
    Greeting["👋 打招呼与引导<br>✋ 阻断点: 询问是否预约"] --> Router1{"🧠 LLM 路由判断"}
    Router1 -- "用户闲聊/无明确意图" --> Greeting
    Router1 -- "明确想预约" --> SelectSpec
    Router1 -- "明确拒绝" --> Cancelled
    
    %% 阶段2: 选科室
    SelectSpec["🏥 选择科室<br>✋ 阻断点: 展示科室列表"] --> Router2{"🧠 LLM 意图与信息提取"}
    Router2 -- "跑题拦截" --> SelectSpec
    Router2 -- "未识别出科室" --> SelectSpec
    Router2 -- "成功提取科室" --> SelectDoc
    
    %% 阶段3: 匹配医生 (无阻断，自动流转)
    SelectDoc["👨‍⚕️ 匹配医生<br>⚙️ 自动查库匹配"] --> SelectDate
    
    %% 阶段4: 选日期
    SelectDate["📅 选择日期<br>✋ 阻断点: 今天/明天"] --> Router3{"🧠 LLM 意图与信息提取"}
    Router3 -- "跑题拦截/未识别" --> SelectDate
    Router3 -- "成功提取日期" --> SelectSlot
    
    %% 阶段5: 选时间段
    SelectSlot["⏰ 选择时间段<br>✋ 阻断点: 展示24H时间列表"] --> Router4{"🧠 LLM 意图与信息提取"}
    Router4 -- "跑题拦截/未识别" --> SelectSlot
    Router4 -- "成功提取时间" --> Confirm
    
    %% 阶段6: 确认
    Confirm["✔️ 核对与确认<br>✋ 阻断点: 确认/改期/取消"] --> Router5{"🧠 LLM 路由判断"}
    Router5 -- "未听清/不确定" --> Confirm
    Router5 -- "想改时间" --> SelectSlot
    Router5 -- "取消预约" --> Cancelled
    Router5 -- "确认预约" --> CollectDetails
    
    %% 阶段7: 收集信息与结束
    CollectDetails["📝 收集患者信息<br>✋ 阻断点: 姓名 + 手机号"] --> Completed
    Completed["🎉 完成预约<br>💾 写入数据库生成预约号"] --> End((结束))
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