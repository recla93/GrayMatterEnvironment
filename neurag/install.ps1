# NeuRAG installer (Windows) — click-and-go, default: NeuRAG + Gray Matter
# (gateway). One shared venv, registers the gateway, opens GUI.
#
# Modes:
#   default           → install NeuRAG + GM (recommended, click-and-go)
#   --no-gm           → standalone (NeuRAG only, registers directly in clients)
#   -Force / --force  → repair mode (pip --force-reinstall --no-deps)
#   -Clear / --clear  → last resort: delete the venv and rebuild (implies -Force).
#                       CODE only — graphs/knowledge.db/bridges are never touched.
#   -EmbedModel <name>  -> embedding model to install (skips the prompt).
param([switch]$Force, [switch]$Clear, [string]$EmbedModel = "")
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
# setuptools reuses build/lib and never drops a file deleted from the source: wipe it so the wheel matches the source.
Remove-Item -Recurse -Force (Join-Path $Here "build") -ErrorAction SilentlyContinue
# Python 3.11+: never import from the folder the installer was started in. Run from the repo, `-m` read neurag/ there (1.9.3) instead of the installed package (1.9.2) and wrote that into the registry (03/12).
$env:PYTHONSAFEPATH = "1"

# PAUSED since 2026-12-02: the models did not use NeuRAG and its worker cost
# ~700 MB, so the suite is Gray Matter + Neuron. The code stays here and comes
# back once it earns its place. GM_WITH_NEURAG=1 = a developer installs it anyway.
if ($env:GM_WITH_NEURAG -ne "1") {
    Write-Host ""
    Write-Host "  NeuRAG is paused: it is not installed for now."
    Write-Host "  Install the suite (Gray Matter + Neuron) from the neuron or gray_matter folder."
    Write-Host "  Developers: set `$env:GM_WITH_NEURAG=1 and run this again."
    exit 0
}

# 0) Parse flags. Default: install with GM (gateway mode). --no-gm = standalone.
$WantGm = $true; $Mode = "gateway"
# PowerShell binds a lone `--no-gm` to the first positional parameter: it became the
# model's name and the whole suite was installed (2026-12-19). Hand it back to $args.
if ($EmbedModel -like "-*") { $args = @($EmbedModel) + $args; $EmbedModel = "" }
foreach ($a in $args) {
    if ($a -eq "--no-gm") { $WantGm = $false; $Mode = "standalone" }
    if ($a -eq "-f" -or $a -eq "--force") { $Force = $true }
    if ($a -eq "-c" -or $a -eq "--clear") { $Clear = $true }
}
# Args da inoltrare al GM installer: quelli ricevuti meno le forme -f/--force,
# più il -Force nativo se in repair mode.
$Fwd = @(); foreach ($a in $args) {
    if ($a -notin @("-f", "--force", "-c", "--clear")) { $Fwd += $a }
}
if ($Clear) { $Force = $true }          # clear is a stronger force
if ($Force) { $Fwd += "-Force" }
if ($Clear) { $Fwd += "-Clear" }        # forwarded: GM owns the shared venv
# --no-deps is only safe in repair mode once the shared deps are already in the
# venv. On a fresh venv (first install, -Clear, "clean" repair) the deps are
# missing and --no-deps ships an unusable install: mcp fails to import at first
# run. mcp is the one hard shared dep, so its presence is the gate.
function Test-HasMCP {
    & $Vpy -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('mcp') else 1)"
    return ($LASTEXITCODE -eq 0)
}
function Get-RepairArgs([switch]$Always) {
    if (($Force -or $Always) -and (Test-HasMCP)) { return @("--force-reinstall", "--no-deps") }
    return @()
}
# La versione e' un'ETICHETTA e puo' mentire: un install andato a meta' lascia il
# dist-info nuovo sui file vecchi, e da li' pip risponde "already satisfied" per
# sempre — un fix spedito senza bump non arriva a chi reinstalla. Visto dal vivo:
# 72 file diversi dal sorgente a versione identica. Si chiede al CODICE. Il
# confronto completo lo fa gray_matter quando c'e' (una implementazione sola,
# condivisa con install.sh); standalone si ripiega su etichetta-contro-codice.
function Test-CodeMatches([string]$module, [string]$srcDir) {
    $probe = Join-Path $env:TEMP "gm_drift_$PID.py"
    @"
import sys
mod, src = sys.argv[1], sys.argv[2]
try:
    from gray_matter.executor import install_drift
    sys.exit(0 if install_drift(mod, src)['state'] == 'same' else 1)
except ImportError:
    pass
try:
    import importlib, importlib.metadata as md
    label = md.version(mod.replace('_', '-'))
    body = getattr(importlib.import_module(mod), '__version__', '')
    sys.exit(0 if (not label or not body or label == body) else 1)
except Exception:
    sys.exit(0)
"@ | Set-Content $probe -Encoding ASCII
    & $Vpy -I "$probe" $module $srcDir
    $ok = ($LASTEXITCODE -eq 0)
    Remove-Item -Force $probe -ErrorAction SilentlyContinue
    return $ok
}
if ($env:GM_OPTIN -eq "0") { $WantGm = $false; $Mode = "standalone" }
# -Yes = "don't ask me anything": one gate for EVERY prompt below. Needed by any
# caller without a usable stdin — CI, a scheduled task, a parent process that
# redirects streams. UserInteractive cannot carry this: it describes the session,
# not the console, so it stays TRUE exactly when Read-Host would hang forever.
# GM_YES compared to "1", never truthiness-tested: in PowerShell the string "0"
# is TRUE, so `-not $env:GM_YES` silenced the prompts for whoever set GM_YES=0
# to ask for them (the sh side reads `[ "${GM_YES:-0}" = "1" ]`).
# Test-CanPrompt is the floor under GM_YES: an AI agent's PowerShell runs
# -NonInteractive (Read-Host throws, and EAP=Stop ends the install) or with
# stdin redirected (Read-Host reads EOF or hangs). Neither shows in
# UserInteractive. Same function in gray_matter/ and neuron/install.ps1.
function Test-CanPrompt {
    if ([Console]::IsInputRedirected) { return $false }
    if ([Environment]::GetCommandLineArgs() | Where-Object { $_ -match '^-noni' }) { return $false }
    return [Environment]::UserInteractive
}
# A console-less GUI launch (CreateNoWindow) still gets past Test-CanPrompt and
# Read-Host throws there: "" is every prompt's default answer.
function Read-Answer([string]$Prompt) {
    try { return (Read-Host $Prompt) } catch { return "" }
}
# Keep the three copies of these two functions equal (test_installer_parity.py).
# The documented place of a per-user program on Windows (2026-12-19). A suite in
# a former default place is kept while this one does not exist: a venv cannot
# move. Same rule as gray_matter/paths.py:default_suite().
function Get-DefaultSuite {
    $la = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $env:USERPROFILE "AppData\Local" }
    $new = Join-Path $la "Programs\GrayMatterEnvironment"
    foreach ($d in @($new, "$env:USERPROFILE\GrayMatterEnvironment", "$la\GrayMatterEnvironment")) {
        if (Test-Path $d -PathType Container) { return $d }
    }
    return $new
}

