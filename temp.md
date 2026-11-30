
# TSV 文件目录
$folder = "D:\GPU_Analysis\chunks"

# 合并后的输出文件
$output = "D:\GPU_Analysis\GPU_Counters_all.tsv"

# 按文件名顺序读取
$files = @(
    Get-ChildItem -LiteralPath $folder `
        -Filter "GPU_*.tsv" -File |
    Sort-Object Name
)

if ($files.Count -eq 0) {
    throw "没有找到 TSV 文件"
}

$encoding = [System.Text.UTF8Encoding]::new($true)

$writer = [System.IO.StreamWriter]::new(
    $output, $false, $encoding
)

$header = $null
$totalRows = 0

try {
    foreach ($file in $files) {

        Write-Host "正在合并: $($file.Name)"

        $reader = [System.IO.StreamReader]::new(
            $file.FullName,
            [System.Text.Encoding]::UTF8,
            $true
        )

        try {
            $currentHeader = $reader.ReadLine()

            if ([string]::IsNullOrEmpty($currentHeader)) {
                throw "文件为空: $($file.Name)"
            }

            # 只写入一次表头
            if ($null -eq $header) {
                $header = $currentHeader
                $writer.WriteLine($header)
            }
            elseif ($currentHeader -cne $header) {
                throw "表头不一致: $($file.Name)"
            }

            # 逐行追加，不一次性读入内存
            while ($null -ne ($line = $reader.ReadLine())) {
                if ($line.Length -gt 0) {
                    $writer.WriteLine($line)
                    $totalRows++
                }
            }
        }
        finally {
            $reader.Dispose()
        }
    }
}
finally {
    $writer.Dispose()
}

Write-Host "合并完成！"
Write-Host "数据行数: $totalRows"
Write-Host "输出文件: $output"
