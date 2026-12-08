param(
    [string]$DestinationRoot = $(
        if ($env:OneDrive) { $env:OneDrive } else { Join-Path $env:USERPROFILE "OneDrive" }
    )
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$keystore = Join-Path $env:USERPROFILE "StudentDocumentsSigning\student-documents-release.p12"
$apk = Join-Path $projectRoot "mobile\build\app\outputs\flutter-apk\app-release.apk"
$backupRoot = Join-Path $DestinationRoot "Student Documents Backup"
$certificateDigest = "FDEB86009278EA217BE4C82B68AF961B4B0E58C41BB51FCC69A76FB4214DA5C9"
$expectedKeyHash = "0BC95EEDA0FC8AD656DCD6A92CE2DD49A463F0DF87377CF8AE588F9A902D0A85"
$expectedApkHash = "613D3657453906ECCCFD786DFA13E08B60EB291436694F7F609626713C00CC83"
$alias = "student-documents-release"

function Publish-StagedFile([string]$source, [string]$destination) {
    if ([IO.File]::Exists($destination)) {
        [IO.File]::Replace($source, $destination, "$source.previous", $true)
    } else {
        [IO.File]::Move($source, $destination)
    }
}

foreach ($required in @($keystore, $apk)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Required release asset is missing: $required"
    }
}
if (-not (Test-Path -LiteralPath $DestinationRoot -PathType Container)) {
    throw "Backup destination does not exist: $DestinationRoot"
}
$projectPath = [IO.Path]::GetFullPath($projectRoot).TrimEnd("\")
$backupPath = [IO.Path]::GetFullPath($backupRoot).TrimEnd("\")
if ($backupPath.Equals($projectPath, [StringComparison]::OrdinalIgnoreCase) -or
    $backupPath.StartsWith("$projectPath\", [StringComparison]::OrdinalIgnoreCase)) {
    throw "The release backup must be outside the Git repository."
}

$keyHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $keystore).Hash
$apkHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $apk).Hash
if ($keyHash -ne $expectedKeyHash) {
    throw "The signing key does not match the designated release key."
}
if ($apkHash -ne $expectedApkHash) {
    throw "The APK does not match the verified 0.1.0 release artifact."
}

[IO.Directory]::CreateDirectory($backupRoot) | Out-Null
$keyBackup = Join-Path $backupRoot (Split-Path -Leaf $keystore)
$apkBackup = Join-Path $backupRoot "student-documents-0.1.0.apk"
$metadataBackup = Join-Path $backupRoot "release-metadata.txt"
$stagingRoot = Join-Path $backupRoot ".staging-$([Guid]::NewGuid().ToString('N'))"
[IO.Directory]::CreateDirectory($stagingRoot) | Out-Null
$stagedKey = Join-Path $stagingRoot (Split-Path -Leaf $keyBackup)
$stagedApk = Join-Path $stagingRoot (Split-Path -Leaf $apkBackup)
$stagedMetadata = Join-Path $stagingRoot (Split-Path -Leaf $metadataBackup)
try {
    Copy-Item -LiteralPath $keystore -Destination $stagedKey
    Copy-Item -LiteralPath $apk -Destination $stagedApk

    $keyBackupHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $stagedKey).Hash
    $apkBackupHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $stagedApk).Hash
    if ($keyHash -ne $keyBackupHash -or $apkHash -ne $apkBackupHash) {
        throw "Release backup verification failed."
    }

    $revision = (& git -C $projectRoot rev-parse HEAD).Trim()
    $dirty = @(& git -C $projectRoot status --porcelain).Count -gt 0
    $metadata = @(
        "Student Documents release recovery metadata",
        "Generated: $([DateTimeOffset]::Now.ToString('o'))",
        "Application version: 0.1.0",
        "Source revision: $revision",
        "Source worktree dirty when backed up: $dirty",
        "Keystore filename: $(Split-Path -Leaf $keyBackup)",
        "Keystore SHA-256: $keyHash",
        "Key alias: $alias",
        "Signing certificate SHA-256: $certificateDigest",
        "APK filename: $(Split-Path -Leaf $apkBackup)",
        "APK SHA-256: $apkHash",
        "",
        "The keystore password is intentionally not stored here.",
        "Keep the password in a separate password manager or offline record."
    )
    [IO.File]::WriteAllLines(
        $stagedMetadata,
        $metadata,
        [Text.UTF8Encoding]::new($false)
    )
    Publish-StagedFile $stagedKey $keyBackup
    Publish-StagedFile $stagedApk $apkBackup
    Publish-StagedFile $stagedMetadata $metadataBackup
} finally {
    if (Test-Path -LiteralPath $stagingRoot) {
        Remove-Item -LiteralPath $stagingRoot -Recurse -Force
    }
}

[PSCustomObject]@{
    BackupDirectory = $backupRoot
    KeystoreSHA256 = $keyHash
    ApkSHA256 = $apkHash
    SourceRevision = $revision
    SourceWorktreeDirty = $dirty
    PasswordBackedUp = "No - store it separately"
} | Format-List
