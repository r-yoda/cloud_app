# クラウドアプリケーション構築

## 目次
- [概要](#概要)
- [使用技術](#使用技術)
- [ディレクトリ構成](#ディレクトリ構成)
- [使用したライブラリ](#使用したライブラリ)
- [1.システム構成図](#1システム構成図)
- [2.環境構築](#2環境構築)
- [3.ローカル環境の準備](#3ローカル環境の準備)
- [4.コード説明](#4コード説明)
- [5.アプリケーションの起動](#5アプリケーションの起動)
- [6.主な機能](#6主な機能)
- [トラブルシューティング](#トラブルシューティング)


## 概要
ここでは、まずアップロードされた音声ファイルを文字起こししデータベースに格納する。<br>
次に格納されたデータをAIが参照し、質問に答えるシステムを構築している

## 使用技術
<img src="https://img.shields.io/badge/-Python-F2C63C?logo=python&style=for-the-badge" alt="Python">
<img src="https://img.shields.io/badge/-Azure-0078D4?logo=microsoft-azure&style=for-the-badge" alt="Azure">
<img src="https://img.shields.io/badge/-Streamlit-F4B4B?logo=streamlit&style=for-the-badge" alt="Streamlit">
<img src="https://img.shields.io/badge/-GitHub-181717?logo=github&style=for-the-badge" alt="GitHub">


## ディレクトリ構成

```

.
└── cloud_app
    ├── README.md
    ├── config
    │    ├── __init__.py
    │    └── settings.py
    ├── modules
    ├── venv
    │    └──(略)
    ├── .env
    ├── .env.sample
    ├── .gitignore
    ├── app.py
    └── requirements.txt

```

<br>

隠しファイル・フォルダは`command + shift + .`で確認できます

以下ののテキストを`.gitignore`にコピーしてください

```

.env
venv/
__pycache__/

```

## 使用したライブラリ

`requirements.txt`にコピーしてください

```

azure-identity
numpy
openai
pyodbc
pandas
python-dotenv
pydub
requests
sqlalchemy
streamlit
streamlit-option-menu

```
<br>

ターミナル上で以下のコマンドを実行

```
pip install -r requirements.txt
```

これで最新版がダウンロードされます

<br>

## 1.システム構成図

- Azure OpenAI Service : GPTモデルによる自然言語応答の生成

- Azure SQL Database / SQL Database Server : 文字起こしされたテキストデータの蓄積

- Azure Speech Service : 音声ファイルから日本語テキストへの高精度な変換

- Streamlit : PythonベースのWebユーザーインタフェース

```mermaid
architecture-beta
    group app_ui(server)[App Layer]
    group ai_services(cloud)[Azure Service]
    group storage(database)[Data Layer] in ai_services

    service web(internet)[User]

    service streamlit(server)[Streamlit] in app_ui

    service speech(cloud)[Speech Service] in ai_services
    service oai(cloud)[OpenAI Service] in ai_services

    service db(database)[SQL Database] in storage
    service dbs(database)[SQL Database Server] in storage


    web:R <--> L:streamlit
    streamlit:B --> T:db
    streamlit:B --> T:speech
    streamlit:R <--> L:oai
    oai:B --> T:db
    speech:R --> L:db
    db:R -- L:dbs
```

## 2.環境構築

### Azure Portalで作業を行います

### &#9312; Azure OpenAI Service

- リソースの作成

    - リソースグループはrgから始まる自身のもの

    - そのほかの設定は特になし

- 作成後、Foundryポータルに移動

    - モデルのデプロイ（gpt-4o）

- エンドポイントとAPIキーの確認

### &#9313; SQL Database Server & Azure SQL Database

1. SQL Databaseを選択

    - リソースグループはrgから始まる自身のもの

    - サーバーの新規作成

        - SQL認証を使用するに設定する

    - ~~コンピューティングとストレージの項目を<mark>汎用目的・サーバーレス</mark>に設定する~~

        - サーバー設定を、使っていない時は料金が増えない設定にしていたのに増えていたので、調査中です。

    - ワークロード環境：運用 / バックアップストレージの冗長性：ローカル

2. ファイヤウォール設定

    - パブリックネットワークを「選択されたネットワーク」に変更

    - ファイアウォール規則で「＋クライアントIPv4アドレスを追加」を押すと自動的に追加される

- データベースの作成

- 認証方式 : SQL認証の有効化

- テーブルの作成 :

    - SQL Server Management Studio(SSMS)がMacでは使えないので、Azure SQL Databaseの左項目のクエリエディタを使用していきます

    - 新しいクエリを作成 → 以下のコードをコピペ → Run

```SQL:テーブル作成

-- もしテーブルが存在していなければ作成する
IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Documents]') AND type in (N'U'))
BEGIN
    CREATE TABLE [dbo].[Documents] (
        [ID] INT IDENTITY(1,1) PRIMARY KEY,
        [Content] NVARCHAR(MAX) NOT NULL,
        [Title] NVARCHAR(200),
        [CreatedAt] DATETIME DEFAULT GETDATE()
    );
END

```

### &#9314; Azure Speech Service

- もしかしたら「音声」という名前になっているかもしれません

- リソースの作成

    - 設定は特になし

- APIキーとリージョンの確認

## 3.ローカル環境の準備

### 必須ツール

- Python3.9以上

- FFmpeg : 音声フォーマット変換

### 仮想環境の作成と有効化

ターミナルで以下を実行してください<br>
`python3 -m venv venv`<br>
`source venv/bin/activate`

### ODBCドライバの設定

1. インストール：`brew install msodbcsql17`

1. 環境変数の設定：`~/.zshrc`に書き込みます

    - .zshrcを開きます：`nano ~/.zshrc`

    - 以下のコードを追記してください

        - Apple Silicon(M1/M2/M3/･･･)の場合：<br>
        `export DYLD_LIBRARY_PATH=/opt/homebrew/lib:$DYLD_LIBRARY_PATH`

        - Intel Macの場合：<br>
        `export DYLD_LIBRARY_PATH=/usr/local/lib:$DYLD_LIBRARY_PATH`

        - P.S.：Apple SiliconかIntel Macかは `左上のリンゴマーク → このMacについて → チップ`で確認できます

    - `control + O(オー)`を押し、`Enter`で保存、`control + X`で閉じる

    - 設定を保存：`source ~/.zshrc`

### 環境変数の設定

- プロジェクトルートに`.env`を作成し以下の情報を入力

```text:.env
AZURE_OPENAI_ENDPOINT=あなたのエンドポイント
AZURE_OPENAI_API_KEY=あなたのキー
AZURE_OPENAI_DEPLOYMENT_NAME=デプロイ名

DB_SERVER=サーバー名.database.windows.net
DB_NAME=データベース名
DB_USER=ユーザー名
DB_PASSWORD=パスワード

SPEECH_KEY=Speechキー
SPEECH_REGION=japaneast
```

[2.環境構築](#2環境構築)にて出てきたAPIキーやエンドポイントなどをここに記載していく

## 4.コード説明

app.pyにコメントアウトしてあるのでそれを確認してください

## 5.アプリケーションの起動

諸々のコーディングが終わった後にターミナルで以下のコマンドを実行<br>

```Bash:
python3 -m streamlit run ファイル名.py
```

## 6.主な機能

### &#9312; 音声文字起こし : MP3/M4A/WAVファイルをアップロードし、16kHzモノラルWAVに自動変換して文字起こし

### &#9313; DB連携 : 文字起こし結果と信頼度スコアをAzure SQL Databaseへ自動保存

### &#9314; AIチャット : 登録したドキュメントや音声の内容について、GPTモデルと対話可能

## トラブルシューティング

- Azure Serverを作成する際、コンピューティングとストレージの項目を設定（汎用目的、サーバーレス）にし忘れる

    - 対策：

        - すぐ終わる作業であれば続行し、終わった後に削除（目安：1日）

        - 終わらない場合は新しく作り、正しい設定をする

    - Hyper scale・サーバーレスの設定だと作成した次の日には2000円超えていました。

<br>

- わからないことをWebの記事を参考にして対処しようとすると時々詰まる<br>
    例：コードにpipがあるけど実はpip3じゃないと動かない

    - 対策：

        - 自身の環境をごちゃごちゃにする前にGeminiに聞く

        - 記事の最終更新日・投稿日を確認する