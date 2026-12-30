# One-time setup for Android mobile automation on an EMULATOR (Appium).
# Installs: Node.js (portable), Android SDK command-line tools, platform-tools (adb), emulator,
# an Android system image, creates the 'qwqer_test' emulator, Appium + UiAutomator2 driver.
# Safe to run again: steps already done are skipped. No admin rights needed.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # much faster downloads
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$AndroidRoot   = "D:\Android"              # no spaces in the path: Android tools dislike them
$Sdk           = Join-Path $AndroidRoot "Sdk"
$AvdHome       = Join-Path $AndroidRoot "avd"
$AvdName       = "qwqer_test"
$SystemImage   = "system-images;android-34;google_apis;x86_64"
$DeviceProfile = "pixel_6"
$NodeDir       = Join-Path $env:LOCALAPPDATA "Programs\nodejs"
$CmdlineToolsUrl = "https://dl.google.com/android/repository/commandlinetools-win-11076708_latest.zip"

function Write-Step($text) { Write-Host "`n=== $text ===" -ForegroundColor Cyan }

function Add-UserPath($folder) {
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (($userPath -split ";") -notcontains $folder) {
        [Environment]::SetEnvironmentVariable("Path", ($userPath.TrimEnd(";") + ";" + $folder), "User")
    }
    if (($env:Path -split ";") -notcontains $folder) { $env:Path = "$folder;$env:Path" }
}

function Set-UserEnv($name, $value) {
    [Environment]::SetEnvironmentVariable($name, $value, "User")
    Set-Item "env:$name" $value
}

function Get-Zip($url, $name) {
    $zip = Join-Path $env:TEMP $name
    Write-Host "Downloading $url"
    Invoke-WebRequest $url -OutFile $zip -UseBasicParsing
    return $zip
}

# ------------------------------------------------------------------ 1. Node.js
Write-Step "1/7 Node.js"
if (Test-Path (Join-Path $NodeDir "node.exe")) {
    Write-Host "Already installed in $NodeDir"
} elseif (Get-Command node -ErrorAction SilentlyContinue) {
    $NodeDir = Split-Path (Get-Command node).Source
    Write-Host "Already installed in $NodeDir"
} else {
    $lts = (Invoke-RestMethod "https://nodejs.org/dist/index.json") | Where-Object { $_.lts } | Select-Object -First 1
    $version = $lts.version
    $zip = Get-Zip "https://nodejs.org/dist/$version/node-$version-win-x64.zip" "node.zip"
    $extract = Join-Path $env:TEMP "node-extract"
    if (Test-Path $extract) { Remove-Item $extract -Recurse -Force }
    Expand-Archive $zip -DestinationPath $extract -Force
    New-Item -ItemType Directory -Force (Split-Path $NodeDir) | Out-Null
    if (Test-Path $NodeDir) { Remove-Item $NodeDir -Recurse -Force }
    Move-Item (Join-Path $extract "node-$version-win-x64") $NodeDir
    Remove-Item $zip, $extract -Recurse -Force
}
Add-UserPath $NodeDir
Write-Host "Node $(node --version)"

# ------------------------------------------------------------------ 2. Java
Write-Step "2/7 Java (JAVA_HOME)"
$jdk = Get-ChildItem "C:\Program Files\Java" -Directory -Filter "jdk*" -ErrorAction SilentlyContinue |
       Sort-Object Name -Descending | Select-Object -First 1
if (-not $jdk) { throw "No JDK found in C:\Program Files\Java. Install JDK 17 or newer, then run this again." }
Set-UserEnv "JAVA_HOME" $jdk.FullName
Write-Host "JAVA_HOME = $($jdk.FullName)"

