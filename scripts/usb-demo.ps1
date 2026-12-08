param(
    [ValidateSet("Start", "Status", "Stop")]
    [string]$Action = "Status"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$waitress = Join-Path $projectRoot ".venv\Scripts\waitress-serve.exe"
$runtimeRoot = Join-Path $env:LOCALAPPDATA "StudentDocumentsDemo"
$pidFile = Join-Path $runtimeRoot "waitress.pid"
$stdoutLog = Join-Path $runtimeRoot "waitress.stdout.log"
$stderrLog = Join-Path $runtimeRoot "waitress.stderr.log"
$hostAddress = "10.33.47.59"
$phoneAddress = "10.33.47.225"
$port = 8000
$maxRequestBodySize = 28311552
$firewallRule = "Student Documents USB Tether 8000"

function Invoke-Elevated([string]$script) {
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
    $process = Start-Process -FilePath "powershell.exe" -Verb RunAs -Wait -PassThru -ArgumentList @(
        "-NoProfile",
        "-EncodedCommand",
        $encoded
    )
    if ($process.ExitCode -ne 0) {
        throw "The elevated firewall operation failed or was cancelled."
    }
}

function Get-TetherAdapter {
    $adapters = @(Get-NetAdapter -IncludeHidden | Where-Object {
        $_.Status -eq "Up" -and $_.InterfaceDescription -match "Remote NDIS"
    })
    foreach ($adapter in $adapters) {
        $address = Get-NetIPAddress -InterfaceIndex $adapter.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object IPAddress -eq $hostAddress
        if ($null -ne $address) {
            return $adapter
        }
    }
    return $null
}

function Get-PhoneState {
    $devices = @(& adb devices -l 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not ($devices -match "^\S+\s+device\b")) {
        return [PSCustomObject]@{ Connected = $false; TetherAddress = $false }
    }
    $addresses = (& adb shell ip -4 addr show rndis0 2>$null) -join "`n"
    return [PSCustomObject]@{
        Connected = $true
        TetherAddress = $addresses -match [regex]::Escape($phoneAddress)
    }
}

function Test-FirewallRule {
    $rule = Get-NetFirewallRule -DisplayName $firewallRule -ErrorAction SilentlyContinue
    if ($null -eq $rule -or -not $rule.Enabled -or $rule.Action -ne "Allow") {
        return $false
    }
    $addresses = $rule | Get-NetFirewallAddressFilter
    $ports = $rule | Get-NetFirewallPortFilter
    return $addresses.LocalAddress -contains $hostAddress -and
        $addresses.RemoteAddress -contains $phoneAddress -and
        $ports.Protocol -eq "TCP" -and
        $ports.LocalPort -contains "$port"
}

function Set-FirewallRule {
    if (Test-FirewallRule) {
        return
    }
    $script = @"
`$name = "$firewallRule"
Get-NetFirewallRule -DisplayName `$name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName `$name -Direction Inbound -Action Allow -Protocol TCP -LocalAddress "$hostAddress" -LocalPort $port -RemoteAddress "$phoneAddress" -Profile Public | Out-Null
"@
    Invoke-Elevated $script
    if (-not (Test-FirewallRule)) {
        throw "The restricted firewall rule could not be verified."
    }
}

function Remove-FirewallRule {
    if ($null -eq (Get-NetFirewallRule -DisplayName $firewallRule -ErrorAction SilentlyContinue)) {
        return
    }
    $script = @"
Get-NetFirewallRule -DisplayName "$firewallRule" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
"@
    Invoke-Elevated $script
}

function Get-DemoListener {
    return Get-NetTCPConnection -LocalAddress $hostAddress -LocalPort $port -State Listen -ErrorAction SilentlyContinue
}

function Test-DemoProcess($process) {
    return $null -ne $process -and
        $process.CommandLine -match [regex]::Escape($waitress) -and
        $process.CommandLine -match [regex]::Escape("--listen=${hostAddress}:$port") -and
        $process.CommandLine -match [regex]::Escape("--max-request-body-size=$maxRequestBodySize") -and
        $process.CommandLine -match "config\.wsgi:application"
}

function Get-RecordedDemoProcess {
    if (-not (Test-Path -LiteralPath $pidFile)) {
        return $null
    }
    $processId = 0
    [void][int]::TryParse(([IO.File]::ReadAllText($pidFile).Trim()), [ref]$processId)
    if ($processId -le 0) {
        return $null
    }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$processId" -ErrorAction SilentlyContinue
    if (Test-DemoProcess $process) {
        return $process
    }
    return $null
}

function Test-LocalHttp {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "http://${hostAddress}:$port/api/docs/" -TimeoutSec 5
        return $response.StatusCode -eq 200
    } catch {
        return $false
    }
}

function Test-PhoneHttp {
    $phone = Get-PhoneState
    if (-not $phone.Connected -or -not $phone.TetherAddress) {
        return $false
    }
    $request = "printf 'GET /api/docs/ HTTP/1.0\r\nHost: ${hostAddress}:$port\r\nConnection: close\r\n\r\n' | nc -w 5 $hostAddress $port | head -n 1"
    $response = (& adb shell $request 2>$null) -join "`n"
    return $response -match "HTTP/1\.[01] 200"
}

function Show-Status {
    $adapter = Get-TetherAdapter
    $phone = Get-PhoneState
    $listener = Get-DemoListener
    [PSCustomObject]@{
        TetherAdapter = if ($null -ne $adapter) { $adapter.Name } else { "Not ready" }
        LaptopAddress = if ($null -ne $adapter) { $hostAddress } else { "Unavailable" }
        PhoneConnected = $phone.Connected
        PhoneTetherAddress = $phone.TetherAddress
        WaitressRunning = $null -ne $listener
        LocalHttp200 = if ($null -ne $listener) { Test-LocalHttp } else { $false }
        PhoneHttp200 = if ($null -ne $listener) { Test-PhoneHttp } else { $false }
        RestrictedFirewall = Test-FirewallRule
        ApiBaseUrl = "http://${hostAddress}:$port/api/v1/"
        RuntimeLogs = $runtimeRoot
    } | Format-List
}

function Start-Demo {
    foreach ($required in @($python, $waitress, (Join-Path $backendRoot ".env"))) {
        if (-not (Test-Path -LiteralPath $required)) {
            throw "Required deployment file is missing: $required"
        }
    }
    if ($null -eq (Get-TetherAdapter)) {
        throw "Enable USB tethering. The release APK requires laptop address $hostAddress."
    }
    $phone = Get-PhoneState
    if (-not $phone.Connected -or -not $phone.TetherAddress) {
        throw "Connect and authorize the Android phone with USB tether address $phoneAddress."
    }

    $existing = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($null -ne $existing -and $existing.LocalAddress -notcontains $hostAddress) {
        throw "TCP port $port is already used by another listener."
    }
    $listener = Get-DemoListener
    if ($null -ne $listener) {
        $recordedProcess = Get-RecordedDemoProcess
        if ($null -eq $recordedProcess -or @($listener.OwningProcess) -notcontains $recordedProcess.ProcessId) {
            throw "Port $port has a listener not owned by this demo controller."
        }
        Show-Status
        return
    }

    $oldSettings = $env:DJANGO_SETTINGS_MODULE
    $process = $null
    $removeFirewallOnFailure = -not (Test-FirewallRule)
    try {
        $env:DJANGO_SETTINGS_MODULE = "config.production"
        & $python (Join-Path $backendRoot "manage.py") check --settings=config.production
        if ($LASTEXITCODE -ne 0) {
            throw "Django production checks failed."
        }
        Set-FirewallRule
        [IO.Directory]::CreateDirectory($runtimeRoot) | Out-Null
        $process = Start-Process -FilePath $waitress -ArgumentList @(
            "--listen=${hostAddress}:$port",
            "--max-request-body-size=$maxRequestBodySize",
            "config.wsgi:application"
        ) -WorkingDirectory $backendRoot -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog -PassThru

        $ready = $false
        foreach ($attempt in 1..20) {
            Start-Sleep -Milliseconds 500
            if (Test-LocalHttp) {
                $ready = $true
                break
            }
            if ($process.HasExited) {
                break
            }
        }
        if (-not $ready) {
            if (-not $process.HasExited) {
                Stop-Process -Id $process.Id -Force
            }
            throw "Waitress did not become ready. Review $stderrLog."
        }
        $listener = @(Get-DemoListener)
        if ($listener.Count -ne 1) {
            throw "The demo listener could not be identified uniquely."
        }
        $listenerProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener[0].OwningProcess)" -ErrorAction SilentlyContinue
        if (-not (Test-DemoProcess $listenerProcess)) {
            throw "The process listening on port $port is not the expected Waitress deployment."
        }
        [IO.File]::WriteAllText($pidFile, "$($listenerProcess.ProcessId)`n", [Text.UTF8Encoding]::new($false))
        if (-not (Test-PhoneHttp)) {
            Stop-Process -Id $listenerProcess.ProcessId -Force
            throw "The phone could not reach the deployed HTTP endpoint."
        }
    } catch {
        foreach ($activeListener in @(Get-DemoListener)) {
            $listenerProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($activeListener.OwningProcess)" -ErrorAction SilentlyContinue
            if (Test-DemoProcess $listenerProcess) {
                Stop-Process -Id $listenerProcess.ProcessId -Force -ErrorAction SilentlyContinue
            }
        }
        if ($null -ne $process -and -not $process.HasExited) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
        if ($removeFirewallOnFailure) {
            try {
                Remove-FirewallRule
            } catch {
                Write-Warning "Remove the failed-start firewall rule with -Action Stop."
            }
        }
        throw
    } finally {
        $env:DJANGO_SETTINGS_MODULE = $oldSettings
    }
    Show-Status
}

function Stop-Demo {
    $stoppedRecordedProcess = $false
    if (Test-Path -LiteralPath $pidFile) {
        $process = Get-RecordedDemoProcess
        if ($null -ne $process) {
            Stop-Process -Id $process.ProcessId -Force
            $stoppedRecordedProcess = $true
        }
        Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
    }

    Remove-FirewallRule
    if ($null -ne (Get-DemoListener)) {
        if ($stoppedRecordedProcess) {
            throw "The recorded Waitress process stopped but port $port is still in use."
        }
        throw "Port $port is owned by a process not recorded by this demo controller."
    }
    Show-Status
}

switch ($Action) {
    "Start" { Start-Demo }
    "Status" { Show-Status }
    "Stop" { Stop-Demo }
}
