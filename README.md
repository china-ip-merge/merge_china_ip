# merge_china_ip

使用 GitHub Actions 每天自动拉取三个中国 IP 列表，计算 CIDR 并集，并发布到 GitHub Release。

## 数据源

- <https://raw.githubusercontent.com/mayaxcn/china-ip-list/master/chnroute.txt>
- <https://raw.githubusercontent.com/gaoyifan/china-operator-ip/refs/heads/ip-lists/china.txt>
- <https://raw.githubusercontent.com/17mon/china_ip_list/refs/heads/master/china_ip_list.txt>

## 输出

Release 固定使用 `china-ip-latest` 标签，附件会在每次运行后覆盖更新：

- `china_ip_list.txt`: 合并后的 CIDR 列表
- `china_ip_list.txt.sha256`: 列表文件 SHA256
- `manifest.json`: 生成时间、源列表统计、输出校验信息

最新文件地址：

- <https://github.com/china-ip-merge/merge_china_ip/releases/latest/download/china_ip_list.txt>
- <https://github.com/china-ip-merge/merge_china_ip/releases/latest/download/china_ip_list.txt.sha256>
- <https://github.com/china-ip-merge/merge_china_ip/releases/latest/download/manifest.json>

## 定时任务

工作流每天北京时间 00:00 执行一次，对应 GitHub Actions cron 的 `0 16 * * *` UTC。也可以在 Actions 页面手动运行 `Merge China IP Lists` 工作流。

## 本地运行

```bash
python scripts/merge_china_ip.py
```

默认输出到 `dist/` 目录。
