# helpdesk-api（スタート地点）

このコースで育てる題材アプリ（架空の会社「みらい商事」の社内ヘルプデスク AI アシスタントの API）の、スタート地点のコードです。
チャット・会話の履歴・ログインと利用制限・社内規程に答える RAG・道具を使うアシスタント・テスト・簡単な画面までがそろっています。
データベースは SQLite、RAG の検索は NumPy で全件と比べる方式、資料の取り込みは BackgroundTasks です（このコースで、本番の形に育てていきます）。

## 動かし方
1. このフォルダを、OneDrive などの同期フォルダの外の作業フォルダ（Windows は ~\handson\genaiops\helpdesk-api、Mac は ~/handson/genaiops/helpdesk-api）に置く
2. `.env.example` をコピーして `.env` を作り、自分の値を入れる（GEMINI_API_KEY と JWT_SECRET。JWT_SECRET は32文字以上のでたらめな文字。作り方は準備の手順書「環境を準備しよう」）。**.env は Git やチャットに入れない**
3. `uv sync` でライブラリを入れる（.venv が作られる）
4. `uv run pytest` でテストが通ることを確かめる
5. `uv run fastapi dev app/main.py` で起動し、http://127.0.0.1:8000/docs を開く

- ライブラリのバージョンは pyproject.toml と uv.lock で固定しています。
- 資料（docs/）・問い合わせ・会話は、すべて架空のものです。
