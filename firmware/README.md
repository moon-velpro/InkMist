# 固件目录

发布路径为 firmware/<应用内实际版本>/folio.bin 及同目录 folio.bin.sha256，二者均使用现有 ink_update_release.py 的输出。

版本目录内容不可变。folio.bin 只能是已验收的 ESP32-S31 原始应用镜像，必须适配现有5 MiB应用槽；不得上传16 MiB合并 Flash 镜像、Bootloader、分区表、NVS或任何私钥。

本轮未发布任何正式版本，故不创建虚构版本目录或占位 BIN。
