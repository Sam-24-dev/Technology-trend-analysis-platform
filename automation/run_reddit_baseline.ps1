param([string]$PreparedMainSha = "", [string]$WindowKey = "")
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$py = Join-Path $repo ".venv311\Scripts\python.exe"
Import-Module (Join-Path $PSScriptRoot "reddit_output_transaction.psm1") -Force

$utcDate = (Get-Date).ToUniversalTime().ToString("yyyy-MM-dd")
$branch = "reddit-source-$($utcDate.Replace('-', ''))"
$filesToStage = @(
  "datos/reddit_sentimiento_frameworks.csv",
  "datos/reddit_temas_emergentes.csv",
  "datos/source_packages/reddit/receipt.json"
)
$parts = $utcDate.Split("-")
$ignoredOutputs = @(
  "datos\latest\reddit_sentimiento_frameworks.csv",
  "datos\latest\reddit_temas_emergentes.csv",
  "datos\history\reddit_sentimiento\year=$($parts[0])\month=$($parts[1])\day=$($parts[2])\reddit_sentimiento_frameworks.csv",
  "datos\history\reddit_temas\year=$($parts[0])\month=$($parts[1])\day=$($parts[2])\reddit_temas_emergentes.csv"
)

function Run-Step {
  param([string]$Label, [string[]]$Command)
  if ($Command[0] -eq "git") { Assert-RedditGitEnvironment }
  Write-Host "==> $Label"
  & $Command[0] $Command[1..($Command.Length - 1)]
  if ($LASTEXITCODE -ne 0) { throw "$Label failed with exit code $LASTEXITCODE" }
}

function Assert-CleanWorktree {
  Assert-RedditGitEnvironment
  $status = @(git status --porcelain)
  if ($LASTEXITCODE -ne 0) { throw "git status failed" }
  $ignored = @(git status --porcelain --ignored --untracked-files=all -- datos/latest datos/history datos/metadata)
  if ($LASTEXITCODE -ne 0) { throw "git ignored-output status failed" }
  $ignored = @($ignored | Where-Object { $_.StartsWith("!! ") })
  if ($status.Count -gt 0 -or $ignored.Count -gt 0) { throw "Pre-existing changes or ignored outputs; refusing to touch them." }
  $currentBranch = (git branch --show-current).Trim()
  if ($LASTEXITCODE -ne 0 -or $currentBranch -ne "main") { throw "The automation requires clean main: $currentBranch" }
}

function Assert-PreparedMainSha {
  Assert-RedditGitEnvironment
  if ($PreparedMainSha -notmatch '^[0-9a-f]{40}$') { throw "Missing or invalid prepared main SHA" }
  $head = (git rev-parse HEAD).Trim()
  if ($LASTEXITCODE -ne 0 -or $head -ne $PreparedMainSha) { throw "HEAD differs from prepared main SHA" }
  $currentBranch = (git branch --show-current).Trim()
  if ($LASTEXITCODE -ne 0 -or $currentBranch -ne "main") { throw "Prepared producer requires main" }
}

function Get-TopicMentions {
  param([string]$Path)
  if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing Reddit topics CSV: $Path" }
  $rows = @(Import-Csv -LiteralPath $Path)
  if ($rows.Count -eq 0) { throw "Empty Reddit topics CSV: $Path" }
  $total = 0
  foreach ($row in $rows) {
    $count = 0
    if (-not [int]::TryParse([string]$row.menciones, [ref]$count) -or $count -le 0) { throw "Invalid Reddit topic count" }
    $total += $count
  }
  return $total
}

