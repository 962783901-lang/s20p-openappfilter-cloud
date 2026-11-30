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

## 接管排错与实际重建（2026-11-30）

新增 reconstruct 模式，允许从已经固定的源码/配置/feeds生成实际编译证据。原始定制补丁完整性仍为 false；source/sdk 发布门禁、全部兼容检查保留，reconstruct 在 verifier 和 final gate 都禁止发布安装包。调查构建不等于可安装产物。

46341225341 与 46341664987 已实际克隆固定源码和 feeds，配置阶段失败。后者诊断证明 CONFIG_PACKAGE_kmod-oaf=m 已存在；根因是本地 config_values 正则仅允许下划线，漏掉包名中的连字符。已修复并新增回归测试。旧包缓存不是最终查明的根因。

最新实际重建运行 46342047445，对应提交 acfbd9f8ea70d4986dd3d4c1ddd2bee48b4fc96a。正在云端执行。已增加真实历史提交 0d734069a8ec7d5f63a6b88c5010ee3f34844124 的工具链重建步骤：先在真实提交上构建，再回到内核源码提交；不修改 banner、vermagic、ABI 或包依赖。源码比较若出现内核补丁目录外变化会停止。

后续脚本已准备将云步骤拆开显示配置、工具链、ABI、内核、OAF依赖与验证，且只编译 OAF 及依赖闭包，避免构建原固件全部无关插件；这些后续改动不影响当前正在运行的旧提交。26项本地检查通过。INSTALL 已按用户已有安装/加载授权更新，仍须备份、模拟安装和启动前审查。

IPK 链接解析改为按路由器根目录约束，允许 ../modules.d 这类安全链接、拒绝越界；266个历史包全部读取成功。314个模块与87个共享库对比哈希全部一致，零差异、零解析错误。此结果更新此前290/86及30个排除包的记录，不代表 OAF 已编译或安装。

内核补丁范围审计进一步完成：历史清单178个内核包的定义全部来自固定主源码或原始固定feeds，无未锁定custom目录内核包。已保存 config/kernel-patch-audit.json 及原始公开 manifest，附全部历史脚本哈希。新的source门禁允许以该有哈希、完整模块来源覆盖的内核/OAF依赖审计作为依据；原始全部无关用户态插件完整性仍明确保持false，不声称重建整个固件。准备脚本会逐项核对178个包的实际Source-Makefile，差异即停止；所有运行时兼容门禁仍生效。

正式source运行46343369625已排队于调查运行46342047445之后。source可发布仍须完整自然ABI、配置、工具链和包验证全部通过。新增公开原工件作为运行库/已安装符号提供模块的比对参考，校验整个下载SHA256及逐文件设备哈希，不上传设备提取物，不将参考核心包加入安装列表。本地实读266包验证通过176个库名称及别名（含musl加载器）。

设备安装基线已通过SSH只读tar输出下载到private/install-backup-2026-11-30，含配置、opkg状态、rc.d及网络关键文件哈希；压缩包31460字节/120项，已离线读取校验。设备没有待提交UCI变更，内核/ABI不变，HNAT启用。此次只做本地备份，未在路由器创建文件；实际安装前仍须按候选包补齐受影响文件并复核状态。


## 2026-11-30 本次失败实证与修复

46342047445 的 check-run annotation 明确为 System.IO.IOException: No space left on device，runner连自身日志也无法写入；日志下载ZIP为空，不属于已取得编译器报错。46343754807 在单元测试停止：kernel-patch-audit.json本机CRLF哈希7875a10b…，Git提交LF哈希ac21fd10…，锁定值此前误用了本机值。

已将审计JSON保存为LF并锁定真实LF字节SHA256；历史原始输入在gitattributes标记-text保留证据原字节。新增完整有效证据链回归检查，本地28项测试通过。云端仅清理临时GitHub-hosted runner预装的无关SDK和Docker镜像，编译前要求至少40GiB空闲。没有修改内核配置、ABI、vermagic或兼容性门禁。当前没有可安装IPK，设备未作安装变更。

修复提交 d8f6727402a49954d2247ea1671856c6e4f07620 已推送；source运行46353894041已启动。云端脚本测试、原始证据门禁、runner准备与40GiB空间预检均通过，已进入固定源码准备阶段。此为进度记录，并非编译或安装成功。


## 2026-11-30 构建成功与实机安装

已通过：完整自然ABI 06f02ebb77fcf1359d7fbdd53f80e5d3、内核6.6.158、完整内核配置、原工具链身份、IPK静态符号/库/依赖检查。设备端全部SHA256与opkg --noaction模拟通过，四个包正式安装返回0。258个不可变安装文件逐项哈希匹配。

已安装：kmod-oaf 6.6.158-r1；appfilter 6.1.8-r1；luci-app-oaf 6.1.4-r1；luci-i18n-oaf-zh-cn 26.110.21645~569f93b。oaf内核驱动版本5.3.3为该上游版本的实际内部版本，并非ABI或包版本伪造。

实机状态：oaf模块init ok；appfilter服务running；ubus appfilter get_oaf_status返回engine_status=1，内核6.6.158，服务6.1.8。自启动链接已由正常postinst建立。没有刷机、重启、强制安装或替换系统核心包。

默认过滤开关enable=0；流量记录record_enable=1；disable_hnat=0，HNAT保持enabled。网络、防火墙、DHCP、SSH配置安装前后SHA256完全一致，无待提交UCI变更。安装默认user_mode缺失触发一次空值写入及UCI缺项提示，已仅在appfilter配置补充user_mode=0并执行oaf_rule reload成功，未改包内容。