# An MSIX app (Claude Desktop and what it launches) diverts some new folders of
# AppData into its private LocalCache: the other clients never see them and
# uninstalling the app deletes them. Ask the disk, not a rule: make the folder,
# write a file, look for it in LocalCache. Diverted: undo, and let a process
# outside the app make the folder; writes into a folder that really exists reach
# the disk (probed 2026-12-19). Still diverted: stop before installing anything.
function Initialize-SuiteFolder([string]$Dir) {
    $la = $env:LOCALAPPDATA
    if (-not $la -or -not $Dir.StartsWith($la + "\", [StringComparison]::OrdinalIgnoreCase)) { return }
    $rel = $Dir.Substring($la.Length + 1)
    $probe = "gm-msix-probe-$PID.tmp"
    $diverted = {
        New-Item -ItemType Directory $Dir -Force | Out-Null
        New-Item -ItemType File (Join-Path $Dir $probe) -Force | Out-Null
        $box = Get-ChildItem (Join-Path $la "Packages") -Directory -ErrorAction SilentlyContinue |
               Where-Object { Test-Path (Join-Path $_.FullName "LocalCache\Local\$rel\$probe") } | Select-Object -First 1
        Remove-Item (Join-Path $Dir $probe) -Force -ErrorAction SilentlyContinue
        $box
    }
    $existed = Test-Path $Dir
    $box = & $diverted
    if ($box -and -not $existed) {
        Remove-Item $Dir -Force -ErrorAction SilentlyContinue     # no -Recurse: it is empty, or it is not ours
        $cmd = "cmd.exe /d /c mkdir `"$Dir`""
        $made = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd } -ErrorAction SilentlyContinue
        if ($made -and $made.ProcessId) { Wait-Process -Id $made.ProcessId -Timeout 10 -ErrorAction SilentlyContinue }
        $box = & $diverted
    }
    if ($box) {
        throw ("This installer is running inside an app container ($($box.Name)) and the suite folder " +
               "($Dir) would land in the app's private LocalCache, invisible to other clients and " +
               "deleted with the app. Run the installer from a normal PowerShell window.")
    }
}
$Ask = ((Test-CanPrompt) -and -not $Force -and ($env:GM_YES -ne "1") -and ($args -notcontains "-Yes"))

# Mode selector: click-and-go (Enter = full suite) or explicit --no-gm.
# Only shows in interactive sessions; non-interactive defaults to gateway.
# Picking [N] is NOT the same question as "standalone forever": NeuRAG can run
# orchestrated by a GM that isn't on disk yet. So [N] asks a second question —
# stay alone, or fetch GM — instead of silently choosing the first for you.
# Returns $true for [G]: leave $WantGm set and let the normal gateway path run.
function Read-NeuragOnlyMode {
    Write-Host "`n  NeuRAG only — which one?"
    Write-Host "    [S] Full standalone — NeuRAG alone, own venv, registers itself in the clients"
    Write-Host "    [G] Get Gray Matter — download GM next to NeuRAG, then install orchestrated"
    Write-Host ""
    $a = Read-Answer "  Choice [S]"
    return ($a -match '^(g|gm|get|gray|graymatter|gray-matter|orchestrated)$')
}
if ($WantGm -and $Ask) {
    Write-Host "`n  Installation mode:"
    Write-Host "    [F] Full suite — GM + Neuron + NeuRAG (recommended)"
    Write-Host "    [N] NeuRAG only — standalone, or with GM fetched for you"
    Write-Host "    [D] Details — what you lose without GM"
    Write-Host ""
    $ans = Read-Answer "  Choice [F]"
    switch -Regex ($ans) {
        '^(n|no|standalone)$' {
            if (Read-NeuragOnlyMode) { $Mode = "gateway" }   # [G]: keep $WantGm
            else { $WantGm = $false; $Mode = "standalone" }
        }
        '^(d|details)$' {
            Write-Host "`n  Without GM you lose:"
            Write-Host "    - Cross-store bridges (NeuRAG <-> Neuron)"
            Write-Host "    - Neighbor auto-surface"
            Write-Host "    - Unified GUI control center"
            Write-Host "    - Auto-registration in MCP clients"
            Write-Host ""
            $ans2 = Read-Answer "  Install Full suite? [Y/n]"
            if ($ans2 -match '^(n|no)$') {
                if (Read-NeuragOnlyMode) { $Mode = "gateway" }   # [G]: keep $WantGm
                else { $WantGm = $false; $Mode = "standalone" }
            }
        }
    }
}

# Python bootstrap. A missing interpreter used to end the install with a link
# and exit 1 — the one dependency the installer refused to handle, on the one
# platform where fixing it is easy. Accepts what the vendored pyturso wheels
# support (cp310..cp314); installs the newest 3.14 from python.org otherwise.
$PyMin = [Version]"3.10"; $PyMax = [Version]"3.14"
function Test-PythonOk([string]$exe) {
    if (-not $exe) { return $false }
    # No 2>$null on a native exe: in PS 5.1 that wraps every stderr line in an
    # ErrorRecord and turns it fatal under EAP=Stop, even at exit code 0 — the
    # rule test_no_native_stderr_redirect_in_powershell enforces. Scope the
    # preference instead; a broken candidate just fails the version match.
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $v = & $exe -c "import sys;print('%d.%d'%sys.version_info[:2])"
        if ($LASTEXITCODE -ne 0 -or -not ("$v".Trim() -match '^\d+\.\d+$')) { return $false }
        $ver = [Version]("$v".Trim())
        return ($ver -ge $PyMin -and $ver -le $PyMax)
    } catch { return $false } finally { $ErrorActionPreference = $prevEap }
}
function Find-Python {
    foreach ($c in @("python", "python3")) {
        $g = Get-Command $c -ErrorAction SilentlyContinue
        # Windows ships App Execution Aliases that are 0-byte stubs opening the
        # Store; they resolve via Get-Command but are not an interpreter.
        if ($g -and (Test-PythonOk $g.Source)) { return $g.Source }
    }
    # The py launcher knows about installs that never touched PATH.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($tag in @("-3.14", "-3.13", "-3.12", "-3.11", "-3.10", "-3")) {
            try {
                $p = & py $tag -c "import sys;print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and (Test-PythonOk $p)) { return $p.Trim() }
            } catch { }
        }
    }
    # Default per-user install location (PrependPath does not affect THIS process).
    foreach ($n in @("Python314", "Python313", "Python312", "Python311", "Python310")) {
        $p = Join-Path $env:LOCALAPPDATA "Programs\Python\$n\python.exe"
        if ((Test-Path $p) -and (Test-PythonOk $p)) { return $p }
    }
    return $null
}
function Install-Python {
    # Resolve the newest 3.14.x from python.org rather than pinning a patch
    # number that may not exist yet (or any more).
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ver = $env:NEURAG_PYTHON_VERSION
    if (-not $ver) {
        try {
            $list = Invoke-WebRequest -Uri "https://www.python.org/ftp/python/" -UseBasicParsing
            $ver = ($list.Links.href | ForEach-Object { $_.TrimEnd('/') } |
                    Where-Object { $_ -match '^3\.14\.\d+$' } |
                    Sort-Object { [Version]$_ } | Select-Object -Last 1)
        } catch { }
    }
    if (-not $ver) { $ver = "3.14.0" }      # offline listing: try the .0 anyway
    $arch = if ([Environment]::Is64BitOperatingSystem) { "amd64" } else { "win32" }
    $url  = "https://www.python.org/ftp/python/$ver/python-$ver-$arch.exe"
    $dst  = Join-Path $env:TEMP "python-$ver-$arch.exe"
    Write-Host "Python not found - installing Python $ver for your user from python.org."
    Write-Host "  $url"
    try { Invoke-WebRequest -Uri $url -OutFile $dst -UseBasicParsing }
    catch { Write-Host "  ERROR: download failed: $($_.Exception.Message)"; return $null }
    Write-Host "  Running the installer (per-user, no admin needed)..."
    # InstallAllUsers=0 keeps it admin-free; Include_pip/tcltk are what Neuron
    # and the control center actually need.
    $p = Start-Process -FilePath $dst -Wait -PassThru -ArgumentList @(
        "/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_pip=1",
        "Include_tcltk=1", "Include_test=0", "AssociateFiles=0")
    Remove-Item -Force $dst -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { Write-Host "  ERROR: the Python installer exited with $($p.ExitCode)."; return $null }
    Write-Host "  Python $ver installed."
    return Find-Python
}
function Ensure-Python {
    $found = Find-Python
    if ($found) { return $found }
    $found = Install-Python
    if ($found) { return $found }
    Write-Host ""
    Write-Host "ERROR: NeuRAG needs Python $PyMin - $PyMax and it could not be installed automatically."
    Write-Host "  Install it manually, then re-run this installer:"
    Write-Host "  https://www.python.org/downloads/"
    exit 1
}