function Assert-RedditSourcePackage {
  param([int]$BaselineMentions)
  $receiptPath = Join-Path $repo $filesToStage[2]
  if (-not (Test-Path -LiteralPath $receiptPath -PathType Leaf)) { throw "Missing Reddit receipt" }
  $receipt = Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
  if ($receipt.source -ne "reddit" -or $receipt.source_date_utc -ne $utcDate -or
      $receipt.reference_date_utc -ne $utcDate -or
      $receipt.posts_count -le 0 -or $receipt.scope.Count -ne 10) { throw "Invalid Reddit receipt source, scope or UTC date" }
  $started = [datetimeoffset]::Parse([string]$receipt.extraction_started_at_utc)
  $finished = [datetimeoffset]::Parse([string]$receipt.extraction_finished_at_utc)
  if ($started.Offset -ne [timespan]::Zero -or $finished.Offset -ne [timespan]::Zero -or
      $started.UtcDateTime.Date -ne $finished.UtcDateTime.Date -or
      $started.UtcDateTime.ToString("yyyy-MM-dd") -ne $utcDate -or $finished -lt $started) {
    throw "Reddit extraction disagreed with the UTC reference date"
  }
  foreach ($name in @("reddit_sentimiento_frameworks.csv", "reddit_temas_emergentes.csv")) {
    $rootPath = Join-Path $repo "datos\$name"
    $latestPath = Join-Path $repo "datos\latest\$name"
    $dataset = if ($name.StartsWith("reddit_sentimiento")) { "reddit_sentimiento" } else { "reddit_temas" }
    $historyPath = Join-Path $repo "datos\history\$dataset\year=$($parts[0])\month=$($parts[1])\day=$($parts[2])\$name"
    $expectedHash = [string]$receipt.outputs.$name.sha256
    if ($expectedHash -notmatch '^[0-9a-f]{64}$') { throw "Missing Reddit output hash: $name" }
    foreach ($path in @($rootPath, $latestPath, $historyPath)) {
      if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
          (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedHash) {
        throw "Reddit output copy mismatch: $name"
      }
    }
  }
  $mentions = Get-TopicMentions -Path (Join-Path $repo $filesToStage[1])
  if ($mentions -ne $receipt.outputs.'reddit_temas_emergentes.csv'.mentions_total -or
      $mentions -lt 400 -or $mentions -lt [math]::Ceiling($BaselineMentions * 0.85)) {
    throw "Reddit coverage below 400 mentions or 85 percent of baseline"
  }
}

function Invoke-SourcePublication {
  param([Parameter(Mandatory = $true)]$Snapshot, [string]$ExpectedReceipt)
  $publication = Join-Path ([IO.Path]::GetTempPath()) ("ttap-reddit-publication-" + [guid]::NewGuid().ToString("N"))
  $head = ""
  $failure = $null
  $owned = @{}
  foreach ($entry in $Snapshot.Entries) {
    $owned[$entry.Target] = Get-PublicationOutputIdentity $entry.Target
  }
  try {
    Assert-PreparedMainSha
    git diff --cached --quiet
    if ($LASTEXITCODE -ne 0) { throw "Producer index changed after extraction; preserve it for inspection" }
    if (@(git for-each-ref "refs/heads/$branch").Count -gt 0 -or $LASTEXITCODE -ne 0) {
      throw "Local Sunday publication branch already exists; preserve it for inspection"
    }
    Run-Step "git worktree add" @("git", "worktree", "add", "--detach", "--", $publication, $PreparedMainSha) | Out-Host
    try {
      foreach ($file in $filesToStage) {
        $source = Join-Path $repo $file
        $destination = Join-Path $publication $file
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
        Copy-Item -LiteralPath $source -Destination $destination -Force
      }
      Run-Step "git add target files" (@("git", "-C", $publication, "add", "--") + $filesToStage) | Out-Host
      $admittedIndex = Assert-LocalRedditAdmission -Index -Root $publication -ExpectedReceipt $ExpectedReceipt
      Run-Step "git commit" @("git", "-C", $publication, "commit", "-m", "chore(data): refresh reddit source package $utcDate") | Out-Host
      Assert-LocalRedditAdmission -Root $publication -ExpectedIndex $admittedIndex -ExpectedReceipt $ExpectedReceipt | Out-Null
      $head = (git -C $publication rev-parse HEAD).Trim()
      if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$') { throw "Cannot resolve publication commit" }
      Run-Step "retain publication commit" @("git", "update-ref", "refs/heads/$branch", $head, ("0" * 40))
    }
    catch {
      Write-Host "Publication worktree retained for inspection: $publication"
      throw
    }
    Run-Step "remove owned publication worktree" @("git", "worktree", "remove", "--", $publication) | Out-Host
  }
  catch {
    $failure = $_
  }
  $restoreStage = "prepared-main"
  try {
    Assert-PreparedMainSha
    $restoreStage = "owned-output-identity"
    foreach ($entry in $Snapshot.Entries) {
      if ((Get-PublicationOutputIdentity $entry.Target) -ne $owned[$entry.Target]) {
        throw "Output changed during staging; refusing to overwrite it"
      }
      if ($entry.Existed -and (Get-PublicationOutputIdentity $entry.Backup) -eq "absent") {
        throw "Required snapshot backup is missing"
      }
    }
    $restoreStage = "restore-files"
    Restore-RedditOutputSnapshotPaths -Snapshot $Snapshot -RelativePaths ($filesToStage + $ignoredOutputs)
    $restoreStage = "restored-byte-identity"
    foreach ($entry in $Snapshot.Entries) {
      $expected = if ($entry.Existed) { Get-PublicationOutputIdentity $entry.Backup } else { "absent" }
      if ((Get-PublicationOutputIdentity $entry.Target) -ne $expected) { throw "Restored bytes differ" }
    }
  }
  catch {
    Write-Host "REDDIT_SOURCE_PUBLICATION_FAILED=1"
    Write-Host "REDDIT_SOURCE_LOCAL_FILE_RESTORE_FAILED=1"
    throw "Producer restoration not verified at $restoreStage ($($_.Exception.GetType().Name)); no remote write. Preserve snapshot $($Snapshot.BackupRoot) and branch $branch."
  }
  Write-Host "REDDIT_SOURCE_LOCAL_FILES_RESTORED=1"
  try {
    Assert-CleanWorktree
  }
  catch {
    Write-Host "REDDIT_SOURCE_PUBLICATION_FAILED=1"
    throw "Producer main not verified at clean-main ($($_.Exception.GetType().Name)); no remote write. Preserve snapshot $($Snapshot.BackupRoot) and branch $branch."
  }
  try {
    Remove-RedditOutputSnapshot -Snapshot $Snapshot
    if ($null -ne $failure) { throw $failure }
    Invoke-PublicationCheck -Head $head
  }
  catch {
    Write-Host "REDDIT_SOURCE_PUBLICATION_FAILED=1"
    throw
  }
}

