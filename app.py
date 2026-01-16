import streamlit as st
from openai import OpenAI
from duckduckgo_search import DDGS
import time

# ==========================================
# 1. 页面配置
# ==========================================
st.set_page_config(page_title="CineChat Agent", page_icon="🕵️", layout="wide")
st.title("🕵️ CineChat Agent: 全网实时电影侦探")
st.caption("Lv.4: Agent 演示 | AI 正在使用 DuckDuckGo 搜索实时互联网")


# ==========================================
# 2. 定义工具函数 (The 'Hands')
# ==========================================
def search_web(query):
    """
    这是 AI 的'手'。它负责去互联网上抓取信息。
    """
    with DDGS() as ddgs:
        # 搜索前 3 条结果
        results = list(ddgs.text(query, max_results=3))
        if results:
            # 把结果拼接成一段文本
            return "\n\n".join([f"来源: {r['title']}\n内容: {r['body']}" for r in results])
        else:
            return "未找到相关网络信息。"


# ==========================================
# 3. 侧边栏设置
# ==========================================
with st.sidebar:
    api_key = st.text_input("sk-fc9b9716682148a59139d461a7a49aed", type="password")
    st.info("💡 提示：试着问问 '最近上映的《...》票房多少？' 或 '昨天发生了什么电影新闻？'")
    if st.button("🗑️ 清空历史"):
        st.session_state.messages = []
        st.rerun()

# ==========================================
# 4. Agent 核心大脑 (The 'Brain')
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "我是联网版 CineChat。想知道最新的电影资讯吗？问我吧！"}]

# 显示历史消息
for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

if prompt := st.chat_input("输入问题..."):
    if not api_key:
        st.error("请输入 API Key")
        st.stop()

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")

    # 1. 用户提问
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.chat_message("user").write(prompt)

    # 2. 构造 System Prompt：教 AI 什么时候该用工具
    # 这里的关键是：我们约定了一个“暗号” —— SEARCH:
    agent_system_prompt = """
    你是一个拥有联网能力的电影助手。

    【思考逻辑】
    当用户问的问题涉及**最新资讯、实时票房、具体数据**（你如果不联网就不知道的事）时：
    请不要直接回答，而是输出且仅输出：SEARCH: 搜索关键词

    例如：
    用户：昨天上映的《沙丘2》票房如何？
    你：SEARCH: 沙丘2 最新票房数据

    当用户只是闲聊或问通用知识时：
    直接正常回答，不要输出 SEARCH:。
    """

    messages = [{"role": "system", "content": agent_system_prompt}] + st.session_state.messages

    # 3. 第一轮调用：AI 决定是否要搜索
    with st.chat_message("assistant"):
        message_placeholder = st.empty()

        # 先让 AI 思考
        response_1 = client.chat.completions.create(
            model="deepseek-chat",
            messages=messages,
            stream=False
        )
        ai_decision = response_1.choices[0].message.content

        # ==========================================
        # 4. Agent 分支判断 (The Router)
        # ==========================================
        if ai_decision.startswith("SEARCH:"):
            # A. 触发了工具调用
            search_query = ai_decision.replace("SEARCH:", "").strip()

            # UI 动效：显示正在搜索
            with st.status("🕵️ 正在检索互联网...", expanded=True) as status:
                st.write(f"🔍 正在搜索: {search_query}")

                # --- 执行 Python 函数 ---
                search_result = search_web(search_query)
                # -----------------------

                st.write("✅ 搜索完成，正在阅读结果...")
                time.sleep(1)  # 假装读得很快
                status.update(label="检索完成！", state="complete", expanded=False)

            # B. 第二轮调用：把搜索结果喂回给 AI，让它总结
            final_system_prompt = f"""
            你刚才使用了搜索引擎。
            【搜索结果】：
            {search_result}

            请根据上面的搜索结果，回答用户的问题：{prompt}。
            如果搜索结果里没有答案，请诚实告知。
            """

            # 生成最终回答
            stream = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "system", "content": final_system_prompt}],  # 这里简化了，只发结果
                stream=True
            )
            response_text = message_placeholder.write_stream(stream)

        else:
            # C. 没有触发工具，直接就是普通回答
            message_placeholder.markdown(ai_decision)
            response_text = ai_decision

    # 保存最终回答
    st.session_state.messages.append({"role": "assistant", "content": response_text})