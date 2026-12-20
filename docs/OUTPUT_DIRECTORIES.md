# Operator media directories

Updater 1.0.11 adds `updater_outputs_configure` through the same Web, MCP and CLI
Job path. It configures the YuE2 publication directory for an installed
Generation image with Controller 1.0.1 or newer. Other providers retain their
existing configuration; this is not a general mount or environment editor.

The Generation card shows **YuE2の出力先** after initial setup completes. Supply an
existing absolute host directory. The runtime UID/GID 10001 must be able to read,
write and traverse it, including its parents. Updater checks permissions with
that identity, including ACLs. It does not create directories, change ownership
or permissions, move existing files, or delete media. Symlinks, system paths,
managed app/state overlap and private-mount overlap are refused.

Finish generation before changing the directory and do not submit another job
until the configuration Job finishes. The manager checks authenticated
Controller idle status immediately before stopping Generation. This check is
not a fence against another client submitting work concurrently. No GPU runtime
switch or generation is performed by the configuration operation.

Web saves the choice via this same typed request:

```json
{
  "application_id": "flamoris-generation-mcp",
  "request_key": "operator-output-choice-1",
  "directories": {"yue2": "/srv/media/music"}
}
```

CLI uses `flamoris-updater call --url <updater-url> --tool updater_outputs_configure
--arguments <json-file-or-stdin>`; consult `call --help` for the installed syntax.
The directories/key are not secrets. Reuse the same request key after a lost
response; different arguments under that key are refused. Poll
`updater_managed_job_get` with the returned `job_id`. A new key represents a new
operator choice, not a recovery retry. An empty `yue2` value disables publication
and removes the dedicated mount without deleting any output.

The source of truth is the installed profile's `output_directories`. Generation
receives a writable bind at `/data/music-output` and an explicit Docker
environment override `FLAMORIS_YUE2_OUTPUT_ROOT=/data/music-output`. The protected
`runtime.env` bytes are preserved. An empty choice overrides that variable with
an empty value. Recorded layout exposes media directories/mounts separately
from private mounts and configuration.

Configuration is a durable Job at the same release: the installed package,
image and settings stay the same; the previous container is retained until a
verified replacement is running. Configuration Job identity is separate from
the current executable package Job, so previous deletion cannot remove the
current package. Normal subsequent compatible releases reuse the operator
choice; catalogs cannot supply media directories or silently overwrite it.
Ordinary mount/security drift remains rejected.

Failure/interruption records `recovery_required`, retains the old container and
does not replay the operation automatically. Do not resubmit with another key;
inspect recorded layout/logs and actual containers with Server Manager. There
is no promise of automatic rollback. Completed human media copies are managed
by the operator, while private Job archives and reproducibility authority remain
in Generation's original outputs area. See the owning Controller storage guide
for publication naming and deletion behavior.

Public defaults contain no private host path. The example above is illustrative;
deployment-specific paths and acceptance records belong in private operations
documentation.


## Shared reference input (1.0.12)

The Generation card also shows **参照画像の共有フォルダ** for Controller 1.0.3 or newer. Select the exact existing ComfyUI input directory. The same bounded Job accepts `directories: {"comfyui": "/absolute/existing/input"}`; the operation name remains `updater_outputs_configure` for compatibility. It records `input_directories.comfyui`, a writable bind to `/data/comfyui-input` and an explicit `FLAMORIS_COMFYUI_INPUT_ROOT` startup override. Compatible updates retain the choice. No additional host mount unit, symlink, model installation or relocation is used.

The path must be separate from models, private app state and human output directories. Runtime UID/GID 10001 needs read/write/traverse access. ComfyUI must read the Controller's confined `flamoris-inputs` copies using the existing directory permissions/group or ACL. Updater does not change these permissions or prove ComfyUI model/node compatibility. Existing files are preserved. An empty value disconnects the bind without deleting images. After configuring this field, use Updater 1.0.12 or newer. Actual reference generation is a separate acceptance check.

## 学習済みLoRA（Updater 1.0.20）

Generation Controller 2.5.0 以降のカードで「学習済みLoRA」を開きます。
署名検証を有効にした Generation と Hub が必要です。設定は管理者が操作できる
範囲に限定してください。Updater 自身にはユーザー認証がありません。

