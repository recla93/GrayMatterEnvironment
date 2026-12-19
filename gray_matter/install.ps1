# Gray-Matter TOTAL installer for Windows — one entry point for the whole
# environment. Installs Gray-Matter plus whichever peers (Neuron, NeuRAG) sit
# next to it into ONE shared venv, registers them in your MCP clients, and opens
# the control center.
#
# One venv (not pipx-isolated) on purpose: a single interpreter must import all
# three. pyturso installs from the prebuilt wheels in Neuron\vendor
# (--find-links) so no Rust/MSVC toolchain is needed.
#
#   powershell -ExecutionPolicy Bypass -File install.ps1
#
# The suite: Gray-Matter + Neuron. NeuRAG (knowledge base) is PAUSED: not
# offered, not installed. Developers only: $env:GM_WITH_NEURAG=1
# Opt out of a peer:  $env:GM_NO_NEURON=1  /  $env:GM_NO_NEURAG=1
#
# Repair mode:  -Force  — bypass the version-skip idempotence and reinstall the
# code even at the same version (pip --force-reinstall --no-deps). This is what
# the GUI "Ripara" button uses: code-only changes (same version) were otherwise
# never reinstalled ("already installed - skipping").
#
# Last resort:  -Clear  — delete the venv and rebuild it from scratch, then
# install as usual (implies -Force). For the states no reinstall can repair: a
# half-written venv, a broken interpreter, a dependency pinned wrong. Removes
# CODE only — graphs, knowledge.db, bridges and the GME registry are untouched.
# It also DELETES the venvs left in the two previous install locations
# (<base>\graymatter\.venv and <base>\gray-matter\.venv): outside -Clear those
# are inherited so an existing install keeps working, and -Clear is the one
# command that converges on the current location — so it is also the one that
# clears the old ones out instead of leaving them on disk forever.
#   -EmbedModel <name>  -> embedding model for Neuron (skips the prompt)
#   -Client <sel>       -> where to register: all|detected|ask|a,b,c
param([switch]$Force, [switch]$Clear, [string]$EmbedModel = "",
      [string]$Client = "")
if ($Clear) { $Force = $true }
$ErrorActionPreference = "Stop"
# Every pip call goes through here. When output is redirected (`*> log`, a GUI,
# a CIM launch), PS 5.1 wraps each native stderr line in a NativeCommandError,
# and under "Stop" that is FATAL: on 2026-11-15/16 a setuptools BuildBackendWarning
# while building NeuRAG's wheel killed the install with no message in the log.
# pip failures are judged by $LASTEXITCODE, as every caller already does.
function Invoke-Pip {
    $ErrorActionPreference = "Continue"     # function scope only
    # setuptools reuses <src>/build/lib and never drops a file deleted from the
    # source, so the wheel shipped it again (03/12: state.py, engine.py, modes.py).
    foreach ($a in $args) {
        if ("$a" -and (Test-Path (Join-Path "$a" "pyproject.toml"))) { Remove-Item -Recurse -Force (Join-Path "$a" "build") -ErrorAction SilentlyContinue }
    }
    & $VPy -m pip @args
}
# The apps whose MCP servers the install stops: named at the end, so the user
# restarts those instead of guessing (their connection does not come back alone).
$script:ClientApps = @()

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $Here
# Python 3.11+: never import from the folder the installer was started in. Run from the repo, `-m` read neurag/ there (1.9.3) instead of the installed package (1.9.2) and wrote that into the registry (03/12).
$env:PYTHONSAFEPATH = "1"
# In repair mode force pip to reinstall the package code even if the version is
# unchanged; --no-deps keeps it fast (heavy deps like fastembed/pyturso stay) —
# but ONLY once the deps are already in the venv. On a fresh/cleaned venv
# (first install, -Clear, "clean" repair) --no-deps ships an unusable install:
# mcp fails to import at first run. mcp is the one hard shared dep, so its
# presence is the gate. The probe runs at call time, not here: between this
# block and the install sites the venv may be rebuilt (clean branch), and the
# answer must reflect the CURRENT venv.
function Test-HasMCP {
    & $VPy -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('mcp') else 1)"
    return ($LASTEXITCODE -eq 0)
}
function Get-RepairArgs([switch]$Always) {
    # -Always: l'utente ha CHIESTO di reinstallare. Senza forzare, pip risponde
    # "already satisfied" a parita' di versione e non copia niente — che e'
    # esattamente come un codice vecchio sopravvive a un reinstall. Il gate su
    # mcp resta: --no-deps su un venv senza deps consegna un install morto.
    if (($Force -or $Always) -and (Test-HasMCP)) { return @("--force-reinstall", "--no-deps") }
    return @()
}
# Il messaggio di un pip fallito deve indicare la causa che si puo' accertare.
# "Check network/Python" e' sbagliato quando la causa e' il limite di 260
# caratteri di Windows: pip lo dice in un HINT a meta' log, e l'ultima riga
# mandava a cercare altrove. Visto il 2026-11-05 con un venv a 120 caratteri:
# WinError 206 su un file di licenza di pywin32, a ~110 caratteri dal venv.
function Write-PipFailure([string]$what) {
    $longOk = $false
    try {
        $v = Get-ItemPropertyValue "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" LongPathsEnabled -ErrorAction Stop
        $longOk = ($v -eq 1)
    } catch { }
    Write-Host "ERROR: $what install failed."
    if (-not $longOk -and $Venv.Length -gt 100) {
        Write-Host "  Likely cause: the venv path is $($Venv.Length) characters long and Windows long paths are OFF."
        Write-Host "  Some packages nest files ~110 characters deep, past the 260-character limit."
        # Non proporre GM_HOME: l'installer lo legge ma non lo rende persistente
        # (le entry dei client non lo portano), quindi codice e dati finirebbero
        # in due radici diverse.
        Write-Host "  Fix: enable Windows long paths (admin PowerShell), then re-run:"
        Write-Host "    Set-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem LongPathsEnabled 1"
    } else {
        Write-Host "  Check network/Python and re-run; the pip output above names the failing package."
    }
}
# Il repo GM (zip GitHub) bundle-a i tool come sottocartelle: cerca prima
# DENTRO il repo ($Here), poi come sibling ($Root, checkout multi-repo).
#
# La cartella si IDENTIFICA dal pyproject, non dal nome. Confrontare il nome
# esatto ("neuron"/"Neuron") rendeva INVISIBILE, in silenzio, ogni peer
# scaricato come zip: GitHub estrae in `Neuron-main`, `neurag-main`,
# `gray-matter-main`, e uno zip di release in `neurag-1.3.1`. È esattamente così
# che un'installazione full-suite finiva con Neuron installato e NeuRAG no —
# senza un solo messaggio, perché "peer assente" è uno stato legittimo.
function Get-ProjectName([string]$dir) {
    $toml = Join-Path $dir "pyproject.toml"
    if (-not (Test-Path $toml)) { return "" }
    foreach ($l in (Get-Content $toml -ErrorAction SilentlyContinue)) {
        if ($l -match '^\s*name\s*=\s*"(.+?)"') {
            return $Matches[1].ToLower().Replace('_', '-')
        }
    }
    return ""
}
function Find-PeerIn([string]$pkg, [string]$parent) {
    if (-not $parent -or -not (Test-Path $parent)) { return $null }
    # 1) nome esatto: il layout di sviluppo, e il caso piu' comune
    foreach ($n in @($pkg, $pkg.Substring(0,1).ToUpper() + $pkg.Substring(1))) {
        $d = Join-Path $parent $n
        if ((Test-Path (Join-Path $d "pyproject.toml")) -and (Get-ProjectName $d) -eq $pkg) { return $d }
    }
    # 2) qualunque sottocartella il cui pyproject dichiari QUESTO pacchetto
    foreach ($d in (Get-ChildItem -Directory $parent -ErrorAction SilentlyContinue)) {
        if ((Get-ProjectName $d.FullName) -eq $pkg) { return $d.FullName }
    }
    return $null
}
function Find-Peer([string]$pkg) {
    foreach ($base in @($Here, $Root)) {
        $d = Find-PeerIn $pkg $base
        if ($d) { return $d }
    }
    return $null
}

$NeuronDir = Find-Peer "neuron"
$NeuragDir = Find-Peer "neurag"
# Wheel offline (pyturso non ha wheel win_amd64 su PyPI): si prendono da OGNI
# vendor presente, non da quella di Neuron. I tre tool sono standalone — dare
# per scontata `neuron/vendor` lasciava un install GM+NeuRAG senza wheel, cioè
# NeuRAG degradato a sqlite3 proprio dove serve il vector SQL. pip accetta
# --find-links ripetuto: si passano tutte, vince chi ha la wheel giusta.
function Get-FindLinks([string[]]$dirs) {
    $out = @()
    foreach ($d in $dirs) {
        if ($d) {
            $v = Join-Path $d "vendor"
            if (Test-Path $v) { $out += @("--find-links", $v) }
        }
    }
    return $out
}
$Find = Get-FindLinks @($Here, $NeuronDir, $NeuragDir)

