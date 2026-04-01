"""基于 LangGraph 的预约挂号智能体，驱动对话流程。"""

import os
from typing import TypedDict, List, Optional
from datetime import datetime

from langgraph.graph import StateGraph, END
from openai import OpenAI
from dotenv import load_dotenv
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command

from services.doctor_service import get_specialities_list, get_doctor_info, generate_time_slots
from services.booking_service import confirm_booking

load_dotenv()

client = OpenAI(
    api_key=os.environ['DEEPSEEK_API'],
    base_url=os.environ['DEEPSEEK_URL']
)

deepseek_model = os.environ['DEEPSEEK_MODEL']

class BookingState(TypedDict):
    """预约对话的状态"""
    messages: List[dict]
    stage: str  # greeting, select_speciality, select_doctor, select_slot, confirm, completed
    selected_speciality: Optional[str]
    selected_doctor: Optional[dict]
    selected_date: Optional[str]
    selected_slot: Optional[str]
    customer_name: Optional[str]
    customer_phone: Optional[str]
    booking_id: Optional[str]
    available_options: List[str]  # 用于 UI 可点击选项
    last_interrupt_message: Optional[str]


def create_initial_state():
    """创建对话初始状态"""
    return {
        "messages": [],
        "stage": "greeting",
        "selected_speciality": None,
        "selected_doctor": None,
        "selected_date": None,
        "selected_slot": None,
        "customer_name": None,
        "customer_phone": None,
        "booking_id": None,
        "available_options": []
    }


def call_llm(
    system_prompt: str,
    user_prompt: str,
    *,
    model: str = deepseek_model,
    temperature: float = 0,
    max_tokens: int = 50,
) -> str:
    """集中处理所有 LLM 调用"""
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        print(f"LLM response: {response.choices[0].message.content.strip()}")
        return response
    except Exception as e:
        print(f"LLM 调用错误: {e}")
        return ""


def is_message_on_topic(
    conversation_snippet: str,
    current_stage: str,
    k: int = 4
) -> bool:
    """护栏：判断对话是否与医院预约挂号相关"""
    if not conversation_snippet:
        return True

    stage_context = {
        "greeting": "预约挂号",
        "select_speciality": "选择就诊科室",
        "select_doctor": "选择医生",
        "select_date": "选择就诊日期",
        "select_slot": "选择就诊时间段",
        "confirm": "确认预约信息",
        "collect_details": "收集患者个人信息",
    }

    context = stage_context.get(current_stage, "预约挂号")

    try:
        response = call_llm(
            system_prompt="""你是一个医院预约系统的意图分类器。
            判断对话是否与预约挂号、选择科室/医生、或讨论健康不适症状有关。
            
            只能回复：
            - 'yes' → 如果用户在讨论医疗话题、症状、医生或预约细节。
            - 'no' → 如果用户在讨论完全无关的话题，如政治、体育、娱乐、金融或日常闲聊。
            
            不要解释。只返回 'yes' 或 'no'。""",
            user_prompt=f"""当前阶段上下文: {context}

近期对话:
{conversation_snippet}

这段对话是否与在医院预约挂号相关？""",
            max_tokens=5
        )

        result = response.choices[0].message.content.strip().lower()
        return result == "yes"

    except Exception as e:
        print(f"⚠️ 主题检查错误: {e}。放行该消息。")
        return True


VALID_ROUTES_PER_STAGE = {
    "greeting": {"greeting", "select_speciality", "cancelled"},
    "select_speciality": {"select_speciality", "select_doctor"},
    "select_doctor": {"select_date"},
    "select_date": {"select_date", "select_slot"},
    "select_slot": {"select_slot", "confirm"},
    "confirm": {"confirm", "collect_details", "cancelled", "select_slot"},
    "collect_details": {"collect_details", "completed"}
}


