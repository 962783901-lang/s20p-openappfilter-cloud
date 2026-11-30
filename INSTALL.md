# S20P 安装说明：仅供静态验证通过后手动执行

**仅在取得静态验证通过的工件后使用本说明。用户已授权在兼容性检查、本地备份和 opkg 模拟安装通过后安装、加载已验证模块并启动服务。** 只使用包含 `COMPATIBLE.json`、`verification.json`、`SHA256SUMS`、`install-order.txt` 的成功 Actions 工件，且状态必须是 `STATIC_VERIFIED_AWAITING_DEVICE_TEST`。静态通过不等于实机安装/加载成功。本文命令不由云构建脚本执行；仅在既有授权边界内进行设备安装。不得改动网络、软件源、硬件加速或防火墙。

## 1. 编译前只读证据采集（可先做）

在项目根目录的 PowerShell 中手动执行：

```powershell
New-Item -ItemType Directory -Force -Path .\private | Out-Null
Get-Content -Raw -Encoding UTF8 .\scripts\router-readonly.sh | ssh root@192.168.30.1 'sh -s' | Set-Content -Encoding UTF8 .\private\inventory.txt
python .\scripts\import_inventory.py .\private\inventory.txt
git diff -- config/target.json
```

使用现有 SSH 登录方式，密码在 SSH 提示中输入，不写进命令或日志。采集脚本只读取 board/kernel、包版本、模块 vermagic 和库/模块 SHA256，不读取 UCI、账号或网络配置，不安装工具，不写入路由器文件。如果系统没有 modinfo 或没有现有模块，会明确报告缺少 vermagic；不要因此自动安装其他内核包。可以使用已有只读工具取得真实 vermagic 后补充本地摘要。

原始 `kernel-config.gz` 保留在 `private/reference`，**不要**上传 GitHub、Actions 工件或粘贴到 issue。云端只比对本地计算的配置指纹。

## 2. 下载与本地复核

授权后用 `scripts/github.ps1 -Action Download -RunId 实际ID` 下载，脚本会再次校验工件清单。也可从成功运行的 Actions 页面下载 `S20P-OAF-...-STATIC-VERIFIED-...`，解压后运行：

```powershell
python .\scripts\download-verified.py '已解压的工件绝对目录'
```

核对 `verification.json` 的 kernel 是 `6.6.158~06f02ebb77fcf1359d7fbdd53f80e5d3-r1`，架构为目标架构，安装包列表齐全，且 `device_tested=false`。diagnostics 工件用于排错，不包含可安装包。

## 3. 安装前检查和备份（按现有安装授权）

首先手动登录核对当前系统是否仍与编译目标一致：

```sh
uname -r
cat /tmp/sysinfo/board_name
opkg status kernel
opkg print-architecture
opkg list-installed | grep -E '^(appfilter|kmod-oaf|luci-app-oaf|luci-app-appfilter|luci-i18n-oaf) '
uci -q get appfilter.global.disable_hnat
```

kernel 包完整版本必须完全匹配，不能仅看 uname。若系统已经安装其他 OAF / LuCI 版本，不直接覆盖混装，先核对文件冲突及备份。若 disable_hnat 已是 1，暂停启动计划，先明确硬件加速的处理决定。

备份只保存在路由器临时目录和本机，绝不上传云端：

```sh
mkdir -p /tmp/s20p-oaf-backup
opkg list-installed > /tmp/s20p-oaf-backup/packages-before.txt
# /etc/config 备份包含私密资料，请保留在本地。
tar -czf /tmp/s20p-oaf-backup/etc-config-before.tar.gz -C / etc/config
```

在本机下载上述备份保存到项目 private 目录，例如：

```powershell
scp -r root@192.168.30.1:/tmp/s20p-oaf-backup .\private\
```

另行保存原 OAF 的 IPK、特征库和已有配置，记录安装前 appfilter / user_info 文件是否存在。备份并不能替代对原安装包的保留。