# Find Python 3.10+ — prefer python on PATH (avoids MSIX redirect), then py launcher.
# Returns the version as 3xx, or 0 for "not a usable interpreter". `[int]$v` used
# to run unguarded on whatever the candidate printed, and under EAP=Stop a cast
# failure is FATAL: a candidate that emits anything non-numeric on stdout — the
# Windows Store App Execution Alias, a conda/pyenv shim banner, any wrapper that
# greets before it answers — killed the installer with a raw .NET conversion
# error. On the exact machine this code path exists for (nothing installed yet),
# instead of the intended "Python 3.10+ not found → let me install it".
# Same shape neuron/install.ps1's Test-PythonOk already used; GM, the entry point
# a new user actually runs, was the one still doing it by hand.
function Get-PythonVersion($exe, $rest) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & $exe @rest -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])"
        if ($LASTEXITCODE -ne 0) { return 0 }
        $last = "$($out | Select-Object -Last 1)".Trim()   # ignore a banner above it
        if ($last -notmatch '^\d+$') { return 0 }
        return [int]$last
    } catch {
        return 0
    } finally { $ErrorActionPreference = $prevEap }
}

$PyExe = $null; $PyArgs = @()
foreach ($cand in @(@("python"), @("py","-3.14"), @("py","-3.13"), @("py","-3.12"),
                    @("py","-3.11"), @("py","-3.10"))) {
    $exe = $cand[0]
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $rest = @(); if ($cand.Count -gt 1) { $rest = $cand[1..($cand.Count-1)] }
    if ((Get-PythonVersion $exe $rest) -ge 310) { $PyExe = $exe; $PyArgs = $rest; break }
}
# Click-and-go bootstrap. Nota: lo stub Windows Store ("python" che apre lo
# Store) fallisce il version-check sopra, quindi arriva qui = trattato come
# assente. Se c'è winget proviamo l'install ufficiale; il py launcher che
# installa viene ritrovato al secondo giro. Fallback: apri python.org.
if (-not $PyExe) {
    Write-Host "Python 3.10+ not found."
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "Installing Python 3.12 via winget (official python.org build)..."
        winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
        $wingetRc = $LASTEXITCODE
        # winget aggiorna il PATH ma non in QUESTO processo: usa il py launcher
        # dal percorso standard, o rilancia lo script.
        $pyLauncher = Join-Path $env:WINDIR "py.exe"
        # ...and the per-user install location: winget's PrependPath does not
        # affect THIS process, and if the py launcher was not part of the package
        # there is nothing on PATH to find. neuron/install.ps1 already looked here;
        # without it a successful winget install still ended in "please RE-RUN".
        $userPy = @()
        foreach ($n in @("Python314", "Python313", "Python312", "Python311", "Python310")) {
            $userPy += ,@((Join-Path $env:LOCALAPPDATA "Programs\Python\$n\python.exe"))
        }
        foreach ($cand in (@(@("py","-3.12"), @($pyLauncher,"-3.12"), @("py","-3")) + $userPy)) {
            $exe = $cand[0]
            if (-not (Get-Command $exe -ErrorAction SilentlyContinue) -and -not (Test-Path $exe)) { continue }
            $rest = @(); if ($cand.Count -gt 1) { $rest = $cand[1..($cand.Count-1)] }
            if ((Get-PythonVersion $exe $rest) -ge 310) { $PyExe = $exe; $PyArgs = $rest; break }
        }
        if (-not $PyExe) {
            # winget's exit code was ignored, so a FAILED install (no network,
            # package unavailable, winget too old) still printed "Python
            # installed - please RE-RUN" — and re-running loops on that same
            # message forever without ever saying what went wrong. Only claim
            # success when winget actually reported it.
            if ($wingetRc -ne 0) {
                Write-Host "winget could not install Python (exit $wingetRc)."
                Write-Host "Opening python.org - install Python 3.12 (check 'Add to PATH'), then re-run."
                Start-Process "https://www.python.org/downloads/"
                exit 1
            }
            Write-Host "Python installed - please RE-RUN this installer (new PATH needs a fresh shell)."
            exit 0
        }
    } else {
        Write-Host "Opening python.org - install Python 3.12 (check 'Add to PATH'), then re-run."
        Start-Process "https://www.python.org/downloads/"
        exit 1
    }
}
Write-Host "Using: $PyExe $($PyArgs -join ' ')"

# Idempotenza VISIBILE (fix 2026-07-21): se la versione installata è già quella
# del sorgente, si SALTA il pip install (niente rebuild muto a ogni re-run).
function Get-SrcVersion([string]$dir) {
    $toml = Join-Path $dir "pyproject.toml"
    if (-not (Test-Path $toml)) { return "" }
    $lines = Get-Content $toml
    foreach ($l in $lines) {
        if ($l -match 'version\s*=\s*"(.+?)"') { return $Matches[1] }
    }
    return ""
}

# INSTALLER-UX §5.3 — "Termina eventuali processi orfani PRIMA di scrivere
# (evita lock Windows)". That step was specified but never implemented in the
# shell installers: the reap lives inside `gray_matter.cli install`, which runs
# after every pip. On Windows a loaded .pyd cannot be replaced, so an install
# over a running gateway died with
#   ERROR: Could not install packages due to an OSError: [WinError 5]
#   Accesso negato: '...\.venv\Lib\site-packages\rpds\rpds.cp314-win_amd64.pyd'
# Deliberately native PowerShell, not `$VPy -m gray_matter...`: this has to work
# when the venv is exactly what is broken (the -Clear case), and -Clear's own
# Remove-Item hits the same lock, so it must come first.
function Get-VenvPids([string]$VenvPath) {
    # Win32_Process, not Get-Process: `.Path` is null for any process this token
    # cannot open, and on a live machine that hid half of them (9 of 18 here) —
    # the survivors keep the .pyd mapped and pip fails anyway. ExecutablePath and
    # CommandLine come straight from the CIM record and are always readable.
    @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ProcessId -ne $PID -and (
            ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($VenvPath, [StringComparison]::OrdinalIgnoreCase)) -or
            ($_.CommandLine    -and $_.CommandLine.IndexOf($VenvPath, [StringComparison]::OrdinalIgnoreCase) -ge 0)
        )
    } | Select-Object -ExpandProperty ProcessId)
}

function Stop-VenvProcesses([string]$VenvPath) {
    if (-not (Test-Path $VenvPath)) { return }
    $pids = Get-VenvPids $VenvPath
    if ($pids.Count -eq 0) { return }
    $script:ClientApps += @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $pids -contains $_.ProcessId } |
        ForEach-Object { (Get-Process -Id $_.ParentProcessId -ErrorAction SilentlyContinue).ProcessName } |
        Where-Object { $_ -and $_ -notmatch '^(python|pythonw|powershell|pwsh|cmd|conhost|bash|sh)$' })
    Write-Host "Stopping $($pids.Count) running process(es) from this venv (they hold the files pip must replace)..."
    # One pass is not enough. The MCP client RESTARTS its stdio server within a
    # few hundred ms, and that server respawns the daemon and the workers: the
    # children take the .pyd files back exactly while pip is writing, which is
    # the window where an upgrade half-fails (new metadata, old code, duplicate
    # dist-info). Seen on a real machine: 8 processes killed, 26 alive a minute
    # later. So keep at it until none is left.
    for ($i = 0; $i -lt 5; $i++) {
        foreach ($p in $pids) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Milliseconds 800    # let Windows release the file handles
        $pids = Get-VenvPids $VenvPath
        if ($pids.Count -eq 0) { return }
    }
    # If they still come back, the problem is not the process but WHO respawns
    # it: name the parent, so the user knows which app to close instead of
    # reading "close your AI apps" and guessing.
    $parents = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
                 Where-Object { $pids -contains $_.ProcessId } |
                 ForEach-Object { (Get-Process -Id $_.ParentProcessId -ErrorAction SilentlyContinue).ProcessName } |
                 Where-Object { $_ } | Sort-Object -Unique)
    Write-Host "  WARNING: $($pids.Count) process(es) keep respawning (PID $($pids -join ', '))."
    if ($parents) {
        Write-Host "  Respawned by: $($parents -join ', ') — close it and re-run."
    } else {
        Write-Host "  Close your AI apps (they respawn the servers) and re-run."
    }
}

# The venv lives under gm_home() (paths.py: <base>\graymatter) like every other
# thing GM owns. It used to be the ONE item in `<base>\gray-matter\`: two nearly
# identical folder names for the same product, which is the first thing every
# tester asks about. $env:GM_HOME is the BASE here, exactly as in paths.py —
# install.sh used to read it as the gray-matter dir itself, so the same variable
# put the venv and the config in unrelated places.
# An EXISTING install is not migrated: a venv is not movable (pyvenv.cfg and the
# Scripts shims carry absolute paths) and the registered MCP clients point at the
# old interpreter. It stays valid where it is and converges on the next -Clear.
# Il fallback su USERPROFILE non è teorico: con LOCALAPPDATA vuoto (servizio,
# scheduled task, env ripulito) `Join-Path ""` NON restituisce un path relativo,
# solleva — e sotto EAP=Stop l'installer muore lì, prima di dire qualsiasi cosa.
# È lo stesso buco che gme.user_base() documenta di aver già tappato in Python.
$OsBase = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA }
          elseif ($env:USERPROFILE) { Join-Path $env:USERPROFILE "AppData\Local" }
          else { throw "Né LOCALAPPDATA né USERPROFILE sono impostati: non so dove installare." }
