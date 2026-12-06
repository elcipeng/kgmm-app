# Download the corpus PDFs and verify them against corpus/manifest.csv (SHA-256).
# Usage:  powershell -File scripts\download_corpus.ps1
$ErrorActionPreference = 'Stop'
$corpus = Join-Path (Split-Path $PSScriptRoot -Parent) 'corpus'
$urls = @{
    'BSET2024' = 'https://www.iea.org/files/cb39c1bf-d2b3-446d-8c35-aae6b1f3a4a0/BatteriesandSecureEnergyTransitions.pdf'
    'GEVO2026' = 'https://www.iea.org/files/857aa690-2a43-453f-9f12-147cc8f0a1dd/GlobalEVOutlook2026.pdf'
    'GCMO2026' = 'https://www.iea.org/files/19c60aa0-ee07-4a20-a138-33c967ac5008/GlobalCriticalMineralsOutlook2026.pdf'
}
New-Item -ItemType Directory -Force (Join-Path $corpus 'pdf') | Out-Null
$failed = 0
foreach ($doc in Import-Csv (Join-Path $corpus 'manifest.csv')) {
    $target = Join-Path $corpus $doc.file
    if (-not (Test-Path $target)) {
        Write-Host "Downloading $($doc.doc_id)..."
        curl.exe -fsSL -o $target $urls[$doc.doc_id]
        if ($LASTEXITCODE -ne 0) { Write-Host "  download failed"; $failed++; continue }
    }
    if ((Get-FileHash $target -Algorithm SHA256).Hash -eq $doc.sha256) { Write-Host "OK        $($doc.doc_id)" }
    else { Write-Host "MISMATCH  $($doc.doc_id): the publisher may have revised the file; page numbers need re-checking"; $failed++ }
}
exit $failed