## 4. 上传并模拟安装

在已解压的成功工件目录中手动执行：

```powershell
ssh root@192.168.30.1 'mkdir -p /tmp/s20p-oaf'
scp *.ipk SHA256SUMS install-order.txt verification.json COMPATIBLE.json root@192.168.30.1:/tmp/s20p-oaf/
```

SHA256SUMS 还包含报告等文件，上传全部清单对应的普通文件，或按下面方法只核对 IPK 行；不忽略任何 IPK 校验失败。

路由器上执行：

```sh
cd /tmp/s20p-oaf
# 只选择 IPK 的清单行；报告文件由本地完整清单复核。
grep '  .*\.ipk$' SHA256SUMS | sha256sum -c -
# install-order.txt 由验证脚本按依赖先后生成，仅包含本工件的安全文件名。
opkg --noaction install $(cat install-order.txt)
```

若模拟安装提示 kernel、架构、依赖或文件冲突，停止。不要修改源地址、更新内核或用强制参数绕过。模拟安装仍可能使用当前软件源解析依赖，因此只接受验证报告已确认的版本；若当前源拟下载其他版本，暂停并重新核对。

## 5. 手动安装与验证

确认兼容检查、备份和模拟结果无误后：

```sh
cd /tmp/s20p-oaf
opkg install $(cat install-order.txt)
# 先检查配置与日志；安装脚本可能启用服务，必须关注是否已启动。
uci -q get appfilter.global.disable_hnat
/etc/init.d/appfilter status
logread | grep -Ei 'oaf|appfilter|unknown symbol|invalid module'
dmesg | tail -n 100
```

按 `install-order.txt` 先装缺少的非核心依赖，再装 kmod-oaf、appfilter、luci-app-oaf，最后装中文包。所有包在一次 opkg 调用中按文件列表交给依赖解析，不从其他来源混入 LuCI / 服务版本。

**启动前必须审查实际安装包与现有配置**：上游服务脚本会调用 hnat.sh，守护进程也会管理模块/规则。上游默认 disable_hnat=0，但不能依赖默认值判断旧配置。disable_hnat=1 时，相关路径可关闭 HNAT 并修改 firewall / turboacc。在确认相关配置不会触发网络变更后，可按用户已有授权加载已验证模块并启动服务；不得改变卸载加速或防火墙。无法保证边界时停止启动。

已获服务启动/模块加载授权，完成上述审查后启动并检查：

```sh
/etc/init.d/appfilter start
lsmod | grep -E '(^oaf|nf_conntrack|xt_conntrack)'
/etc/init.d/appfilter status
logread | grep -Ei 'oaf|appfilter'
dmesg | tail -n 100
```

出现 Unknown symbol、invalid module format、依赖错误、异常重启或网络异常时，停止进一步操作并保留日志。不要强制加载。

在 LuCI 中验证可见性、正常流量统计和规则效果。firewall4 与 kmod-ipt-conntrack 的组合需要实测；硬件 NAT 和软件流量卸载可能使流量绕过 DPI。关闭加速可能增加 CPU 负载、降低千兆吞吐，当前未提供测量结果或自动调整指令。

## 6. 回滚

失败后按已有授权回滚本次变更，停止服务，按实际包名先移除中文包和 LuCI，再移除服务及内核模块：

```sh
/etc/init.d/appfilter stop
# 若中文包存在，先移除；名称以 opkg list-installed 为准。
opkg remove luci-i18n-oaf-zh-cn
opkg remove luci-app-oaf
opkg remove appfilter
opkg remove kmod-oaf
```

不强制卸载忙碌模块，不重启路由器，不自动删除附带依赖。仅对这次新装、无其他使用者的依赖单独评估移除。若之前已有 OAF，用保留的原 IPK 及 appfilter / user_info 配置恢复原版本；不要把整个 etc/config 备份直接覆盖回去，以免恢复无关网络设置。恢复范围只限本次变更，不覆盖无关配置；不执行重启或网络重配置。
