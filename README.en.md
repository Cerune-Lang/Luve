# ![Luve](docs/luve.svg)

[日本語](README.md) | English

Luve is a local [MCP server](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) written in Cerune. It reads one UTF-8 JSON message per line over stdio.

| Application | Client tools | Access |
| --- | --- | --- |
| `luve` | `cerune_search` | Read ten Japanese and English manuals |
| `luve-check` | `cerune_search`, `paletta_cases`, `paletta_verify` | Read the guides and plan, inspect [case settings and expected results](#check-the-expected-result-before-running-a-case) and run the registered compiler |
| `luve-evidence` | `cerune_search` | Read summaries of two saved checks |
| `luve-exports` | `cerune_search` | Read the [Native and WAT declaration comparison](#compare-native-and-wat-exports) |
| `luve-constants` | `cerune_search` | [Compare IR and VM constant evaluation counts](#compare-constant-evaluation-counts) |
| `luve-output` | `cerune_search` | [Find the first differing line in saved standard output](#compare-saved-standard-output) |

## Check the project

Extract the Windows x64 or Linux x64 `cerune-kit` from [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) and put the directory containing `cerune` on PATH.

```sh
git clone --recurse-submodules https://github.com/Cerune-Lang/Luve.git
cd Luve
cerune project lock --manifest Cerune.toml --allow-read . --check
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan luve --manifest Cerune.toml --route vm
```

For an existing clone, run `git submodule update --init`. [Cerune.toml](Cerune.toml) maps the imports `pkg:paletta::json`, `plan`, `verify`, `evidence`, `exports` and `constant-evaluations` to [Paletta](https://github.com/Cerune-Lang/Paletta). [Cerune.lock](Cerune.lock) pins the manifest and library sources. Run `cerune project graph luve --manifest Cerune.toml --allow-read .` to trace imports.

[CI](.github/workflows/check.yml) reads ten guides from the same release and uses examples from the pinned Paletta submodule to compare 18 replies across HIR, MIR, SSA and VM. The [reply test](tests/replies.ceru) checks output length, exit status, stop reason, node and source span for each route. It reports the case name if even one row disagrees with the fixture despite a passing summary.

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
        "--permissions-sha256", "d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada",
        "--file-root", "/path/to/Luve/target/desk"
      ]
    }
  }
}
```

Open `cerune://docs/reference/language.ja.md` or call `cerune_search` with `{"query":"print","language":"en"}`. A literal query takes 1–128 Unicode scalars. ASCII ignores case. Up to 12 hits, one per line. Lines start at 1. UTF-8 byte positions start at 0 and exclude the end. Restart to reload edited manuals (1 MiB each).

### Check the JSON your client sends

After receiving the `initialize` reply, send `{"jsonrpc":"2.0","method":"notifications/initialized"}`. Omit `params` or supply an object such as `{}`. If you send `null` or an array, Luve keeps waiting for a valid notification.

| Input | Reply and next step |
| --- | --- |
| Missing `params.uri` in `resources/read`, or a null, number or empty string | `-32602`. Send a URI from `resources/list` as a string. |
| A URI string outside the list | `-32002` (`Resource not found`). Check the resources on the running server. |
| Missing `arguments.name` in `paletta_verify`, or a null, number or empty string for `name` in `paletta_cases` or `paletta_verify` | `-32602`. Send a case name as a string, for example `{"name":"sum"}`. |
| A path such as `../sum` in `paletta_cases` | `-32602`. Use 1–48 characters. Begin with a lowercase ASCII letter and use lowercase ASCII letters, digits, `_` or `-`. |
| `expectation` without a `name`, a string such as `"true"` in place of a boolean, or an unknown key in `paletta_cases` or `paletta_verify` | `-32602`. Use `{"name":"stop","expectation":true}` with `paletta_cases` and just `{"name":"stop"}` with `paletta_verify`. |
| A valid case name outside the plan | `structuredContent.error` is `unknown-case`. Pick a name from `paletta_cases`. |

A `ping` with no `id` is a notification. Luve reads the next line without replying. With `"id":""`, Luve returns the same empty string as the ID and `{}` as the result. With `"id":null`, it returns `-32600` (Invalid Request).

Replies preserve the digits and string escapes of the request `id`. For example, `"\u0031"` comes back as `"\u0031"`. See `tool-input` and `malformed` in the [test plan](Cerune.test.toml) for complete exchanges.

### Search one guide

To find how to register tests, pass these arguments to `cerune_search`.

```json
{"query":"test","uri":"cerune://docs/design/project-core.en.md"}
```

Choose a `uri` from `resources/list`. A single guide uses its own language. Searching all guides defaults to Japanese. If you provide both a language and a URI, the guide must match both.

When a reply includes `next`, pass that value as `after` in your next call. For example, if the last match was on line 120 of this guide, use the following arguments.

```json
{"query":"test","uri":"cerune://docs/design/project-core.en.md","after":{"uri":"cerune://docs/design/project-core.en.md","line":120}}
```

Keep the query and filters unchanged. Use an existing line number from 1 to 1,048,576 for `after.line`. [Paletta’s JSON conversion](https://github.com/Cerune-Lang/Paletta/blob/f0372824b8ecdc2be2c4a39b1e737abb58a0643d/docs/json.en.md) accepts the integer `1`. Passing `1.0`, `1e0` or `"1"` results in an invalid argument error. Search resumes on the following line and can continue into subsequent guides when searching all resources. The final page contains only `hits`. Positions refer to the guides loaded at startup. After updating the guides and restarting Luve, start a fresh search.

### Save the server and check that it starts (development build)

The `project run` example above works with the v0.12.0 release. To save and replay a server, use a [development build that supports multi-file images](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/owned-routes.en.md#save-a-multi-file-application). Set `CERUNE_DEV` to the absolute path of that executable. With all ten manuals in place, run this script from the Luve root.

| Application | Observed IR / VM formats | Why the compiler selected them |
| --- | --- | --- |
| `luve` | 50 / 44 | The application has 2,062 functions including helpers. Its highest VM instruction origin is NodeId 66,294. The previous limits were 2,048 and 65,535 respectively. |
| `luve-check` | 50 / 44 | The highest VM instruction origin is NodeId 66,473, above the previous limit of 65,535. |
| `luve-evidence` | 50 / 44 | The application has 2,080 functions including generated helpers. |
| `luve-exports` | 47 / 41 | User and dependency sources total 72,797 bytes, above 64 KiB, excluding bundled standard modules. |
| `luve-constants` | 47 / 41 | User and dependency sources total 69,998 bytes, above 64 KiB, excluding bundled standard modules. |

These observations come from Windows x86-64. Library and compiler updates can change the selected formats. Use the same compiler for saving and replay.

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

The `ir` and `vm` lines should show the same `ping` reply. Each image includes the full source of Luve and its dependencies. Run images you built yourself and grant access to stdin and the manuals directory at launch.

## Run reviewed examples

Run [Paletta setup](https://github.com/Cerune-Lang/Paletta/blob/32393af533336fe5419eaf17e7447ca4d2f87093/README.en.md#inspect-the-project) in `vendor/Paletta` to create its process configuration. Copy `plan.json`, `sum.ceru`, `stop.ceru`, `array.ceru` and `matrix.ceru` from `vendor/Paletta/examples` to `target/desk`. From Luve, check the plan and use the following stdio launch command.

```sh
cerune project plan luve-check --manifest Cerune.toml --route vm
cerune project run luve-check --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root target/desk --process-config vendor/Paletta/target/process.json -- plan.json
```

If the plan check fails at startup, `luve-check` replies to the first valid `initialize` request with `error.code` set to `-32603` and exits immediately. `error.message` contains only the reason name.

- For `invalid-plan`, check the plan format and compare the source SHA-256 with the value in the plan.
- `compiler-digest-failed`, `plan-digest-failed` and `source-digest-failed` mean the SHA-256 digest of the compiler, plan or source file could not be obtained, respectively.

### Check the expected result before running a case

After startup, `paletta_cases` answers directly from the loaded plan. Pass `{}` to get all names in `cases` and the subset that also checks saved IR and VM in `image_cases`. Pass `{"name":"stop"}` to see the case name, whether it uses saved images and the per-image byte limit.

Pass `{"name":"stop","expectation":true}` to include the expected result in `structuredContent`. The source and expected output text stay local.

```json
{"name":"stop","images":false,"image_bytes":null,"expectation":{"stdout_bytes":4,"stop":{"code":"division-by-zero","start":64,"end":69}}}
```

`stdout_bytes` counts UTF-8 bytes in standard output, including newlines. This case should print four bytes and stop on division by zero at source byte offsets 64 through 68. Offsets start at zero and exclude `end`.

For `{"name":"sum","expectation":true}`, the value of `expectation` is `{"stdout_bytes":3,"stop":null}`. The program should print three bytes and exit normally.

Omit `expectation` or set it to `false` for just the case settings. To run a case, pass only `name` to `paletta_verify`. Paletta checks the output text against the plan as well.

| Arguments | Expected behavior |
| --- | --- |
| `{"name":"stop"}` | Print 海 and a newline, then stop at division by zero on HIR, MIR, SSA and VM |
| `{"name":"sum"}` | Print 16 and a newline on all six routes, including the saved programs |
| `{"name":"array"}` | Print `["青空"]` and a newline, then stop at `a[1]` on all six routes |
| `{"name":"matrix"}` | Change the second seat and check that the copy keeps the original value. The reply records the output size (24 bytes) and verdict for each of the six routes. |

Check `structuredContent.passed` for the verdict and `routes` for each route’s output length and stop location. Images and output text stay between Paletta and the compiler.

### Inspect a timed-out route

In a row with `status` set to `timeout`, read [`progress`](https://github.com/Cerune-Lang/Paletta/blob/main/README.en.md#reading-a-timeout). The `started` field tells you whether the child started. The `phase` field identifies the operation at the deadline. For example, `wait` means waiting for the child to exit. A route with `stage` set to `build` was creating an IR or VM image. Results from earlier routes stay in the record.

| Field in `progress` | How to read it |
| --- | --- |
| `stdin_requested` and `stdin_accepted` | Bytes of input requested and bytes accepted by the pipe. |
| `stdout_read` and `stderr_read` | Bytes read from standard output and standard error. When `progress_known` is `false`, the accepted and read counts are confirmed lower bounds. |
| `cleanup` and `cleanup_reported` | The runtime’s assessment of cleanup including its deadline, and the host’s own report. |

A timeout sets `passed` to `false` and `agreement` to `null`. To retry, call `paletta_verify` again.

Only the operator chooses the executable, arguments and approved files. Review documents and plans before sharing them with any client. Requests run in order (64 KiB per line including LF). Cancellation cannot interrupt a synchronous check. The bundled configuration allows five seconds per child.

### Inspect the packet examples before running them

Choose one example below from `vendor/Paletta/examples`. Create a dedicated folder in Luve and copy in the ten guides from `target/desk` and the selected example’s `plan.json` and `program.ceru`. For example, if you create `target/receipt` for the `receipt` case, use `--file-root target/receipt` in the launch command above.

| Example | `paletta_cases` arguments | `structuredContent` |
| --- | --- | --- |
| [Bytes remaining](https://github.com/Cerune-Lang/Paletta/tree/32393af533336fe5419eaf17e7447ca4d2f87093/examples/numeric) | `{"name":"numeric"}` | `{"name":"numeric","images":false,"image_bytes":null}` |
| [Packet receipt](https://github.com/Cerune-Lang/Paletta/tree/32393af533336fe5419eaf17e7447ca4d2f87093/examples/receipt) | `{"name":"receipt"}` | `{"name":"receipt","images":true,"image_bytes":600000}` |

- For `numeric`, use the Cerune v0.12.0 release with `vendor/Paletta/target/process.json` from the setup above. The four routes run directly from source, so the image limit is `null`.
- For `receipt`, follow the [Paletta instructions](https://github.com/Cerune-Lang/Paletta/blob/32393af533336fe5419eaf17e7447ca4d2f87093/README.en.md#choose-the-ir-and-vm-image-size-limit) to register a development compiler. Append `--image-bytes 600000` to the `configure` command. Start Luve with `--process-config vendor/Paletta/target/receipt/process.json`. The 600000-byte limit applies to each of the IR and VM images.

Pass `{"name":"receipt","expectation":true}` to `paletta_cases` to see that the expected result is 75 bytes of standard output and a normal exit. To run it, pass `{"name":"receipt"}` to `paletta_verify`. To switch examples, restart `luve-check` with the corresponding folder and process configuration.

### Replay the same replies with a saved checker

[CI](.github/workflows/check.yml) compares replies to the [test requests](tests/requests.jsonl). It also runs the [checker](tests/replies.ceru) on HIR, MIR, SSA and VM. The expected output is `ok` for the complete 18 replies, `17` when the last reply is missing and `extra response` when it appears twice.

To try the saved checker, finish the setup above with the ten v0.12.0 guides. Keep the published `cerune` on PATH. Set `CERUNE_DEV` to the absolute path of a [compiler that can save line reads](https://github.com/Cerune-Lang/Cerune/pull/630) and run this shell script from the Luve root.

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

Expect `ir ok` followed by `vm ok`. Only the initial session invokes Paletta. Both replays read the same replies. The saved programs include full source text. Use only the test guides and replies.

## Compare Native and WAT exports

At startup `luve-exports` uses [Paletta](https://github.com/Cerune-Lang/Paletta/blob/f0372824b8ecdc2be2c4a39b1e737abb58a0643d/docs/exports.en.md) to compare declarations. Place the two `exports.json` reports generated from the same sources in a dedicated folder as `native.json` and `wat.json`. Each file may contain up to 32,768 bytes.

The [sample function](tests/exports) takes an `i32` and an `f32` and returns an `f32`. Changing every `f32` to `f64` in the WAT report yields `Different` at the first mismatched parameter. Point `--file-root` at your folder for a real comparison.

```sh
cerune project plan luve-exports --manifest Cerune.toml --route vm
cerune project run luve-exports --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root tests/exports < tests/exports.jsonl
```

Read `cerune://evidence/exports` from the MCP client. Reading and searching access the same one-line summary.

| Result | What to check |
| --- | --- |
| `Matched` | Count of public names with matching parameter types and order, return types, function IDs and declaration locations. Call each library to check its runtime behavior. |
| `Different` | For example, `parameter native-index=0` points to the parameters of the first function in the Native list. |
| `Rejected` | For `wat expected-value byte=20`, inspect byte 20 of the WAT document. Indices and offsets start at zero. |

Names, source and raw file contents stay local. This application has read access only to the two reports. Restart Luve to load updated input. When upgrading existing clients, review the added [permissions](Cerune.permissions.toml) and use the new digest shown by `project plan` for each application.

## Compare constant evaluation counts

`luve-constants` uses [Paletta](https://github.com/Cerune-Lang/Paletta/blob/d18c59a3f5e632d8938f4a03d013fae19a13e3d2/docs/constant-evaluations.en.md) to compare the number of instructions used to evaluate each constant in IR and VM images built from the same source. Try the [sample reports](tests/constants) with Cerune v0.12.0.

```sh
cerune project plan luve-constants --manifest Cerune.toml --route vm
cerune project run luve-constants --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root tests/constants < tests/constants.jsonl
```

Read `cerune://evidence/constants` with MCP `resources/read`. The sample returns `IR / VM | Matched / 一致 | count=2 steps=48`. Both reports record 39 instructions for constant ID `2` and 9 for ID `5`. The `cerune_search` tool searches this single line.

| Result | Meaning |
| --- | --- |
| `Matched` | `count` is the number of constants with recorded counts. `steps` is their total instruction count. |
| `Unrecorded` | Both reports have zero recorded counts. |
| `Missing` | For example, `side=vm id=5` means the VM report lacks the entry for ID `5`. |
| `Different` | The first differing ID and the two instruction counts. |
| `Rejected` | Check the format of the report named by `ir` or `vm`. For `pair`, check that both images came from the same source. |

To compare saved images called `program.ir.json` and `program.vm.json`, create two inspection reports with a development build of Cerune that reports `constant_evaluations`. In Bash, run the following commands.

```sh
reports=$(mktemp -d) || exit 1
cerune inspect-image ir program.ir.json --json > "$reports/ir.json" &&
cerune inspect-image vm program.vm.json --json > "$reports/vm.json" &&
printf '%s\n' "$reports"
```

Replace `--file-root tests/constants` in the startup command above with `--file-root "$reports"`. Luve reads both files at startup, up to 32,768 bytes each. Restart after changing a report. Source text, paths and hashes stay local.

## Compare saved standard output

`luve-output` compares `expected.stdout` and `actual.stdout` without rerunning the original program. At startup it reads each UTF-8 file once, up to 65,536 bytes per file, and calls [Paletta’s `compare_output`](https://github.com/Cerune-Lang/Paletta/blob/328651e20015c281ab1cc82d88899a86bc471ce3/lib/evidence.ceru#L43).

Try the [sample files](tests/output) in Bash. Check the [two files Luve may read](Cerune.permissions.toml) in the plan, then enter the `permissions-sha256` value it prints.

```bash
cerune project plan luve-output --manifest Cerune.toml --route vm
read -r -p 'permissions-sha256 = ' pin &&
  cerune project run luve-output --manifest Cerune.toml --allow-read . --route vm \
    --permissions-sha256 "$pin" --file-root tests/output < tests/output.jsonl
```

The `resources/read` request in [tests/output.jsonl](tests/output.jsonl) reads this line from `cerune://evidence/output`.

```text
Different / 不一致 | offset=8 line=2 byte_in_line=2 expected_bytes=10 actual_bytes=10 line_endings_only=false
```

The expected output is `status\n10\n` and the actual output is `status\n11\n`, with `\n` denoting LF. The first difference is at byte 2 of line 2, or byte offset 8 counting from zero. When `line_endings_only=true`, replacing CRLF with LF in both files makes them match.

The session keeps only the summary. Searching for `byte_in_line` with `cerune_search` finds this line. Searching for `status` from the original text returns no hits.

To compare your own files, set `--file-root` to their directory. Use only data suitable for publication because traces can contain the input text. Restart Luve after updating either file.

## Read saved results

Place the two files below in an empty `target/reports`. Luve reads them on startup and returns fixed summaries.

| File | MCP URI | What the report checks |
| --- | --- | --- |
| `program.record.json` from [Paletta](https://github.com/Cerune-Lang/Paletta/blob/32393af533336fe5419eaf17e7447ca4d2f87093/README.en.md#verify-an-earlier-single-file-cpu-run) | `cerune://evidence/cisa` | Cisa's 17-word ROM printed 20, 10 and 12 on four routes and exited normally |
| `liseos.entry.json` from the `liseos-entry` artifact in [LiseOS CI](https://github.com/Cerune-Lang/LiseOS/actions/workflows/bootstrap.yml) | `cerune://evidence/liseos` | QEMU reached `main` in the selected ELF |

Supply two lowercase SHA-256 values from trusted builds. Set `compiler` to the output of `cerune digest --compiler` from the compiler used for Cisa. Set `elf` to the digest of the booted `liseos.elf`. Check the source repository and commit of any CI reports you use.

```sh
cerune project plan luve-evidence --manifest Cerune.toml --route vm
cerune project run luve-evidence --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 d6504659616448053231fc0a50468dd2a7fc1a88b74d73ec06b1372017892ada --file-root target/reports -- "$compiler" "$elf"
```

A mismatch gives “Record rejected” for that resource. Search covers the two summaries. Raw records and hashes stay local. To repeat a check, run Paletta or the LiseOS boot test and restart Luve with the new results.