# Radice UNICA della suite. GM_HOME resta l'override e vale gia' la radice
# suite, come in paths.py: sotto ci vanno graymatter/, registry/, neuron/,
# neurag/ — una cartella sola da guardare, copiare o cancellare.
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
$GmBase = if ($env:GM_HOME) { $env:GM_HOME } else { Get-DefaultSuite }
Initialize-SuiteFolder $GmBase
$Venv = Join-Path $GmBase "graymatter\.venv"
# Le due posizioni precedenti, nell'ordine in cui sono esistite. Un venv non e'
# spostabile (pyvenv.cfg e gli script hanno path assoluti, e i client MCP
# puntano al suo interprete): se ce n'e' gia' uno lo si continua a usare, e
# converge alla posizione nuova al primo -Clear.
# Si eredita solo un venv SANO. Bastava che la cartella esistesse, e un residuo
# rotto — .venv presente ma senza pyvenv.cfg, cioe' una cancellazione a meta' —
# veniva preferito alla creazione di uno nuovo. Da li' in poi OGNI chiamata
# all'interprete moriva con "failed to locate pyvenv.cfg" e l'installer tirava
# dritto fino a dichiarare INSTALL COMPLETE. Visto su una macchina vera.
function Test-VenvUsable([string]$p) {
    if (-not (Test-Path (Join-Path $p "pyvenv.cfg"))) { return $false }
    return (Test-Path (Join-Path $p "Scripts\python.exe"))
}
$LegacyVenvs = @((Join-Path $OsBase "graymatter\.venv"), (Join-Path $OsBase "gray-matter\.venv"))
# Outside -Clear one of them is INHERITED (a venv is not movable). Under -Clear
# it is not: adopting the old location in the very command meant to start clean
# is how an install never converges on the GME root.
if (-not $Clear) {
    foreach ($old in $LegacyVenvs) {
        if ((Test-VenvUsable $old) -and -not (Test-VenvUsable $Venv)) { $Venv = $old; break }
    }
}
# NeuRAG is PAUSED since 2026-12-02: the models did not use it and its worker
# cost ~700 MB. The suite is Gray Matter + Neuron, with no choice to make; NeuRAG
# stays in the repo and comes back once it earns its place. GM_WITH_NEURAG=1 is
# the developer's switch to install it anyway (the gateway honours the same one).
$WantNeurag = (-not $env:GM_NO_NEURAG) -and ($env:GM_WITH_NEURAG -eq "1")
# Not wanted: forget the sibling, or the banner says "NeuRAG: installed" and
# record-paths runs against a venv without it.
if (-not $WantNeurag) { $NeuragDir = $null }
Stop-VenvProcesses $Venv
# -Clear: throw the venv away and rebuild. A "clean" option existed before, but
# only as a letter in an interactive prompt — and -Force skipped that prompt, so
# exactly when you needed a clean rebuild you could not ask for one. As a flag it
# also reaches the GUI's Ripara button and any script.
# CODE ONLY: graphs, knowledge.db, bridges and the GME registry are user data and
# live outside the venv. Wiping those is `gray-matter repair` / `uninstall`.
# A venv is "there" only if its interpreter actually RUNS. Test-Path on the
# folder is not that test: a Remove-Item that deleted pyvenv.cfg and then hit a
# locked .pyd leaves Lib\ and Scripts\ behind, the folder still exists, creation
# is skipped, and the first pip dies with
#   python.exe : failed to locate pyvenv.cfg
# as a raw NativeCommandError. Seen on a real machine after an interrupted wipe.
function Test-VenvHealthy([string]$VenvPath) {
    if (-not (Test-Path (Join-Path $VenvPath "pyvenv.cfg"))) { return $false }
    $py = Join-Path $VenvPath "Scripts\python.exe"
    if (-not (Test-Path $py)) { return $false }
    & $py -c "import sys" | Out-Null      # no: see the note by $ErrorActionPreference
    return ($LASTEXITCODE -eq 0)
}

function Remove-Venv([string]$VenvPath, [string]$why) {
    Write-Host "$why ($VenvPath)"
    Write-Host "  (user memory is NOT touched — graphs, knowledge.db and bridges live elsewhere)"
    # Killing harder is not the answer: deleting 280 MB takes seconds, and an
    # MCP client respawning DURING the delete re-locks files the sweep already
    # passed. One kill+remove pass left 8422 items behind (seen live) while the
    # very same Remove-Item, run by hand a minute later, cleaned everything with
    # no error at all. So loop: each pass takes more away, and after the first
    # one the venv is broken enough that respawned servers die immediately.
    $left = 0
    for ($i = 0; $i -lt 3; $i++) {
        Stop-VenvProcesses $VenvPath      # a live process is what makes a wipe partial
        Remove-Item -Recurse -Force $VenvPath -ErrorAction SilentlyContinue
        # The test is NOT "does the folder still exist". An EMPTY folder survives
        # its own deletion for as long as a process holds it as its working
        # directory, and Test-Path stays $true: -Clear called a perfectly
        # successful removal a failure, exited 1, and reinstalled nothing — hence
        # "-Clear does nothing". Seen on a real machine: 283 MB gone, empty
        # folder pinned, exit 1. Count the CONTENT, not the shell.
        $left = @(Get-ChildItem -LiteralPath $VenvPath -Recurse -Force -ErrorAction SilentlyContinue).Count
        if ($left -eq 0) { break }
        Write-Host "  ($left item(s) still there — something respawned mid-wipe, retrying)"
    }
    if ($left -gt 0) {
        Write-Host "ERROR: could not fully remove $VenvPath ($left item(s) left)."
        Write-Host "  Close your AI apps (they respawn the servers) and re-run with -Clear."
        exit 1
    }
    if (Test-Path $VenvPath) {
        # `python -m venv` writes into an existing empty folder without
        # complaining: a pinned shell is not a problem, and saying so keeps it
        # from reading like a silent failure.
        Write-Host "  (empty folder still pinned by a process — harmless, the rebuild writes into it)"
    }
}

if ($Clear) {
    if (Test-Path $Venv) {
        Remove-Venv $Venv "Clear: removing the venv and rebuilding from scratch"
    }
    # The venvs of PREVIOUS locations. Until now the installer only looked at
    # them — the loop above adopted one — and never removed any: they sat on
    # disk forever, hundreds of MB each, named by no command at all. -Clear is
    # the one moment an install really converges on the new location, so it is
    # also the one moment the old ones should go.
    foreach ($old in $LegacyVenvs) {
        if ((Test-Path $old) -and ($old -ne $Venv)) {
            Remove-Venv $old "Clear: removing a leftover venv from a previous install location"
        }
    }
}
# A leftover half-venv is repaired, not inherited: that is the whole point.
if ((Test-Path $Venv) -and -not (Test-VenvHealthy $Venv)) {
    Remove-Venv $Venv "Damaged venv detected (pyvenv.cfg missing or interpreter dead) — rebuilding"
}
# venv: Plan A stdlib venv, Plan B virtualenv, else EXIT with guidance.
if (-not (Test-Path $Venv)) {
    & $PyExe @PyArgs -m venv $Venv
    if (-not (Test-VenvHealthy $Venv)) { & $PyExe @PyArgs -m virtualenv $Venv }
    if (-not (Test-VenvHealthy $Venv)) {
        Write-Host "ERROR: could not create a working venv at $Venv."
        Write-Host "  Check disk space and permissions, then re-run."
        exit 1
    }
}
$VPy = Join-Path $Venv "Scripts\python.exe"
# -Yes / GM_YES = "don't ask me anything": ONE gate for every prompt below.
# Needed by any caller without a usable stdin (CI, scheduled task, a GUI that
# redirects streams). UserInteractive cannot carry this — it describes the
# session, not the console, so it stays TRUE exactly when Read-Host would hang.
# GM_YES is compared to "1", never tested for truthiness: in PowerShell the
# string "0" is TRUE (only "" is false), so `-not $env:GM_YES` silenced the
# prompts for whoever set GM_YES=0 to ask for them. Same contract as the sh
# side (`[ "${GM_YES:-0}" = "1" ]`).
# Test-CanPrompt is the floor under GM_YES: an AI agent's PowerShell runs
# -NonInteractive (Read-Host throws, and EAP=Stop ends the install) or with
# stdin redirected (Read-Host reads EOF or hangs). Neither shows in
# UserInteractive. Same function in neuron/ and neurag/install.ps1.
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
$Ask = ((Test-CanPrompt) -and -not $Force -and
        ($env:GM_YES -ne "1") -and ($args -notcontains "-Yes"))
# pip self-upgrade is non-critical: never let it abort the install.
Invoke-Pip install --upgrade pip --quiet | Out-Null