# ------------------------------------------------------------------ 3. Android command-line tools
Write-Step "3/7 Android SDK command-line tools"
$sdkmanager = Join-Path $Sdk "cmdline-tools\latest\bin\sdkmanager.bat"
$avdmanager = Join-Path $Sdk "cmdline-tools\latest\bin\avdmanager.bat"
if (Test-Path $sdkmanager) {
    Write-Host "Already installed"
} else {
    $zip = Get-Zip $CmdlineToolsUrl "cmdline-tools.zip"
    $extract = Join-Path $env:TEMP "cmdline-tools-extract"
    if (Test-Path $extract) { Remove-Item $extract -Recurse -Force }
    Expand-Archive $zip -DestinationPath $extract -Force
    New-Item -ItemType Directory -Force (Join-Path $Sdk "cmdline-tools") | Out-Null
    Move-Item (Join-Path $extract "cmdline-tools") (Join-Path $Sdk "cmdline-tools\latest")
    Remove-Item $zip, $extract -Recurse -Force
}
Set-UserEnv "ANDROID_HOME" $Sdk
Set-UserEnv "ANDROID_SDK_ROOT" $Sdk
Set-UserEnv "ANDROID_AVD_HOME" $AvdHome
New-Item -ItemType Directory -Force $AvdHome | Out-Null

# ------------------------------------------------------------------ 4. SDK packages
Write-Step "4/7 platform-tools, emulator, Android 14 system image (about 2 GB download, first time only)"
$ErrorActionPreference = "Continue"
# Accept the Android SDK licenses: answers are fed through cmd from a file (piping from PowerShell
# into a .bat does not reach sdkmanager's prompt)
$answers = Join-Path $env:TEMP "sdk-license-answers.txt"
Set-Content $answers (@("y") * 30) -Encoding ascii
cmd /c "`"$sdkmanager`" --sdk_root=`"$Sdk`" --licenses < `"$answers`"" | Out-Null
Remove-Item $answers
& $sdkmanager "--sdk_root=$Sdk" "platform-tools" "emulator" $SystemImage
$ErrorActionPreference = "Stop"
$emulator = Join-Path $Sdk "emulator\emulator.exe"
$systemImageDir = Join-Path $Sdk ($SystemImage -replace ";", "\")
foreach ($required in @((Join-Path $Sdk "platform-tools\adb.exe"), $emulator, $systemImageDir)) {
    if (-not (Test-Path $required)) { throw "Install incomplete, missing: $required" }
}
Add-UserPath (Join-Path $Sdk "platform-tools")
Add-UserPath (Join-Path $Sdk "emulator")

# ------------------------------------------------------------------ 5. Emulator (AVD)
Write-Step "5/7 Emulator '$AvdName'"
$existing = & $emulator -list-avds 2>$null
if ($existing -contains $AvdName) {
    Write-Host "Already created"
} else {
    $ErrorActionPreference = "Continue"
    "no" | & $avdmanager create avd -n $AvdName -k $SystemImage -d $DeviceProfile --force
    if ($LASTEXITCODE -ne 0) { throw "avdmanager failed (exit $LASTEXITCODE)" }
    $ErrorActionPreference = "Stop"
}
# PC keyboard typing (for manual scan entries), enough RAM and storage
$configFile = Join-Path $AvdHome "$AvdName.avd\config.ini"
$settings = @{ "hw.keyboard" = "yes"; "hw.ramSize" = "2048"; "disk.dataPartition.size" = "6G";
               "hw.gpu.enabled" = "yes"; "hw.gpu.mode" = "auto" }
$lines = Get-Content $configFile | Where-Object { $settings.Keys -notcontains ($_ -split "=", 2)[0].Trim() }
$lines += $settings.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }
Set-Content $configFile $lines -Encoding ascii

# ------------------------------------------------------------------ 6. Appium
Write-Step "6/7 Appium + UiAutomator2 driver"
$ErrorActionPreference = "Continue"
if (-not (Get-Command appium -ErrorAction SilentlyContinue)) {
    npm install -g appium
}
Write-Host "Appium $(appium --version)"
$drivers = appium driver list --installed 2>&1 | Out-String
if ($drivers -match "uiautomator2") {
    Write-Host "UiAutomator2 driver already installed"
} else {
    appium driver install uiautomator2
}

# ------------------------------------------------------------------ 7. Python packages
Write-Step "7/7 Python packages"
python -m pip install -q -r (Join-Path $PSScriptRoot "requirements.txt")

Write-Step "Hardware acceleration check"
& $emulator -accel-check

Write-Step "Done"
Write-Host "Start the emulator with start_emulator.bat (tests also start it automatically)."
Write-Host "Reopen VS Code / terminals so the new settings apply." -ForegroundColor Green
