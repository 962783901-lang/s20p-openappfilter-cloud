# S20P OpenAppFilter：GitHub Actions 云端交叉编译

目标仅为现有 S20P 的 `mediatek/filogic`、`aarch64_cortex-a53`、内核 `6.6.158`、完整 kernel 包版本 `6.6.158~06f02ebb77fcf1359d7fbdd53f80e5d3-r1`。不调用本地 WSL2，不构建/刷写固件。已获 SSH 调查及在兼容检查、备份和模拟安装通过后安装的授权；禁止修改既有网络设置。

**当前交付状态：项目已建立；未执行云构建；无可安装 IPK。** 运行时依赖证据已提取。已找到 512 个包版本全部一致的历史构建；原始顶层配置和四个 feeds 固定提交现已从 SHA256 验证通过的历史工件取回；定制源码与工具链身份仍待确认，GitHub 尚未登录。脚本对缺失资料会停止，不会把同名 SDK 或当前 SNAPSHOT 当作匹配环境。

## 项目结构

```text
.github/workflows/build-oaf.yml   手动工作流：audit / source / sdk
config/target.json               固定目标与本地参考配置指纹
config/build-lock.json           主源码、OAF、feeds、补丁、SDK 的锁
scripts/discover.py              历史 SDK / kmods / 发布资料调查
scripts/setup-runner.sh          Ubuntu Actions runner 环境准备
scripts/prepare.py               校验锁、下载源码/SDK、配置固定 feeds
scripts/build.sh                 工具链、内核、依赖及 OAF 编译
scripts/check_kernel.py          自然 ABI 与完整配置指纹比对
scripts/check_toolchain.py       GCC / Binutils / 编译器修订检查
scripts/verify_ipk.py            IPK / ELF / vermagic / 符号 / 依赖验证
scripts/finalize.py              失败报告与最终产物校验门禁
scripts/router-readonly.sh       供用户手动执行的只读运行时信息采集
scripts/import_inventory.py      本地导入允许字段，不导入路由器配置
scripts/github.ps1              授权后建私有库、推送、触发、跟踪与下载
scripts/download-verified.py     下载后再次检查工件内校验清单
scripts/check-local.py           本地语法、工作流与安全门禁测试
scripts/doctor.py                本地阻塞项检查
INSTALL.md                      待验证后使用的手动安装与回滚说明
BUILD_REPORT.md                 调查与构建状态报告
BLOCKERS.md                     缺失资料和下一步
private/                        只在本地保存的原始资料，Git 忽略
工作文件/                       本地调查、工具和校验结果，Git 忽略
.work/                          Actions 源码、缓存、日志、诊断，Git 忽略
 deliverables/                  全部验证通过才创建，Git 忽略
```

## 使用流程

1. 阅读 `BUILD_REPORT.md`、`BLOCKERS.md`、`config/README.md`；当前已固定主源码与 OAF 完整提交，不固定尚不明来源的 feeds。
2. 本地测试需要 `python -m pip install -r requirements-local.txt`。执行 `scripts/github.ps1 -Action Login` 完成设备码授权（凭据交由 Git Credential Manager 保管）。GitHub 授权后，在 PowerShell 执行 `scripts/github.ps1 -Action Publish`，默认创建私有仓库 `s20p-openappfilter-cloud`。脚本不提交 `private`、`工作文件` 或 `.work`，不读取/输出令牌。
3. 先运行 `scripts/github.ps1 -Action Run -Mode audit`，调查结果在 Actions 的 diagnostics 工件中。audit 成功只表示调查运行完毕。
4. 补齐公开原始构建资料，填入有真实 SHA256 的锁文件；SDK 必须证明完整内核树、配置、符号表、工具链均匹配，否则用完整源码重建。
5. 使用本地只读采集流程补齐 vermagic、包版本和库哈希。原始配置始终保留本地，只提交不可逆指纹和允许的运行时摘要。
6. 重新提交锁文件，运行 `scripts/github.ps1 -Action Run -Mode source` 或 `-Mode sdk`。源码模式先执行原构建规则生成内核 ABI，再编译内核及已选包，不生成固件镜像。
7. `scripts/github.ps1 -Action Watch -RunId 实际运行ID` 跟踪；失败后查看 diagnostics 的 `first-errors.json` 和具体日志。修复首个实质错误后重新提交、运行。不自动无休止重试。
8. 仅在工作流最终验证通过时出现 `S20P-OAF-...-STATIC-VERIFIED-...` 工件。`scripts/github.ps1 -Action Download -RunId 实际运行ID` 会下载、复核校验清单，失败时只下载诊断工件。

也可在 GitHub 网页 Actions → S20P OpenAppFilter cloud build → Run workflow 手动触发。所有编译都在 `ubuntu-24.04` runner；本地仅做资料调查、仓库管理及脚本测试。私有仓库 Actions 分钟数、缓存与工件配额受账号计划限制。

## 验证边界

- 按固定源码的 `.config.set` 规则自然计算 ABI，并与 `.vermagic` 和目标 ABI 三方比较；不写入 ABI 或修改依赖。OpenWrt 包 ABI 与 Linux 模块 `vermagic` 是不同检查项。
- 内核配置比对保留每个显式配置值，不能用 `/proc/config.gz` 替代 OpenWrt 顶层 `.config`。
- ELF64 / AArch64、小端、模块安装路径、实际 vermagic、完整 kernel 依赖、Module.symvers 导出、GPL-only 符号和命名空间必须通过。`CONFIG_MODVERSIONS` 未启用，不声称 CRC 已验证。
- 用户态 musl 解释器、动态库依赖、运行库真实哈希和强未定义符号检查必须通过。暂不支持的版本化动态符号会拒绝发布。
- 递归选择缺少的非核心依赖；不打包替换 kernel、libc、opkg、网络/防火墙核心组件。已安装模块的符号提供者需有相同包版本、精确 kernel 依赖和模块哈希证据。
- 所有候选包只有通过整套静态验证才输出，状态为 **静态验证通过，待实机验证**。不声称安装、加载、DPI、firewall4 或转发性能已实测。

缓存仅包括 `dl` 下载与 ccache，键含 runner、锁文件和脚本指纹；不缓存已准备内核树和 staging_dir，避免错误 ABI 状态复用。下载内容仍校验源哈希，GCC ccache 以编译器内容校验。失败日志独立上传，不上传未经验证的 IPK 或原始用户配置。无 push / pull_request 自动触发，也无自动发布 Release。

新增 reconstruct 调查模式：根据已恢复的原始配置与 feeds 实际重建工具链/内核配置以定位差异；允许原始定制源审计未完成时收集编译证据，但 verify_ipk 和最终发布门禁都拒绝发布该模式产物。source/sdk 的原始资料门禁及所有 ABI、vermagic、工具链、符号、库和依赖检查仍保留。