function Test-AlreadyInstalled([string]$pkg, [string]$dir) {
    $src = Get-SrcVersion $dir
    if (-not $src) { return $null }
    $probe = Join-Path $env:TEMP "gm_probe.py"
    $n = $pkg.ToLower().Replace('_','-')
    # importlib.metadata.version() — the same call install.sh has always used.
    # The previous version walked every distribution reading d.metadata["Name"],
    # and on Python 3.14 that emits
    #   DeprecationWarning: Implicit None on return values is deprecated and
    #   will raise KeyErrors
    # because email.message.Message.__getitem__ returns None for a missing
    # header. The `or ""` never helped: the warning fires on the lookup itself.
    # version() also normalises gray_matter/gray-matter for us.
    #
    # Still a temp file, not `-c`: a raising one-liner would print a traceback on
    # stderr, and under ErrorActionPreference=Stop PowerShell treats that as a
    # FATAL error even with 2>$null (the trap documented above). Swallowing the
    # exception in Python keeps stderr empty.
    @"
import importlib.metadata as m, sys
try:
    sys.stdout.write(m.version("$n"))
except Exception:
    pass
"@ | Set-Content $probe -Encoding ASCII
    $inst = & $VPy -I "$probe"
    Remove-Item -Force $probe -ErrorAction SilentlyContinue
    # Installato = c'e' un dist-info, a QUALUNQUE versione. Prima rispondeva
    # solo a parita' di versione: un bump del sorgente (1.4.1 -> 1.5.3) finiva
    # nel ramo "prima installazione" — interview completa, niente menu, niente
    # "upgrading". Il caso piu' comune era l'unico a non passare dal menu.
    if ($inst -and $inst.Trim()) { return $inst.Trim() }
    return $null
}
# "Stessa versione" NON vuol dire "stesso codice": un install andato a meta'
# lascia il dist-info nuovo sui file vecchi, e da li' in poi pip risponde
# "already satisfied" per sempre. Visto dal vivo: neuron con 72 file diversi dal
# sorgente e la versione dichiarata identica. Quindi si confrontano i FILE.
# Il confronto completo lo fa gray_matter (UNA implementazione, la stessa che
# usa install.sh); senza GM si ripiega sull'etichetta-contro-codice, che e' la
# parte che morde davvero e non richiede nessuna dipendenza.
function Get-CodeDrift([string]$module, [string]$srcDir) {
    $probe = Join-Path $env:TEMP "gm_drift_$PID.py"
    @"
import sys
mod, src = sys.argv[1], sys.argv[2]
try:
    from gray_matter.executor import install_drift
    r = install_drift(mod, src)
    sys.stdout.write(r['state'] + '|' + r['detail'])
except Exception:
    try:
        import importlib, importlib.metadata as md
        label = md.version(mod.replace('_', '-'))
        body = getattr(importlib.import_module(mod), '__version__', '')
        if label and body and label != body:
            sys.stdout.write('differ|dist-info %s, code %s' % (label, body))
        else:
            sys.stdout.write('unknown|file comparison unavailable')
    except Exception:
        sys.stdout.write('unknown|')
"@ | Set-Content $probe -Encoding ASCII
    $out = & $VPy -I "$probe" $module $srcDir
    Remove-Item -Force $probe -ErrorAction SilentlyContinue
    if (-not $out) { return @{ state = "unknown"; detail = "" } }
    $parts = ("$out".Trim() -split '\|', 2)
    return @{ state = $parts[0]; detail = $(if ($parts.Count -gt 1) { $parts[1] } else { "" }) }
}

function Get-SetupSummary {
    $probe = Join-Path $env:TEMP "gm_setup_$PID.py"
    @"
import sys
try:
    from gray_matter.executor import setup_summary
    sys.stdout.write(setup_summary())
except Exception:
    pass
"@ | Set-Content $probe -Encoding ASCII
    $out = & $VPy -I "$probe"
    Remove-Item -Force $probe -ErrorAction SilentlyContinue
    return "$out".Trim()
}

# Returns: "skip", "upgrade", "reinstall", "deps", "clean" or "wipe". Non-interactive =>
# "skip", TRANNE quando il codice installato non e' quello del sorgente: li' lo
# "skip" non e' una scelta dell'utente ma un default, e un default non deve
# tenere in vita codice vecchio.
# $module/$srcDir vanno passati: questa funzione serve sia il gateway sia i peer,
# e chiedere sempre la deriva di gray_matter mostrerebbe al peer il dato di un
# altro pacchetto.
function Prompt-InstallChoice([string]$label, [string]$ver, [string]$module, [string]$srcDir) {
    # Versione diversa = upgrade: non e' una domanda. pip liscio, non
    # --force-reinstall --no-deps: la versione nuova puo' portare dipendenze
    # nuove, e --no-deps le perderebbe.
    $src = Get-SrcVersion $srcDir
    if ($src -and $ver -ne $src) {
        Write-Host "`n$label $ver is installed; this source is $src - upgrading. Data, settings and registrations KEPT."
        return "upgrade"
    }
    $drift = Get-CodeDrift $module $srcDir
    if ($Force) { return "reinstall" }
    # Codice diverso a parita' di versione: non lo si puo' chiedere come se
    # fosse una reinstallazione a vuoto, ed e' esattamente il caso in cui
    # "Skip" (il default) e' la risposta sbagliata.
    Write-Host "`n$label $ver is already installed."
    $setup = Get-SetupSummary
    if ($setup)          { Write-Host "  Setup: $setup" }
    if ($drift.detail)   { Write-Host "  Code:  $($drift.detail)" }
    if ($drift.state -eq "differ") {
        Write-Host "  -> the installed code is NOT this source: [R] is the one you want."
    }
    Write-Host ""
    # Sotto ogni voce: il flag che la riproduce senza menu e il comando che
    # parte davvero. Un nome ("Reinstall") non dice cosa tocca; pip si'.
    $pipRe = if (Test-HasMCP) { "pip install --force-reinstall --no-deps" } else { "pip install" }
    Write-Host "  [R]einstall - refresh the code. Data, settings and registrations KEPT"
    Write-Host "                = install.ps1 -Force   ->  $pipRe $srcDir"
    Write-Host "  [D]eps      - repair the venv dependencies only, tools untouched"
    Write-Host "                ->  pip install $srcDir"
    Write-Host "  [C]lean     - delete the venv and rebuild it, then reinstall. Data KEPT"
    Write-Host "                = install.ps1 -Clear   ->  rm $Venv; python -m venv; $pipRe $srcDir"
    Write-Host "  [W]ipe      - FULL RESET: also deletes memory, knowledge and settings"
    Write-Host "                ->  gray-matter uninstall (purge), then [C]lean"
    Write-Host "  [S]kip      - keep the current installation"
    # No console (GUI installer: CreateNoWindow, stdin not redirected) => Read-Host
    # throws, and ErrorActionPreference=Stop would abort the whole install. The
    # UserInteractive gate is deliberately NOT back (it was wrong: it is true in
    # that very case); catching the failure delivers the documented "skip".
    # -Yes / GM_YES / no console: the same answer as a failed prompt.
    try { if (-not $Ask) { throw "not asking" }; $ans = Read-Host "Choice" }
    catch {
        if ($drift.state -eq "differ") {
            Write-Host "  (not asking - but the installed code is stale: refreshing)"
            return "reinstall"
        }
        Write-Host "  (not asking - keeping the current install; -Force refreshes it)"
        return "skip"
    }
    switch -Regex ($ans) {
        '^(r|reinstall)$' { return "reinstall" }
        '^(d|deps)$'      { return "deps" }
        '^(c|clean)$'     { return "clean" }
        '^(w|wipe)$'      {
            # Cancellare la memoria dell'utente non puo' stare dietro a un
            # tasto solo: si scrive la parola. Un [W] battuto per sbaglio al
            # posto di [S] non deve costare il grafo.
            Write-Host "  This deletes the semantic memory, the knowledge vault and every setting."
            try { $c = Read-Host "  Type WIPE to confirm" } catch { $c = "" }
            if ($c -ceq "WIPE") { return "wipe" }
            Write-Host "  Not confirmed - keeping the current installation."
            return "skip"
        }
        default            { return "skip" }
    }
}

