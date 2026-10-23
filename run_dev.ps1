# 一键起后端 + 图形前端（Windows PowerShell）
$python = "python"
if (-not (Get-Command $python -ErrorAction SilentlyContinue)) {
    $python = "C:\Users\lhm27\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
}

$port = 8765
Start-Process -FilePath $python -ArgumentList "-m", "backend.server", "--port", "$port", "--store", "json"
Start-Sleep -Seconds 2
& $python -m frontend.gui --api "http://127.0.0.1:$port"
