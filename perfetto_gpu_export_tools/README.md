# Perfetto GPU Counters: 导出原始 CSV 和 Excel 宽表

适用于 Windows 10/11、Python 3 和 APA/Perfetto Trace。**不需要在浏览器里点击导出**。

## 一、准备

1. 下载本压缩包并解压，例如 `D:\GPU_Analysis`。
2. 将 APA 录制的 `.perfetto-trace` 放入相同文件夹，重命名为 `snl.perfetto-trace`（也可以在命令中使用实际名称）。
3. 使用 PowerShell 执行：

```powershell
cd D:\GPU_Analysis
curl.exe -L https://get.perfetto.dev/trace_processor -o trace_processor
python --version
```

`trace_processor` 是官方 Python 启动脚本，首次运行可能从官方下载对应 Windows 原生程序。

## 二、导出所有 GPU Counters

```powershell
python .\perfetto_gpu_export.py --trace .\snl.perfetto-trace --processor .\trace_processor --out .\output
```

导出文件：

- `output\gpu_counters_long.csv`：全部原始 GPU Counter 样本，行格式为相对时间 ns、轨道 ID、Counter 名称、单位、数值。
- `output\gpu_counters_wide_part001.csv`：Excel 宽表。第一列为相对时间 ns，第二列为秒，随后每个 Counter 占一列。
- 如超过 Excel 一张工作表的行数限制，会自动生成 `part002.csv` 等。

**特点：** 不需要手动写上百个 `MAX(CASE WHEN ...)`；包含 `gpu_counter_track` 的全部有值轨道，覆盖 UI 的 General/System/Vertex/Fragment/Primitive/Memory/Compute 等 GPU Counters 子分组。

## 三、转为 .xlsx

Excel -> 数据 -> 从文本/CSV -> 选择 `gpu_counters_wide_part001.csv`，加载后另存为 Excel 工作簿 `.xlsx`。

请注意：

- 同一时间戳有多个不同 GPU Counter 的样本时，会按列并排。
- 不同 Counter 的时间戳不相同，其他列会留空，这不表示零。
- 如果单一 Counter 在同一精确时间戳有多个样本，会产生多行相同时间戳以避免丢数据。
- 原始长表始终保留每一个原始样本；宽表**不进行插值、重采样或聚合**。
- `GPU Memory`、CPU Frequency 之类独立轨道不包含在本脚本的 GPU 硬件 Counters 范围内。
- Excel 每张表最多 1,048,576 行、16,384 列；超过行数会分文件，列数超过上限会报错。
- 如果 CSV 极大，Excel 的导入或保存可能仍有内存压力；原始 CSV 可保留供进一步分析。

## 四、已经有长表 CSV？

跳过 Trace Processor 重新解析，直接执行：

```powershell
python .\perfetto_gpu_export.py --from-long .\output\gpu_counters_long.csv --out .\output
```

## 五、官方文档

- https://perfetto.dev/docs/getting-started/command-line-analysis
- https://perfetto.dev/docs/reference/trace-processor-cli
- https://perfetto.dev/docs/data-sources/gpu
