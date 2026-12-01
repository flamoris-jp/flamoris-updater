# 切り替え前に失敗した更新ジョブを終了する

1.0.18で追加し、1.0.19で通常の0644 bootstrap設定ファイルの読み取りを修正しました。
公開・導入・実機確認は別の工程です。
対象は、既存のDockerアプリの更新が `download`、`verify_current`、
`verify_migration_input`、`stage` のいずれかで失敗した場合です。

完全な実行記録に停止・切り替え・DB移行の着手がなく、登録済み旧版が
正常に稼働していることを確認できた場合だけ、ジョブを `failed_safe` で
終了します。候補のプロファイル生成を再実行しないため、設定生成そのものが
失敗した場合にも使用できます。

インストール、Native更新、Updater自身の更新、停止着手後、履歴欠損、
未知の操作、別の実行中・復旧待ちジョブがある場合は拒否します。
旧版を起動し直す操作や、DB・設定・データの復元ではありません。

## 通常の管理画面・MCP・HTTP・CLI

管理画面の「ジョブの詳細・経過」で、失敗した更新の
「切り替え前の安全確認」を実行します。確認結果を読んでから
「失敗したジョブを安全に終了」を押します。

| 操作 | 引数 | 結果 |
| --- | --- | --- |
| `updater_update_recovery_check` | `application_id`, `job_id` | 読み取り検証と `verification_digest`。ジョブは変更しない |
| `updater_update_recovery_close` | 同じIDと `verification_digest` | 再検証後、終了と復旧レシートを一つのトランザクションで保存 |

CLIでは `flamoris-updater call --url <導入済みURL> --tool <上記操作> --arguments <JSONファイル>`
を使用します。任意のパス、コマンド、フェーズ変更は受け付けません。

確認と終了の間でジョブ・旧版登録・実行記録・コンテナが変われば終了を拒否します。
同じ終了要求を再送した場合は、保存済みレシートを返します。再度の更新や
終了処理は実行しません。応答喪失時はジョブとレシートを確認します。

元のエラー・失敗情報・停止位置・リクエストキー・実行記録を保持します。
取得済みファイル、ステージしたイメージ、設定、DB、データ、旧版は削除しません。
元の更新リクエストキーは同じ終了済みジョブを指し続けます。
原因を修正して再び更新する場合は、新しいリクエストキーを使用します。

## 旧Updaterがジョブに塞がれて自己更新できない場合

独立した管理者のコンソールまたはSSHで、新版配布物の専用コマンドを実行します。
通常のUpdater MCPは、旧版に存在しない復旧機能を呼ぶことはできません。

1. [配布物の取得・検証](DISTRIBUTION.md)に従い、対応CPUの1.0.19 Native
   archiveとSHA256SUMSを取得します。ハッシュとbundleの索引を検証し、
   管理者所有の新しい展開先へ配置します。**bootstrapは実行しません。**
2. Server Managerと既存の[配置・ログ](DIAGNOSTICS.md)で、対象ジョブ、
   稼働旧版、実際の `setup.json`、Web・manager・supervisorのunitを確認します。
   保留中の別ジョブがあれば、この手順で実行しないでください。
3. 既存の3サービスを停止します。アプリのコンテナは停止しません。

   ```bash
   sudo systemctl stop flamoris-updater.service flamoris-updater-manager.service flamoris-updater-supervisor.service
   ```

4. 展開した配布物の `bin/flamoris-updater-pre-cutover` で読み取り確認します。
   下記のパスとIDは、観測した値に置き換えます。

   ```bash
   sudo /reviewed/runtime/bin/flamoris-updater-pre-cutover \
     --setup /observed/updater/setup.json \
     --application example-app \
     --job job-REPLACE
   ```

5. `verified_pre_cutover`、旧版・失敗対象版、返されたダイジェストを確認してから、
   同じコマンドに次を追加します。

   ```text
   --apply --verification-digest sha256:REPLACE
   ```

   コマンドは3サービスが存在し、すべて `inactive` であることを検証します。
   検証中の変化や不明な結果ではジョブを閉じません。DBの直接編集や
   エラーの無視、別のキーでの同一更新再実行は行わないでください。
6. `failed_safe` レシートを確認します。unitや設定は変更されていません。
   既存の3サービスを起動し、元のジョブが履歴に残り、旧版が稼働していることを
   確認してから、通常の自己更新で1.0.19へ進みます。

   ```bash
   sudo systemctl start flamoris-updater-manager.service flamoris-updater.service flamoris-updater-supervisor.service
   ```

固定supervisorの元の配置、既存設定、制御ジャーナルを保持します。
終了済みレシートがある場合、再実行は同じレシートの読み取りになります。
未確定・終了拒否時は[診断手順](DIAGNOSTICS.md)に戻ります。
