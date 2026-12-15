# ![Luve](docs/luve.svg)

[日本語](README.md) | English

Luve is a local [MCP server](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) written in Cerune. It reads one UTF-8 JSON message per line over stdio.

| Application | Client tools | Access |
| --- | --- | --- |
| `luve` | `cerune_search` | Read ten Japanese and English manuals |
| `luve-check` | `cerune_search`, `paletta_cases`, `paletta_verify` | Also read the reviewed plan and run the registered compiler |

## Check the project

Use the [pinned Cerune build](https://github.com/Cerune-Lang/Cerune/commit/53c8cd7560b5ed6ff84167348603490460b0a0f8) on Windows x64 or Linux x64. In that checkout run `cargo build --locked --release --bin cerune --example subprocess_linux_supervisor` and add its `target/release` to PATH.

```sh
git clone --recurse-submodules https://github.com/Cerune-Lang/Luve.git
cd Luve
cerune project lock --manifest Cerune.toml --allow-read . --check
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan luve --manifest Cerune.toml --route vm
```

For an existing clone, run `git submodule update --init`. [Cerune.toml](Cerune.toml) maps the imports `pkg:paletta::json`, `plan` and `verify` to [Paletta](https://github.com/Cerune-Lang/Paletta). [Cerune.lock](Cerune.lock) pins the manifest and library sources. Run `cerune project graph luve --manifest Cerune.toml --allow-read .` to trace imports.

[CI](.github/workflows/check.yml) also runs the `sum` and `stop` cases from `vendor/Paletta` on v0.11.0. Checking Luve’s dependencies requires the development compiler above for `str::slice`.

## Read and search manuals

Copy the ten public manuals into a dedicated directory. Choose Bash or PowerShell.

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

Review [the requested permissions](Cerune.permissions.toml) and check the SHA-256 in the plan against this client example. Replace the paths with absolute paths.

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

Open `cerune://docs/reference/language.ja.md` or call `cerune_search` with `{"query":"print","language":"en"}`. A literal query takes 1–128 Unicode scalars. ASCII ignores case. Up to 12 hits, one per line. Lines start at 1. UTF-8 byte positions start at 0 and exclude the end. Restart to reload edited manuals (1 MiB each).

## Run reviewed examples

Run [Paletta setup](vendor/Paletta/README.en.md) in `vendor/Paletta` to create its process configuration. Copy `plan.json`, `sum.ceru` and `stop.ceru` from `vendor/Paletta/examples` to `target/desk`. From Luve, check the plan and use the following stdio launch command.

```sh
cerune project plan luve-check --manifest Cerune.toml --route vm
cerune project run luve-check --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 ed07333060ad53d32419690d79fead0fa1a7b2c0d555862271f622539284e7b6 --file-root target/desk --process-config vendor/Paletta/target/process.json -- plan.json
```

Send `{"name":"stop"}` to `paletta_verify`. Check `structuredContent.passed` for agreement with the expected output and stop on HIR, MIR, SSA and VM. Only the operator chooses the executable, arguments and approved files. Review documents and plans before sharing them with any client. Requests run in order (64 KiB per line including LF). Cancellation cannot interrupt a synchronous check. The bundled configuration allows five seconds per child.
