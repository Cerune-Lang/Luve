# ![Luve](docs/luve.svg)

[日本語](README.md) | English

Luve serves local Cerune guides and checks approved examples through MCP over standard input and output.

```text
MCP client ⇄ Luve (stdio) ─┬─ cerune://docs/reference/language.ja.md
                          ├─ cerune_search → lookup.ceru → URI + line
                          └─ paletta_verify → lookup.ceru → Paletta → verdict.ceru
```

## Start locally

Use Python 3.11+, Git and a checkout of [Cerune docs](https://github.com/Cerune-Lang/Cerune/tree/v0.11.0/docs). Run these commands in a virtual environment.

```sh
python -m pip install .
cerune-luve --docs /path/to/Cerune/docs
```

This exposes ten English and Japanese resources covering the language, CLI, architecture, project commands and observation bundles. Luve reads the files at startup. Restart after updating them.

| Additional arguments | Tools | Example |
| --- | --- | --- |
| `--compiler` | `cerune_search` returns up to twelve matching lines and document URIs. Literal search ignores ASCII case. | `{"query":"print","language":"en"}` |
| Both `--compiler` and `--plan` | `paletta_cases` lists the approved names. `paletta_verify` runs one case. | `{"name":"stop"}` |

## Connect a client

Use a [published compiler](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) and the [Paletta examples](https://github.com/Cerune-Lang/Paletta/tree/2320ae562dc1b103984078803a9feaf6b0a8c028/examples). Substitute absolute paths. On Windows use `cerune-luve.exe` and `cerune.exe`.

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

[lookup.ceru](cerune_luve/lookup.ceru) searches guide text and matches approved case names exactly. For `stop`, [Paletta](https://github.com/Cerune-Lang/Paletta) checks the failing division, prior output and agreement across four execution routes. Results include output lengths, verdicts, source positions and hashes.

Choose guides that the connected client may read and a plan you have reviewed. The client selects a case by its registered name. Review the client's sharing settings before transmitting guide text or search results to other services.

## Tests

Set `CERUNE_DOCS`, `CERUNE_BIN` and `PALETTA_PLAN` to the paths above and run `python -m unittest discover -s tests -v`. Tests exercise a real stdio client, HIR/MIR/SSA/VM lookup equivalence, rejected requests and compiler replacement.