def llm_router(state: BookingState, k=4) -> str:
    """基于用户意图进行路由，同时执行护栏逻辑"""
    current_stage = state.get("stage", "greeting")
    messages = state.get("messages", [])
    recent_messages = messages[-k:]
    conversation_snippet = "\n".join(
        f"{'用户' if m['role']=='user' else '助手'}: {m['content']}"
        for m in recent_messages
    )

    # ===== 状态绕过 =====
    if current_stage == "select_speciality" and state.get("selected_speciality"):
        print(f"状态绕过: 已选科室 '{state['selected_speciality']}'。跳转至选医生。")
        return "select_doctor"

    if current_stage == "select_date" and state.get("selected_date"):
        return "select_slot"

    if current_stage == "select_slot" and state.get("selected_slot"):
        return "confirm"

    # ===== 护栏：跑题检测 =====
    if state["messages"] and not is_message_on_topic(conversation_snippet, current_stage, k=k):
        try:
            response = call_llm(
                system_prompt="""你是一个友好的医院导诊助手。
                当用户问无关话题时，礼貌拒绝并引导回预约。
                保持在1-2句话。温暖且有帮助。""",
                user_prompt=f"""用户问了无关话题: "{conversation_snippet}"
                生成一个礼貌拒绝并询问是否继续预约的回复。""",
                max_tokens=50
            )
            off_topic_response = response.choices[0].message.content.strip()
        except:
            off_topic_response = "抱歉，我主要负责医院预约挂号服务。请问您需要继续预约吗？"

        state["messages"].append({
            "role": "assistant",
            "content": off_topic_response
        })
        return current_stage

    # ===== 路由逻辑 =====
    routing_prompts = {
        "greeting": f"""分析对话:
        {conversation_snippet}
        
        用户想要预约挂号或继续预约流程吗？
        只能回复：
        - 'select_speciality' 如果他们想预约或开始流程。
        - 'cancelled' 如果他们明确想停止。
        - 'greeting' 如果他们只是打招呼或没有明确意图。""",

        "select_speciality": f"""分析对话:
        {conversation_snippet}
        
        是否已经成功识别或从可用列表中选择了就诊科室？
        (当前状态中的科室: {state['selected_speciality'] or '无'})
        
        只能回复：'select_doctor' 如果已选择，'select_speciality' 如果还不清楚。""",

        "select_date": f"""分析对话:
        {conversation_snippet}
        
        是否已经选择了就诊日期？
        (当前状态中的日期: {state['selected_date'] or '无'})
        
        只能回复：'select_slot' 如果已选择，'select_date' 如果还不清楚。""",

        "select_slot": f"""分析对话:
        {conversation_snippet}
        
        是否已经选择了具体的就诊时间段？
        (当前状态中的时间段: {state['selected_slot'] or '无'})
        
        只能回复：'confirm' 如果已选择，'select_slot' 如果还不清楚。""",

        "confirm": f"""分析用户的回复: "{conversation_snippet}"
                    用户确认要预约这个号吗？
                    只能回复：
                    - 'collect_details' 如果他们说好、确认、没问题。
                    - 'cancelled' 如果他们说不要了、取消、先不挂了。
                    - 'select_slot' 如果他们想改时间或重新选时间段。
                    - 'confirm' 如果不清楚需要再问一次。"""
    }

    if current_stage not in routing_prompts:
        return current_stage

    try:
        response = call_llm(
            system_prompt="你是一个对话AI路由专家。总是只回复确切的路由名称，不要加任何标点符号。",
            user_prompt=routing_prompts[current_stage],
            max_tokens=20
        )
        route = response.choices[0].message.content.strip().lower().replace("'", "").replace('"', "").strip()
        print(f"路由决策: {route}")
    except Exception as e:
        print(f"⚠️ 路由错误: {e}。默认返回 {current_stage}")
        return current_stage

    valid_routes = VALID_ROUTES_PER_STAGE.get(current_stage, {current_stage})

    if route not in valid_routes:
        print(f"⚠️ 无效路由 '{route}' 对于阶段 '{current_stage}'。有效: {valid_routes}。默认返回 '{current_stage}'")
        return current_stage

    return route