function Get-PublicationOutputIdentity {
  param([string]$Path)
  for ($part = $Path; $part; $part = Split-Path -Parent $part) {
    $item = Get-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
    if ($null -ne $item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      throw "Publication output or ancestor is a reparse point"
    }
  }
  if (-not (Test-Path -LiteralPath $Path)) { return "absent" }
  return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
}

function Invoke-PublicationCheck {
  param([string]$Head)
  Assert-RedditGitEnvironment
  if (-not $WindowKey) { $WindowKey = Get-PublicationWindowKey }
  $arguments = @("-I", "-B", (Join-Path $repo "scripts/publish_reddit_source_package.py"),
                 "--root", $repo, "--window", $WindowKey, "--base", $PreparedMainSha)
  if ($Head) { $arguments += @("--head", $Head) }
  $result = @(& $py @arguments)
  if ($LASTEXITCODE -ne 0) { throw "Reddit publication stopped; see diagnostic and retain pending commit" }
  if ($result.Count -ne 1 -or $result[0] -notmatch '^(NO_PENDING_PUBLICATION|https://github\.com/Sam-24-dev/Technology-trend-analysis-platform/pull/[1-9][0-9]*)$') {
    throw "Publication returned no verified result"
  }
  return [string]$result[0]
}

function Get-PublicationWindowKey {
  $local = (Get-Date).ToUniversalTime().AddHours(-5)
  if ($local.DayOfWeek -eq [DayOfWeek]::Sunday -and $local.TimeOfDay -ge [timespan]::FromHours(21)) {
    return $local.ToString("yyyy-MM-dd")
  }
  if ($local.DayOfWeek -eq [DayOfWeek]::Monday -and $local.TimeOfDay -lt [timespan]::FromMinutes(90)) {
    return $local.AddDays(-1).ToString("yyyy-MM-dd")
  }
  throw "Publication window closed"
}

