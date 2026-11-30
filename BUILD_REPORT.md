# 执行结果（2026-11-30）

状态：未能编译；未取得可验证 IPK；未安装、加载模块或启动服务。当前网络未改动。没有使用容器绕过宿主内核限制。

已完成运行时证据提取并保存在本地 private。真实内核 6.6.158，kernel 包 6.6.158~06f02ebb77fcf1359d7fbdd53f80e5d3-r1，vermagic 为 6.6.158 SMP mod_unload aarch64。云工作流与验证脚本已有，先前 19 项本地门禁测试通过；这不代表交叉编译成功。

本轮找到 yhlh9982/Actions-OpenWrt-MT798X 的历史 S20P 发布，标签 24.10-clx-s20p-Yuzhii0718-openwrt-24.10-6.6-20261014-2320。历史清单全部 512 个包版本与当前设备一致，设备另有 24 个包。完整 kernel 包也一致。这是强来源线索，尚不等于二进制相同或内核复现成功。

对应 Actions run 为 38562555995，工作流提交 3980fd68000554e023ca50008cfa2e1c88eb24df。已取回该提交的工作流、设备配置种子和 3 个 DIY 脚本。原工作流对源码、feeds 和多个自定义包使用浮动分支，不能把配置种子当作原始完整 config.buildinfo，锁文件的缺失项继续保留 null/false。

API 返回完整 bin 工件 11905164811（433483661 字节，响应称未过期，截止 2027-01-12T12:16:21Z）；其中是否含 kmod-oaf、SDK、config.buildinfo、feeds.buildinfo 尚未验证。下载 API 返回 403 限流，公开 nightly.link 两种入口均返回 404。当前没有 GitHub 登录凭据，未创建远程仓库或触发 Actions。没有重复等待登录。

启动脚本审查发现 hnat.sh 在 disable_hnat=1 时会关闭硬件加速，并可能修改防火墙/重载；上游默认值为 0。后续安装必须检查实际配置及安装脚本，不能只依据默认值判断安全。尚未证明现有加速状态下能完整识别或过滤实际流量。

下一步：用户在本机完成 GitHub 登录后，先下载上述 bin 工件并核对 API SHA256，检查原始 buildinfo/包；再依据取回证据补锁，运行现有 Actions。若找到历史 IPK，仍需完整静态检查、本地备份、opkg 模拟安装及启动前审查。需要改防火墙或关闭加速时必须另行确认。

公开来源摘要：config/historical-candidate.json。调查原文件：工作文件/research/historical-*、对应历史 manifest。敏感设备提取：private/device-extract-2026-11-30，仅本地保存。未上传原始提取资料或凭据。

## 历史工件取回后的进展（2026-11-30）

已通过 nightly.link 的实际 GET 下载 bin 工件 11905164811；先前 HEAD 404 不代表 GET 不可用。433483661 字节的实际 SHA256 为 a5889e989662a0eed1fe56f25794f5eff3c7daa3457492e09259f4c5662a3752，与 GitHub API 摘要一致。

已取回公开 config.buildinfo、feeds.buildinfo、version.buildinfo，并原样保存 config/historical；不是设备私有配置。build-lock.json 已填写真实原始配置指纹和四个 feeds 固定提交。prepare.py 支持读取该目录内有来源记录且 SHA256 一致的文件，路径逃逸和哈希不符会拒绝。21 项本地测试通过，未执行交叉编译。补丁完整性仍为 false，不提前解除门禁。

离线读取历史 IPK，已比较的 290 个模块、86 个库与设备记录的 SHA256 全部一致；30 个包因检查器拒绝链接条目而排除，未声称其通过。工件共555条目录项，没有 OAF IPK、SDK 或 Module.symvers，不能直接安装 OAF。完整工件及比较明细保留工作文件/research，不上传。

现阶段阻塞收敛为：GitHub 未登录，以及原始定制源/工具链身份复现仍未完成。历史配置与 feeds 固定提交缺口已解除；前述“工件未下载/配置尚缺”的记录由本节取代。未安装、加载或启动 OAF，未改动路由器。

## 工具链来源进一步核查

已下载并验证 yhlh 工具链缓存的实际 SHA256 0ce153673f6048ed928d99b24952a1c8539a9a501b9d7a5f1bc09b4b3b2b811e。离线检查 GCC 可执行文件字符串为 OpenWrt GCC 13.3.0 r0-6e1f514，与设备 r0-0d73406 不符；拒绝作为原始工具链。pahole 包内有 dwarves-1.28 源路径，仅是工具线索。未执行这些 Linux 二进制。

已通过公开 commit patch 将设备编译器短修订解析为完整源码提交 0d734069a8ec7d5f63a6b88c5010ee3f34844124。其与运行内核源码 18eebfc 的公开 comparison diff 仅涉及 7 个 mediatek 内核补丁文件，未显示 tools/toolchain 变更。这提供了在原始提交上独立构建工具链、再用于最终内核源码的候选路径；仍需云端核验提交关系、完整源码差异、编译器实际输出和内核配置/ABI，不能修改编译器标识冒充复现。暂未实施未验证的工具链替换。

下一步优先事项：完成本机 GitHub 登录；随后核验原始定制源码完整性并在 Actions 中验证上述工具链复现路径。当前没有其他可安全执行的安装步骤，不等待无人交互的登录。

## 停止重复尝试的复核

本机 GitHub 非交互登录检查再次失败；无远程仓库、云编译或 OAF IPK。doctor 仍拒绝原始定制补丁完整性未确认的构建。公开资料及脚本工作已保存，未发现可安全安装的候选。相同登录阻塞跨连续执行仍存在，停止自动重复调查，等待本机完成 GitHub 登录后继续。未安装任何包或修改设备。

## GitHub 授权后执行（2026-11-30）

已验证账号 962783901-lang，已创建私有仓库 https://github.com/962783901-lang/s20p-openappfilter-cloud 并提交代码。原“未登录/未创建仓库”的记录已解除。

首次 Actions audit 46339888744 失败于 Ubuntu 依赖名称 python3-elftools。已修正为 python3-pyelftools，并启用该步骤 pipefail；提交 ef7d63efb93be5f5155837c11cd255cc3417987b。第二次 audit 46340051201 成功，诊断工件已下载到工作文件/actions/46340051201。audit 不是编译成功。

登录后取回历史 run 38562555995 日志，确认原构建命中工具链缓存 toolchain-mediatek-filogic-0e70d7888bc3c226；当前缓存 API 对该键返回0条，不能继续依赖它。日志及响应仅存本地工作文件/research。

源码模式 Actions 46340157440 已触发，仍遵守原始定制补丁完整性门禁，不会修改ABI或依赖字符串绕过。安装和路由器配置尚未变更。

源码运行 46340157440 已失败，prepare.log 明确报告原始定制补丁完整性未确认；未开始编译。诊断已下载。另修复工作流 shell 默认值为显式 bash，使所有带 tee 的步骤保留 pipefail，预检失败即停止，避免无效安装 runner 依赖。GitHub 已登录，无需用户重复授权。下一步是完成原定制源核查及工具链重建路径，不是再次登录。
