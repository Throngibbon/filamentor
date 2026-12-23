# Filamentor – Druck-Brücke für den Etikettendrucker (Windows)
# Holt Etiketten vom Filamentor-NAS ab und druckt sie auf dem Brother QL-800 an diesem PC.
# Läuft ohne Zusatzprogramme (Windows PowerShell 5 oder neuer). Fenster offen lassen oder per Autostart starten.

$Server  = '%%SERVER%%'          # Adresse der Filamentor-App
$Token   = '%%TOKEN%%'           # Geräte-Token (wie bei der Waage)
$Printer = '%%PRINTER%%'         # Name des Druckers in Windows; leer = automatisch „QL-800“ suchen
$Version = "1.0"

$ErrorActionPreference = "Stop"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class FilamentorRaw {
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
  public class DOCINFO { public string pDocName; public string pOutputFile; public string pDataType; }
  [DllImport("winspool.drv", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool OpenPrinter(string n, out IntPtr h, IntPtr d);
  [DllImport("winspool.drv", SetLastError = true)] static extern bool ClosePrinter(IntPtr h);
  [DllImport("winspool.drv", CharSet = CharSet.Unicode, SetLastError = true)] static extern int StartDocPrinter(IntPtr h, int level, [In] DOCINFO di);
  [DllImport("winspool.drv", SetLastError = true)] static extern bool EndDocPrinter(IntPtr h);
  [DllImport("winspool.drv", SetLastError = true)] static extern bool StartPagePrinter(IntPtr h);
  [DllImport("winspool.drv", SetLastError = true)] static extern bool EndPagePrinter(IntPtr h);
  [DllImport("winspool.drv", SetLastError = true)] static extern bool WritePrinter(IntPtr h, IntPtr buf, int len, out int written);
  public static string Send(string printer, byte[] data) {
    IntPtr h;
    if (!OpenPrinter(printer, out h, IntPtr.Zero)) return "Drucker nicht gefunden: " + printer + " (Fehler " + Marshal.GetLastWin32Error() + ")";
    try {
      var di = new DOCINFO { pDocName = "Filamentor Etikett", pDataType = "RAW" };
      if (StartDocPrinter(h, 1, di) == 0) return "Druckauftrag nicht startbar (Fehler " + Marshal.GetLastWin32Error() + ")";
      StartPagePrinter(h);
      IntPtr p = Marshal.AllocHGlobal(data.Length);
      try {
        Marshal.Copy(data, 0, p, data.Length);
        int w; bool ok = WritePrinter(h, p, data.Length, out w);
        EndPagePrinter(h); EndDocPrinter(h);
        if (!ok || w != data.Length) return "Nur " + w + " von " + data.Length + " Bytes gesendet";
      } finally { Marshal.FreeHGlobal(p); }
      return "";
    } finally { ClosePrinter(h); }
  }
}
"@

function Find-Printer {
  if ($Printer) { return $Printer }
  try { $p = Get-Printer | Where-Object { $_.Name -like "*QL-800*" } | Select-Object -First 1; if ($p) { return $p.Name } } catch {}
  try { $p = Get-WmiObject Win32_Printer | Where-Object { $_.Name -like "*QL-800*" } | Select-Object -First 1; if ($p) { return $p.Name } } catch {}
  return ""
}

function Call($path, $body) {
  $json = $body | ConvertTo-Json -Compress
  return Invoke-RestMethod -Method Post -Uri ($Server.TrimEnd("/") + $path) -Headers @{ "X-Token" = $Token } `
    -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 20
}

$Host.UI.RawUI.WindowTitle = "Filamentor Druck-Brücke"
Write-Host "Filamentor Druck-Brücke $Version  –  Server: $Server"
$name = Find-Printer
if (-not $name) { Write-Host "Kein Brother QL-800 gefunden. Treiber installiert? Druckername oben bei `$Printer eintragen." -ForegroundColor Yellow }
else { Write-Host "Drucker: $name" -ForegroundColor Green }
$wasOk = $null
while ($true) {
  try {
    if (-not $name) { $name = Find-Printer }
    $job = Call "/api/labels/next" @{ pc = $env:COMPUTERNAME; printer = $(if ($name) { $name } else { "kein QL-800 gefunden" }); version = $Version }
    if ($wasOk -ne $true) { Write-Host ("{0:HH:mm:ss}  Mit Filamentor verbunden – warte auf Etiketten" -f (Get-Date)) -ForegroundColor Green; $wasOk = $true }
    if ($job.id) {
      if (-not $name) { $err = "Kein Brother QL-800 an diesem PC gefunden" }
      else { $err = [FilamentorRaw]::Send($name, [Convert]::FromBase64String($job.data)) }
      if ($err) { Write-Host ("{0:HH:mm:ss}  Fehler: {1}" -f (Get-Date), $err) -ForegroundColor Red }
      else { Write-Host ("{0:HH:mm:ss}  Gedruckt: {1} × {2}" -f (Get-Date), $job.copies, $job.label) }
      Call "/api/labels/done" @{ id = $job.id; ok = (-not $err); msg = $err } | Out-Null
      continue
    }
  } catch {
    $m = $_.Exception.Message
    if ($m -match "401") { $m = "Geräte-Token falsch – oben bei `$Token eintragen (App: Einstellungen → Waage einrichten)" }
    if ($wasOk -ne $false) { Write-Host ("{0:HH:mm:ss}  Keine Verbindung: {1}" -f (Get-Date), $m) -ForegroundColor Yellow; $wasOk = $false }
    Start-Sleep -Seconds 5
  }
  Start-Sleep -Seconds 2
}