# Embedding model choice. Embedding is MANDATORY, exactly as in Neuron:
# fastembed and pyturso are hard dependencies of the package, so this install
# fails rather than proceeding without them. There used to be a "none - lexical
# only" answer here, from when fastembed was an optional extra. It outlived that
# and had to go, for two reasons:
#   * it contradicted the dependency. NeuRAG's own measurement is recall@5 67%
#     vector-only -> 94% hybrid (§6b): an install that answers "lexical only" is
#     shipping the degraded half of the tool as a menu entry;
#   * it did not even do what it said. It wrote embed_model = '' , and '' means
#     "follow Neuron / the multilingual default" — so it configured the very
#     model it promised not to download, printed "no embedding model will be
#     downloaded", and fetched one on first use. `lexical_only_requested()`
#     looks for the literal string "none", which nothing ever wrote.
# Lexical-only is still reachable for whoever genuinely wants it, where an
# expert knob belongs: `neurag config set embed_model none`. Nothing was
# removed from the runtime — only from the menu that recommended it.
# The vault is EMPTY at install time, the only moment this choice is free:
# vectors of different models/widths are not comparable, so changing it later
# means re-indexing everything.
# Persisted via neurag/settings.py (the tool's own config surface), NOT an env
# var: the MCP client respawns the server from an arbitrary cwd.
# Names/dims verified against fastembed's list_supported_models().
$EmbedModels = @(
    @{ name = "";                                                            dim = 0;    size = "0 MB";   note = "MiniLM-L12 multilingual (paraphrase-multilingual-MiniLM-L12-v2) - default, best on documents" }
)
function Select-EmbedModel {
    if ($EmbedModel) {
        foreach ($m in $EmbedModels) { if ($m.name -eq $EmbedModel) { return $m } }
        # Unknown name is not an error: fastembed supports more than we list.
        return @{ name = $EmbedModel; dim = 0; size = "?"; note = "custom" }
    }
    # One model on the menu (mpnet left on 2026-12-18): nothing to ask.
    return $EmbedModels[0]
}
function Save-EmbedModel([string]$Vpy, $Model) {
    # Nothing chosen, nothing written: saving "" reset a vault built with another model (as install.sh).
    if (-not $Model.name) { Write-Host "  Embedding model: the saved one, else the default, MiniLM-L12 multilingual."; return }
    $dim = $Model.dim
    if ($dim -eq 0) {
        # No 2>$null here: redirecting a native exe's stderr in PS 5.1 wraps
        # each line in an ErrorRecord and turns it fatal under EAP=Stop (the
        # rule test_no_native_stderr_redirect_in_powershell enforces).
        $prevProbeEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $probe = & $Vpy -c "from fastembed import TextEmbedding
print(next((m['dim'] for m in TextEmbedding.list_supported_models() if m['model']=='$($Model.name)'), 384))"
        } catch { $probe = "" } finally { $ErrorActionPreference = $prevProbeEap }
        $dim = if ("$probe".Trim() -match '^\d+$') { [int]"$probe".Trim() } else { 384 }
    }
    # Through the environment, not string-interpolated into the source: a model
    # name with an apostrophe used to close the Python literal and the choice was
    # silently lost (same fix as gray_matter/install.ps1).
    $env:NS_EMBED_NAME_SAVE = $Model.name
    & $Vpy -c "import os