def greeting_node(state: BookingState) -> BookingState:
    """问候用户并暂停以查看是否需要挂号"""
    state["stage"] = "greeting"
    msg = "👋 您好，欢迎来到仁和诊所！请问需要预约挂号吗？"

    if state["messages"] and state["messages"][-1]["role"] == "user":
        conversation_snippet = "\n".join(
            f"{'用户' if m['role']=='user' else '助手'}: {m['content']}"
            for m in state["messages"][-2:]
        )
        try:
            response = call_llm(
                system_prompt="""你是仁和诊所的友好导诊助手。
                自然回应用户的问候，并询问是否需要预约挂号。
                保持在1句话。""",
                user_prompt=f"近期对话:\n{conversation_snippet}\n助手:",
                max_tokens=50
            )
            llm_msg = response.choices[0].message.content.strip()
            if llm_msg:
                msg = llm_msg
        except:
            pass

    if not state["messages"] or state["messages"][-1]["role"] != "assistant":
        state["messages"].append({
            "role": "assistant",
            "content": msg,
            "options": ["预约挂号"]
        })

    user_input = interrupt({
        "role": "assistant",
        "content": msg,
        "available_options": ["预约挂号"]
    })
    state["messages"].append({"role": "user", "content": user_input})
    return state


def select_speciality_node(state: BookingState) -> BookingState:
    """处理科室选择"""
    state["stage"] = "select_speciality"
    specialities = get_specialities_list()
    msg = "请选择您要挂号的科室："

    last_msg = state["messages"][-1]["content"] if state["messages"] else ""
    if last_msg != msg and "无法识别" not in last_msg:
        state["messages"].append({
            "role": "assistant",
            "content": msg,
            "options": specialities
        })

    raw_user_input = interrupt({
        "role": "assistant",
        "content": msg,
        "available_options": specialities
    })

    prompt = f"""从以下内容中提取就诊科室: "{raw_user_input}"
    可选科室: {', '.join(specialities)}
    只能返回列表中的确切名称或 "UNKNOWN"。"""

    try:
        response = call_llm(
            system_prompt="你负责从消息中提取信息。",
            user_prompt=prompt,
            max_tokens=30
        )
        extracted = response.choices[0].message.content.strip()

        selected = None
        for spec in specialities:
            if spec in extracted or extracted in spec:
                selected = spec
                break

        if selected:
            state["selected_speciality"] = selected
            state["messages"].append({"role": "user", "content": raw_user_input})
        else:
            state["messages"].append({
                "role": "assistant",
                "content": f"抱歉，无法识别该科室。请从以下列表中选择：{', '.join(specialities)}"
            })
    except Exception as e:
        print(f"提取错误: {e}")

    return state


def select_doctor_node(state: BookingState) -> BookingState:
    """识别医生并进入选日期环节"""
    speciality = state["selected_speciality"]
    doctor = get_doctor_info(speciality)

    if not doctor:
        state["messages"].append({
            "role": "assistant",
            "content": "抱歉，该科室暂无出诊医生。请重新选择科室。"
        })
        state["stage"] = "select_speciality"
        return state

    state["selected_doctor"] = doctor
    state["stage"] = "select_date"
    return state


def select_date_node(state: BookingState) -> BookingState:
    """处理日期选择"""
    state["stage"] = "select_date"
    doctor = state["selected_doctor"]

    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now().replace(day=datetime.now().day + 1)).strftime("%Y-%m-%d")
    available_dates = ["今天", "明天"]

    title = f"为您匹配到{state['selected_speciality']}：{doctor['doctor_name']}。请问您想哪天来看诊？目前可约今天（{today}）和明天（{tomorrow}）。"
    if not state["messages"] or state["messages"][-1]["content"] != title:
        state["messages"].append({
            "role": "assistant",
            "content": title,
            "options": available_dates
        })
    raw_user_input = interrupt({
        "role": "assistant",
        "content": title,
        "available_options": available_dates
    })

    prompt = f"""从以下内容中提取日期: "{raw_user_input}"
    相对日期参考: 今天是 {today}, 明天是 {tomorrow}。
    只能返回 YYYY-MM-DD 格式的日期或 "UNKNOWN"。"""

    try:
        response = call_llm(
            system_prompt="你负责从消息中提取日期。",
            user_prompt=prompt,
            max_tokens=20
        )
        extracted = response.choices[0].message.content.strip()

        if "今天" in raw_user_input:
            selected = today
        elif "明天" in raw_user_input:
            selected = tomorrow
        else:
            selected = extracted if extracted != "UNKNOWN" else None

        if selected:
            state["selected_date"] = selected
            state["messages"].append({"role": "user", "content": raw_user_input})
        else:
            state["messages"].append({
                "role": "assistant",
                "content": "抱歉，没能理解您说的日期。请问是约今天还是明天呢？"
            })
    except Exception as e:
        print(f"日期提取错误: {e}")

    return state


