import subprocess

out = subprocess.run(
    ["powershell", "-NoProfile", "-Command", "(Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue) | Select-Object OwningProcess"],
    capture_output=True, text=True,
)
print("TCP8000:", out.stdout, out.stderr)
ps = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Process | Where-Object { $_.Id -in @((Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue).OwningProcess) } | Select-Object Id, ProcessName"], capture_output=True, text=True)
print("PS:", ps.stdout, ps.stderr)