from neurag import settings
settings.set('embed_model', os.environ['NS_EMBED_NAME_SAVE'])
settings.set('embed_dim', $dim)
print('saved')"
    if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: could not save the model choice - the default stays active."; return }

    Write-Host "`n  Downloading the embedding model ($($Model.size), one-time)."
    Write-Host "  Large models take several minutes - this is NOT frozen."
    # Never fatal: NeuRAG re-fetches lazily on first use and degrades to lexical
    # search rather than breaking. Progress bar off - HF's tqdm redraws with a
    # carriage return and emits no newline, so a logged install looks softlocked.
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $prevBars = $env:HF_HUB_DISABLE_PROGRESS_BARS
    $env:HF_HUB_DISABLE_PROGRESS_BARS = "1"
    $ok = $false
    try {
        # No redirect at all: output flows straight to the console / the GUI's
        # reader, which is what makes a long download visibly alive.
        & $Vpy -W "ignore" -c "from neurag.embedder import get_embedder
get_embedder()
print('EMBED_MODEL_READY')"
        $ok = ($LASTEXITCODE -eq 0)
    } catch {
        Write-Host "    $($_.Exception.Message)"
    } finally {
        $env:HF_HUB_DISABLE_PROGRESS_BARS = $prevBars
        $ErrorActionPreference = $prevEap
    }
    if ($ok) { Write-Host "  [OK] $($Model.name) cached." }
    else { Write-Host "  [!] download failed - NeuRAG stays lexical until it succeeds (install continues)." }
}