$gmVer = Test-AlreadyInstalled "gray-matter" $Here
if ($gmVer) {
    $choice = Prompt-InstallChoice "Gray-Matter" $gmVer "gray_matter" $Here
    # Stop AGAIN, after the prompt. The call at the top of the script is not
    # enough in the interactive flow (double-clicked install.cmd): while the user
    # reads the menu, the MCP client notices its stdio server died and respawns
    # it — so by the time pip runs the .pyd is mapped again and we are back to
    # "[WinError 5] Accesso negato". Non-interactive runs never showed this
    # because there is no pause between the kill and the write.
    Stop-VenvProcesses $Venv
    if ($choice -eq "wipe") {
        Write-Host "Full reset: removing data, settings and client registrations..."
        # Si DELEGA all'uninstall gia' collaudato (guidato dal manifest):
        # l'installer non cancella dati di suo. Lo impone anche
        # `test_clear_never_touches_user_data`, e una seconda regola di
        # cancellazione sarebbe l'ennesima copia da tenere allineata.
        & $VPy -c "from gray_matter.executor import execute_uninstall; execute_uninstall(purge_data=True, assume_yes=True, remove_venv=False)"
        if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: the reset did not complete - continuing with the reinstall." }
        $choice = "clean"     # dopo il wipe il venv si ricostruisce comunque
    }
    if ($choice -eq "deps") {
        # Senza --no-deps e senza --force-reinstall: pip lascia stare il codice
        # (gia' soddisfatto) e installa solo cio' che manca. E' il caso vero di
        # "venv da riparare" — mcp sparito, fastembed a meta'.
        Write-Host "Repairing dependencies only (tools untouched)..."
        Invoke-Pip install $Here
        if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: dependency repair failed." }
    }
    if ($choice -eq "clean") {
        Write-Host "Removing venv and reinstalling from scratch..."
        Remove-Item -Recurse -Force $Venv -ErrorAction SilentlyContinue
        if (Test-Path $Venv) { Write-Host "ERROR: could not remove $Venv — close your AI apps (they respawn the servers) and re-run."; exit 1 }
        & $PyExe @PyArgs -m venv $Venv
        if (-not (Test-Path (Join-Path $Venv "Scripts\python.exe"))) { & $PyExe @PyArgs -m virtualenv $Venv }
        $VPy = Join-Path $Venv "Scripts\python.exe"
        Invoke-Pip install --upgrade pip | Out-Null
    }
    if ($choice -ne "skip" -and $choice -ne "deps") {
        Write-Host "$(if ($choice -eq "upgrade") { "Upgrading" } else { "Reinstalling" }) Gray-Matter..."
        $Repair = if ($choice -eq "upgrade") { @() } else { Get-RepairArgs -Always }
        Invoke-Pip install @Repair $Here
        if ($LASTEXITCODE -ne 0) { Invoke-Pip install --no-cache-dir @Repair $Here }
        if ($LASTEXITCODE -ne 0) { Write-PipFailure "gray-matter (the required gateway)"; exit 1 }
        & $VPy -c "import sys;sys.stderr=sys.stdout;import gray_matter"
        if ($LASTEXITCODE -ne 0) { Write-Host "ERROR: gray-matter module not found after install"; exit 1 }
        Write-Host "  gray-matter OK"
    } else {
        Write-Host "Keeping Gray-Matter $gmVer."
    }
} else {
    Write-Host "Installing Gray-Matter..."
    $Repair = Get-RepairArgs
    Invoke-Pip install @Repair $Here
    if ($LASTEXITCODE -ne 0) { Invoke-Pip install --no-cache-dir @Repair $Here }
    if ($LASTEXITCODE -ne 0) { Write-PipFailure "gray-matter (the required gateway)"; exit 1 }
    & $VPy -c "import sys;sys.stderr=sys.stdout;import gray_matter"
    if ($LASTEXITCODE -ne 0) { Write-Host "ERROR: gray-matter module not found after install"; exit 1 }
    Write-Host "  gray-matter OK"
}
# GM_PEER_DIR set → coupled mode (called from Neuron/install.ps1 or NeuRAG):
# install GM + the calling peer, then detect and ask about other siblings.
function Install-Peer([string]$dir, [string]$label) {
    $pkg = (Split-Path -Leaf $dir).ToLower()
    # Peers land in the SAME venv as GM and are installed after it, so a peer
    # with looser pins can pull a shared dep past GM's cap (an old Neuron with
    # an uncapped `mcp>=1.28` dragged in mcp 2.x and broke GM's server import).
    # pip only warns about that and exits 0 — feed the peer's own caps when it
    # ships them, and see the pip check before the final banner.
    $Cons = @()
    $cf = Join-Path $dir "constraints.txt"
    if (Test-Path $cf) { $Cons = @("-c", $cf) }
    $peerVer = Test-AlreadyInstalled $pkg $dir
    if ($peerVer) {
        $choice = Prompt-InstallChoice $label $peerVer $pkg $dir
        Stop-VenvProcesses $Venv        # same respawn window as above
        if ($choice -eq "wipe") {
            # [W]ipe per un PEER cancellerebbe la memoria semantica del tool:
            # quella decisione spetta a `gray-matter uninstall` (che sa cosa
            # rimuovere). Qui il menu mostrava W e poi non cancellava NIENTE.
            Write-Host "  [W]ipe is not available for peers here — use 'gray-matter uninstall' (data decisions live there)."
            return
        }
        if ($choice -eq "deps") {
            # Solo dipendenze: senza --force pip ripara i mancanti e tocca il
            # codice solo se davvero diverso. Prima questa voce eseguiva un
            # reinstall FORZATO del codice, l'opposto dell'etichetta.
            Write-Host "Repairing $label dependencies..."
            Invoke-Pip install @Find @Cons $dir
            if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: dependency repair failed - continuing." }
            return
        }
        if ($choice -ne "skip") {
            if ($choice -eq "clean") {
                Write-Host "Removing venv and reinstalling from scratch..."
                Remove-Item -Recurse -Force $Venv -ErrorAction SilentlyContinue
                if (Test-Path $Venv) { Write-Host "ERROR: could not remove $Venv — close your AI apps (they respawn the servers) and re-run."; exit 1 }
                & $PyExe @PyArgs -m venv $Venv
                if (-not (Test-Path (Join-Path $Venv "Scripts\python.exe"))) { & $PyExe @PyArgs -m virtualenv $Venv }
                $VPy = Join-Path $Venv "Scripts\python.exe"
                Invoke-Pip install --upgrade pip | Out-Null
                # The peers sit in the same venv as GM, so a clean rebuild takes
                # the gateway down with it - put it back before the peer.
                $Repair = Get-RepairArgs
                Invoke-Pip install @Repair $Here
                if ($LASTEXITCODE -ne 0) { Invoke-Pip install --no-cache-dir @Repair $Here }
                if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: gray-matter reinstall failed after venv rebuild."; return }
            }
            Write-Host "$(if ($choice -eq "upgrade") { "Upgrading" } else { "Reinstalling" }) $label..."
            # -Always: la reinstallazione e' stata CHIESTA. Senza forzare, pip
            # risponde "already satisfied" a parita' di versione e non copia
            # niente — ed e' proprio da qui che e' passato un neuron con 72 file
            # vecchi sotto la versione giusta. Il gate su mcp resta dentro
            # Get-RepairArgs: --no-deps su un venv senza deps consegna un
            # install morto, e un peer non capato trascina le shared dep oltre
            # il cap di GM. "upgrade": pip liscio, la versione nuova risolve
            # da se' (e porta le dipendenze nuove).
            $Repair = if ($choice -eq "upgrade") { @() } else { Get-RepairArgs -Always }
            Invoke-Pip install @Find @Repair $dir
            if ($LASTEXITCODE -ne 0) { Invoke-Pip install @Repair $dir }
            if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: $label reinstall failed - continuing." }
        } else {
            Write-Host "Keeping $label $peerVer."
        }
        return
    }
    Write-Host "Installing $label ($dir)..."
    $Repair = Get-RepairArgs
    Invoke-Pip install @Find @Cons @Repair $dir
    if ($LASTEXITCODE -ne 0) { Invoke-Pip install @Cons @Repair $dir }
    if ($LASTEXITCODE -ne 0) { Write-Host "  WARNING: $label install failed - continuing." }
}

