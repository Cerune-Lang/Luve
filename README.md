# ![Luve](docs/luve.svg)

日本語 | [English](README.en.md)

Cerune で書いたローカルの [MCP サーバー](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)です。標準入出力で、UTF-8 の JSON を1行ずつやり取りします。

| アプリ | 使えるツール | 許可する操作 |
| --- | --- | --- |
| `luve` | `cerune_search` | 日英の資料10件を読む |
| `luve-check` | `cerune_search`,  `paletta_cases`, `paletta_verify` | 資料と検証計画を読み、登録したコンパイラで作例を試す |

## プロジェクトを確認する

Windows x64 または Linux x64 で [指定版の Cerune](https://github.com/Cerune-Lang/Cerune/commit/53c8cd7560b5ed6ff84167348603490460b0a0f8) を使います。Cerune のディレクトリで `cargo build --locked --release --bin cerune --example subprocess_linux_supervisor` を実行し、できた `target/release` を PATH に追加します。

```sh
git clone --recurse-submodules https://github.com/Cerune-Lang/Luve.git
cd Luve
cerune project lock --manifest Cerune.toml --allow-read . --check
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan luve --manifest Cerune.toml --route vm
```

取得済みなら `git submodule update --init` を実行します。[Cerune.toml](Cerune.toml) で [Paletta](https://github.com/Cerune-Lang/Paletta) を登録し、`pkg:paletta::json` など3つのライブラリを参照します。[Cerune.lock](Cerune.lock) で読み込むマニフェストとソースを固定します。参照先は `cerune project graph luve --manifest Cerune.toml --allow-read .` で確認できます。

v0.11.0 でも [CI](.github/workflows/check.yml) で `vendor/Paletta` の `sum` と `stop` を試せます。Luve の依存先を検査するには、`str::slice` を使える上記の開発版が必要です。

## 資料を読み、検索する

公開できる資料10件を専用のフォルダに置きます。Bash または PowerShell のどちらかで実行してください。

```bash
docs=/path/to/Cerune/docs
mkdir -p target/desk
cp "$docs"/reference/{language,cli}.{ja,en}.md target/desk/
cp "$docs"/design/{architecture,project-core,observation-bundle}.{ja,en}.md target/desk/
```

```powershell
$docs = 'D:/path/to/Cerune/docs'
New-Item -ItemType Directory -Force target/desk
foreach ($name in 'language','cli','architecture','project-core','observation-bundle') {
    $section = if ($name -in 'language','cli') { 'reference' } else { 'design' }
    foreach ($lang in 'ja','en') { Copy-Item -LiteralPath "$docs/$section/$name.$lang.md" -Destination target/desk }
}
```

[許可する名前](Cerune.permissions.toml) と計画の SHA-256 を確認し、次のクライアント設定例のパスを実際の絶対パスに置き換えます。

```json
{
  "mcpServers": {
    "luve": {
      "command": "/path/to/cerune",
      "args": [
        "project", "run", "luve",
        "--manifest", "/path/to/Luve/Cerune.toml",
        "--allow-read", "/path/to/Luve",
        "--route", "vm",
        "--permissions-sha256", "ed07333060ad53d32419690d79fead0fa1a7b2c0d555862271f622539284e7b6",
        "--file-root", "/path/to/Luve/target/desk"
      ]
    }
  }
}
```

例として `cerune://docs/reference/language.ja.md` を開けます。`cerune_search` に `{"query":"print","language":"ja"}` を渡すと、1行1件、最大12件を返します。検索語は1〜128文字（Unicode スカラー値）で、英字は ASCII の大小を同一視します。行番号は1から、UTF-8 のバイト位置は0から数え、終端は一致の直後です。資料は起動時に各1 MiBまで読みます。

## 登録した作例を試す

`vendor/Paletta` で [Paletta の準備](vendor/Paletta/README.md) を行い、子プロセスの設定を作ります。`vendor/Paletta/examples` の `plan.json`、`sum.ceru`、`stop.ceru` を Luve の `target/desk` にコピーします。Luve に戻り、計画を確認して次の起動コマンドをクライアントに指定します。

```sh
cerune project plan luve-check --manifest Cerune.toml --route vm
cerune project run luve-check --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 ed07333060ad53d32419690d79fead0fa1a7b2c0d555862271f622539284e7b6 --file-root target/desk --process-config vendor/Paletta/target/process.json -- plan.json
```

`paletta_verify` に `{"name":"stop"}` を渡すと、HIR・MIR・SSA・VM の先行出力と停止位置が期待どおりかを `structuredContent.passed` で確認できます。実行先・引数・ファイルの指定は起動側が管理します。クライアントへ渡せる資料と計画を選んでください。要求は1行64 KiB（LF を含む）までで、到着順に処理します。実行中の同期検証は取消通知で中断できず、同梱設定では子プロセスごとに5秒で打ち切ります。
