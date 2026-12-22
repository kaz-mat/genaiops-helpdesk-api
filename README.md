# helpdesk-api（第8章の完成形: 評価の回帰テストと CI）

このコースで育てる題材アプリ（架空の会社「みらい商事」の社内ヘルプデスク AI アシスタントの API）の、第8章を終えたときのコードです。
チャット・会話の履歴・ログインと利用制限・社内規程に答える RAG・道具を使うアシスタント・テスト・簡単な画面までがそろっています。
第2章で、データベースを SQLite から PostgreSQL（Docker Compose または Neon）に移し、テーブルの変更を Alembic のマイグレーションで管理する形にしました。
第3章で、埋め込みを pgvector の vector 型の列に保存し、近い順の検索をデータベースに任せる形（HNSW のインデックスつき）にしました。
第4章で、資料の取り込みを BackgroundTasks からジョブキュー（Procrastinate。ジョブも PostgreSQL に置く）に移し、別のプロセスのワーカーが動かす形にしました（再試行・冪等）。
第5章で、ログを JSON にして trace_id を付け、OpenTelemetry のトレースを Phoenix に送る形にしました（ツール・検索・ジョブまで1本のトレース）。
第6章で、呼び出しごとの費用を料金表（app/costs.py）から計算して記録し、日ごと・利用者ごとの集計（/usage/daily）と、1日の費用の上限（DAILY_COST_LIMIT_USD）を足しました。
第7章で、評価データ（evaluation/dataset.json）・コードの判定・判定役（evaluation/judge.py）・判定役の確かめ（evaluation/agreement.py）を足しました。
- 評価: `uv run python -m evaluation.run --judge`（20問。間を空けるので数分かかる）→ evaluation/results.json
- 判定役の確かめ: `uv run python -m evaluation.agreement`
第8章で、評価を pytest の回帰テスト（tests/eval。答えが決まっている判定だけ）にし、GitHub Actions で回すようにしました。
- PR ごと: .github/workflows/test.yml（GitHub の Secrets に GEMINI_API_KEY を登録すると、評価のテストも動く）
- 判定役の評価（手で起動）: .github/workflows/eval.yml（N 回の平均を evaluation/baseline.json の基準値と比べる）
- 自分の PC で評価のテストを動かす: テスト専用のデータベースを作り（`docker compose exec db createdb -U helpdesk helpdesk_test`）、`.env` に `TEST_DATABASE_URL=postgresql+psycopg://helpdesk:helpdesk@localhost:5432/helpdesk_test` を書いて `uv run pytest -m eval`
- 検索の確かめ: `uv run python scripts/make_practice_chunks.py`（練習用の断片 20,000 件）→ `uv run python scripts/search_check.py`。終わったら `uv run python scripts/make_practice_chunks.py --delete` で片付ける

## 動かし方
1. このフォルダを、OneDrive などの同期フォルダの外の作業フォルダ（Windows は ~\handson\genaiops\helpdesk-api、Mac は ~/handson/genaiops/helpdesk-api）に置く
2. `.env.example` をコピーして `.env` を作り、自分の値を入れる（GEMINI_API_KEY と JWT_SECRET。JWT_SECRET は32文字以上のでたらめな文字。作り方は準備の手順書「環境を準備しよう」）。**.env は Git やチャットに入れない**
3. `docker compose up -d` で PostgreSQL を起動する（Neon を使うときは、.env の DATABASE_URL を Neon の接続文字列にする）
4. `uv sync` でライブラリを入れる（.venv が作られる）
5. `uv run alembic upgrade head` でテーブルを作る
6. `uv run pytest` でテストが通ることを確かめる（テストはメモリの中の SQLite を使う）
7. `uv run fastapi dev app/main.py` で起動し、http://127.0.0.1:8000/docs を開く
8. （トレースを見るとき）別のターミナルで Phoenix を起動する: Windows は `$env:PHOENIX_HOST="127.0.0.1"; uvx --from arize-phoenix==20.21.2 phoenix serve`、Mac は `PHOENIX_HOST=127.0.0.1 uvx --from arize-phoenix==20.21.2 phoenix serve` → http://127.0.0.1:6006
9. 別のターミナルで `uv run python -m procrastinate --app=app.worker.qapp worker --queues=ingest` を起動する（資料の取り込みを動かすワーカー）
- SQLite（helpdesk.db）のデータを移すときは、テーブルを作った直後に `uv run python scripts/migrate_sqlite.py`

- ライブラリのバージョンは pyproject.toml と uv.lock で固定しています。
- 資料（docs/）・問い合わせ・会話は、すべて架空のものです。