管理入口：浏览器打开路由器后台192.168.30.1，登录后进入“服务 → 应用过滤”（可能显示App Filter），或访问 /cgi-bin/luci/admin/services/appfilter 。刷新页面或重新登录以加载新菜单。

实际识别与拦截效果尚未验证：已产生客户端/访问记录，但检查时非零Appid记录为0。不能据此声称应用识别、阻断规则或吞吐测试已通过。不为测试擅自关闭HNAT或开启过滤规则。

IPK与原始云端报告保持原字节；SHA256SUMS对应原始云端文件。本文件为额外实机报告，不在原清单内。COMPATIBLE.json中的静态状态是原始构建证据，不改写为已验证过滤效果。

备份与详细含设备信息的日志仅保存在项目private/install-backup-2026-11-30-final目录，不在交付压缩包或GitHub仓库中。

重新安装时遵循INSTALL.md：先核对完整kernel包版本、备份、校验SHA256并opkg --noaction；任何不匹配立即停止。不使用--force参数。首次启动若缺少user_mode，可执行：

```sh
uci set appfilter.global.user_mode='0'
uci commit appfilter
oaf_rule reload
```

不要为了获得统计数据勾选“禁用硬件加速”。过滤规则与加速互相影响时另行测试。



# 应用统计空白修复结果（2026-11-30）

已在实机修复，未重编译或替换IPK。

原因：原OAF工作模式为网关模式work_mode=0，识别hook为FORWARD。现有OpenClash的透明代理规则将连接重定向/TPROXY至本机，相关流量不经该识别路径。将OAF自己的工作模式改为旁路采集work_mode=1后，使用已有PREROUTING采集路径，立即出现有效Appid；此设置不改变路由器的主路由/旁路由网络拓扑。

仅更改appfilter.global.work_mode：0→1。先只改运行时sysctl验证，再经上游ubus set_app_filter_base保存并加载。保持enable=0、record_enable=1、disable_quic=0、app_filter_mode=0、disable_hnat=0。没有开启拦截或关闭硬件加速。

实际验收：TianTian的dev_list返回Google（Appid8079），dev_visit_list返回total=1，dev_visit_time返回60秒。另一台终端返回华为云（Appid7011），统计60秒。已证实内核识别、守护进程记录、页面所用ubus访问/时间接口均有数据。不是伪造记录或注入统计数据。历史空白时段无法补录；只统计可识别的新流量。

最终HNAT=enabled、OpenClash enable=1，appfilter服务running。network/firewall/dhcp/dropbear四个配置文件逐字节与本次修复前备份一致，无待提交UCI变更。仅OAF采集模式已持久保存；未重启设备。服务自动启动保持原有状态。

后台刷新“用户列表”，选择TianTian→设备详情查看Google及访问时间。短连接/短时间使用先按上游统计周期累计，不保证所有App及所有加速/加密流量均可识别。阻断规则、吞吐和长时间稳定性未进行验收。

如重新安装后需要同样设置，先确认disable_hnat=0、没有未提交UCI变更，备份appfilter配置后：

```sh
ubus call appfilter set_app_filter_base '{"enable":0,"work_mode":1,"record_enable":1,"disable_quic":0,"app_filter_mode":0}'
```

原IPK与SHA256SUMS不变；本报告及先前实机结果为原云工件以外的附加报告。private/dpi-fix-2026-11-30保存本地设备备份与真实接口响应，不上传。


# OAF页面布局修复（2026-11-30）

已直接应用到路由器/usr/lib/lua/luci/view/admin_network/user_status.htm，仅追加限定OAF表格/弹窗的CSS，不改识别或统计数据。

浏览器实测当前Vantage主题对表格施加负边距，表格比滚动容器向左超出20px；弹窗th计算样式为sticky、top=52px。修复限定两个OAF表格margin=0、表头正常文档流，扩大设备和IP列并禁止MAC/IP换行，弹窗适配视口并在内部滚动。未修改全站主题。

应用后以新浏览器会话登录真实路由器测试，无临时CSS注入：1600/2260/1100宽度下表格左缘与容器对齐，页面无额外横向溢出；1600x1000和390x844下弹窗位于视口内，表头不与首行重叠。真实页面截图和原文件备份仅存private/ui-layout-2026-11-30。

刷新页面（Ctrl+F5）生效。现有IPK保留原始已验证字节，包自身不包含此次后加的页面补丁。若覆盖安装原IPK，需重新应用补丁；项目prepare.py已加入同样补丁，未来云编译自动带入，当前未为纯样式改动重新编译内核。

手动应用：先备份路由器上述user_status.htm，再用本目录user_status.htm替换同一路径，权限0644。回滚时恢复备份模板。不要修改其他文件或安装不匹配的内核包。


## FlowLens 2026-11-30

GitHub Actions run 46375203923: success. Installed luci-app-flowlens 0.1.27-r2 and nlbwmon 2024.02.21~c7616bcf-r1 after dependency, ELF and opkg simulation checks. Desktop/mobile visibility guards rebuilt from source in cloud. Real LuCI browser checks passed without JavaScript errors; device JSON and throughput observed. Kernel ABI and network/firewall/DHCP/SSH configuration unchanged. Delivery: 交付/S20P-FlowLens-云构建安装包.zip.
