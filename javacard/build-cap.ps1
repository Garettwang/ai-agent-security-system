param(
    [string]$JavaCardHome = $env:JAVA_CARD_HOME,
    [string]$OutDir = "build",
    [string]$TargetApiJar = $env:JCOP_JC221_API_JAR,
    [string]$PackageAid = "0xD0:0x70:0x02:0xCA:0x44:0x10",
    [string]$AppletAid = "0xD0:0x70:0x02:0xCA:0x44:0x10:0x01"
)

if (-not $JavaCardHome) {
    $sdkRoot = Resolve-Path "..\vendor\oracle_javacard_sdks" -ErrorAction SilentlyContinue
    $localSdk = $null
    if ($sdkRoot) {
        $localSdk = Get-ChildItem -Path $sdkRoot.Path -Directory |
            Where-Object { $_.Name -match "222|221|2_2_2" } |
            Sort-Object Name -Descending |
            Select-Object -First 1
    }
    if ($localSdk) {
        $JavaCardHome = $localSdk.FullName
    }
}

if (-not $JavaCardHome) {
    throw "JAVA_CARD_HOME is not set and no Java Card 2.2.x SDK folder was found under vendor\oracle_javacard_sdks. Expected a directory name containing 222, 221, or 2_2_2, such as jc222_kit."
}

if (-not $TargetApiJar) {
    $localJcopApiJar = Join-Path (Get-Location) "lib\api_classic.jar"
    if (Test-Path $localJcopApiJar) {
        $TargetApiJar = $localJcopApiJar
    }
}

if ($TargetApiJar) {
    $apiJar = $TargetApiJar
} else {
    $apiJar = Join-Path $JavaCardHome "lib\api_classic.jar"
    if (-not (Test-Path $apiJar)) {
        $apiJar = Join-Path $JavaCardHome "lib\api.jar"
    }
}

$exportPath = Join-Path $JavaCardHome "api_export_files"

if (-not (Test-Path $apiJar)) { throw "Missing Java Card API jar. Expected a JCOP jc221.jar, lib\api_classic.jar, or lib\api.jar." }
if (-not $TargetApiJar -and -not (Test-Path $exportPath)) { throw "Missing $exportPath" }

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
New-Item -ItemType Directory -Force -Path "bin" | Out-Null
New-Item -ItemType Directory -Force -Path "lib" | Out-Null
Copy-Item -LiteralPath $apiJar -Destination "lib\api_classic.jar" -Force

if ($TargetApiJar) {
    $exportPath = Join-Path $OutDir "target-api-exports"
    if (Test-Path $exportPath) {
        Remove-Item -LiteralPath $exportPath -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $exportPath | Out-Null
    Push-Location $exportPath
    try {
        jar xf (Resolve-Path $apiJar).Path
    } finally {
        Pop-Location
    }
}

$sdkLibs = (Get-ChildItem -Path (Join-Path $JavaCardHome "lib") -Filter "*.jar" | ForEach-Object { $_.FullName }) -join ";"
$converterJar = Join-Path $JavaCardHome "lib\converter.jar"
$converterMain = "com.sun.javacard.converter.Main"
if ((Test-Path $converterJar) -and -not (jar tf $converterJar | Select-String -Quiet "com/sun/javacard/converter/Main.class")) {
    $converterMain = "com.sun.javacard.converter.Converter"
}

javac -source 1.5 -target 1.5 -g:none -classpath $apiJar -d bin src\com\example\security\SecurityApplet.java
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

java "-Djc.home=$JavaCardHome" -classpath $sdkLibs $converterMain `
    -classdir bin `
    -out CAP EXP JCA `
    -exportpath $exportPath `
    -d $OutDir `
    -applet $AppletAid com.example.security.SecurityApplet `
    com.example.security $PackageAid 1.0

exit $LASTEXITCODE
