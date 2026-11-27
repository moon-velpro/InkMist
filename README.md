# lnkMist OTA 静态托管准备（P1.4.2-R2）

本仓库仅托管设备 OTA 文件，不建设官网，不提供网页刷机。既有 LICENSE 保留原样。

唯一仓库：moon-velpro/InkMist；发布分支：main；发布目录：/(root)。
预期 OTA 根地址：https://moon-velpro.github.io/InkMist/

## 当前状态

本次只上传托管骨架、非固件网络探针和验证工具。没有发布正式固件，没有生成生产私钥，也没有更改设备端配置。正式发布者公钥和发布源尚未配置，设备 OTA 实机验收尚未完成。

channels/stable.json、firmware/<实际版本>/folio.bin、folio.bin.sha256 和 update-settings.conf 必须由现有 tools/ink_update_release.py 在维护者本地生成。本次不放空清单、不放测试签名、不虚构版本目录。不存在 stable.json 是有意的发布阻断。

## 目标发布结构

~~~text
LICENSE                              # 保留现有文件
.nojekyll                            # 原样发布静态文件
channels/
  README.md                          # 当前已上传
  stable.json                        # 签名和验证完成后才上传
firmware/
  README.md                          # 当前已上传
  <实际版本>/
    folio.bin                        # 原始应用 BIN，非完整 Flash 镜像
    folio.bin.sha256                  # 发布工具生成，不手工改写
update-settings.conf                 # 发布工具生成的公开配置，可留维护者本地
validation/
  range-probe.dat                     # 非固件，无可刷写内容
  range-probe.dat.sha256
tools/
  verify_pages_ota.py
~~~

## 需要维护者在 GitHub 网页执行

1. 打开 https://github.com/moon-velpro/InkMist/settings/pages 。
2. 在 Build and deployment 的 Source 选择 Deploy from a branch。
3. Branch 选择 main，目录选择 /(root)，点击 Save。
4. 确认 Enforce HTTPS 已启用；github.io 域名可能显示为默认强制启用。
5. 在 Actions 查看 pages build and deployment 成功后，验证具体文件地址。

不添加 CNAME，不改用其他域名，不创建其他仓库，不配置自定义 Actions 部署。本仓库没有 index.html，根目录出现 404 不能代替对具体 OTA 文件的验证。

官方配置说明：
- https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site
- https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https

## 首次网络验证

下载本仓库工具和探针到本地，使用 Python 3.10 或更高版本：

~~~powershell
python tools/verify_pages_ota.py --url https://moon-velpro.github.io/InkMist/validation/range-probe.dat --file validation/range-probe.dat --sidecar-url https://moon-velpro.github.io/InkMist/validation/range-probe.dat.sha256 --report pages-probe-result.json
~~~

工具使用系统信任的 HTTPS 证书链；拒绝重定向和压缩响应；核对 HEAD、完整 GET 的 Content-Length、字节数及 SHA-256；实际发送首段、非零偏移、中部和尾部 Range 请求，并严格要求 206、准确 Content-Range、长度及切片内容。

404、跳转、200 响应 Range、错误 Content-Range、缺少/错误 Content-Length、压缩或摘要不符，均为失败。Accept-Ranges: bytes 本身不算通过。工具只读网络并写本地报告，不上传、不启用 OTA、不部署 stable.json。

探针通过只证明该探针的服务行为。正式 BIN 必须在自己的最终 URL 重跑验证；桌面 TLS 通过也不能替代 ESP32-S31 的证书链、下载和安装实机验收。

## 正式发布流程（本轮不执行）

使用正式工程已有工具，保持原签名合同：

~~~powershell
python D:/M5papers3/InkReader-Metalio/tools/ink_update_release.py --app <已验收的原始应用BIN> --origin https://moon-velpro.github.io/InkMist/ --key-id <正式发布者标识> --public-key <公开P256公钥.pem> --private-key <源码树外离线保管的生产私钥.pem> --output <不存在的新发布目录> --channel stable --notes <更新说明>
~~~

不要执行尖括号占位命令。本工具不生成私钥。私钥不得进入仓库、网站、设备或上传包；不得使用测试密钥签正式版。

1. 维护者先完成固件验收，确认应用版本序号高于设备当前版本。当前 0.1.0 并非本次已发布版本。
2. 离线运行现有发布工具，生成并自校验 P-256 签名清单及原始应用镜像。
3. 先上传 firmware/<实际版本>/folio.bin 和 folio.bin.sha256；版本目录内容不可变，已有版本不得覆盖。
4. 等待 Pages 部署完成，对最终 BIN URL 运行下列验证；--file 必须指向发布包中同一原始应用镜像。
5. 全部通过后才最后上传 channels/stable.json，再次等待 Pages 部署并下载清单核验其字节及签名。签名验证使用正式工程现有 verify_envelope，不另立格式。
6. update-settings.conf 仅含公开配置，可由维护者另行分发；不得擅自变更生产设备配置。

~~~powershell
python tools/verify_pages_ota.py --url https://moon-velpro.github.io/InkMist/firmware/<实际版本>/folio.bin --file <发布包>/firmware/<实际版本>/folio.bin --sidecar-url https://moon-velpro.github.io/InkMist/firmware/<实际版本>/folio.bin.sha256 --report <本地证据目录>/pages-firmware-result.json
~~~

现有合同保持 key_id/payload/signature 外层、canonical JSON payload、原始64字节 P-256 r||s 签名以及产品、芯片、硬件、布局和同源 URL 绑定。产品为 InkReaderMetalio / esp32s31，布局为 inkreader-metalio-16m-dual-5m-v1，应用必须在现有5 MiB槽内。

16 MiB 合并 Flash 镜像不得作为 OTA folio.bin。原有更新界面、下载恢复、校验、备用应用分区安装及重启机制均不改动。

任何网络检查不符合现有客户端要求时，停止正式发布；不得改为重定向地址或放宽客户端校验。GitHub Releases 和 raw.githubusercontent.com 不是本任务的 OTA 下载替代地址。
Pages publishing source: main / (root).