def select_slot_node(state: BookingState) -> BookingState:
    """处理时间段选择"""
    state["stage"] = "select_slot"
    doctor = state["selected_doctor"]
    available_slots = generate_time_slots(doctor["office_timing"])

    message = f"请选择就诊时间段：{', '.join(available_slots)}"

    if state["messages"][-1]["content"] != message:
        state["messages"].append({
            "role": "assistant",
            "content": message,
            "options": available_slots
        })

    raw_user_input = interrupt({
        "role": "assistant",
        "content": message,
        "available_options": available_slots
    })

    prompt = f"""从以下内容中提取时间段: "{raw_user_input}"
    可选时间段: {', '.join(available_slots)}
    只能返回确切的时间段或 "UNKNOWN"。"""

    try:
        response = call_llm(
            system_prompt="你负责从消息中提取时间段。",
            user_prompt=prompt,
            max_tokens=20
        )
        extracted = response.choices[0].message.content.strip()

        selected = next((s for s in available_slots if s in extracted), None)

        if selected:
            state["selected_slot"] = selected
            state["messages"].append({"role": "user", "content": raw_user_input})
        else:
            state["messages"].append({
                "role": "assistant",
                "content": "没听清，请问您要选哪个时间段？"
            })
    except Exception as e:
        print(f"时间段提取错误: {e}")

    return state


def confirm_node(state: BookingState) -> BookingState:
    """处理确认阶段"""
    state["stage"] = "confirm"
    doctor = state["selected_doctor"]
    slot = state["selected_slot"]
    date = state["selected_date"] or "今天"

    message = f"""请核对您的预约信息：

**科室：** {doctor['speciality']}
**医生：** {doctor['doctor_name']}
**日期：** {date}
**时间：** {slot}

请问确认预约吗？"""

    options = ["确认", "取消", "重新选时间"]

    if not state["messages"] or state["messages"][-1].get("content") != message:
        state["messages"].append({
            "role": "assistant",
            "content": message,
            "options": options
        })

    user_choice = interrupt({
        "role": "assistant",
        "content": message,
        "available_options": options
    })

    state["messages"].append({
        "role": "user",
        "content": user_choice
    })

    return state


def collect_details_node(state: BookingState) -> BookingState:
    """在最终预约前收集患者信息"""

    msg_name = "请输入您的姓名："
    if state["messages"][-1]["content"] != msg_name:
        state["messages"].append({"role": "assistant", "content": msg_name})
    name = interrupt(msg_name)
    state["messages"].append({"role": "user", "content": name})

    msg_phone = "请输入您的手机号码："
    if state["messages"][-1]["content"] != msg_phone:
        state["messages"].append({"role": "assistant", "content": msg_phone})
    phone = interrupt(msg_phone)
    state["messages"].append({"role": "user", "content": phone})

    state["customer_name"] = name
    state["customer_phone"] = phone
    state["stage"] = "completed"

    return state