function Assert-LocalRedditAdmission {
  param([switch]$Index, [switch]$Worktree, [string]$ExpectedIndex, [string]$ExpectedReceipt, [string]$Root = $repo)
  Assert-RedditGitEnvironment
  $arguments = @("-I", "-B", (Join-Path $repo "scripts/check_reddit_package_admission.py"), "--root", $Root, "--base", $PreparedMainSha)
  if ($Worktree) { $arguments += "--worktree" }
  elseif ($Index) { $arguments += @("--index", "--expected-receipt", $ExpectedReceipt) }
  else {
    $head = (git -C $Root rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Cannot resolve committed package SHA" }
    $arguments += @("--head", $head, "--expected-index", $ExpectedIndex, "--expected-receipt", $ExpectedReceipt)
  }
  $result = @(& $py @arguments)
  if ($LASTEXITCODE -ne 0 -or $result.Count -ne 1) { throw "Local Reddit package admission failed" }
  $admission = $result[0] | ConvertFrom-Json
  $identity = if ($Worktree) { $admission.receipt_fingerprint } else { $admission.index_fingerprint }
  if ($admission.classification -ne "source-package" -or $admission.eligibility -ne "pass" -or
      $identity -notmatch '^[0-9a-f]{64}$') { throw "Local admission did not accept a package" }
  return [string]$identity
}

Set-Location $repo
Assert-CleanWorktree
Assert-PreparedMainSha
foreach ($file in ($filesToStage + $ignoredOutputs)) {
  Get-PublicationOutputIdentity (Join-Path $repo $file) | Out-Null
}
$previous = Invoke-PublicationCheck
if ($previous -ne "NO_PENDING_PUBLICATION") {
  Write-Output "PR_URL=$previous"
  exit 0
}
if (@(git for-each-ref "refs/heads/$branch").Count -gt 0 -or $LASTEXITCODE -ne 0) {
  throw "An unrecorded publication commit is retained for this window; inspect it before retrying"
}
$baselineMentions = Get-TopicMentions -Path (Join-Path $repo $filesToStage[1])
$outputSnapshot = New-RedditOutputSnapshot -ProjectRoot $repo -RelativePaths ($filesToStage + $ignoredOutputs)
$env:ETL_REFERENCE_DATE_UTC = $utcDate
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:DATA_WRITE_LEGACY_CSV = "1"
$env:DATA_WRITE_LATEST_CSV = "1"
$env:DATA_WRITE_HISTORY_CSV = "1"
$env:DATA_HISTORY_PARTITION_MODE = "day"
$env:REDDIT_SUBREDDIT_LIST = "webdev,programming,learnprogramming,Python,javascript,typescript,reactjs,node,devops,MachineLearning"
$env:REDDIT_SUBREDDIT = $env:REDDIT_SUBREDDIT_LIST
$env:REDDIT_LIMIT = "3000"
$env:REDDIT_PER_SUBREDDIT_LIMIT = "300"
$env:REDDIT_RSS_FEED_DELAY_SECONDS = "2"
$env:REDDIT_SUBREDDIT_DELAY_SECONDS = "2"
$env:REDDIT_RSS_429_BACKOFF_SECONDS = "60"
$env:REDDIT_RSS_MAX_ATTEMPTS = "2"

try {
  Run-Step "reddit source extraction" @($py, "backend\reddit_etl.py", "--source-package")
  Assert-RedditSourcePackage -BaselineMentions $baselineMentions
  $sourceReceipt = Assert-LocalRedditAdmission -Worktree
}
catch {
  $failure = $_
  Write-Output "REDDIT_SOURCE_PACKAGE_FAILED_ROLLBACK=1"
  Assert-PreparedMainSha
  foreach ($entry in $outputSnapshot.Entries) {
    Get-PublicationOutputIdentity $entry.Target | Out-Null
    if ($entry.Existed -and (Get-PublicationOutputIdentity $entry.Backup) -eq "absent") {
      throw "Required snapshot backup is missing; preserving evidence"
    }
  }
  Restore-RedditOutputSnapshot -Snapshot $outputSnapshot
  Assert-CleanWorktree
  throw $failure
}

$prUrl = Invoke-SourcePublication -Snapshot $outputSnapshot -ExpectedReceipt $sourceReceipt
Write-Output "PR_URL=$prUrl"