# The console script is a convenience wrapper around `python -m <module>`; it
# is NOT guaranteed to exist. pip can install the package and skip it (a
# --no-deps repair over a half-removed venv, a Scripts/ dir the AV quarantined).
# `& <missing path>` is a TERMINATING error under ErrorActionPreference=Stop, so
# the install died right after pip succeeded: code on disk, nothing registered,
# no shortcut, no manifest. The module form always works if the package
# imports, so fall back to it instead of taking the whole install down.
function Invoke-Tool {
    param([string]$Venv, [string]$Exe, [string]$Module, [Parameter(ValueFromRemainingArguments = $true)]$Rest)
    $path = Join-Path $Venv "Scripts\$Exe"
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        if (Test-Path $path) { & $path @Rest }
        else {
            Write-Host "  ($Exe not found in the venv - using python -m $Module)"
            & (Join-Path (Join-Path $Venv "Scripts") "python.exe") -m $Module @Rest
        }
    } catch {
        Write-Host "  WARNING: $Exe $Rest failed: $($_.Exception.Message)"
    } finally { $ErrorActionPreference = $prevEap }
}

# STANDALONE: only NeuRAG, its own venv. Reversible: re-run without --no-gm
# and GM takes over (gateway + bridges). Also the safety net when GM cannot
# be obtained (§6: degrade, don't exit).
function Install-Standalone {
    Write-Host "Installing NeuRAG STANDALONE (no Gray Matter - add it any time by re-running)."
    # Ask before the long pip phase, write after it (needs the venv's python).
    $Chosen = Select-EmbedModel
    $PyExe = Ensure-Python      # installs it from python.org if absent
    # Stessa regola di neuron/install.ps1: anche lo standalone sta nella radice
    # UNICA della suite, cosi' aggiungere Gray Matter dopo non richiede traslochi.
    $RBase = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $env:USERPROFILE "AppData\Local" }
    $Home_ = if ($env:NEURAG_HOME) { $env:NEURAG_HOME }
             else { $s = Get-DefaultSuite; Initialize-SuiteFolder $s; Join-Path $s "neurag" }
    $RLegacy = Join-Path $RBase "neurag"
    if ((Test-Path (Join-Path $RLegacy ".venv")) -and -not (Test-Path (Join-Path $Home_ ".venv"))) {
        $Home_ = $RLegacy
    }
    $Venv = Join-Path $Home_ ".venv"
    # INSTALLER-UX §5.3 — kill what runs from this venv BEFORE pip writes to it.
    # A loaded .pyd cannot be replaced on Windows: pip dies with
    #   [WinError 5] Accesso negato: <venv>/Lib/site-packages/rpds/rpds.cp314-win_amd64.pyd
    # The reap inside `gray_matter.cli install` runs long after every pip.
    # Win32_Process, not Get-Process: `.Path` is null for processes this token
    # cannot open, which hid half of them on a live machine.
    $VenvPids = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ProcessId -ne $PID -and (
            ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($Venv, [StringComparison]::OrdinalIgnoreCase)) -or
            ($_.CommandLine    -and $_.CommandLine.IndexOf($Venv, [StringComparison]::OrdinalIgnoreCase) -ge 0)
        )
    } | Select-Object -ExpandProperty ProcessId)
    if ($VenvPids.Count -gt 0) {
        Write-Host "Stopping $($VenvPids.Count) running process(es) from this venv (they hold the files pip must replace)..."
        foreach ($p in $VenvPids) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Milliseconds 800
    }
    # Un venv "c'è" solo se il suo interprete PARTE. Test-Path sulla cartella non
    # è quel test: una Remove-Item che cancella pyvenv.cfg e poi inciampa in un
    # .pyd bloccato lascia Lib\ e Scripts\, la cartella esiste ancora, la
    # creazione viene saltata e il primo pip muore con
    #   python.exe : failed to locate pyvenv.cfg
    # come NativeCommandError grezzo. Visto su una macchina vera.
    function Test-VenvHealthy([string]$VenvPath) {
        if (-not (Test-Path (Join-Path $VenvPath "pyvenv.cfg"))) { return $false }
        $p = Join-Path $VenvPath "Scripts\python.exe"
        if (-not (Test-Path $p)) { return $false }
        & $p -c "import sys" | Out-Null
        return ($LASTEXITCODE -eq 0)
    }
    function Remove-Venv([string]$VenvPath, [string]$why) {
        Write-Host "$why ($VenvPath)"
        Write-Host "  (user memory is NOT touched - it lives outside the venv)"
        Remove-Item -Recurse -Force $VenvPath -ErrorAction SilentlyContinue
        if (Test-Path $VenvPath) {
            Write-Host "ERROR: could not fully remove $VenvPath."
            Write-Host "  Close your AI apps (they respawn the servers) and re-run with -Clear."
            exit 1
        }
    }
    if ($Clear -and (Test-Path $Venv)) {
        Remove-Venv $Venv "Clear: removing the venv and rebuilding from scratch"
    }
    # Un mezzo-venv si ripara, non si eredita: e' tutto il punto.
    if ((Test-Path $Venv) -and -not (Test-VenvHealthy $Venv)) {
        Remove-Venv $Venv "Damaged venv detected (pyvenv.cfg missing or interpreter dead) - rebuilding"
    }
    if (-not (Test-Path $Venv)) {
        & $PyExe -m venv $Venv
        if (-not (Test-VenvHealthy $Venv)) {
            Write-Host "ERROR: could not create a working venv at $Venv - check disk space and permissions"
            exit 1
        }
    }
    $Vpy = Join-Path $Venv "Scripts\python.exe"
    & $Vpy -m pip install --upgrade pip | Out-Null
    if ($Force) { Write-Host "Repair: reinstalling NeuRAG (forced)..." }
    $Drifted = (-not $Force) -and (-not (Test-CodeMatches "neurag" $Here))
    if ($Drifted) { Write-Host "NeuRAG: the installed code is NOT this source - forcing a refresh." }
    $Vendor = Join-Path $Here "vendor"
    $Cons = @(); $cf = Join-Path $Here "constraints.txt"
    if (Test-Path $cf) { $Cons = @("-c", $cf) }   # caps the majors — see constraints.txt
    $Repair = if ($Drifted) { Get-RepairArgs -Always } else { Get-RepairArgs }
    if (Test-Path $Vendor) { & $Vpy -m pip install --find-links $Vendor @Repair $Here }
    else { & $Vpy -m pip install @Repair $Here }
    if ($LASTEXITCODE -ne 0) {
        & $Vpy -m pip install @Repair $Here
        if ($LASTEXITCODE -ne 0) { Write-Host "ERROR: NeuRAG install failed — check network, or try: pip install --upgrade pip"; exit 1 }
    }
    # The pyturso pin must land in repair mode too: --no-deps leaves the old
    # wheel in place, and 0.6.1 rejects the flags db.py now passes
    # (TURSO_OPEN_KW) -> every store degraded. pyproject.toml is the one source
    # of the pin; already satisfied = pip no-op.
    $TursoPin = (Select-String -Path (Join-Path $Here "pyproject.toml") -Pattern '"(pyturso==[^"]+)"' |
                 Select-Object -First 1).Matches.Groups[1].Value
    if ($TursoPin) {
        if (Test-Path $Vendor) { & $Vpy -m pip install -q --find-links $Vendor $TursoPin }
        else { & $Vpy -m pip install -q $TursoPin }
        if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: $TursoPin not installed - NeuRAG runs on the sqlite3 tier." }
    }
    Save-EmbedModel $Vpy $Chosen
    # Ship our OWN copy of gray_matter (the wheel we vendor) into the standalone
    # venv. Without it `import gray_matter` fails here, which silently disabled:
    # the direct-register guard, go-standalone/release_tool, and the GME write
    # below (it logged nothing and wrote nothing). Best-effort.
    $GmWheelDir = Join-Path $Here "_gm_vendor"
    $GmWheel = Get-ChildItem -Path $GmWheelDir -Filter "gray_matter-*.whl" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($GmWheel) {
        try { & $Vpy -m pip install -q --no-deps --no-index "$($GmWheel.FullName)" } catch { }
    }
    # Coming FROM a gateway install? Release NeuRAG from GM's management BEFORE
    # the direct registration, otherwise every client ends up double-registered
    # (gateway entry keeps proxying these same tools) and GM still considers us
    # managed. Requires the wheel above; skipped when GM was never installed.
    $Suite = if ($env:GM_HOME) { $env:GM_HOME } else { Get-DefaultSuite }
    $WasGateway = (Test-Path (Join-Path $Suite "graymatter\manifest.json")) -or `
                  (Test-Path (Join-Path $Suite "graymatter\settings.json"))
    if ($WasGateway) {
        Write-Host "Gray Matter detected: releasing NeuRAG from gateway management..."
        try { & $Vpy -c "from gray_matter.clients import release_tool; [print('  ' + l) for l in release_tool('neurag')]" } catch { }
        if ($LASTEXITCODE -ne 0) {
            Write-Host "  (!) automatic release failed — complete the switch with: neurag go-standalone"
        }
    }
    # Handshake assets (see neuron/install.ps1 for the why). Idempotent.
    try {
        $HookSrc = Join-Path $Venv "Lib\site-packages\neurag\clients\deploy_hooks.py"
        if (Test-Path $HookSrc) { & $Vpy $HookSrc }
    } catch { Write-Host "  (handshake assets not deployed: $($_.Exception.Message))" }
    # Let the user choose WHERE this registers. "ask" prompts (detected
    # clients pre-selected, Enter accepts); with no console to ask on it
    # falls back to "detected", which never touches a client the user
    # does not have. -Yes / non-interactive never prompts.
    $ClientSel = if ($Ask) { "ask" } else { "detected" }
    Invoke-Tool $Venv "neurag.exe" "neurag.cli" register --client $ClientSel
    # Truthful banner: a failed registration must not print INSTALL COMPLETE.
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "  ============================================================"
        Write-Host "  [FAIL] registration exited $LASTEXITCODE - install NOT complete."
        Write-Host "  ============================================================"
        exit 1
    }
    Invoke-Tool $Venv "neurag.exe" "neurag.cli" doctor
    
    # --- GME Registry ---
    # One line instead of ~30 of hand-written JSON: gray_matter/gme.py is the
    # single writer (and the reader). Six shell copies in two languages is what
    # let the PowerShell BOM and the macOS path divergence ship unnoticed.
    # Works thanks to the vendored wheel installed above; best-effort anyway.
    try { & $Vpy -m gray_matter.gme register "$Here" } catch { }
    
    # Desktop icon "NeuRAG" → doppio click apre il control center (bootstrappa GM
    # al primo click). Best-effort: non blocca l'install se fallisce.
    try { & $Vpy -m neurag.cli gui --shortcut-only } catch {}
    $NeuRAGVer = (Invoke-Tool $Venv "neurag.exe" "neurag.cli" --version | Select-Object -Last 1)
    if (-not "$NeuRAGVer".Trim()) { $NeuRAGVer = "?" }   # never print a blank version
    # An explicit, affirmative terminator. Without it the script just stopped
    # producing output and callers could not tell "finished successfully" from
    # "still working" or "died quietly".
    Write-Host ""
    Write-Host "  ============================================================"
    Write-Host "  [OK] INSTALL COMPLETE - NeuRAG $NeuRAGVer (standalone)"
    Write-Host "  ============================================================"
    $shown = if ($Chosen.name) { $Chosen.name } else { "default (follows Neuron)" }
    Write-Host "  Embedding model: $shown"
    Write-Host "  Restart your AI apps to load the server."
    Write-Host "  Desktop icon 'NeuRAG' opens the control center (installs Gray Matter on first click)."
    Write-Host ""
    exit 0
}
if (-not $WantGm) { Install-Standalone }

# 1) Local GM (bundled or sibling) — zero-network, always the safest path.
foreach ($gm in @((Join-Path $Here "gray_matter"), (Join-Path (Split-Path -Parent $Here) "gray_matter"))) {
    $inst = Join-Path $gm "install.ps1"
    if (Test-Path $inst) {
        $env:GM_PEER_DIR = $Here
        & powershell -ExecutionPolicy Bypass -File $inst @Fwd
        if ($LASTEXITCODE -eq 0) { exit 0 }
        Write-Host "WARNING: GM installer failed (exit $LASTEXITCODE), continuing with the fallback paths."
        break
    }
}

# GM is the required gateway: if missing, fetch it. Safest source first. These
# remote paths activate once Gray Matter is published (GitHub release / PyPI).
# Da bumpare a ogni release di GM (RELEASE-CHECKLIST): una costante stantia qui
# scarica una GM vecchia accanto a un NeuRAG corrente — la stessa deriva che in
# Neuron aveva lasciato 1.1.2 mentre GM era a 1.4.0. La CI di NeuRAG la controlla
# contro l'ultimo tag pubblicato, come quella di Neuron.
$GmVersion = if ($env:GM_VERSION) { $env:GM_VERSION } else { "1.12.0" }
$GmRepo    = if ($env:GM_REPO)    { $env:GM_REPO }    else { "recla93/gray-matter" }
$GmSha256  = $env:GM_SHA256          # optional: pin the release zip checksum
$Cache     = if ($env:GM_CACHE)   { $env:GM_CACHE }  else { Join-Path $Here ".gm-bootstrap" }
Write-Host "Gray Matter not found locally - bootstrapping it (GM is the required gateway)."
New-Item -ItemType Directory -Force -Path $Cache | Out-Null

# 2) Primary remote: pinned GitHub release zip of the GM repo (immutable tag,
#    TLS, optional SHA256). Reuses the exact same tested install.ps1 pipeline.
$Url = "https://github.com/$GmRepo/archive/refs/tags/v$GmVersion.zip"
$Zip = Join-Path $Cache "gm-$GmVersion.zip"
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
} catch { Remove-Item $Zip -Force -ErrorAction SilentlyContinue }
if (Test-Path $Zip) {
    if ($GmSha256) {
        $h = (Get-FileHash -Algorithm SHA256 $Zip).Hash
        if ($h -ne $GmSha256) { Write-Host "ERROR: GM checksum mismatch — re-download or set `$env:GM_SHA256 to skip"; exit 1 }
    }
    Expand-Archive -Path $Zip -DestinationPath $Cache -Force
    $gm = Get-ChildItem -Directory $Cache -Filter "gray-matter*" | Select-Object -First 1
    if ($gm) {
        $inst = Join-Path $gm.FullName "install.ps1"
        if (Test-Path $inst) {
            $env:GM_PEER_DIR = $Here
            & powershell -ExecutionPolicy Bypass -File $inst @Fwd
            if ($LASTEXITCODE -eq 0) { exit 0 }
            Write-Host "WARNING: GM installer failed (exit $LASTEXITCODE), continuing with the fallback paths."
        }
    }
}

# 3) Fallback: PyPI. Install GM into the venv, then drive the gateway install.
$PyExe = Find-Python        # PyPI fallback: use it only if already present
if ($PyExe) {
    & $PyExe -m pip install "gray-matter==$GmVersion"
    if ($LASTEXITCODE -eq 0) {
        & $PyExe -m pip install --find-links (Join-Path $Here "vendor") $Here
        $gmcli = Get-Command gray-matter -ErrorAction SilentlyContinue
        if ($gmcli) { & gray-matter install @args; if ($LASTEXITCODE -eq 0) { exit 0 } }
    }
}

# GM unobtainable → degrade to standalone (§6), don't strand the user.
Write-Host "WARNING: could not obtain Gray Matter (offline, or not yet published)."
Write-Host "Falling back to a STANDALONE NeuRAG install - re-run this script later to add GM."
Install-Standalone
