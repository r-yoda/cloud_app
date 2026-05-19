import streamlit as st
import os
import azure.cognitiveservices.speech as speechsdk
from pydub import AudioSegment
import pyodbc
import json
from openai import AzureOpenAI
import openai
from dotenv import load_dotenv

# .envファイルを読み込む
load_dotenv()

# --- ページ設定 ---
st.set_page_config(page_title="ドキュメント検索チャットボット", layout="wide")
st.title("🎙️ ドキュメント検索チャットボット (音声対応)")

# --- 1. 音声文字起こし関数 ---
def transcribe_audio(uploaded_file):
    try:
        # 1. 音声フォーマットの標準化
        audio = AudioSegment.from_file(uploaded_file)
        audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)

        temp_wav = "standardized_audio.wav"
        audio.export(temp_wav, format="wav")

        # 2. Speech Serviceの設定
        speech_config = speechsdk.SpeechConfig(
            subscription=os.getenv("SPEECH_KEY"),
            region=os.getenv("SPEECH_REGION")
        )
        speech_config.speech_recognition_language = "ja-JP"

        # 沈黙と判断する時間を5秒に延長
        speech_config.set_property(speechsdk.PropertyId.Speech_SegmentationSilenceTimeoutMs, "5000")
        # 詳細出力（信頼度スコア取得用）
        speech_config.output_format = speechsdk.OutputFormat.Detailed

        audio_config = speechsdk.audio.AudioConfig(filename=temp_wav)
        recognizer = speechsdk.SpeechRecognizer(speech_config=speech_config, audio_config=audio_config)

        # 3. 文字起こし実行
        result = recognizer.recognize_once_async().get()

        # 4. 結果の処理
        if result.reason == speechsdk.ResultReason.RecognizedSpeech:
            details = json.loads(result.json)
            if 'NBest' in details and len(details['NBest']) > 0:
                confidence = details['NBest'][0].get('Confidence', 0.0)
            else:
                confidence = 0.0

            return {"text": result.text, "confidence": confidence, "success": True}

        elif result.reason == speechsdk.ResultReason.NoMatch:
            return {"success": False, "error": "音声が認識できませんでした。"}
        else:
            return {"success": False, "error": f"エラー: {result.reason}"}

    except Exception as e:
        return {"success": False, "error": f"プログラムエラー: {str(e)}"}

# --- 2. SQL Database 保存関数 ---
def save_to_db(text, confidence):
    server = os.getenv("DB_SERVER")
    database = os.getenv("DB_NAME")
    username = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")

    # Mac環境 (Homebrew) でのドライバのパス
    driver_path = '/opt/homebrew/lib/libmsodbcsql.18.dylib'

    # パスが存在するかチェック
    if not os.path.exists(driver_path):
        st.error(f"ドライバが見つかりません: {driver_path}\nbrew install msodbcsql18 を実行してください。")
        return False

    # 接続文字列（中括弧を二重にせず、直接パスを渡す書き方）
    conn_str = f'DRIVER={{{driver_path}}};SERVER={server};DATABASE={database};UID={username};PWD={password};Encrypt=yes;TrustServerCertificate=yes'

    try:
        # timeoutを長めに設定
        with pyodbc.connect(conn_str, timeout=15) as conn:
            with conn.cursor() as cursor:
                query = "INSERT INTO Documents (Content, Title) VALUES (?, ?)"
                cursor.execute(query, (text, f"Audio_Transcribed_Conf_{confidence:.2f}"))
                conn.commit()
                return True
    except Exception as e:
        st.error(f"DB保存エラー: {e}")
        return False

# --- 3. サイドバー：音声入力セクション ---
st.sidebar.header("🔈 音声文字起こし・登録")
audio_file = st.sidebar.file_uploader("音声ファイルをアップロード", type=['mp3', 'm4a', 'wav'])

if audio_file:
    if st.sidebar.button("文字起こし & DB登録を実行"):
        with st.sidebar:
            with st.spinner("処理中..."):
                res = transcribe_audio(audio_file)
                if res["success"]:
                    st.success(f"文字起こし成功！ (信頼度: {res['confidence']:.2f})")
                    st.text_area("認識されたテキスト:", value=res["text"], height=100)

                    # DBに保存
                    if save_to_db(res["text"], res["confidence"]):
                        st.success("データベースに保存しました。")
                else:
                    st.error(res["error"])

# --- 4. メインエリア：AIチャットセクション ---
st.header("💬 AIチャット")

# 1. まずクライアントを定義
client = AzureOpenAI(
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version="2024-02-15-preview"
)

# 2. DBから情報を取ってくる関数
def get_context_from_db():
    server = os.getenv("DB_SERVER")
    database = os.getenv("DB_NAME")
    username = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    driver_path = '/opt/homebrew/lib/libmsodbcsql.18.dylib'
    conn_str = f'DRIVER={{{driver_path}}};SERVER={server};DATABASE={database};UID={username};PWD={password};Encrypt=yes;TrustServerCertificate=yes'

    try:
        with pyodbc.connect(conn_str) as conn:
            with conn.cursor() as cursor:
                # 最新の5件を取得
                cursor.execute("SELECT TOP 5 Content FROM Documents ORDER BY CreatedAt DESC")
                rows = cursor.fetchall()
                return "\n".join([row[0] for row in rows])
    except Exception as e:
        st.error(f"コンテキスト取得エラー: {e}")
        return ""

# 3. 質問入力欄と回答処理
user_input = st.text_input("質問を入力してください（例：アナウンスの内容を教えて）")

if st.button("AIに質問する"):
    if user_input:
        try:
            with st.spinner("データベースを確認して回答を考えています..."):
                # DBから文字起こし内容を取得
                context = get_context_from_db()

                # AIへの指示（プロンプト）を組み立てる
                system_prompt = f"""
                あなたは、提供された【ドキュメント内容】に基づいて回答するアシスタントです。
                答えが【ドキュメント内容】に含まれていない場合は「わかりません」と答えてください。

                【ドキュメント内容】:
                {context}
                """

                # AIチャット実行
                response = client.chat.completions.create(
                    model=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME"),
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_input}
                    ],
                    timeout=30.0
                )
                st.subheader("AIからの回答")
                st.info(response.choices[0].message.content)
        except Exception as e:
            st.error(f"AIチャットエラー: {e}")
    else:
        st.warning("質問を入力してください。")