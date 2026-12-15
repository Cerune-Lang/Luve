# ![Luve](docs/luve.svg)

日本語 | [English](README.en.md)

Luve はローカルで動く MCP サーバーです。Cerune の仕様を読み、登録した作例がどの式で停止したかをクライアントから確認できます。

```text
MCP client ⇄ Luve (stdio) ─┬─ cerune://docs/reference/language.ja.md
                          ├─ cerune_search → lookup.ceru → URI + line
                          └─ paletta_verify → lookup.ceru → Paletta → verdict.ceru
```

## 起動する

Python 3.11 以降、Git、[Cerune の docs](https://github.com/Cerune-Lang/Cerune/tree/v0.11.0/docs) を用意します。仮想環境で次のコマンドを実行します。

```sh
python -m pip install .
cerune-luve --docs /path/to/Cerune/docs
```

この起動方法では仕様、CLI、コンパイラの処理手順、プロジェクト管理、観測記録について日英10文書を読めます。Luve は起動時に指定のファイルを読みます。更新後は再起動してください。

| 追加する引数 | 使える機能 | 入力例 |
| --- | --- | --- |
| `--compiler` | `cerune_search` が行番号と文書 URI を返します。英字は ASCII の大文字・小文字を区別せず、最大12件を表示します。 | `{"query":"print","language":"ja"}` |
| さらに `--plan` | `paletta_cases` が承認した作例を列挙し、`paletta_verify` が実行します。 | `{"name":"stop"}` |

## クライアントから使う

[公開コンパイラ](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) と [Paletta の作例](https://github.com/Cerune-Lang/Paletta/tree/2320ae562dc1b103984078803a9feaf6b0a8c028/examples) を使う設定例です。各パスを実際の絶対パスに置き換えます。Windows では `cerune-luve.exe` と `cerune.exe` を指定します。

```json
{
  "mcpServers": {
    "luve": {
      "command": "/path/to/cerune-luve",
      "args": [
        "--docs", "/path/to/Cerune/docs",
        "--compiler", "/path/to/cerune",
        "--plan", "/path/to/Paletta/examples/plan.json"
      ]
    }
  }
}
```

[lookup.ceru](cerune_luve/lookup.ceru) が本文を検索し、大文字・小文字も含めて登録名を照合します。`stop` はゼロ除算が起きる式、停止までの出力、4経路の一致を [Paletta](https://github.com/Cerune-Lang/Paletta) が検査します。検証結果には出力の長さと判定、停止位置、ハッシュが含まれます。

クライアントに読ませてよい文書と、実行を承認した計画を選んでください。作例を選ぶ入力は登録名だけです。資料本文や検索結果を外部のサービスへ送るかどうかは接続先の設定も確認してください。

## 試験

`CERUNE_DOCS`、`CERUNE_BIN`、`PALETTA_PLAN` を上の絶対パスに設定し、`python -m unittest discover -s tests -v` を実行します。実際の標準入出力を使った MCP 接続、検索処理の HIR・MIR・SSA・VM での一致、対象外の入力、起動後のコンパイラ変更を検査します。
