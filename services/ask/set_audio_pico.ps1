# Делает «Pico Streaming Speaker» устройством вывода звука по умолчанию (если шлем подключён).
# Запуск: powershell -NoProfile -ExecutionPolicy Bypass -File set_audio_pico.ps1 [-Name "Pico Streaming Speaker"]
param([string]$Name = "Pico Streaming Speaker")

$cs = @"
using System;
using System.Runtime.InteropServices;
[Guid("F8679F50-850A-41CF-9C72-430F290290C8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPolicyConfig {
    int GetMixFormat(); int GetDeviceFormat(); int ResetDeviceFormat(); int SetDeviceFormat();
    int GetProcessingPeriod(); int SetProcessingPeriod(); int GetShareMode(); int SetShareMode();
    int GetPropertyValue(); int SetPropertyValue();
    [PreserveSig] int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)] string id, int role);
    int SetEndpointVisibility();
}
[ComImport, Guid("870af99c-171d-4f9e-af0d-e63df40c2bc9")] class CPolicyConfigClient {}
public static class JK3DAudio {
    public static int SetDefault(string id) {
        var p = (IPolicyConfig)new CPolicyConfigClient();
        int r = 0;
        for (int role = 0; role < 3; role++) r |= p.SetDefaultEndpoint(id, role);
        return r;
    }
}
"@
Add-Type -TypeDefinition $cs

$base = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
$found = $null
foreach ($k in Get-ChildItem $base) {
    $state = (Get-ItemProperty $k.PSPath).DeviceState
    if ($state -ne 1) { continue }
    $props = Get-ItemProperty ($k.PSPath + "\Properties") -ErrorAction SilentlyContinue
    if (-not $props) { continue }
    $iface = $props.'{b3f8fa53-0004-438e-9003-51a46e139bfc},6'
    $dname = $props.'{a45c254e-df1c-4efd-8020-67d146a850e0},2'
    if (("$iface $dname") -like "*$Name*") { $found = $k.PSChildName; break }
}
if (-not $found) { Write-Output "NOT_FOUND"; exit 1 }
$id = "{0.0.0.00000000}." + $found
$r = [JK3DAudio]::SetDefault($id)
Write-Output "OK $id $r"