1. ComfyUI 出力のうち、末尾が `flamoris-lora` の既存ディレクトリだけを指定します。
   UID 10001 にディレクトリの読み取りと通過、対象の重みの読み取りが必要です。
   所有者以外が読めない重みは、管理者が承認した原本に限って読み取り ACL を設定します。
   Updater は個別の重みの検査、権限変更、フォルダ作成を行いません。
2. 登録先は既存の読み取り専用モデル領域の直下にある `loras` に固定されます。
   署名済みジョブの issuer と subject を確認し、許可するクライアントを1件指定します。
   秘密鍵の入力は不要です。「一覧のみ」では両方のマウントを読み取り専用にします。
   「一覧と共有モデルへの登録」では登録先だけに書き込みを許可します。
   登録先はサービスと管理者だけが書き込める領域にし、0640 の新規ファイルを
   ComfyUI が読めるよう専用グループと setgid を設定してください。
3. 生成がアイドルのときに保存します。既存の設定ジョブが Generation を再起動し、
   実際のマウント、権限、環境変数とヘルスを確認します。以後の登録は再起動不要です。
   同じ環境変数で既存の出力先や登録権限を設定済みの場合は競合を解決してから使います。
   互換更新や参照画像の設定変更では選択を保持します。古い Controller への変更前には
   接続を解除してください。解除してもファイルは削除されません。

CLI、Web、MCP で同じ `updater_lora_configure` を使います。以下は架空の例です。

```json
{"application_id":"flamoris-generation-mcp","request_key":"example-1","binding":{"training_directory":"/srv/example/flamoris-lora","issuer":"hub","subject":"client-a","allow_register":true}}
```

新しい request_key と `"binding":null` で解除します。旧ジョブで証跡が欠落した場合のみ、
binding の recovered に、別途保管したジョブ ID ごとの sha256、bytes、pairs を
最大16件指定できます。署名のないジョブには権限を付与しません。対象やパスを変更する際は
証跡を再確認してください。保存後はジョブの状態を確認し、不明な結果を再送しないでください。
Generation 側の loras.list、loras.register、models.get、実際の画像生成は別々に確認します。

## Files connection

Updater 1.0.21 以降の Generation MCP 2.7.0 以上のカードで「Filesから原画を取り込む」を開きます。
バージョン判定には Generation MCP の配布版を使います。組み込み Controller 2.6.0 に対応します。

1. 管理者だけが利用できる HTTPS またはローカルの管理画面で操作します。Updater には利用者認証がありません。
2. Files の直接転送を有効にし、Generation から到達可能な HTTPS オリジンを確認します。
   画面にはホストと必要なポートまでを指定します。パスや認証情報を含めないでください。
3. 許可するルート ID と、その直下からの相対フォルダを分けて入力します。
   例は `assets` と `training/example` です。配下の画像が共有の管理入力に入ることを確認してください。
4. Hub の署名検証が有効な発行者とクライアントを指定します。既存の LoRA 設定は初期入力に使います。
   Files の許可は別に保存され、LoRA の登録権限は変更しません。
5. Files の専用トークンをパスワード欄に入力します。変更時も再入力が必要です。
   トークンをチャット、コマンド引数、公開ログに貼らないでください。
6. Generation が空いているときに「Files接続設定を保存」を押します。
   実行中のジョブを確認し、完了まで新たな生成を控えてください。既存の手動設定と競合する場合は停止します。
7. 設定ジョブはコンテナの環境変数とヘルスを検証します。接続先への認証や実データ取り込みは別工程です。
   [直接取り込み仕様](https://github.com/flamoris-jp/flamoris-generation-mcp/blob/main/docs/LORA_TRAINING.md#direct-files-import-270)に従い、許可した画像の固定版で確認してください。

`updater_files_configure` takes `application_id` (flamoris-generation-mcp),
`request_key`, `binding` (origin, issuer, subject, root_id, prefix) and a write-only
`token` of 32–512 visible ASCII characters. Use the operator form to submit secrets.
Disconnect with a null binding and no token. A changed credential requires a new request key.
A lost receipt must be reconciled in history before resubmission.

The helper supplies FLAMORIS_FILES_ORIGIN, FLAMORIS_FILES_TOKEN and FLAMORIS_FILES_GRANTS
via a private, versioned environment file. The base environment stays intact. Public profiles
contain the binding and a receipt ID only. Docker administrators can read container environments.
Compatible upgrades retain the selected configuration. Disconnect removes it from the
active container. Private historical configuration and retired containers may still contain
old credentials. Revoke obsolete tokens at Files. No original or imported image is removed.
