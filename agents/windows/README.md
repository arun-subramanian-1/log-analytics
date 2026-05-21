# Windows Agent

Wraps `portal-agent` as a Windows Service using NSSM or sc.exe.

```powershell
# Build
cd ../core && cargo build --release

# Register device
.\portal-agent.exe register --hostname $env:COMPUTERNAME --os windows

# Upload logs
.\portal-agent.exe upload --case-id <CASE_ID> --file C:\logs\app.log
```

Production: code-sign with Authenticode, deploy via Intune/SCCM.