if ($env:GM_PEER_DIR -and (Test-Path (Join-Path $env:GM_PEER_DIR "pyproject.toml"))) {
    # Coupled mode: called from Neuron or NeuRAG installer.
    # Always install GM + the calling peer, then detect other siblings and ask.
    $Find += Get-FindLinks @($env:GM_PEER_DIR)
    $PeerLabel = Split-Path -Leaf $env:GM_PEER_DIR
    Install-Peer $env:GM_PEER_DIR $PeerLabel
    # Detect other peers as siblings of the calling peer's parent
    $PeerParent = Split-Path -Parent $env:GM_PEER_DIR
    $OtherPeers = @()
    # GM_NO_NEURON / GM_NO_NEURAG were honoured only in the full-suite branch
    # below, so a caller that set them here got asked anyway — and the caller
    # that matters is a GUI installer with no stdin, where Read-Host hangs.
    # Same env contract in both branches now.
    if ($PeerLabel -ne "neuron" -and $PeerLabel -ne "Neuron" -and -not $env:GM_NO_NEURON) {
        $nd = Find-PeerIn "neuron" $PeerParent
        if ($nd) { $OtherPeers += @{dir=$nd; label="Neuron"} }
    }
    if ($PeerLabel -ne "neurag" -and $PeerLabel -ne "Neurag" -and $WantNeurag) {
        $nd = Find-PeerIn "neurag" $PeerParent
        if ($nd) { $OtherPeers += @{dir=$nd; label="NeuRAG"} }
    }
    # -Yes / GM_YES = "don't ask": include what was found (the recommended
    # answer) instead of blocking on a prompt nobody can see. Opting a peer
    # OUT is what GM_NO_<PEER> is for.
    $GmAsk = $Ask   # one gate for every prompt (defined near the top)
    foreach ($op in $OtherPeers) {
        $opVer = Test-AlreadyInstalled $op.label.ToLower() $op.dir
        if ($opVer) {
            Write-Host "`n  $($op.label) $opVer detected alongside $PeerLabel."
        } else {
            Write-Host "`n  $($op.label) source found alongside $PeerLabel."
        }
        if (-not $GmAsk) {
            Write-Host "  Including $($op.label) (non-interactive; set GM_NO_$($op.label.ToUpper())=1 to skip)."
            Install-Peer $op.dir $op.label
            continue
        }
        Write-Host "  [Y]es — add $($op.label) to the suite"
        Write-Host "  [N]o  — keep $PeerLabel standalone"
        $ans = Read-Answer "  Include $($op.label)? [Y]"
        if ($ans -notmatch '^(n|no)$') {
            Install-Peer $op.dir $op.label
        } else {
            Write-Host "  Skipping $($op.label)."
        }
    }
} else {
    # Full suite mode — tools bundled INSIDE the GM repo zip, or siblings.
    #
    # GM è l'ORCHESTRATORE: se un peer manca se lo scarica, non si limita a dire
    # all'utente di clonarselo. Prima era il contrario, e non aveva senso:
    # neuron/install.ps1 (Get-GrayMatter) tira dentro GM con tre fallback, mentre
    # GM — l'unico che dichiara di installare la full suite — stampava un
    # messaggio e proseguiva a metà. Nessun tag fisso qui: il branch di default è
    # quello che la CI dei peer testa, e una costante di versione da tenere
    # allineata a mano è esattamente la deriva che il guard su GM_VERSION ha
    # appena chiuso. Ogni passo degrada: git → zip → il vecchio messaggio.
    $PeerRepos = @{ "neuron" = "recla93/Neuron"; "neurag" = "recla93/neurag" }

    function Report-MissingPeer([string]$Label, [string]$Dir, [string]$Url) {
        Write-Host ""
        Write-Host "  [i] $Label not found next to Gray Matter - it will NOT be installed."
        Write-Host "      Gray Matter works on its own, with that half of the memory missing."
        Write-Host "      To add it: clone $Url into a '$Dir'"
        Write-Host "      folder next to this one, then run this installer again."
    }

    function Get-PeerFromGitHub([string]$pkg, [string]$label) {
        $repo = $PeerRepos[$pkg]
        $target = Join-Path $Root $pkg
        Write-Host ""
        Write-Host "  $label non è accanto a Gray Matter: lo scarico ($repo)."
        # 1) git — aggiornabile, ed è quello che vuole uno sviluppatore.
        if (Get-Command git -ErrorAction SilentlyContinue) {
            # NIENTE 2>&1: git scrive "Cloning into..." su stderr e PS 5.1 lo
            # trasformerebbe in un NativeCommandError su un clone riuscito.
            & git clone --depth 1 "https://github.com/$repo.git" $target
            $d = Find-PeerIn $pkg $Root
            if ($d) { Write-Host "      [OK] $label in $d"; return $d }
            Remove-Item -Recurse -Force $target -ErrorAction SilentlyContinue
            Write-Host "      git clone non ha prodotto un checkout usabile - provo lo zip."
        }
        # 2) zip del branch di default. `main` e `master` entrambi, invece di
        #    incollare qui il branch di ogni repo: si sposta senza avvisare.
        #    Lo zip estrae in `<repo>-<branch>` e Find-Peer ora lo riconosce dal
        #    pyproject, quindi il rename è un di più, non un requisito.
        $tmp = Join-Path $env:TEMP "gm-peer-$pkg-$PID"
        foreach ($branch in @("main", "master")) {
            Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
            New-Item -ItemType Directory -Force -Path $tmp | Out-Null
            $zip = Join-Path $tmp "$pkg.zip"
            try {
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                Invoke-WebRequest -UseBasicParsing -OutFile $zip `
                    -Uri "https://github.com/$repo/archive/refs/heads/$branch.zip"
            } catch { continue }
            if (-not (Test-Path $zip)) { continue }
            try { Expand-Archive -Path $zip -DestinationPath $tmp -Force } catch { continue }
            $ex = Get-ChildItem -Directory $tmp -ErrorAction SilentlyContinue |
                  Where-Object { Test-Path (Join-Path $_.FullName "pyproject.toml") } |
                  Select-Object -First 1
            if (-not $ex) { continue }
            # Il rename è best-effort: se fallisce (lock, permessi) si lascia la
            # cartella dov'è e la si usa comunque, invece di buttare il download.
            $dest = $target
            try { Move-Item -Path $ex.FullName -Destination $dest -Force -ErrorAction Stop }
            catch { $dest = $ex.FullName }
            Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
            if ((Get-ProjectName $dest) -eq $pkg) { Write-Host "      [OK] $label in $dest"; return $dest }
        }
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
        return $null
    }

    function Resolve-Peer([string]$pkg, [string]$label, [string]$dir) {
        if ($dir) { return $dir }
        $fetched = Get-PeerFromGitHub $pkg $label
        if ($fetched) { return $fetched }
        Write-Host "      download non riuscito (rete/git assenti?)."
        Report-MissingPeer $label $pkg "https://github.com/$($PeerRepos[$pkg])"
        return $null
    }

    if (-not $env:GM_NO_NEURON) {
        $NeuronDir = Resolve-Peer "neuron" "Neuron (semantic memory)" $NeuronDir
        if ($NeuronDir) { $Find += Get-FindLinks @($NeuronDir); Install-Peer $NeuronDir "Neuron" }
    }
    if ($WantNeurag) {
        $NeuragDir = Resolve-Peer "neurag" "NeuRAG (knowledge base)" $NeuragDir
        if ($NeuragDir) { $Find += Get-FindLinks @($NeuragDir); Install-Peer $NeuragDir "NeuRAG" }
    }
}

# Last stop before the dependency phase (pyturso / pywebview / fastembed all
# write into site-packages). The "Include <peer>?" prompt above is another
# window in which the MCP client can respawn a server.
Stop-VenvProcesses $Venv

# Probe presenza modulo SENZA stderr: `import x` stampa il traceback su
# stderr e sotto ErrorActionPreference=Stop PowerShell lo tratta come errore
# FATALE anche con 2>$null (stesso tranello del probe versioni, vedi sopra).
# find_spec non importa e non scrive niente: solo exit code.
function Test-PyModule([string]$module) {
    & $VPy -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('$module') else 1)"
    return ($LASTEXITCODE -eq 0)
}

# Best-effort turso tier: wheel vendored (Neuron\vendor o vendor del peer),
# altrimenti PyPI. Se fallisce NON blocca: si degrada al tier sqlite3.
# Sempre, non solo se manca: il pin cambia (0.6.1 -> 0.8.3) e il codice nuovo
# passa a turso.connect() flag che la versione vecchia rifiuta. "turso c'e'"
# non vuol dire "c'e' quella giusta", e la riparazione --no-deps non lo
# aggiorna. Se la versione e' gia' quella, pip non fa niente.
Write-Host "Enabling the Turso vector tier (best-effort)..."
Invoke-Pip install -q @Find "pyturso==0.8.3"
if ($LASTEXITCODE -ne 0) {
    Write-Host "  pyturso not available here - running on the sqlite3 tier (still fully functional)."
}

# Best-effort GUI nativa: pywebview. Senza, la GUI degrada al browser — che
# funziona ma vive appesa a una console (chiusa quella, GUI morta). Con la
# finestra nativa il control center è autosufficiente.
if (-not (Test-PyModule "webview")) {
    Write-Host "Enabling the native GUI window (best-effort)..."
    Invoke-Pip install "pywebview>=5.0"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  pywebview not available - the control center will open in the browser."
    }
}

# Best-effort semantic tier: fastembed (retrieval preciso, meno token).
if (-not (Test-PyModule "fastembed")) {
    Write-Host "Enabling the semantic embedding tier (best-effort)..."
    Invoke-Pip install "fastembed>=0.5.0,<1.0"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  fastembed not available - lexical ranking only (still functional)."
    }
}

# Gateway model (INSTALLER-UX): register ONLY gray-matter, deploy hooks, manifest.
# Hook assets now live INSIDE the neuron package (src/neuron/clients); the GM
# resolver finds them via importlib after install. For a source checkout we still
# hint the dev path — new in-package location first, legacy repo-root as fallback.
if ($NeuronDir) {
    foreach ($rel in @("src\neuron\clients", "clients")) {
        $cand = Join-Path $NeuronDir $rel
        if (Test-Path (Join-Path $cand "claude-code-hook\neuron_sessionstart_hook.py")) {
            $env:GM_NEURON_CLIENTS = $cand
            break
        }
    }
}
# Embedding model — asked HERE because the full-suite path installs Neuron
# without ever running Neuron's own installer, so these users were never given
# the choice. Same list and same persistence (neuron.config.set_user_env) as
# neuron/install.ps1 — keep the two in sync.
$EmbedModels = @(
    @{ name = "ibm-granite/granite-embedding-97m-multilingual-r2"; dim = 384;  size = "370 MB"; note = "multilingual (EN+IT) - default, best recall; suite ~1.5 GB RAM" },
    @{ name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"; dim = 384;  size = "220 MB"; note = "multilingual (EN+IT) - light; suite ~1.5 GB RAM" }
)
# Granite is the default on every PC (2026-12-10): embedding 200 live facts in
# one process, its working set stayed under MiniLM's (1.81 against 1.94 GB);
# no RAM rule picks MiniLM any more.
# Two choices since 2026-12-18: mpnet left the menu, no better recall for 1.0 GB and
# vectors twice as wide. A memory built with it keeps it (saved_embed_model).
$EmbedDefault = 0
function Select-GmEmbedModel {
    if ($EmbedModel) {
        foreach ($m in $EmbedModels) { if ($m.name -eq $EmbedModel) { return $m } }
        return @{ name = $EmbedModel; dim = 0; size = "?"; note = "custom" }
    }
    if (-not $Ask) { return $EmbedModels[$EmbedDefault] }
    Write-Host "`n  Embedding model (downloaded once, defines the memory's vector space):"
    for ($i = 0; $i -lt $EmbedModels.Count; $i++) {
        $m = $EmbedModels[$i]
        Write-Host ("    [{0}] {1}" -f ($i + 1), $m.note)
        Write-Host ("        {0}  ({1}-dim, {2})" -f $m.name, $m.dim, $m.size)
    }
    Write-Host ""
    Write-Host "  Changing this later requires re-embedding the whole store."
    try { $a = Read-Host "  Choice [$($EmbedDefault + 1)]" } catch { $a = "" }
    if ($a -match '^[1-9][0-9]*$' -and [int]$a -le $EmbedModels.Count) { return $EmbedModels[[int]$a - 1] }
    return $EmbedModels[$EmbedDefault]
}
function Save-GmEmbedModel([string]$Vpy, $Model) {
    # Never fatal: a wrong/absent model choice must not take the install down.
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        # Through the environment, not string-interpolated into the source: an
        # -EmbedModel with an apostrophe in it used to close the Python literal
        # and the choice was silently lost behind the generic "not saved" line.
        $env:GM_EMBED_NAME = $Model.name
        $env:GM_EMBED_DIM  = "$($Model.dim)"
        & $Vpy -c "import os
from neuron.config import set_user_env
print(set_user_env(NS_EMBED_MODEL=os.environ['GM_EMBED_NAME'], NS_EMBED_DIM=os.environ['GM_EMBED_DIM']))"
        if ($LASTEXITCODE -ne 0) { Write-Host "  (embedding model choice not saved - default stays active)"; return }
        Write-Host "`n  Downloading the embedding model ($($Model.size), one-time)."
        Write-Host "  Large models take several minutes - this is NOT frozen."
        $prevBars = $env:HF_HUB_DISABLE_PROGRESS_BARS
        $env:HF_HUB_DISABLE_PROGRESS_BARS = "1"
        # Into the folder the suite's workers read (gray_matter._worker.model_cache):
        # fastembed's own default is %TEMP%, where a worker would not find it and
        # would download again on its first call (2026-11-28). NeuRAG's model too,
        # or its first call downloads it inside the 60 s call timeout.
        & $Vpy -W "ignore" -c "import os
from gray_matter._worker import model_cache
os.environ.setdefault('FASTEMBED_CACHE_PATH', model_cache())
from neuron.server import _get_embedder
_get_embedder()
try:
    from neurag.embedder import get_embedder
    get_embedder()
except ImportError:
    pass
except Exception as e:
    print('NeuRAG model not cached now, its first use downloads it:', type(e).__name__)
print('EMBED_MODEL_READY')"
        $env:HF_HUB_DISABLE_PROGRESS_BARS = $prevBars
        if ($LASTEXITCODE -eq 0) { Write-Host "  [OK] $($Model.name) cached." }
        else { Write-Host "  [!] download failed - Neuron retries on first use (install continues)." }
    } catch {
        Write-Host "  [!] embedding step skipped: $($_.Exception.Message)"
    } finally { $ErrorActionPreference = $prevEap }
}

# Tells `cli install` that this script owns the final word, so its own
# "Done. Restart your AI apps." does not land in the middle of our output.
$env:GM_INSTALLER = "1"

# `try { & native } catch { }` does NOT swallow a subprocess's stderr: the
# best-effort steps below stayed silent about failing while printing a full
# Python traceback into the log, right before the OK banner. Run them quietly and
# say, in one line, what was skipped and why.
function Invoke-BestEffort([string]$label, [scriptblock]$cmd) {
    $prevEap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try {
        # Capture (not stream) so a failure can be reported as ONE line instead
        # of a traceback; on success the output is passed through unchanged,
        # since those lines are the confirmation the user is reading for.
        $out = & $cmd 2>&1
        if ($LASTEXITCODE -eq 0) { $out | ForEach-Object { Write-Host "$_" } }
        else {
            # Interpolare un ErrorRecord da' "System.Management.Automation.
            # RemoteException", cioe' il NOME DEL TIPO al posto del messaggio: e'
            # quello che il log del collega mostrava quattro volte di fila,
            # nascondendo l'errore vero (un venv senza pyvenv.cfg). Si estrae il
            # testo reale e si prende l'ultima riga NON vuota.
            $msg = @($out | ForEach-Object {
                if ($_ -is [System.Management.Automation.ErrorRecord]) {
                    if ($_.Exception -and $_.Exception.Message) { $_.Exception.Message }
                    else { $_.ToString() }
                } else { "$_" }
            } | Where-Object { "$_".Trim() } | Select-Object -Last 1)
            if (-not $msg) { $msg = "exit $LASTEXITCODE, nessun messaggio" }
            Write-Host "  [!] $label skipped: $msg"
        }
    } catch {
        Write-Host "  [!] $label skipped: $($_.Exception.Message)"
    } finally { $ErrorActionPreference = $prevEap }
}

# Trasloco sotto la radice unica, PRIMA di registrare qualsiasi cosa: se i dati
# si spostano dopo, il manifest e il registro puntano gia' ai path vecchi.
# Copia + verifica + rimozione, mai un move cieco (vedi migrate_to_suite_root).
Invoke-BestEffort "migrazione sotto GrayMatterEnvironment" {
    & $VPy -c "from gray_matter.paths import migrate_to_suite_root
for r in migrate_to_suite_root():
    print(('  [OK] ' if r['ok'] else '  [!] ') + r['from'] + ' -> ' + r['to'] + '  ' + r['detail'])"
}

# Cosa c'era gia' e se era allineato. Va DOPO l'install dei pacchetti (serve un
# venv da cui importare) ma PRIMA di registrare i client, cosi' un interprete
# morto o una suite incompleta si leggono qui e non come `spawn ... ENOENT`
# tre giorni dopo. Non aggiusta niente da solo: dice cosa e come.
# GM_TARGET_PYTHON dice al preflight QUALE venv questo install ha adottato
# (l'adozione puo' redirigere $Venv su un layout storico): senza, il report
# prometteva riscritture verso il path canonico mai realmente scritto.
$env:GM_TARGET_PYTHON = $VPy
Invoke-BestEffort "controllo dell'esistente" { & $VPy -m gray_matter.preflight }

Write-Host "Installing the gateway (register + hooks + manifest)..."
# Where to register: explicit -Client wins, else ask when there is a console,
# else "detected" (never touches a client the user does not have).
$ClientSel = if ($Client) { $Client } elseif ($Ask) { "ask" } else { "detected" }
try { & $VPy -m gray_matter.cli install --client $ClientSel }
catch { & $VPy -m gray_matter.cli register --gateway --client $ClientSel }
# A nonzero exit here means NO clients were registered (or half): declaring
# INSTALL COMPLETE after this was the lie that cost a debugging session.
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "  ============================================================"
    Write-Host "  [FAIL] registration step exited $LASTEXITCODE - install NOT complete."
    Write-Host "  ============================================================"
    exit 1
}

# Embedding model for Neuron (full-suite users never see neuron/install.ps1).
# Si chiede SOLO se non c'e' gia' un modello salvato: ad ogni run interattivo
# la domanda tornava, e un [2] battuto al posto di [1] su un reinstall cambia
# lo spazio vettoriale del grafo. -EmbedModel esplicito vince sempre.
function Get-SavedEmbedModel {
    $probe = Join-Path $env:TEMP "gm_embed_$PID.py"
    @"
try:
    from neuron.config import saved_embed_model
    m, where = saved_embed_model()
    print(where + '|' + m if m else '')
except Exception:
    print('')
"@ | Set-Content $probe -Encoding ASCII
    $out = & $VPy -I "$probe"
    Remove-Item -Force $probe -ErrorAction SilentlyContinue
    return "$out".Trim()
}
if ($NeuronDir) {
    # "env|<model>" (already saved) or "store|<model>" (an older install that
    # never saved it: the memory's vectors say which one, and it stays).
    $saved = if ($EmbedModel) { "" } else { Get-SavedEmbedModel }
    if ($saved) {
        $where, $name = $saved -split '\|', 2
        Write-Host "`n  Embedding model: keeping $name (pass -EmbedModel to change it)."
        if ($where -eq "store") {
            $known = $EmbedModels | Where-Object { $_.name -eq $name } | Select-Object -First 1
            Save-GmEmbedModel $VPy $(if ($known) { $known } else { @{ name = $name; dim = 0; size = "?"; note = "kept" } })
        }
    } else {
        $GmChosen = Select-GmEmbedModel
        Save-GmEmbedModel $VPy $GmChosen
    }
}

# Registro path sorgente (SoC): ogni componente registra il PROPRIO sorgente nel
# proprio registro; GM li scopre chiedendo ai peer. Si riscrive a ogni install.
Invoke-BestEffort "source path record (gray-matter)" { & $VPy -m gray_matter.cli record-env --gm $Here }
if ($NeuronDir) { Invoke-BestEffort "source path record (Neuron)" { & $VPy -m neuron record-paths --source $NeuronDir } }
if ($NeuragDir) { Invoke-BestEffort "source path record (NeuRAG)" { & $VPy -m neurag.cli record-paths --source $NeuragDir } }

# --- GME Registry ---
# `cli install` above already registers every tool (installer.plan emits
# register_gme). Repeated here as the safety net for its `catch { cli register }`
# path, which writes no manifest and no registry: one line, same single writer,
# so the two can never drift the way six shell copies did.
Invoke-BestEffort "GME registry" { & $VPy -m gray_matter.gme register $Here }

# Desktop shortcut to the control center — a REAL Windows .lnk (with icon), not a
# raw .cmd. Targets pythonw.exe so there is no console flash; falls back to the
# python.exe icon if the bundled GM.ico can't be found.
$Desk = [Environment]::GetFolderPath("Desktop")
if ($Desk) {
    # pythonw.exe = windowed interpreter (no console); fall back to python.exe.
    $VPyw = Join-Path (Split-Path $VPy) "pythonw.exe"
    if (-not (Test-Path $VPyw)) { $VPyw = $VPy }

    # App dir (persist the icon there, out of the user's way).
    $AppDir = Join-Path $GmBase "graymatter"   # = paths.gm_home(), GM_HOME included
    if (-not (Test-Path $AppDir)) { New-Item -ItemType Directory -Force -Path $AppDir | Out-Null }

    # Use the bundled GM.ico (pre-rendered, no conversion needed).
    $IconPath = $VPyw   # sensible default: the interpreter's own icon
    try {
        $icoSrc = & $VPy -c "import gray_matter,os;p=os.path.join(os.path.dirname(gray_matter.__file__),'assets','gray-matter.ico');print(p) if os.path.isfile(p) else exit(1)"
        if ($icoSrc -and (Test-Path $icoSrc)) {
            $ico = Join-Path $AppDir "gray-matter.ico"
            Copy-Item $icoSrc $ico -Force
            if (Test-Path $ico) { $IconPath = $ico }
        }
    } catch { }   # any failure — keep the python.exe icon, never block install

    $lnkPath = Join-Path $Desk "Gray Matter.lnk"
    try {
        $ws = New-Object -ComObject WScript.Shell
        $sc = $ws.CreateShortcut($lnkPath)
        $sc.TargetPath       = $VPyw
        $sc.Arguments        = "-m gray_matter.cli gui"
        $sc.WorkingDirectory = $AppDir
        $sc.IconLocation     = $IconPath
        $sc.Description       = "Gray Matter control center"
        $sc.Save()
        # Retire a stale .cmd launcher from previous installs.
        $oldCmd = Join-Path $Desk "Gray Matter GUI.cmd"
        if (Test-Path $oldCmd) { Remove-Item $oldCmd -Force -ErrorAction SilentlyContinue }
    } catch {
        # COM unavailable (rare) — fall back to the old .cmd so the user still has a launcher.
        Set-Content -Path (Join-Path $Desk "Gray Matter GUI.cmd") `
            -Value "@`"$VPy`" -m gray_matter.cli gui" -Encoding ASCII
    }
}

# A peer install can leave the shared venv internally inconsistent (pip prints
# "dependency resolver ... conflicts" and still exits 0), and the banner below
# then declares success over a venv whose servers crash on import. Say it here,
# where the user is still reading, instead of at the next MCP startup.
$prevEap3 = $ErrorActionPreference; $ErrorActionPreference = "Continue"
# A refresh at the same version runs pip with --no-deps (Get-RepairArgs), so a
# dependency ADDED without a version bump never arrived: on 2026-11-23 pip check
# said "neurag 1.9.1 requires python-docx, which is not installed" and the
# banner still said INSTALL COMPLETE. Install what is missing, then check.
$missing = @(Invoke-Pip check | ForEach-Object {
    if ("$_" -match 'requires (\S+?),? which is not installed') { $Matches[1] } } | Sort-Object -Unique)
if ($missing) {
    Write-Host "Installing missing dependencies: $($missing -join ', ')"
    Invoke-Pip install @Find @missing | Out-Null
}
$pipCheck = Invoke-Pip check     # no 2>&1: PS 5.1 wraps native stderr in ErrorRecords
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    if (-not ($pipCheck | Where-Object { "$_".Trim() })) {
        # `pip check` fallito SENZA dire niente = non e' un conflitto, e'
        # l'interprete che non parte. Stampare "conflicting dependencies" con
        # l'elenco vuoto mandava a cercare il problema sbagliato.
        Write-Host "  [!] Il venv non e' utilizzabile: $VPy non risponde."
        Write-Host "      Rilancia con -Clear per ricostruirlo da zero."
    } else {
        Write-Host "  [!] The venv has conflicting dependencies - servers may fail to start:"
        $pipCheck | ForEach-Object { Write-Host "      $_" }
        Write-Host "      Fix: update the offending source to a version with matching pins and re-run."
    }
}
$ErrorActionPreference = $prevEap3

# An explicit, affirmative terminator: callers (and the user) could not tell
# "finished successfully" from "still working" or "died quietly".
$GmVer = "?"
try {
    $prevEap2 = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $GmVer = (& $VPy -m gray_matter.cli --version | Select-Object -Last 1)
    $ErrorActionPreference = $prevEap2
} catch { }
if (-not "$GmVer".Trim()) { $GmVer = "?" }
# Se la versione non si legge, l'interprete non parte: NIENTE e' installato, per
# quanto ne sappiamo. Il banner diceva comunque "[OK] INSTALL COMPLETE - Gray
# Matter ?", e un log del campo mostrava esattamente quello sopra quattro
# "failed to locate pyvenv.cfg". Un terminatore affermativo che non sa
# distinguere riuscito da morto e' peggio di nessun terminatore.
Write-Host ""
Write-Host "  ============================================================"
if ($GmVer -eq "?") {
    Write-Host "  [X] INSTALL FALLITA - Gray Matter non e' avviabile"
    Write-Host "  ============================================================"
    Write-Host "      $VPy non risponde (venv incompleto o corrotto)."
    Write-Host "      Rilancia con -Clear per ricostruire il venv da zero:"
    Write-Host "        powershell -ExecutionPolicy Bypass -File install.ps1 -Clear"
    exit 1
}
Write-Host "  [OK] INSTALL COMPLETE - Gray Matter $GmVer"
Write-Host "  ============================================================"
if ($NeuronDir) { Write-Host "  Neuron:  installed" }
if ($NeuragDir) { Write-Host "  NeuRAG:  installed" }
# The install stopped every process of this venv, the daemon included: start
# it again, so the memory hooks answer on the very next message instead of
# after the first client that happens to spawn it. -I: never import from the
# folder the installer runs in (the repo root would mean the SOURCE).
# GM_NO_DAEMON_START=1 skips it (tests, sandboxes).
if ($env:GM_NO_DAEMON_START -ne "1") {
    $prevEap3 = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $VPy -I -m gray_matter.cli start
    $ErrorActionPreference = $prevEap3
}
$apps = @($script:ClientApps | Sort-Object -Unique)
if ($apps.Count -gt 0) {
    Write-Host "Done. Restart these apps, the install closed their Gray Matter connection: $($apps -join ', ')"
} else {
    Write-Host "Done. Restart your AI apps to load the servers."
}
Write-Host "Control center: double-click 'Gray Matter' on your Desktop"
Write-Host "                (or run: $VPy -m gray_matter.cli gui)"
# L'installer NON apre piu' il control center da solo. Lanciarlo qui lo apriva
# nel momento peggiore — subito dopo aver scritto venv, registrazioni e
# shortcut, con il daemon non ancora a regime — ed era anche l'ultima cosa che
# l'utente vedeva fallire di un'installazione in realta' riuscita. In piu'
# girava con $VPy (python.exe, con console) invece che con pythonw.exe: un'altra
# finestra nera. L'icona sul Desktop c'e': la si apre quando si vuole.
