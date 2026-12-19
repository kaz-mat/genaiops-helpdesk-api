"""簡単な画面（Streamlit）。API を呼んで、チャットと規程への質問を試す
動かし方（API を起動したまま、別のターミナルで）:
    uv run --group ui streamlit run ui/streamlit_app.py
"""
import os

import httpx
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")   # 公開した API を使うときは、ここを変える

st.set_page_config(page_title="社内ヘルプデスク", page_icon="💬")
st.title("社内ヘルプデスク AI アシスタント")


def login(email: str, password: str) -> str | None:
    res = httpx.post(f"{API_URL}/auth/login", data={"username": email, "password": password}, timeout=30)
    if res.status_code != 200:
        st.sidebar.error("ログインできませんでした。メールアドレスとパスワードを確かめてください")
        return None
    return res.json()["access_token"]


def call_api(mode: str, question: str, token: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if mode == "ふつうのチャット":
        body = {"message": question, "conversation_id": st.session_state.get("conversation_id")}
        res = httpx.post(f"{API_URL}/chat", json=body, headers=headers, timeout=120)
    else:
        res = httpx.post(f"{API_URL}/ask", json={"question": question}, headers=headers, timeout=120)
    if res.status_code != 200:
        return {"answer": f"エラー {res.status_code}: {res.json().get('detail')}"}
    return res.json()


with st.sidebar:
    email = st.text_input("メールアドレス")
    password = st.text_input("パスワード", type="password")
    if st.button("ログイン"):
        st.session_state.token = login(email, password)
    if st.session_state.get("token"):
        st.success("ログインしています")

mode = st.radio("モード", ["ふつうのチャット", "規程に質問"], horizontal=True)
st.session_state.setdefault("history", [])
for role, text in st.session_state.history:            # これまでのやり取りを表示し直す
    st.chat_message(role).write(text)

if question := st.chat_input("質問を入力"):
    if not st.session_state.get("token"):
        st.warning("先に、左の欄からログインしてください")
        st.stop()
    st.chat_message("user").write(question)
    res = call_api(mode, question, st.session_state.token)
    st.chat_message("assistant").write(res["answer"])
    if res.get("conversation_id"):
        st.session_state.conversation_id = res["conversation_id"]   # 次の質問も、同じ会話の続きにする
    for i, s in enumerate(res.get("sources", []), 1):                # 規程に質問したときは、出典も見せる
        st.caption(f"[{i}] {s['document']}（近さ {s['score']}）: {s['text']}…")
    st.session_state.history += [("user", question), ("assistant", res["answer"])]
