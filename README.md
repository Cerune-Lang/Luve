# ![Luve](docs/luve.svg)

日本語 | [English](README.en.md)

Cerune で書いたローカルの [MCP サーバー](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)です。標準入出力で、UTF-8 の JSON を1行ずつやり取りします。

| アプリ | 使えるツール | 許可する操作 |
| --- | --- | --- |
| `luve` | `cerune_search` | 日英の資料10件を読む |
| `luve-check` | `cerune_search`, `paletta_cases`, `paletta_verify` | 資料と検証計画を読み、実行前に[作例の設定と合格条件](#実行前に合格条件を確認する)を確認し、登録したコンパイラで試す |
| `luve-evidence` | `cerune_search` | 検証記録2件の要約を読む |
| `luve-exports` | `cerune_search` | [Native と WAT の公開関数を比較](#native-と-wat-の公開関数を比べる)し、結果の要約を読む |
| `luve-constants` | `cerune_search` | [IR と VM で定数の評価に使った命令数を比べる](#定数の評価命令数を比べる) |
| `luve-output` | `cerune_search` | [保存した標準出力で最初に異なる行を探す](#保存した標準出力を比べる) |

## プロジェクトを確認する

Windows x64 または Linux x64 用の [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) から `cerune-kit` を展開し、`cerune` のあるディレクトリを PATH に加えます。

```sh
git clone --recurse-submodules https://github.com/Cerune-Lang/Luve.git
cd Luve
cerune project lock --manifest Cerune.toml --allow-read . --check
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan luve --manifest Cerune.toml --route vm
```

取得済みなら `git submodule update --init` を実行します。[Cerune.toml](Cerune.toml) で [Paletta](https://github.com/Cerune-Lang/Paletta) を登録し、`pkg:paletta::json` や `pkg:paletta::constant-evaluations` など6つのライブラリを参照します。[Cerune.lock](Cerune.lock) で読み込むマニフェストとソースを固定します。参照先は `cerune project graph luve --manifest Cerune.toml --allow-read .` で確認できます。

[CI](.github/workflows/check.yml) は同じ版のガイド10件を読み、同梱した Paletta の作例を使って、18件の応答を HIR・MIR・SSA・VM で照合します。[応答の試験](tests/replies.ceru)は、各経路の出力バイト数、終了値、停止理由、式番号、ソース位置を確認します。全体が合格と表示されていても、1経路の記録だけが期待と異なれば作例名を返します。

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
        "--permissions-sha256", "d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada",
        "--file-root", "/path/to/Luve/target/desk"
      ]
    }
  }
}
```

例として `cerune://docs/reference/language.ja.md` を開けます。`cerune_search` に `{"query":"print","language":"ja"}` を渡すと、1行1件、最大12件を返します。検索語は1〜128文字（Unicode スカラー値）で、英字は ASCII の大小を同一視します。行番号は1から、UTF-8 のバイト位置は0から数え、終端は一致の直後です。資料は起動時に各1 MiBまで読みます。

### クライアントから送る JSON を確認する

`initialize` の応答を受け取ったら、`{"jsonrpc":"2.0","method":"notifications/initialized"}` を送ります。この通知の `params` は省略するか、`{}` などのオブジェクトを指定します。`null` や配列を送った場合は、Luve は次の初期化完了通知を待ちます。

| 送った値 | 応答と次の操作 |
| --- | --- |
| `resources/read` の `params.uri` を省略、または `null`、数値、空文字列を指定 | `-32602`。`resources/list` から URI を選んで文字列で送ります。 |
| 一覧にない URI を文字列で指定 | `-32002`（`Resource not found`）。起動中のサーバーで資料の一覧を確認します。 |
| `paletta_verify` で `arguments.name` を省略、または `paletta_cases` か `paletta_verify` の `name` に `null`、数値、空文字列を指定 | `-32602`。`{"name":"sum"}` のように作例名を文字列で送ります。 |
| `paletta_cases` の `name` に `../sum` のようなパスを指定 | `-32602`。名前は 1〜48 文字で、英小文字で始め、英小文字・数字・`_`・`-` を使います。 |
| `paletta_cases` に `{"expectation":true}` や `{"name":"stop","expectation":"true"}` を渡す、または `paletta_cases`・`paletta_verify` に未定義のキーを追加 | `-32602`。`paletta_cases` の `expectation` には作例名と組み合わせて真偽値を指定します。`paletta_verify` は `name` だけを受け付けます。 |
| 書式に合う作例名が計画にない場合 | `structuredContent.error` が `unknown-case` になります。`paletta_cases` から名前を選びます。 |

`ping` で `id` を省略すると、Luve は通知として扱い、次の入力に進みます。`"id":""` には同じ空文字列の ID と `result` の `{}` を返し、`"id":null` には `-32600`（Invalid Request）を返します。

`id` に指定した整数の桁や文字列のエスケープ表記は応答にもそのまま残ります。たとえば `"\u0031"` には `"\u0031"` が返ります。[テスト計画](Cerune.test.toml) の `tool-input` と `malformed` で要求と応答を確認できます。

### 特定の資料を調べる

テストの登録方法を知りたいときは、`cerune_search` に次の引数を渡します。

```json
{"query":"test","uri":"cerune://docs/design/project-core.ja.md"}
```

`uri` は `resources/list` にある資料から選びます。資料を指定するとその言語、全体を検索するときは既定で日本語を使います。資料と言語の両方を指定すると、両方が一致するかを検査します。

続きを読むには、応答に `next` があるときにその値を次の呼出しの `after` に渡します。たとえば最後の一致がこの資料の120行目なら、次のように指定します。

```json
{"query":"test","uri":"cerune://docs/design/project-core.ja.md","after":{"uri":"cerune://docs/design/project-core.ja.md","line":120}}
```

同じ検索語と条件のまま、指定行の次から読みます。`after.line` は資料にある行の番号を 1〜1,048,576 の整数で指定します。[Paletta の JSON 変換](https://github.com/Cerune-Lang/Paletta/blob/f0372824b8ecdc2be2c4a39b1e737abb58a0643d/docs/json.ja.md)で `1` を整数として読み、`1.0`、`1e0`、`"1"` には引数エラーを返します。全体検索では次の資料にも進みます。最後の応答は `hits` のみです。行番号は起動時の資料に対応するので、資料を差し替えて再起動したら最初から検索してください。

### サーバーを保存して起動を確かめる（開発版）

上の `project run` は公開版 v0.12.0 で使えます。サーバーを保存・再実行する場合は、[複数ファイルの保存に対応する開発版](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/owned-routes.ja.md#複数ファイルのアプリを保存する)を使います。`CERUNE_DEV` に実行ファイルの絶対パスを指定し、資料10件を用意した Luve のルートで実行してください。

| アプリ | 今回確認した IR / VM の形式 | 選ばれた理由 |
| --- | --- | --- |
| `luve` | 50 / 44 | 補助関数を含めて 2,062 関数あり、VM 命令の NodeId は最大 66,294 です。従来の上限はそれぞれ 2,048 と 65,535 です。 |
| `luve-check` | 50 / 44 | VM 命令の出自を示す NodeId が最大 66,473 で、従来の上限 65,535 を超えます。 |
| `luve-evidence` | 50 / 44 | 生成した補助関数などを含めて 2,080 関数あります。 |
| `luve-exports` | 47 / 41 | 標準モジュールを除くソースが合計 72,797 バイトで、64 KiB を超えます。 |
| `luve-constants` | 47 / 41 | 標準モジュールを除くソースが合計 69,998 バイトで、64 KiB を超えます。 |

この表は Windows x86-64 での確認結果です。ライブラリとコンパイラの更新によって選ばれる形式が変わるので、保存時と同じコンパイラで再実行します。

```sh
set -eu
dir=$(mktemp -d target/luve.XXXXXXXX)
for route in ir vm; do
  "$CERUNE_DEV" project build "$route" luve --manifest Cerune.toml \
    --allow-read . --include-sources -o "$dir/$route.json"
  reply=$(printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"ping"}' |
    "$CERUNE_DEV" run-image "$route" "$dir/$route.json" --allow-stdin \
      --manifest Cerune.toml --target luve \
      --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada \
      --file-root target/desk)
  printf '%s %s\n' "$route" "$reply"
  test "$reply" = '{"jsonrpc":"2.0","id":1,"result":{}}'
done
```

`ir` と `vm` の各行に同じ `ping` 応答が出れば成功です。保存ファイルには依存先を含むソース全文が入ります。自分でビルドしたファイルを使い、標準入力と資料フォルダへのアクセスは起動時に指定します。

## 登録した作例を試す

`vendor/Paletta` で [Paletta の準備](https://github.com/Cerune-Lang/Paletta/blob/32393af533336fe5419eaf17e7447ca4d2f87093/README.md#プロジェクトを確認する) を行い、子プロセスの設定を作ります。`vendor/Paletta/examples` の `plan.json`、`sum.ceru`、`stop.ceru`、`array.ceru`、`matrix.ceru` を Luve の `target/desk` にコピーします。Luve に戻り、計画を確認して次の起動コマンドをクライアントに指定します。

```sh
cerune project plan luve-check --manifest Cerune.toml --route vm
cerune project run luve-check --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root target/desk --process-config vendor/Paletta/target/process.json -- plan.json
```

起動時に計画の検査に失敗すると、`luve-check` は最初の有効な `initialize` に `error.code` が `-32603` の応答を返し、その場で終了します。`error.message` に入るのは理由を示す名前だけです。

- `invalid-plan` なら、計画の書式を確認し、ソースの SHA-256 を計画の登録値と照合します。
- `compiler-digest-failed`、`plan-digest-failed`、`source-digest-failed` は、それぞれコンパイラ、計画、ソースの SHA-256 を取得できなかったことを示します。

### 実行前に合格条件を確認する

起動後の `paletta_cases` は、読み込んだ計画だけを使って応答します。`{}` を渡すと、`cases` に全作例名、`image_cases` に保存した IR と VM も照合する作例名が返ります。`{"name":"stop"}` なら、作例名、保存の有無、保存データの上限が分かります。

`{"name":"stop","expectation":true}` を渡すと、`structuredContent` に合格条件が加わります。ソースと期待出力の本文は手元に残ります。

```json
{"name":"stop","images":false,"image_bytes":null,"expectation":{"stdout_bytes":4,"stop":{"code":"division-by-zero","start":64,"end":69}}}
```

`stdout_bytes` は改行を含む標準出力の UTF-8 バイト数です。この例では、4 バイトの出力の後にゼロ除算で停止する予定です。ソースの先頭を 0 とすると、対象の式は UTF-8 のバイト位置 64〜68 にあります。`end` の 69 は式の直後です。

`{"name":"sum","expectation":true}` なら `expectation` は `{"stdout_bytes":3,"stop":null}` で、3 バイトを出力して正常終了することを期待します。

`expectation` を省くか `false` にすると作例の設定だけが返ります。実行するときは `paletta_verify` に `name` だけを渡します。Paletta は出力の本文も計画と照合します。

| 引数 | 確認する内容 |
| --- | --- |
| `{"name":"stop"}` | HIR・MIR・SSA・VM で「海」と改行を出力してゼロ除算で停止 |
| `{"name":"sum"}` | 保存後を含む6経路で16と改行を出力 |
| `{"name":"array"}` | 6経路で `["青空"]` と改行を出力して `a[1]` で停止 |
| `{"name":"matrix"}` | 座席表の2列目を変更し、コピーに元の値が残ることを6経路で確認。応答には各経路の出力バイト数（24）と判定を記録 |

`structuredContent.passed` で合否、`routes` で経路ごとの出力バイト数と停止位置を確認できます。保存データと出力本文はコンパイラと Paletta の間で扱います。

### 時間切れの経路を調べる

`status` が `timeout` の行では、[`progress`](https://github.com/Cerune-Lang/Paletta/blob/main/README.md#時間切れが起きた箇所を読む) の `started` で子プロセスの起動状況、`phase` で時間切れになった工程を確認します。たとえば `wait` は終了待ちです。`stage` が `build` なら、保存用の IR または VM を生成中に制限時間を迎えたことを示します。先に完了した経路の結果も残ります。

| `progress` の項目 | 読み方 |
| --- | --- |
| `stdin_requested` と `stdin_accepted` | 入力として渡す予定のバイト数と、パイプが受け付けたバイト数です。 |
| `stdout_read` と `stderr_read` | 標準出力と標準エラーから読んだバイト数です。`progress_known` が `false` なら、入力の受理数と出力の読取り数は確認済みの下限です。 |
| `cleanup` と `cleanup_reported` | 後処理の期限を考慮した判定と、実行環境から届いた報告です。 |

時間切れの応答は `passed` が `false`、`agreement` が `null` です。再試験するときは `paletta_verify` をもう一度呼びます。

実行先・引数・ファイルの指定は起動側が管理します。クライアントへ渡せる資料と計画を選んでください。要求は1行64 KiB（LF を含む）までで、到着順に処理します。実行中の同期検証は取消通知で中断できず、同梱設定では子プロセスごとに5秒で打ち切ります。

### 実行前に受信例の設定を確認する

`vendor/Paletta/examples` から下表の作例を 1 つ選びます。Luve に作例専用のフォルダを作り、`target/desk` の資料 10 件と、選んだ作例の `plan.json`、`program.ceru` を入れます。たとえば `receipt` 用に `target/receipt` を作った場合は、上の起動コマンドで `--file-root target/receipt` を指定します。

| 作例 | `paletta_cases` の引数 | `structuredContent` |
| --- | --- | --- |
| [残りのバイト数](https://github.com/Cerune-Lang/Paletta/tree/32393af533336fe5419eaf17e7447ca4d2f87093/examples/numeric) | `{"name":"numeric"}` | `{"name":"numeric","images":false,"image_bytes":null}` |
| [受信記録](https://github.com/Cerune-Lang/Paletta/tree/32393af533336fe5419eaf17e7447ca4d2f87093/examples/receipt) | `{"name":"receipt"}` | `{"name":"receipt","images":true,"image_bytes":600000}` |

- `numeric` は配布版 Cerune v0.12.0 と上の `vendor/Paletta/target/process.json` で試せます。4 経路で実行するため、保存データの上限は `null` です。
- `receipt` は [Paletta の手順](https://github.com/Cerune-Lang/Paletta/blob/32393af533336fe5419eaf17e7447ca4d2f87093/README.md#保存する-ir-と-vm-の上限を選ぶ)に従い、開発版を登録するときに `configure` の末尾に `--image-bytes 600000` を付けます。Luve で `--process-config vendor/Paletta/target/receipt/process.json` を指定します。保存する IR と VM の上限はそれぞれ 600000 バイトです。

`paletta_cases` に `{"name":"receipt","expectation":true}` を渡すと、合格条件として標準出力 75 バイトと正常終了を確認できます。実行するときは `paletta_verify` に `{"name":"receipt"}` を渡します。作例を切り替えるときは、対応するフォルダと設定で `luve-check` を起動し直します。

### 検査プログラムを保存して同じ応答を試す

[CI](.github/workflows/check.yml) は [テスト用の要求](tests/requests.jsonl)への応答を照合します。[検査プログラム](tests/replies.ceru) も HIR・MIR・SSA・VM で実行します。18件の検査が通ると `ok`、最後の1件を取り除くと `17`、1件重ねると `extra response` と表示します。

開発版では、この検査プログラムを保存して実行できます。上の準備を済ませ、資料には v0.12.0 の10件を使います。`cerune` は公開版のまま、`CERUNE_DEV` に [行入力の保存に対応するコンパイラ](https://github.com/Cerune-Lang/Cerune/pull/630)の絶対パスを指定し、Luve のルートで次のシェルスクリプトを実行します。

```sh
set -eu
dir=$(mktemp -d target/replies.XXXXXXXX)
cerune project run luve-check --manifest Cerune.toml --allow-read . --route vm \
  --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada \
  --file-root target/desk --process-config vendor/Paletta/target/process.json -- plan.json \
  < tests/requests.jsonl > "$dir/replies.jsonl"
for route in ir vm; do
  "$CERUNE_DEV" project build "$route" check-replies --manifest Cerune.toml \
    --allow-read . --include-sources -o "$dir/$route.json"
  result=$("$CERUNE_DEV" run-image "$route" "$dir/$route.json" --allow-stdin < "$dir/replies.jsonl")
  test "$result" = ok
  printf '%s %s\n' "$route" "$result"
done
```

`ir ok`、`vm ok` の順に表示されます。Paletta を呼び出すのは応答を作る最初の1回です。再実行には同じ応答を渡します。保存ファイルはソース全文を含むので、テスト用の資料と応答だけを使ってください。

## Native と WAT の公開関数を比べる

`luve-exports` は起動時に [Paletta](https://github.com/Cerune-Lang/Paletta/blob/f0372824b8ecdc2be2c4a39b1e737abb58a0643d/docs/exports.ja.md) で公開一覧を比較します。同じソースから作った Native と WAT の `exports.json` を、専用フォルダにそれぞれ `native.json` と `wat.json` という名前で置きます。各ファイルの上限は 32,768 バイトです。

[作例](tests/exports)は、引数が `i32` と `f32`、戻り値が `f32` の関数1件です。WAT 側の `f32` を全て `f64` に変えると、最初の差が引数にあることを `Different` で確認できます。実際の比較では `--file-root` に上記のフォルダを指定します。

```sh
cerune project plan luve-exports --manifest Cerune.toml --route vm
cerune project run luve-exports --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root tests/exports < tests/exports.jsonl
```

MCP クライアントからは `cerune://evidence/exports` を読みます。読取りと検索で参照できる内容は同じ要約1件です。

| 表示 | 次に確認すること |
| --- | --- |
| `Matched` | 公開名、引数の型と順序、戻り値の型、関数番号、宣言位置が一致した件数を確認します。実行結果は各ライブラリを呼び出して確かめます。 |
| `Different` | たとえば `parameter native-index=0` は Native 側の先頭の関数の引数が異なることを示します。 |
| `Rejected` | `wat expected-value byte=20` なら WAT 側の先頭から 20 バイト目を調べます。添字と位置は 0 始まりです。 |

入力した関数名、ソース、ファイルの内容はローカルに保ちます。このアプリに許可するのは2件の読取りだけです。入力を更新したら Luve を再起動してください。既存のクライアント設定では [許可一覧](Cerune.permissions.toml)の追加を確認し、各アプリの `project plan` が表示する確認値に更新します。

## 定数の評価命令数を比べる

`luve-constants` は、同じソースから作った IR と VM で、定数ごとの評価命令数が一致するかを [Paletta](https://github.com/Cerune-Lang/Paletta/blob/d18c59a3f5e632d8938f4a03d013fae19a13e3d2/docs/constant-evaluations.ja.md) で調べます。まず、配布版 Cerune v0.12.0 と[同梱の報告書](tests/constants)で試します。

```sh
cerune project plan luve-constants --manifest Cerune.toml --route vm
cerune project run luve-constants --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root tests/constants < tests/constants.jsonl
```

MCP の `resources/read` で `cerune://evidence/constants` を読むと、`IR / VM | Matched / 一致 | count=2 steps=48` が返ります。定数 ID `2` の39命令と ID `5` の9命令が両方で一致しています。`cerune_search` の検索対象もこの1行です。

| 結果 | 読み方 |
| --- | --- |
| `Matched` | `count` は命令数が記録された定数の件数、`steps` はその合計命令数です。 |
| `Unrecorded` | どちらの報告書も記録が0件です。 |
| `Missing` | `side=vm id=5` なら VM 側で ID `5` の記録が欠けています。 |
| `Different` | 最初に差が出た ID と、IR と VM の命令数を表示します。 |
| `Rejected` | `ir` または `vm` ならその報告書の形式を、`pair` なら両方のソースが同じかを確認します。 |

手元の保存データ `program.ir.json` と `program.vm.json` を使う場合は、`constant_evaluations` に対応した開発版 Cerune で、比較用の報告書を作ります。次の例は Bash 用です。

```sh
reports=$(mktemp -d) || exit 1
cerune inspect-image ir program.ir.json --json > "$reports/ir.json" &&
cerune inspect-image vm program.vm.json --json > "$reports/vm.json" &&
printf '%s\n' "$reports"
```

上の起動例で `--file-root tests/constants` を `--file-root "$reports"` に替えます。Luve は起動時に各報告書を最大 32,768 バイト読みます。報告書を更新したら再起動します。ソース、パス、ハッシュはローカルに保ちます。

## 保存した標準出力を比べる

`luve-output` は起動時に、期待した出力 `expected.stdout` と実際の出力 `actual.stdout` を1回ずつ読み、[Paletta の `compare_output`](https://github.com/Cerune-Lang/Paletta/blob/328651e20015c281ab1cc82d88899a86bc471ce3/lib/evidence.ceru#L43) で照合します。各ファイルは UTF-8 で 65,536 バイトまでです。元のプログラムの再実行は不要です。

[同梱の例](tests/output)を Bash で試します。`project plan` で[読取りを許可する2ファイル](Cerune.permissions.toml)を確認し、表示された `permissions-sha256` の値を入力してください。

```bash
cerune project plan luve-output --manifest Cerune.toml --route vm
read -r -p 'permissions-sha256 = ' pin &&
  cerune project run luve-output --manifest Cerune.toml --allow-read . --route vm \
    --permissions-sha256 "$pin" --file-root tests/output < tests/output.jsonl
```

[tests/output.jsonl](tests/output.jsonl) の `resources/read` で `cerune://evidence/output` を読むと、次の1行が返ります。

```text
Different / 不一致 | offset=8 line=2 byte_in_line=2 expected_bytes=10 actual_bytes=10 line_endings_only=false
```

期待値は `status\n10\n`、実際の出力は `status\n11\n` で、`\n` は LF です。最初の違いは2行目の2バイト目で、先頭を0とする `offset` は8です。`line_endings_only=true` なら両方の CRLF を LF にそろえると一致します。

MCP で読めるのは比較結果の1行だけです。`cerune_search` で `byte_in_line` を検索するとこの行が見つかり、本文の `status` は0件です。

`--file-root` に手元の2ファイルを置いたフォルダを指定できます。実行トレースなどに本文が残る場合があるため、公開できるデータだけを使い、更新後は Luve を再起動してください。

## 保存した結果を読む

空の `target/reports` に次の2件を置きます。起動時に読み、確認できた結果を定型文で返します。

| ファイル | MCP で開く URI | 確認する内容 |
| --- | --- | --- |
| [Paletta で作った](https://github.com/Cerune-Lang/Paletta/blob/32393af533336fe5419eaf17e7447ca4d2f87093/README.md#以前の単一ファイル版の実行記録を確認する) `program.record.json` | `cerune://evidence/cisa` | Cisa の17命令の ROM が 4 経路で 20、10、12 を出力して終了 |
| [LiseOS の CI](https://github.com/Cerune-Lang/LiseOS/actions/workflows/bootstrap.yml) の `liseos-entry` に入った `liseos.entry.json` | `cerune://evidence/liseos` | QEMU が指定した ELF の `main` に到達 |

信頼できるビルドから2つの SHA-256 を用意します。`compiler` は Cisa の検証に使った `cerune digest --compiler` の値、`elf` は起動した `liseos.elf` の値です。いずれも英小文字で指定します。CI の記録を使うときは実行元と対象コミットも確認してください。

```sh
cerune project plan luve-evidence --manifest Cerune.toml --route vm
cerune project run luve-evidence --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root target/reports -- "$compiler" "$elf"
```

一致しない項目には「記録不一致」と表示します。検索対象はこの2件の要約です。元の本文とハッシュは手元に残ります。再検証は Paletta や LiseOS 側で行い、起動し直して新しい結果を読みます。
