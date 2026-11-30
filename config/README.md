# 锁文件和证据

`target.json` 中固定 ABI 来自用户要求；规范化内核配置 SHA256 在本地由原始 kernel-config.gz 计算。原始 gzip 原封不动存于 private/reference，不提交、不上传。

`build-lock.json` 的 null、空 feeds 列表和 false 是真实缺口，不是默认值。先取得原固件发布方的公开 `config.buildinfo`、`feeds.buildinfo`、工具链/SDK、额外补丁说明。当前 SNAPSHOT 的 buildinfo 不能替代原始资料。

`source.original_config` 填入包含 `url`（公开 HTTPS，无凭据或查询参数）及 `sha256`（真实 64 位散列）的对象。`source.feeds` 的每项包含 `name`、`url`、`commit`（原始完整 40 位提交），须覆盖全部原始 feeds，至少有 luci。`source.patches` 依实际顺序列出公开额外补丁的 URL / SHA256；主提交自带补丁不重复添加。完成原始来源核对后才能将 `extra_patches_complete` 改 true。

`sdk` 若非 null，需要 `url`、`sha256`、`provenance`、`source_commit`、`kernel_directory` 字段。source_commit 必须与原始主提交一致，kernel_directory 是 SDK 内相对路径，且不能逃出解包根目录。SDK 内须有 `.config`、`.config.set`、`.vermagic`、`Module.symvers`、`vmlinux`、`include/config/kernel.release`，还需固定原始 feeds。普通用户态 SDK 若缺符号表/内核树就改源码模式，不向其中复制别的内核资料。

取得设备只读摘要后，在本地执行 `python scripts/import_inventory.py private/inventory.txt`，审阅 `git diff -- config/target.json`。只导入包名版本、文件名散列、内核版本、设备标识及模块 vermagic；不接受未知字段，不导入 UCI、网络配置或密钥。共享库和已安装模块以实际文件 SHA256 比对，无法证明时停止发布。

完整内核配置指纹只忽略注释和条目顺序，保留所有显式值，包括编译器和 pahole 信息。由于原设备使用 pahole 1.28，而 runner 的软件包版本可能不同，若出现 CONFIG_PAHOLE_VERSION 差异，需要固定并校验原工具，不应删除配置项或放宽比对。工具链也须有实际 GCC banner `r0-0d73406` 证据；不能只写一个相同的版本字符串。

2026-11-30：原始构建工件已取回。original_config 现支持 path/sha256/provenance 格式，path 只能解析到项目 config/historical 内；也继续支持公开 URL/SHA256。已恢复原始配置及四个 feeds 提交，extra_patches_complete 仍为 false，不能据此编译发布。
