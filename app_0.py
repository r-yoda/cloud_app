import streamlit as st
import os
from openai import AzureOpenAI
import openai # エラーハンドリング用
from dotenv import load_dotenv

# .env読み込み
load_dotenv()

st.set_page_config(page_title="検証用Streamlitアプリ", layout="wide")
st.title("📄 ドキュメント検証用チャットボット")

# --- サイドメニュー：ファイルアップロード機能 ---
st.sidebar.header("設定")
uploaded_file = st.sidebar.file_uploader("テキストファイルをアップロード", type=['txt'])

file_content = ""
if uploaded_file is not None:
    # ファイルをテキストとして読み込む
    file_content = uploaded_file.read().decode("utf-8")
    st.sidebar.success("ファイルの読み込みに成功しました！")
    with st.sidebar.expander("ファイルの中身を確認"):
        st.write(file_content)

# --- Azure OpenAI クライアントの初期化 ---
client = AzureOpenAI(
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version="2024-02-15-preview"
)

# --- メインUI：レスポンス表示機能 ---
user_input = st.text_input("質問を入力してください")

if st.button("送信"):
    if user_input:
        # プロンプトの構築（ファイル内容があればコンテキストとして追加）
        system_message = "あなたは親切なアシスタントです。"
        if file_content:
            system_message += f"\n以下のドキュメントの内容に基づいて回答してください：\n{file_content}"

        try:
            # API呼び出し（タイムアウト設定を追加）
            with st.spinner("AIが考え中..."):
                response = client.chat.completions.create(
                    model=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME"),
                    messages=[
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_input}
                    ],
                    timeout=30.0 # 理解ポイント：タイムアウト対応（30秒）
                )

            # 結果表示
            st.subheader("AIからのレスポンス")
            st.write(response.choices[0].message.content)

        # --- エラーハンドリング（理解ポイント） ---
        except openai.APITimeoutError:
            st.error("API呼び出しがタイムアウトしました。しばらく待ってから再度お試しください。")
        except openai.APIConnectionError:
            st.error("APIへの接続に失敗しました。ネットワーク設定やエンドポイントを確認してください。")
        except openai.AuthenticationError:
            st.error("APIキーの認証に失敗しました。.envファイルを確認してください。")
        except Exception as e:
            st.error(f"予期せぬエラーが発生しました: {e}")

    else:
        st.warning("質問を入力してください。")