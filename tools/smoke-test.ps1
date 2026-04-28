# Comprehensive smoke test for the Iran News Dashboard
# Run with: pwsh tools/smoke-test.ps1
$ErrorActionPreference = "Continue"
$BASE = "https://frontend-production-2efe.up.railway.app"

$script:Total = 0
$script:Passed = 0
$script:FailedTests = @()

function Invoke-Test {
  param(
    [string]$TestName,
    [string]$Url,
    [string]$Method = "GET",
    [string]$RequestBody = $null,
    [int]$ExpectedStatus,
    [string]$ExpectedBodyContains = $null
  )
  $script:Total++
  $line = "[{0,2}] {1}" -f $script:Total, $TestName
  Write-Host -NoNewline ($line.PadRight(60) + " ")

  $statusCode = 0
  $responseBody = ""
  try {
    $params = @{
      Uri = $Url; Method = $Method; UseBasicParsing = $true; TimeoutSec = 60
    }
    if ($RequestBody) {
      $params.Body = $RequestBody
      $params.ContentType = "application/json"
    }
    $resp = Invoke-WebRequest @params
    $statusCode = [int]$resp.StatusCode
    $responseBody = $resp.Content
  } catch {
    if ($_.Exception.Response) {
      $statusCode = [int]$_.Exception.Response.StatusCode
      try { $responseBody = $_.ErrorDetails.Message } catch { $responseBody = "" }
    } else {
      $statusCode = -1
      $responseBody = $_.Exception.Message
    }
  }

  $okStatus = ($statusCode -eq $ExpectedStatus)
  $okBody = $true
  if ($ExpectedBodyContains) {
    $okBody = ($responseBody -match [regex]::Escape($ExpectedBodyContains))
  }

  if ($okStatus -and $okBody) {
    $script:Passed++
    Write-Host "PASS  ($statusCode)" -ForegroundColor Green
  } else {
    $preview = if ($responseBody.Length -gt 120) { $responseBody.Substring(0, 120) + "..." } else { $responseBody }
    Write-Host "FAIL  (got $statusCode, expected $ExpectedStatus)" -ForegroundColor Red
    Write-Host "      body: $preview" -ForegroundColor DarkGray
    $script:FailedTests += $TestName
  }
}

Write-Host ""
Write-Host "Smoke tests against $BASE" -ForegroundColor Magenta
Write-Host ("=" * 70)

# Page rendering
Invoke-Test "GET /"                         "$BASE/"          "GET" $null 200 "html"
Invoke-Test "GET /twitter"                  "$BASE/twitter"   "GET" $null 200 "html"
Invoke-Test "GET /telegram"                 "$BASE/telegram"  "GET" $null 200 "Telegram"

# Existing endpoints (regression check)
Invoke-Test "GET /api/news?topic=test"      "$BASE/api/news?topic=test"  "GET" $null 200 "articles"

# Telegram endpoint validation
Invoke-Test "POST /me empty body"           "$BASE/api/telegram/me"        "POST" '{}' 400 "bot token"
Invoke-Test "POST /me invalid token"        "$BASE/api/telegram/me"        "POST" '{"botToken":"invalid"}' 400 "Not Found"
Invoke-Test "POST /get-chat empty"          "$BASE/api/telegram/get-chat"  "POST" '{}' 400 "required"
Invoke-Test "POST /get-chat token only"     "$BASE/api/telegram/get-chat"  "POST" '{"botToken":"x"}' 400 "required"
Invoke-Test "POST /send-test empty"         "$BASE/api/telegram/send-test" "POST" '{}' 400 "required"
Invoke-Test "POST /send empty"              "$BASE/api/telegram/send"      "POST" '{}' 400 "required"
Invoke-Test "POST /send-batch empty"        "$BASE/api/telegram/send-batch" "POST" '{}' 400 "required"

# Wrong method handling
Invoke-Test "GET /api/telegram/me (405)"    "$BASE/api/telegram/me"        "GET" $null 405
Invoke-Test "GET /api/telegram/send (405)"  "$BASE/api/telegram/send"      "GET" $null 405

# Bad JSON
Invoke-Test "POST /me malformed JSON"       "$BASE/api/telegram/me"        "POST" 'not-json' 422

Write-Host ("=" * 70)
$color = if ($script:Passed -eq $script:Total) { "Green" } else { "Yellow" }
Write-Host ("Result: {0}/{1} passed" -f $script:Passed, $script:Total) -ForegroundColor $color
if ($script:FailedTests.Count -gt 0) {
  Write-Host "Failed tests:" -ForegroundColor Red
  $script:FailedTests | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
  exit 1
}
exit 0