def completed_node(state: BookingState) -> BookingState:
    """最终确定预约并插入数据库"""
    state["stage"] = "completed"
    doctor = state["selected_doctor"]
    slot = state["selected_slot"]
    date = state["selected_date"]
    name = state["customer_name"]
    phone = state["customer_phone"]

    booking_id = confirm_booking(
        doctor_id=doctor["doctor_id"],
        customer_name=name,
        customer_phone=phone,
        time_slot=slot,
        appointment_date=date
    )

    state["booking_id"] = booking_id

    message = f"""✅ 预约挂号成功！

                **预约号：** {booking_id}
                **医生：** {doctor['doctor_name']} ({doctor['speciality']})
                **日期：** {date}
                **时间：** {slot}

                感谢您选择仁和诊所，请按时就诊。"""

    state["messages"].append({
        "role": "assistant",
        "content": message
    })

    state["available_options"] = []
    state["stage"] = "completed"

    return state


def cancelled_node(state: BookingState) -> BookingState:
    """处理取消预约"""
    state["messages"].append({
        "role": "assistant",
        "content": "好的，感谢您的咨询。如需预约请发送“你好”重新开始。",
        "options": ["重新预约"]
    })

    state["available_options"] = ["重新预约"]
    state["stage"] = "cancelled"

    return state


def build_booking_graph():
    workflow = StateGraph(BookingState)

    workflow.add_node("greeting", greeting_node)
    workflow.add_node("select_speciality", select_speciality_node)
    workflow.add_node("select_doctor", select_doctor_node)
    workflow.add_node("select_date", select_date_node)
    workflow.add_node("select_slot", select_slot_node)
    workflow.add_node("confirm", confirm_node)
    workflow.add_node("collect_details", collect_details_node)
    workflow.add_node("completed", completed_node)
    workflow.add_node("cancelled", cancelled_node)

    workflow.set_entry_point("greeting")

    workflow.add_conditional_edges("greeting", llm_router, {"greeting": "greeting", "select_speciality": "select_speciality", "cancelled": "cancelled"})
    workflow.add_conditional_edges("select_speciality", llm_router, {"select_speciality": "select_speciality", "select_doctor": "select_doctor"})
    workflow.add_edge("select_doctor", "select_date")
    workflow.add_conditional_edges("select_date", llm_router, {"select_date": "select_date", "select_slot": "select_slot"})
    workflow.add_conditional_edges("select_slot", llm_router, {"select_slot": "select_slot", "confirm": "confirm"})
    workflow.add_conditional_edges("confirm", llm_router, {"confirm": "confirm", "collect_details": "collect_details", "cancelled": "cancelled", "select_slot": "select_slot"})
    workflow.add_edge("collect_details", "completed")

    workflow.add_edge("completed", END)
    workflow.add_edge("cancelled", END)

    return workflow.compile(checkpointer=MemorySaver())

booking_graph = build_booking_graph()


def process_message(state: BookingState, user_message: str, thread_id: str = "default_session") -> BookingState:
    """处理用户消息通过预约图"""
    config = {"configurable": {"thread_id": thread_id}}

    current_state = booking_graph.get_state(config)

    if current_state.tasks and current_state.tasks[0].interrupts:
        result = booking_graph.invoke(Command(resume=user_message), config=config)
    else:
        if user_message.lower() not in ["hi", "你好"] or state["messages"]:
            if not state["messages"] or state["messages"][-1].get("content") != user_message:
                state["messages"].append({
                    "role": "user",
                    "content": user_message
                })
        result = booking_graph.invoke(state, config=config)

    snapshot = booking_graph.get_state(config)
    if snapshot.tasks and snapshot.tasks[0].interrupts:
        interrupt_value = snapshot.tasks[0].interrupts[0].value

        msg_content = ""
        options = []
        if isinstance(interrupt_value, dict):
            msg_content = interrupt_value.get("content", "")
            options = interrupt_value.get("available_options", [])
        else:
            msg_content = str(interrupt_value)

        if msg_content:
            last_msg_content = result["messages"][-1].get("content", "") if result["messages"] else ""
            if last_msg_content != msg_content:
                result["messages"].append({
                    "role": "assistant",
                    "content": msg_content,
                    "options": options
                })
            else:
                result["messages"][-1]["options"] = options

        result["available_options"] = options
    else:
        if "available_options" not in result:
            result["available_options"] = []
    
    return result