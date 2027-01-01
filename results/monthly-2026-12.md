## FMA soak — December 2026 update

**Environment:** qa.fleetdm.com, fleet 65 · builds: 5.0.0-rc.2611301918 (25457173c7), 5.0.0-rc.2612022138 (219e695427), 5.0.0-rc.2612032103 (5219266507), 5.0.0-rc.2612041516 (3f555e702a), 5.0.0-rc.2612071407 (150066a959), 5.0.0-rc.2612080136 (640c9bed79), 5.1.0-rc.2612151645 (84763bd38a), 5.1.0-rc.2612182147 (40a33ae204), 5.1.0-rc.2612232310 (b3dfc80fba)

**1. Runs** — 18970 cycles: pass 10776, findings 1843, flaky 78, environment 1381, harness 9, skipped 4883

**2. Coverage** — darwin 999/983 (101.6%), quarter 1/1 this week 932/933, twice_daily 10/10 on time, daily 15/15 on time, twice_weekly 25/25 on time; windows 711/707 (100.6%), quarter 1/1 this week 646/657, twice_daily 10/10 on time, daily 15/15 on time, twice_weekly 25/25 on time

**3. Escapes caught or confirmed**

| Issue | State | Title |
|---|---|---|
| #38583 | open | Ingest and persist `bundle_version` for mac os software |
| #39032 | closed | Out of date FMA - Evernote |
| #39136 | merged | Evernote: update darwin to latest and freeze |
| #42082 | open | Windows FMAs: Support multiple architectures |
| #44626 | open | Policy automation-installed applications not returned in package_receipts |
| #45895 | merged | DMG install script use yes and update scripts |
| #47037 | merged | Add several Windows FMAs |
| #49123 | closed | Send browser User-Agent when downloading FMA installers |
| #49682 | closed | Show a clear error when adding Mozilla Firefox and Firefox ESR to the same fleet |
| #50077 | open | Windows software with version in name still matches wrong title for apps needing a custom match pattern |
| #50208 | merged | Moved changes file |
| #50264 | merged | Regenerate macOS FMA install scripts |
| #50811 | merged | Validate all Fleet-maintained apps |
| #50937 | open | Allow multi-file software installers via archive extraction |
| #51025 | closed | tool to decrypt encrypted DB values |
| #51793 | open | Build dependency checking and installation into Windows FMAs |
| #51875 | closed | Per-user Windows Fleet-maintained apps install into SYSTEM's profile, where they are unusable and often unremovable |
| #51940 | merged | Fix per-user install context for 32 Windows Fleet-maintained apps |
| #53050 | open | Allow both x64 and ARM64 Windows FMA variants of the same app in one fleet |
| #53828 | merged | Keep Go-http-client token in FMA installer User-Agent |
| #53892 | merged | Add WezTerm as a macOS FMA |
| #55093 | closed | Firefox installed or updated by Fleet on macOS has root:admin rwxr-xr-x permissions, triggering a looping helper tool prompt |
| #55168 | merged | Fix FMA installer downloads for Avast Secure Browser, DbVisualizer, and Visual Paradigm |
| #55209 | merged | Redesign eM Client Windows FMA for eM Client 11 |
| #55246 | merged | Match both ChatGPT bundle identifiers in macOS FMA queries |
| #55298 | merged | Update macOS Fleet-maintained apps: Defender bump, nightly version bumps, and freezes |
| #55360 | closed | Adding a Fleet-maintained app returns 500 "mismatch in maintained app SHA256 hash" with an unhelpful message |
| #55864 | merged | Update Fleet-maintained apps |
| #55961 | closed | Explore Fleet-maintained apps and build sustained FMA automation |
| #56136 | merged | Update Fleet-maintained apps: nightly version bumps; MEGAsync, Mobirise, and Twobird freezes |
| #56532 | closed | Sourcetree Fleet-maintained app installs with root-only permissions, so users can't open it |
| #56589 | merged | Unfreeze MEGAsync (darwin) |
| #56802 | merged | Add ARM64 Windows Fleet-maintained apps for 23 popular apps |
| #56851 | open | Support both x64 and ARM64 Windows FMA builds in one fleet |
| #56873 | open | Fleet-maintained apps: pinning a hashless app to an older version installs the latest version |
| #56891 | open | Fleet-maintained apps: a failed installer download returns 500 with the raw network error |
| #56948 | open | Windows uninstall reports success when the app wasn't installed by its MSI, and the app stays installed |
| #56971 | closed | Fleet-maintained apps: AWS CLI (Windows) is never detected, so its patch policy always passes |
| #57008 | closed | Fleet-maintained apps: MEGAsync (macOS) patch policy fails on up-to-date hosts |
| #57025 | open | macOS `ChatGPT.app` (bundle id `com.openai.codex`) is listed as "Codex" in software inventory — search for "ChatGPT" misses it; three different "Codex" titles on the Software page |
| #57031 | merged | Updating all macOS Fleet-maintained app scripts |
| #57051 | closed | Druva InSync (GovCloud) colliding with Druva InSync |
| #57076 | merged | Fix Kiro CLI and update Fleet-maintained apps |
| #57113 | closed | Fleet-maintained apps: REAPER (Windows) is never detected, so its patch policy always passes |
| #57114 | closed | Fleet-maintained apps: Arduino IDE (Windows) install always fails with 1603 (per-user MSI under SYSTEM hits the 260-character path limit) |
| #57116 | closed | Fleet-maintained apps: Evernote (macOS) installs a 2024 build (10.105.4) labeled as 11.40.3 |
| #57118 | closed | Fleet-maintained apps: Sublime Text (Windows) registers no version, so its patch policy fails on every host |
| #57119 | closed | Fleet-maintained apps: Sequel Ace (macOS) detection uses the wrong bundle ID, so installs land on a separate title |
| #57120 | closed | Fleet-maintained apps: JASP (macOS) detection uses an outdated bundle ID (org.jasp-stats.JASP → org.jaspstats.jasp) |
| #57132 | closed | Software installers: after a failed upload, uploading the same package again serves a truncated installer (local filesystem store) |
| #57133 | open | Fleet-maintained apps: a failed add returns 500 but leaves the app added, so adding it again returns 409 |
| #57136 | closed | Fleet-maintained apps: Galaxy Modeler (Windows) is never detected, so its patch policy always passes |
| #57137 | closed | Fleet-maintained apps: PostgreSQL 18 (Windows) is never detected (installer registers "PostgreSQL 18 " with a trailing space) |
| #57138 | closed | Fleet-maintained apps: PostgreSQL 18 (Windows) can't be reinstalled after an uninstall, and the uninstall is reported as failed |
| #57139 | open | Fleet-maintained apps: Azul Zulu JRE 25 (Windows) installs land on a separate title (MSI upgrade code skips name match) |
| #57141 | open | Software package API: "patch: true" creates a patch policy with no install automation, so the update never installs |
| #57148 | open | fleetd: a timed-out script's child processes keep running, and on macOS an orphaned installer blocks every later package install |
| #57149 | closed | Fleet-maintained apps: 010 Editor (Windows) install fails with exit code 5 while the app is open |
| #57151 | closed | Fleet-maintained apps: OpenCloud Desktop (macOS) detection uses the wrong bundle ID, so installs land on a separate title |
| #57152 | closed | Fleet-maintained apps: ocenaudio and Zettlr (Windows) install into the SYSTEM profile and can't be uninstalled |
| #57153 | closed | Fleet-maintained apps: cmux (macOS) patch policy fails right after installing the current version (0.65.2.2 vs 0.65.2) |
| #57157 | closed | Fleet-maintained apps: Snagit (Windows) is never detected, so its patch policy always passes |
| #57186 | merged | Check Sublime Text (Windows) version from sublime_text.exe |
| #57190 | merged | Regenerate macOS zip FMA outputs for ditto extraction (2/4) |
| #57217 | merged | Remove 10 macOS FMAs that Gatekeeper rejects |
| #57224 | closed | Fleet-maintained apps: Evernote (Windows) is never detected, so its patch policy always passes |
| #57225 | closed | Fleet-maintained apps: AnyBurn (Windows) patch policy fails right after installing the current version (6.9.0.0 vs 6.9) |
| #57321 | closed | Fleet-maintained apps: Webex (Windows) is never detected, so its patch policy always passes |
| #57333 | closed | Fleet-maintained apps: dupeGuru (Windows) is never detected, so its patch policy always passes |
| #57334 | closed | Fleet-maintained apps: Plantronics Hub (Windows) is never detected, so its patch policy always passes |
| #57335 | closed | Fleet-maintained apps: Ollama (Windows) install always fails with exit code 1 |
| #57336 | open | Fleet-maintained apps: Steam (macOS) can't be added: 422 Validation Failed |
| #57337 | closed | Fleet-maintained apps: Wondershare Filmora (macOS) is never detected (bundle ID com.wondershare.filmoramac vs filmoramacos) |
| #57338 | closed | Fleet-maintained apps: WeChat (macOS) patch policy fails right after installing the current version (4.2.0.16 vs 4.2.0) |
| #57341 | closed | Fleet-maintained apps: BitBox (macOS) is never detected (bundle ID ch.shiftcrypto.BitBoxApp vs ch.shiftcrypto.wallet) |
| #57347 | merged | Stop running apps before Inno Setup installs in Windows FMAs |
| #57370 | merged | Fix macOS FMA patch policies that fail on up-to-date hosts |
| #57390 | closed | Fleet-maintained apps: Google Drive (Windows) can't be installed again after Fleet uninstalls it (exit 1610) |
| #57391 | closed | Fleet-maintained apps: MonitorControl (macOS) never detected after install (bundle ID mismatch) |
| #57497 | open | Keep apps.json name and unique_identifier in sync with FMA inputs |
| #57498 | closed | Fleet-maintained apps: draw.io (Windows) exists/patched queries never match the installed app, so its patch policy always passes |
| #57499 | closed | Fleet-maintained apps: Kiro (Windows) install fails with exit code 1 while the app is open |
| #57500 | closed | Fleet-maintained apps: NoSQL Workbench (Windows) is never detected, so its patch policy always passes |
| #57501 | closed | Fleet-maintained apps: Paint.NET (Windows) install always fails and nothing is installed |
| #57502 | closed | Fleet-maintained apps: ShareFile (Windows) is never detected, so its patch policy always passes |
| #57503 | closed | Fleet-maintained apps: Tower (Windows) installs into the SYSTEM profile instead of a machine-wide location |
| #57504 | closed | Fleet-maintained apps: Wacom Tablet (Windows) is never detected, so its patch policy always passes |
| #57506 | closed | Fleet-maintained apps: XQuartz (macOS) is never detected (bundle ID org.macosforge.xquartz.X11 vs org.xquartz.X11) |
| #57547 | closed | Fleet-maintained apps: Descript (Windows) can't be uninstalled — every uninstall fails "The system cannot find the file specified" |
| #57548 | closed | Fleet-maintained apps: Jabra Direct (Windows) is never detected, so its patch policy always passes |
| #57549 | closed | Fleet-maintained apps: Microsoft Teams (Windows) uninstall removes Teams but reports failure (exit 1603) |
| #57550 | closed | Fleet-maintained apps: OBS Studio (Windows) install fails with exit code 2 while the app is open |
| #57551 | closed | Fleet-maintained apps: Scrivener (Windows) installs into the SYSTEM profile instead of a machine-wide location |
| #57552 | open | Software: uninstall scripts are killed after 5 minutes instead of the documented 1 hour |
| #57553 | closed | Fleet-maintained apps: Geany (Windows) is never detected after install, so its patch policy always passes |
| #57554 | closed | Fleet-maintained apps: GoLand (Windows) install doesn't finish while GoLand is open, and the host's queue stays blocked behind it |
| #57555 | closed | Fleet-maintained apps: SQL Server Management Studio (Windows) is never seen as running, so "patch when closed" can't hold the install back |
| #57556 | closed | Fleet-maintained apps: Twine (Windows) installs into the SYSTEM profile and can't be uninstalled |
| #57557 | closed | Fleet-maintained apps: Visual Studio Professional 2022 (Windows) reinstall over an existing install fails with exit code 1 |
| #57558 | closed | Fleet-maintained apps: Twingate (Windows) is never detected, so its patch policy always passes |
| #57601 | closed | Fleet-maintained apps: OpenVPN Connect (Windows) is never detected, so its patch policy always passes |
| #57659 | closed | Fleet-maintained apps: GoAnywhere OpenPGP Studio (Windows) install fails with exit code 1 while the app is open |
| #57660 | closed | Fleet-maintained apps: Standard Notes (Windows) installs into the SYSTEM profile and can't be uninstalled |
| #57673 | closed | Fleet-maintained apps: DevToys (Windows) is never detected, so its patch policy always passes |
| #57674 | closed | Fleet-maintained apps: gPodder (Windows) is never detected, so its patch policy always passes |
| #57681 | open | FMA: Adobe Acrobat Reader (Windows) shows up in inventory under a separate "DC" title, not the Fleet-maintained title |
| #57700 | closed | Fleet-maintained apps: Nagstamon (Windows) is never detected, so its patch policy always passes |
| #57701 | closed | Fleet-maintained apps: Sonos (Windows) install always fails with exit code 1619 |
| #57748 | closed | Fleet-maintained apps: Snagit (macOS) can't be reinstalled or uninstalled after it's been opened ("did not quit" though it isn't running) |
| #57805 | closed | Fleet-maintained apps: Autopsy (Windows) is never detected after install, so its patch policy always passes |
| #57806 | closed | Fleet-maintained apps: Burp Suite Community Edition (macOS) is never detected after install |
| #57807 | closed | Fleet-maintained apps: Mozilla VPN (macOS) can't be updated or uninstalled after Fleet installs it ("did not quit") |
| #57808 | closed | Fleet-maintained apps: Mozilla VPN (macOS) install hangs until Fleet kills it on some Macs, blocking the host's queue for an hour |
| #57809 | closed | Fleet-maintained apps: RStudio (Windows) install fails with exit code 2 while the app is open |
| #57810 | closed | Fleet-maintained apps: XnView MP (Windows) is never detected after install, so its patch policy always passes |
| #57817 | closed | Fleet-maintained apps: Processing (macOS) is never detected after install (bundle ID org.processing.four vs org.processing.app) |
| #57818 | closed | Fleet-maintained apps: Elgato Wave Link (macOS) is never detected after install (bundle ID com.elgato.WaveLink vs com.elgato.WaveLink3) |
| #57819 | closed | Fleet-maintained apps: OnionShare (macOS) is never detected after install (bundle ID org.onionshare.onionshare vs OnionShare) |
| #57827 | open | Fleet-maintained apps: Crestron AirMedia (Windows) can't be added — vendor returns 403 to Fleet's download User-Agent (regression of #49123) |
| #57855 | open | Fix Crestron AirMedia FMA download 403: retry without the Go User-Agent token |
| #57883 | merged | Fleet-maintained apps: fix Visual Studio Professional 2022 (Windows) reinstall failing with exit code 1 |
| #57888 | merged | Fix GoLand (Windows) reinstall hanging on the installer's non-empty-directory prompt |
| #57894 | merged | Full pass of macOS Fleet-maintained apps |
| #57915 | closed | Fleet-maintained apps: Novabench (macOS) installs root-only, so users can't open it |
| #57916 | open | Software: adding a macOS app attaches it to another app's title when only the name matches (Recents → Apple's Finder Recents) |
| #57917 | closed | Fleet-maintained apps: Requestly (Windows) installs into the SYSTEM profile and can't be uninstalled |
| #57918 | closed | Fleet-maintained apps: Stretchly (Windows) installs into the SYSTEM profile and can't be uninstalled |
| #57919 | closed | Fleet-maintained apps: Syncovery (macOS) patch policy fails right after installing the current version |
| #57920 | closed | Fleet-maintained apps: Tailscale (macOS) can't be updated or uninstalled after Fleet installs it ("did not quit") |
| #57921 | closed | Fleet-maintained apps: Thorium Reader (Windows) installs into the SYSTEM profile and can't be uninstalled |
| #57922 | closed | Fleet-maintained apps: Zed (Windows) installs into the SYSTEM profile instead of a machine-wide location |
| #57923 | closed | Fleet-maintained apps: coconutBattery (macOS) never shows an installed version (catalog bundle ID is its login-item helper) |
| #57924 | closed | Fleet-maintained apps: WezTerm (macOS) can't be updated while it's open ("did not quit") |
| #57957 | closed | Fleet-maintained apps: Affinity (macOS) install over the open app quits it and doesn't relaunch it |
| #58021 | closed | Fleet-maintained apps: Burp Suite Professional (Windows) install fails with exit code 1 while the app is open |
| #58022 | closed | Fleet-maintained apps: Krita (Windows) exists query never matches, so its patch policy always passes |
| #58023 | closed | Fleet-maintained apps: Smartsheet (Windows) installs into the SYSTEM profile and can't be uninstalled |
| #58024 | closed | Fleet-maintained apps: Wrike (Windows) installs into the SYSTEM profile instead of a machine-wide location |
| #58026 | merged | Update Fleet-maintained apps |
| #58043 | closed | Fleet-maintained apps: Burp Suite Community Edition (Windows) install fails with exit code 1 while the app is open |
| #58044 | closed | Fleet-maintained apps: Ferdium (macOS) is never detected after install, so its patch policy always passes |
| #58045 | closed | Fleet-maintained apps: Vernier Spectral Analysis (Windows) is never detected, so its patch policy always passes |
| #58051 | closed | Fleet-maintained apps: NordVPN (Windows) is never detected, so its patch policy always passes |
| #58052 | closed | Fleet-maintained apps: SigmaOS and Malwarebytes for Mac (macOS) show "Update available" forever after installing the current version |
| #58067 | merged | Update Fleet-maintained apps |
| #58069 | closed | Fleet-maintained apps: grepWin (Windows) is never detected, so its patch policy always passes |
| #58070 | closed | Fleet-maintained apps: Rtools (Windows) install fails because its script stops the installer after 480 seconds |
| #58075 | closed | Fleet-maintained apps: Cursor (Windows) install fails with exit code 5 while the app is open |
| #58080 | closed | Fleet-maintained apps: Prism (macOS) can't be updated or uninstalled while it's open ("did not quit") |
| #58081 | closed | Fleet-maintained apps: ShareFile (macOS) never shows an installed version and its patch policy always fails (catalog bundle ID is a nested XPC service) |
| #58082 | closed | Fleet-maintained apps: Logi Options+ (macOS) install doesn't quit the app when it's open |
| #58084 | open | Fleet-maintained apps: Notion (Windows) shows as installed with Notion Calendar's version on hosts that only have Notion Calendar |
| #58089 | closed | Fleet-maintained apps: i1Profiler (macOS) can't be updated or uninstalled while it's open ("did not quit") |
| #58132 | closed | Fleet-maintained apps: MEGAsync (Windows) install always fails with exit code 2 |
| #58133 | closed | Fleet-maintained apps: PureVPN (macOS) can't be updated or uninstalled after Fleet installs it ("did not quit") |
| #58134 | closed | Fleet-maintained apps: Spotify (Windows) installs into the SYSTEM profile instead of the signed-in user's |
| #58135 | closed | Fleet-maintained apps: Vivaldi (Windows) install never finishes while Vivaldi is open, and later installs and uninstalls fail (exit 60) |
| #58160 | closed | Fleet-maintained apps: Pale Moon (Windows) install never finishes on Windows on ARM |
| #58173 | closed | Fleet-maintained apps: JetBrains IDEs (Windows) other than GoLand still hang on reinstall (non-empty install directory) |
| #58197 | closed | Fleet-maintained apps: Antigravity IDE (Windows) installs into the SYSTEM profile instead of the signed-in user's |
| #58198 | closed | Fleet-maintained apps: KNIME Analytics Platform (Windows) is never detected, so its patch policy always passes |
| #58227 | closed | Fleet-maintained apps: Klokki (macOS) never shows an installed version and its patch policy always fails (catalog bundle ID is its login-item helper) |
| #58228 | closed | Fleet-maintained apps: Notesnook (Windows) can't be uninstalled — every uninstall fails "The system cannot find the file specified" |
| #58319 | closed | Fleet-maintained apps: Tableau Prep (Windows) install fails with exit code 65535 while the app is open |
| #58320 | closed | Fleet-maintained apps: Fellow (Windows on ARM) can't be uninstalled, and later installs stay pending |
| #58365 | merged | Fix FMA ingestion for eM Client, Grok Bot, and PowerShell (Windows) |
| #58497 | closed | Fleet-maintained apps: REDCINE-X PRO (macOS) shows version 1.0 and its patch policy always fails (catalog bundle ID is the bundled RED Tether app) |
| #58530 | closed | Fleet-maintained apps: SuperCollider (Windows) is never detected after install, so its patch policy always passes |
| #58624 | closed | Fleet-maintained apps: Visual Studio Community 2022 (Windows) reinstall over an existing install fails with exit code 1 |
| #58659 | open | Fleet-maintained apps: Microsoft Teams (Windows) shows as installed on hosts that only have the Teams Meeting Add-in for Office |
| #58756 | closed | Fleet-maintained apps: Garmin BaseCamp (Windows) is never detected by its exists/patched queries, so its patch policy always passes |
| #58757 | closed | Fleet-maintained apps: Comet (Windows) is never detected after install, so its patch policy always passes |
| #58758 | closed | Fleet-maintained apps: Adobe Creative Cloud (Windows) uninstall soon after install reports success but leaves the app installed |
| #58849 | merged | Remove software package object from software title responses |
| #58861 | open | Fleet-maintained apps: Webex Recorder and Player (Windows) installs land on a second title with the same name |
| #58888 | open | Software: reinstalling right after an uninstall can leave the install with no status (macOS) |
| #58942 | closed | Fleet-maintained apps: Notion Calendar (Windows) install times out after 15 minutes while the app is open |
| #58946 | closed | Windows FMAs Burp Suite Community/Professional stuck at 2026.3.3 (winget packages replaced by PortSwigger.BurpSuite) |
| #58979 | open | Remove the PyCharm Community Edition FMA (discontinued by JetBrains) |
| #59005 | merged | Bump Microsoft Defender FMA to 101.26092.0012 |
| #59021 | closed | Fleet-maintained apps: DB Browser for SQLite (Windows) is never detected, so its patch policy always passes |
| #59031 | merged | macOS FMAs: force-quit an app that won't quit instead of failing the install |
| #59093 | closed | Fleet-maintained apps: Druva inSync (macOS) never shows an installed version (catalog bundle ID is the nested client app) |
| #59094 | closed | Fleet-maintained apps: Whispering (macOS) isn't relaunched after an install over the open app, though the log says it was |
| #59095 | open | Software: adding a macOS installer reuses a same-name title with a different bundle ID, so installs land on a second title |
| #59096 | closed | Windows Program Files scan lists executables of installed programs, Windows components and uninstallers as software |
| #59098 | merged | Skip executables of listed programs, Windows components and uninstallers in the Program Files scan |
| #59149 | closed | Fleet-maintained apps: Rider (macOS) install over the open app quits it and doesn't relaunch it |
| #59164 | merged | Update Fleet-maintained apps |
| #59193 | closed | Fleet-maintained apps (macOS): relaunch_application should open by path, retry, and log open's error |
| #59194 | merged | macOS FMAs: relaunch by path, retry, and log open's error, in every script |
| #59238 | open | Fleet-maintained apps: pinning a version turns Self-service off (and unpinning turns it back on) |
| #59242 | open | Fleet-maintained app install script doesn't quit a running app on macOS: "application id … is running" returns false when run by fleetd as root |
| #59255 | merged | Remove the old policy endpoints, policy_ids, and old policy fields |
| #59267 | merged | Unfreeze Dialpad for Windows (2610.1.0) |
| #59270 | closed | Unfreeze probe: validate 52 frozen FMAs (do not merge) |
| #59297 | merged | Unfreeze 16 Fleet-maintained apps that pass validation |
| #59362 | open | Fleet-maintained apps: jamovi (macOS) can't be added — its catalog URL is gone (404) |
| #59366 | closed | Fleet-maintained apps: WinRAR (Windows) install over the open app hangs until Fleet kills it, blocking the host's queue for an hour |
| #59420 | merged | Update Fleet-maintained apps |
| #59454 | merged | Exit nonzero when UpgradeCode uninstall scripts can't list installed products |
| #59532 | closed | Fleet-maintained apps: Windscribe (Windows) install fails with exit code 1603 while the app is open, and the app is left unregistered |
| #59564 | closed | Fleet-maintained apps: FreeCAD (Windows) install fails with exit code 2 while the app is open |
| #59565 | closed | Fleet-maintained apps: Wrike (Windows) install fails with a fatal MSI error while the app is open |
| #59566 | closed | Fleet-maintained apps: SQL Server Management Studio 22 (Windows) install fails while the app is open, and the old copy keeps running |
| #59567 | closed | Fleet-maintained apps: NoSQL Workbench (Windows) install never finishes while the app is open, and blocks the host's queue |
| #59568 | closed | Fleet-maintained apps: Galaxy Modeler (Windows) install never finishes while the app is open, and blocks the host's queue |
| #59569 | closed | Fleet-maintained apps: Evernote (Windows) install always fails with exit code 2 |
| #59570 | closed | Fleet-maintained apps: DevToys (Windows) installs into the SYSTEM profile instead of the signed-in user's |
| #59571 | closed | Fleet-maintained apps: Webex (Windows) installs into the SYSTEM profile instead of a location users can open |
| #59572 | closed | Fleet-maintained apps: GoldenDict-ng (Windows) is never detected by its exists/patched queries, so its patch policy always passes |
| #59573 | closed | Fleet-maintained apps: Kiro CLI (macOS) is never detected after install, so its patch policy always passes |
| #59574 | closed | Fleet-maintained apps: Transmission (macOS) never shows an installed version after install |
| #59575 | open | Fleet-maintained apps: Commander One (macOS) never shows an installed version after install |
| #59576 | closed | Fleet-maintained apps: Maestral (macOS) install over the open app reports success while an old process keeps running |
| #59577 | closed | Fleet-maintained apps: QGIS (macOS) install over the open app closes it and doesn't reopen it |
| #59578 | closed | Fleet-maintained apps: Docker Desktop (Windows) install always fails because the installer refuses a per-user install from SYSTEM |
| #59579 | closed | Fleet-maintained apps: DisplayLink Manager (macOS) install fails on a host that already has the same version |
| #59598 | merged | Full macOS Fleet-maintained app catalog validation |
| #59625 | merged | Update Fleet-maintained apps |
| #59708 | merged | Install DevToys, Webex and Docker Desktop where users can run them |
| #59709 | merged | Fix four Fleet-maintained app identifiers that don't match the installer |
| #59740 | closed | Fleet-maintained apps: Elmedia Player (macOS) never shows an installed version after install |
| #59834 | closed | Fleet-maintained apps: Infix PDF Editor (Windows) install hangs after the app is already installed, and stays pending |
| #59835 | closed | Fleet-maintained apps: ProtoPie (Windows) installs into the SYSTEM profile instead of the signed-in user's |
| #59843 | merged | Fix Evernote (Windows) installs that always fail with exit code 2 |
| #59844 | merged | Validating updated Fleet-maintained apps |
| #59906 | closed | Unfreeze RightFont (darwin) |
| #59961 | closed | Fleet-maintained apps: Evernote (Windows) install never finishes while the app is open, and the old copy keeps running |
| #60012 | closed | Fleet-maintained apps: Logi Options+ (macOS) installs 2.9.1013853 while the catalog lists 3.0.1024647, so its patch policy can't pass |
| #60013 | closed | Fleet-maintained apps: Visual Paradigm (macOS) can't be added because the catalog's pinned installer URL returns 404 |
| #60044 | merged | Fix Wrike (Windows) FMA ingestion after winget added a user-scope manifest |
| #60052 | closed | Fleet-maintained apps: Windsurf (Windows) can't be added because the catalog's pinned installer URL returns 404 |
| #60053 | closed | Fleet-maintained apps: XnConvert (Windows) patch policy never detects the app, so it always passes |
| #60113 | closed | Fleet-maintained apps: Microsoft Word (macOS) uninstall leaves the Office licensing LaunchDaemon behind |
| #60114 | closed | Fleet-maintained apps: Adobe Creative Cloud (macOS) uninstall leaves its installer LaunchDaemon and helper behind |
| #60127 | merged | Pin Logi Options+ (macOS) to the build its installer serves every host |
| #60129 | merged | Point Visual Paradigm (macOS) at the vendor's rolling 18.1 download |
| #60193 | closed | Unfreeze darktable (darwin) |
| #60194 | closed | Unfreeze ElectronMail (darwin) |
| #60195 | closed | Unfreeze Icon Composer (darwin) |
| #60197 | closed | Unfreeze VIA (darwin) |
| #60234 | merged | Update Fleet-maintained apps |
| #60279 | closed | Fleet-maintained apps: Infix PDF Editor (Windows) install fails with exit code 5 while the app is open |
| #60280 | closed | Fleet-maintained apps: Infix PDF Editor (Windows) uninstall leaves its printer service and startup entry running |
| #60282 | open | Fleet-maintained apps: Docker Desktop (Windows) reinstall hangs and leaves its installer running |
| #60283 | merged | Update Fleet-maintained apps and handle Cursor's rename to Grok Build |
| #60324 | merged | Update Evernote (macOS) Fleet-maintained app to 11.45.7 |
| #60347 | closed | Fleet-maintained apps: Garmin Express (macOS) uninstall leaves Garmin Express.app in /Applications |
| #60348 | closed | Fleet-maintained apps: Antigravity IDE (Windows) uninstall leaves its install directory behind and is reported as failed |
| #60383 | merged | Validating dmg based Fleet-maintained apps |
| #60564 | merged | Unfreeze Keeper Password Manager (darwin) |
| #60566 | merged | Unfreeze Topaz Photo AI (darwin) |
| #60587 | merged | Re-pin Downie (macOS) to 4.13.6 (frozen) |
| #60647 | merged | Update multiple Fleet-maintained apps |
| #60687 | closed | Fleet-maintained apps: Harmony SASE (macOS) uninstall can't remove its immutable LaunchDaemon plists and still reports success |
| #60688 | closed | Fleet-maintained apps: Omnissa Horizon Client (Windows) uninstall leaves Horizon Client listed as installed, plus its Zoom VDI and HTML5 components |
| #60689 | closed | Fleet-maintained apps: Adobe Creative Cloud (macOS) install runs until Fleet kills it after 1 hour |
| #60701 | closed | Fleet-maintained apps: SecureSafe (macOS) 2.25.4 install fails running the package's scripts and leaves the app behind |
| #60777 | closed | Fleet-maintained apps: Surge (macOS) uninstall leaves Surge Dashboard.app in /Applications |
| #60778 | closed | Fleet-maintained apps: Cato Client (Windows) uninstall leaves the CatoNetworksVPN driver installed |
| #60779 | closed | Fleet-maintained apps: Dropbox (Windows) uninstall leaves the DbxSvc service installed and running |
| #60816 | closed | Fleet-maintained apps: FreeCAD (Windows) install still fails with exit code 2 while the app is open |
| #60817 | closed | Fleet-maintained apps: XCreds (macOS) uninstall leaves the xcreds-overlay LaunchAgent behind |
| #60848 | closed | Unfreeze Logi Options+ (darwin) |
| #60889 | merged | SecureSafe (macOS): revert to 2.25.0 and freeze |
| #60901 | merged | Cato Client (Windows): remove the CatoNetworksVPN driver on uninstall |
| #60933 | closed | Fleet-maintained apps: Keeper Password Manager (macOS) installs 18.6.6 while the catalog lists 18.7.0, so its patch policy can't pass |
| #60946 | merged | Bump Microsoft Defender FMA to 101.26102.0009 |
| #60950 | closed | Fleet-maintained apps: Logi Options+ (Windows) can't be added since 2026-12-03 (SHA-256 mismatch; frozen at 2.8.981479) |
| #60956 | closed | Unfreeze Downie (darwin) |
| #60958 | closed | Unfreeze Twobird (darwin) |
| #60959 | closed | Unfreeze Usage (darwin) |
| #60974 | closed | Fleet-maintained apps: PowerShell (ARM64) is on 7.6.9 while 7.6.10 and the x64 app are on 7.6.10 |
| #60975 | closed | Fleet-maintained apps: Tableau Prep (macOS) is frozen at 2026.3.1 but its catalog entry installs 2026.3.2 |
| #61051 | merged | Fix five Fleet-maintained app bugs: Docker Desktop Dock, Tableau Prep, PowerShell ARM64, Logi Options+, Keeper |
| #61161 | merged | Update Fleet-maintained apps |
| #61165 | closed | Fleet-maintained apps: Directory Opus (Windows) can't be installed again after Fleet uninstalls it (install exit code 8) |
| #61166 | closed | Fleet-maintained apps: NETworkManager (Windows) shows "Update available" forever after installing the current version |
| #61197 | merged | Fleet-maintained apps: match NETworkManager (Windows) version to what its installer registers |
| #61261 | merged | Full macOS Fleet-maintained apps validation |
| #61300 | closed | Fleet-maintained apps: Headlamp (Windows) uninstall doesn't stop the running app, which keeps running and leaves its folder behind |
| #61301 | closed | Fleet-maintained apps: NordVPN (Windows) uninstall leaves the WireGuard driver service behind |
| #61350 | merged | Unfreeze NVIDIA GeForce NOW (darwin) |
| #61430 | merged | Update Fleet-maintained apps |
| #61466 | closed | Fleet-maintained apps: SQL Server Management Studio 22 (Windows) reinstall over an existing copy fails with exit 1, even with the app closed |
| #61477 | closed | Fleet-maintained apps: PreForm (Windows) uninstall leaves the Formlabs updater's services and scheduled tasks behind |
| #61483 | closed | Fleet-maintained apps: dotTrace (Windows) uninstall leaves the JetBrains ETW Host Service installed and running |
| #61485 | closed | Fleet-maintained apps: Another Redis Desktop Manager (Windows) install over the open app hangs until Fleet stops it, blocking the host's queue for an hour |
| #61486 | closed | Fleet-maintained apps: Elgato Camera Hub (Windows) uninstall leaves the ElgatoVirtualCamera driver installed |
| #61487 | closed | Fleet-maintained apps: MEGAsync (Windows) can't be added (SHA-256 mismatch; catalog pinned at 6.7.1) |
| #61488 | closed | Fleet-maintained apps: Pritunl (macOS) uninstall leaves its privileged helper behind |
| #61499 | closed | Fleet-maintained apps: Microsoft Excel (macOS) uninstall leaves the Office licensing helper binary behind |
| #61541 | merged | Office FMAs (macOS): remove the shared licensing helper only with the last Office app |
| #61543 | closed | Fleet-maintained apps: Mozilla VPN (Windows) uninstall leaves the split-tunnel kernel driver registered and running |
| #61544 | closed | Fleet-maintained apps: EndNote (Windows) uninstall leaves "ResearchSoft Direct Export Helper" installed |
| #61545 | closed | Fleet-maintained apps: Amazon WorkSpaces (macOS) uninstall leaves an empty WorkSpaces.app in /Applications |
| #61546 | closed | Fleet-maintained apps: Cryptomator (Windows) install fails with exit code 1603 while the app is open |
| #61550 | merged | MEGAsync (Windows): pin 7.0.0.3 and freeze until winget catches up |
| #61578 | closed | Fleet-maintained apps: Citrix Workspace (macOS) uninstall leaves the CitrixEpaAgent LaunchAgent behind |
| #61579 | closed | Fleet-maintained apps: TreeSize Free (Windows) shows "Update available" forever after installing the current version |
| #61580 | closed | Fleet-maintained apps: LibreOffice (Windows) uninstall leaves the LibreOfficeMaintenance service registered |
| #61625 | merged | Update Fleet-maintained apps |
| #61636 | merged | Another Redis Desktop Manager (Windows) FMA: close the app before installing |
| #61666 | merged | Update Fleet-maintained apps |
| #61689 | closed | Fleet-maintained apps: Tenacity (Windows) install fails with exit code 5 while the app is open, and the app can't be uninstalled afterward |
| #61690 | closed | Fleet-maintained apps: Lightshot (Windows) uninstall leaves its "update-sys" scheduled task registered |
| #61766 | closed | Fleet-maintained apps: Zoom VDI Universal Plugin (ARM64) (Windows) uninstall leaves the Zoom VDI Plugin Management companion installed |
| #61821 | merged | Update Fleet-maintained apps |
| #61832 | closed | Fleet-maintained apps: CrashPlan (Windows) uninstall leaves its CrashPlanTray startup entry registered |
| #61833 | closed | Fleet-maintained apps: Global VPN Client (Windows) uninstall leaves its SWVNIC virtual adapter driver service registered |
| #61880 | closed | Fleet-maintained apps: Lenovo System Update (Windows) uninstall leaves its processes running, so every later install fails with exit code 5 |
| #62017 | closed | Fleet-maintained apps: ocenaudio (Windows) can't be added (SHA-256 mismatch; catalog pinned at 3.22.3) |
| #62076 | merged | ocenaudio (Windows): pin 3.22.4 and freeze until winget catches up |
| #62290 | merged | Update Fleet-maintained apps |
| #62347 | open | Microsoft Store apps: install fails with bare 0x803FB01A when the Microsoft Store app is removed |
| #62383 | closed | Update Fleet-maintained apps |
| #62397 | closed | Fleet-maintained apps: CrystalDiskMark (Windows) install fails with exit code 5 while the app is open |
| #62398 | closed | Fleet-maintained apps: Cursor (Windows) installs never land on the app's software title |
| #62399 | closed | Fleet-maintained apps: Logi Options+ (Windows) can't be added again (SHA-256 mismatch at 3.0.1033036, the version #60950 was fixed to) |
| #62422 | merged | Validating and updating multiple Fleet-maintained apps |
| #62433 | merged | Update Fleet-maintained apps |
| #62714 | closed | Windows FMA Snagit stuck at 26.4.0 (winget package TechSmith.Snagit.2026 replaced by TechSmith.Snagit.2027) |
| #62728 | closed | Windows FMA WeChat stuck at 3.9.12.57 (winget package Tencent.WeChat replaced by Tencent.WeChat.Universal) |
| #62729 | open | Windows FMAs behind the vendor's release because their winget packages stopped updating (MindManager, Franz, ProtoPie, Notion Calendar, Binance, Scribus) |
| #62730 | closed | Windows FMA KNIME stuck at 5.8.3 (winget package Knime.AnalyticsPlatform.LTS stopped updating; KNIME ships 5.8.5) |
| #62804 | closed | Fleet-maintained apps: Langflow (Windows) can't be added (SHA-256 mismatch; catalog pinned at 1.14.0) |
| #62805 | closed | Fleet-maintained apps: AdGuard (macOS) uninstall leaves its privileged helper behind |
| #62806 | closed | Fleet-maintained apps: MEGAsync (Windows) can't be added (SHA-256 mismatch; catalog frozen at 7.0.0.3) |
| #62807 | closed | Fleet-maintained apps: CustomShortcuts (macOS) can't be added (SHA-256 mismatch; catalog pinned at 2.0.1) |
| #62870 | closed | Fleet-maintained apps: ocenaudio (Windows) can't be added again (SHA-256 mismatch; catalog frozen at 3.22.4) |
| #62871 | closed | Fleet-maintained apps: Logi Options+ (Windows) reinstall leaves Logi Plugin Service behind after uninstall |
| #62899 | closed | Fleet-maintained apps: RVTools (Windows) can't be added (installer URL 404s; catalog pinned at 4.7.1) |
| #62961 | closed | Fleet-maintained apps: Box Tools (macOS) uninstall leaves its own LaunchAgents behind |
| #62977 | open | Fleet-maintained apps: Google Drive (Windows) reinstall over the same version fails with exit 1638 |
| #62992 | merged | Update Fleet-maintained apps |
| #63071 | merged | Update Fleet-maintained apps |

**4. Build changes**

### 5.0.0-rc.2612032103 (5219266507) → 5.0.0-rc.2612022138 (219e695427)
47 app runs seen on both builds; 6 changed.

| App | Old build | New build | |
|---|---|---|---|
| brave-browser/windows@861 (lifecycle) | findings | flaky | changed |
| burp-suite/darwin@860 (lifecycle) | pass | environment | 🔴 regressed |
| microsoft-365-copilot/windows@859 (lifecycle) | pass | flaky | 🔴 regressed |
| microsoft-teams/darwin@865 (lifecycle) | pass | skipped | 🔴 regressed |
| tailscale/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| vlc/windows@859 (lifecycle) | findings | pass | ✅ fixed |
### 5.0.0-rc.2612022138 (219e695427) → 5.0.0-rc.2612041516 (3f555e702a)
94 app runs seen on both builds; 10 changed.

| App | Old build | New build | |
|---|---|---|---|
| brave-browser/windows@861 (lifecycle) | flaky | findings | changed |
| brave-browser/windows@862 (lifecycle) | flaky | pass | ✅ fixed |
| cloudflare-warp/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| google-chrome/darwin@865 (lifecycle) | findings | pass | ✅ fixed |
| logi-options+/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| microsoft-teams/darwin@865 (lifecycle) | skipped | pass | ✅ fixed |
| omnissa-horizon-client/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| omnissa-horizon-client/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| onedrive/windows@859 (lifecycle) | flaky | pass | ✅ fixed |
| teleport-suite/darwin@865 (lifecycle) | pass | findings | 🔴 regressed |
### 5.0.0-rc.2612041516 (3f555e702a) → 5.0.0-rc.2612071407 (150066a959)
209 app runs seen on both builds; 14 changed.

| App | Old build | New build | |
|---|---|---|---|
| brave-browser/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| brave-browser/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| cloudflare-warp/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| dell-display-and-peripheral-manager/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| docker-desktop/darwin@865 (lifecycle) | pass | flaky | 🔴 regressed |
| docker-desktop/darwin@865 (update_path) | pass | findings | 🔴 regressed |
| docker/windows@861 (update_path) | findings | pass | ✅ fixed |
| dropbox/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| firefox/darwin@865 (update_path) | pass | findings | 🔴 regressed |
| isobuster/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| logi-options+/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| microsoft-defender/darwin@865 (update_path) | pass | findings | 🔴 regressed |
| openvpn-connect/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| spotify/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
### 5.0.0-rc.2612071407 (150066a959) → 5.0.0-rc.2612080136 (640c9bed79)
536 app runs seen on both builds; 87 changed.

| App | Old build | New build | |
|---|---|---|---|
| allway-sync/windows@862 (lifecycle) | findings | skipped | changed |
| amazon-workspaces/darwin@865 (lifecycle) | findings | pass | ✅ fixed |
| another-redis-desktop-manager/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| another-redis-desktop-manager/windows@861 (lifecycle) | findings | flaky | changed |
| another-redis-desktop-manager/windows@862 (lifecycle) | environment | findings | changed |
| antigravity-ide/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| antigravity-ide/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| aptakube/windows@861 (update_path) | pass | flaky | 🔴 regressed |
| avast-secure-browser/darwin@860 (lifecycle) | flaky | pass | ✅ fixed |
| avs-image-converter/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| azul-zulu-25-jre/windows@862 (lifecycle) | findings | skipped | changed |
| azure-cli/windows@861 (lifecycle) | pass | flaky | 🔴 regressed |
| biscuit/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| blender/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| brave-browser/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| brave-browser/windows@861 (lifecycle) | flaky | pass | ✅ fixed |
| chatbox/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| citrix-workspace/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| clipboardfusion/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| cloudflare-warp/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| delinea-connection-manager/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| dell-command-update/windows@862 (lifecycle) | findings | skipped | changed |
| directory-opus/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| docker/windows@859 (lifecycle) | findings | environment | changed |
| dottrace/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| dropbox-arm64/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| elgato-camera-hub/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| endnote/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| glpi-agent/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| glpi-agent/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| headlamp/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| isobuster/windows@862 (lifecycle) | findings | skipped | changed |
| ksnip/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| langflow/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| lenovo-system-update/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| lenovo-system-update/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| level-screen-recorder/windows@862 (lifecycle) | findings | skipped | changed |
| libreoffice-arm64/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| ltspice/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| megasync/windows@862 (lifecycle) | findings | skipped | changed |
| microsoft-defender/darwin@860 (update_path) | pass | findings | 🔴 regressed |
| microsoft-defender/darwin@865 (update_path) | findings | pass | ✅ fixed |
| microsoft-odbc-driver-18-arm64/windows@864 (lifecycle) | flaky | pass | ✅ fixed |
| microsoft-teams/windows@862 (lifecycle) | flaky | pass | ✅ fixed |
| mongodb-database-tools/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| mozilla-vpn/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| netlogo/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| networkmanager/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| new-relic-infrastructure-agent/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| new-relic-infrastructure-agent/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| openssl-light/windows@862 (lifecycle) | findings | skipped | changed |
| openvpn/windows@862 (lifecycle) | findings | skipped | changed |
| parallels-client/windows@862 (lifecycle) | findings | skipped | changed |
| pdf-arranger/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| pdf-xchange-editor/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| pdf24-creator/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| power-bi/windows@859 (lifecycle) | flaky | pass | ✅ fixed |
| preform/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| prisma-browser-arm64/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| prisma-browser/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| pritunl/darwin@865 (lifecycle) | findings | pass | ✅ fixed |
| qgis@ltr/windows@862 (lifecycle) | findings | skipped | changed |
| r/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| slack/darwin@865 (patch_when_closed) | findings | harness | changed |
| sonic-pi/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| sonicwall-netextender-arm64/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| spotify/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| sql-server-management-studio/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| sql-server-management-studio/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| sqlcmd/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| tableau-prep/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| tailscale-arm64/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| tailscale/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| talkdesk/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| updf/darwin@865 (lifecycle) | pass | flaky | 🔴 regressed |
| veracrypt/windows@862 (lifecycle) | findings | skipped | changed |
| viscosity/windows@862 (lifecycle) | findings | skipped | changed |
| visual-paradigm/darwin@865 (lifecycle) | findings | pass | ✅ fixed |
| visual-studio-code/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| vnc-server/windows@862 (lifecycle) | findings | skipped | changed |
| wacom-tablet/windows@862 (lifecycle) | findings | skipped | changed |
| wazuh-agent/windows@862 (lifecycle) | findings | skipped | changed |
| windows-app/windows@862 (lifecycle) | findings | skipped | changed |
| xpipe/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| zerotier-one/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| zoom-vdi-universal-plugin-arm64/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| zoom-vdi-workplace/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
### 5.0.0-rc.2612080136 (640c9bed79) → 5.1.0-rc.2612151645 (84763bd38a)
770 app runs seen on both builds; 87 changed.

| App | Old build | New build | |
|---|---|---|---|
| 010-editor/darwin@865 (patch_when_closed) | harness | pass | ✅ fixed |
| 1password/darwin@865 (lifecycle) | pass | findings | 🔴 regressed |
| 1password/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| 1password/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| 3dxware-10/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| 3dxware-10/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| advanced-ip-scanner/windows@862 (lifecycle) | findings | skipped | changed |
| airdroid/darwin@865 (lifecycle) | pass | findings | 🔴 regressed |
| airparrot/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| aptakube/windows@629 (transition) | findings | pass | ✅ fixed |
| azul-zulu-25-jdk/windows@862 (lifecycle) | findings | skipped | changed |
| chatgpt/darwin@865 (lifecycle) | findings | pass | ✅ fixed |
| citrix-workspace/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| clockassist/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| commander-one/darwin@860 (lifecycle) | findings | pass | ✅ fixed |
| creative-force-kelvin/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| cursor-arm64/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| cursor/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| cursor/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| cursor/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| dataspell/darwin@860 (lifecycle) | pass | flaky | 🔴 regressed |
| dell-display-and-peripheral-manager/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| devolutions-launcher/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| discord/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| docker/windows@862 (lifecycle) | findings | skipped | changed |
| docker/windows@862 (update_path) | pass | findings | 🔴 regressed |
| endnote/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| epic-games/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| firefox@esr-arm64/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| foobar2000/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| foobar2000/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| foobar2000/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| git/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| google-ads-editor/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| google-chrome/windows@861 (update_path) | skipped | findings | changed |
| gpg4win/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| granola/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| grok-bot/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| gsudo/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| ibm-semeru-jdk-11/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| ibm-semeru-jdk-17/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| ibm-semeru-jdk-21/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| intune-debug-toolkit/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| irfanview/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| ironpython/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| isobuster/windows@862 (lifecycle) | skipped | findings | changed |
| karabiner-elements/darwin@860 (lifecycle) | findings | pass | ✅ fixed |
| karabiner-elements/darwin@865 (lifecycle) | findings | flaky | changed |
| kicad/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| lenovo-system-update/windows@862 (lifecycle) | findings | skipped | changed |
| libreoffice/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| linear/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| logi-options+/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| logi-options+/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| marktext/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| mediainfo/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| megasync/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| microsoft-365-copilot/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| microsoft-access-database-engine-2016/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| microsoft-azure-storage-explorer/windows@862 (lifecycle) | findings | skipped | changed |
| microsoft-defender/darwin@865 (update_path) | pass | findings | 🔴 regressed |
| microsoft-office/windows@859 (lifecycle) | flaky | pass | ✅ fixed |
| microsoft-office/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| mixxx/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| mpc-hc/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| ocenaudio/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| onedrive/windows@862 (lifecycle) | findings | skipped | changed |
| openvpn-connect/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| orcaslicer/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| prisma-browser-arm64/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| slack/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| sonicwall-netextender/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| ultravnc/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| updf/darwin@865 (lifecycle) | flaky | pass | ✅ fixed |
| uvtools/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| viscosity/windows@862 (lifecycle) | skipped | findings | changed |
| visual-studio-code/windows@859 (lifecycle) | pass | flaky | 🔴 regressed |
| visual-studio-code/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| visual-studio-code/windows@863 (update_path) | findings | pass | ✅ fixed |
| visual-studio-code@insiders/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| vlc/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| windows-app-arm64/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| winlogbeat/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| winscp/windows@862 (lifecycle) | pass | skipped | 🔴 regressed |
| wiztree/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| zed/windows@862 (lifecycle) | flaky | pass | ✅ fixed |
| zoom-vdi-universal-plugin-arm64/windows@864 (lifecycle) | pass | findings | 🔴 regressed |
### 5.1.0-rc.2612151645 (84763bd38a) → 5.1.0-rc.2612182147 (40a33ae204)
761 app runs seen on both builds; 75 changed.

| App | Old build | New build | |
|---|---|---|---|
| 3dxware-10/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| activitywatch/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| adobe-creative-cloud/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| advanced-ip-scanner/windows@862 (lifecycle) | skipped | findings | changed |
| affinity/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| airtame/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| avs-image-converter/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| avs-media-player/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| azul-zulu-25-jdk/windows@862 (lifecycle) | skipped | findings | changed |
| box-tools/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| brave-browser/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| brave-browser/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| cheetah3d/darwin@865 (lifecycle) | pass | findings | 🔴 regressed |
| cherry-studio/darwin@860 (lifecycle) | pass | flaky | 🔴 regressed |
| chrome-remote-desktop-host/darwin@865 (lifecycle) | pass | findings | 🔴 regressed |
| citrix-workspace/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| clockassist/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| coder-desktop-arm64/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| creative-force-triad/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| crystaldiskmark/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| crystaldiskmark/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| cube-browser/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| cursor-arm64/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| cursor/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| cursor/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| cursor/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| dataspell/darwin@860 (lifecycle) | flaky | pass | ✅ fixed |
| dell-optimizer/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| devolutions-launcher/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| discord/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| docker/windows@862 (update_path) | findings | pass | ✅ fixed |
| elgato-camera-hub/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| endnote/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| foobar2000/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| garmin-basecamp/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| google-chrome/windows@862 (update_path) | findings | pass | ✅ fixed |
| gpg4win/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| hp-prime-virtual-calculator/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| ibm-semeru-jre-21/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| isobuster/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| karabiner-elements/darwin@865 (lifecycle) | flaky | pass | ✅ fixed |
| langflow/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| langflow/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| lm-studio/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| logi-options+/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| logi-options+/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| make-me-admin/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| megasync/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| microsoft-365-copilot/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| microsoft-copilot/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| ocenaudio/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| okta-verify/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| openssl-light/windows@862 (lifecycle) | flaky | pass | ✅ fixed |
| openvpn-connect/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| orcaslicer/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| paint-dot-net-arm64/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| paint-dot-net/windows@861 (lifecycle) | pass | findings | 🔴 regressed |
| plantronics-hub/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| power-bi/windows@859 (lifecycle) | pass | flaky | 🔴 regressed |
| prisma-browser-arm64/windows@863 (lifecycle) | findings | pass | ✅ fixed |
| remote-desktop-manager/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| rstudio/windows@862 (lifecycle) | skipped | findings | changed |
| slack/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| spotify/windows@862 (lifecycle) | pass | flaky | 🔴 regressed |
| sql-server-management-studio/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| talkdesk/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| vc-redist-x64/windows@859 (lifecycle) | pass | skipped | 🔴 regressed |
| virtualbox/windows@862 (lifecycle) | skipped | findings | changed |
| visual-studio-2022-enterprise/windows@859 (lifecycle) | pass | environment | 🔴 regressed |
| visual-studio-2022-professional/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| vnc-viewer/windows@862 (lifecycle) | skipped | findings | changed |
| windows-app/windows@862 (lifecycle) | skipped | pass | ✅ fixed |
| yubico-yubikey-manager/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| zoom-vdi-universal-plugin-arm64/windows@864 (lifecycle) | findings | pass | ✅ fixed |
| zoom/windows@863 (update_path) | findings | pass | ✅ fixed |
### 5.1.0-rc.2612182147 (40a33ae204) → 5.1.0-rc.2612232310 (b3dfc80fba)
573 app runs seen on both builds; 43 changed.

| App | Old build | New build | |
|---|---|---|---|
| 1password/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| adobe-acrobat-reader/windows@863 (lifecycle) | findings | environment | changed |
| airtable/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| asana/windows@863 (update_path) | pass | findings | 🔴 regressed |
| box-tools/darwin@865 (lifecycle) | findings | pass | ✅ fixed |
| brave-browser/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| claude/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| claude/windows@863 (update_path) | pass | findings | 🔴 regressed |
| darktable/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| figma/windows@863 (update_path) | pass | findings | 🔴 regressed |
| firefox@nightly/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| firefox@nightly/windows@863 (update_path) | pass | findings | 🔴 regressed |
| gnupg/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| google-chrome/darwin@865 (update_path) | pass | flaky | 🔴 regressed |
| google-credential-provider-for-windows/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| google-drive/windows@859 (lifecycle) | environment | pass | ✅ fixed |
| google-drive/windows@863 (lifecycle) | pass | environment | 🔴 regressed |
| google-earth-pro/darwin@865 (lifecycle) | findings | flaky | changed |
| grammarly-desktop/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| hp-prime-virtual-calculator/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| megasync/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| microsoft-defender/darwin@865 (update_path) | findings | pass | ✅ fixed |
| notion-calendar/windows@859 (lifecycle) | findings | pass | ✅ fixed |
| notion-calendar/windows@861 (lifecycle) | findings | pass | ✅ fixed |
| notion-calendar/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| openssl-light/windows@862 (lifecycle) | pass | findings | 🔴 regressed |
| postman/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| postman/windows@863 (update_path) | pass | findings | 🔴 regressed |
| requestly/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| rider/windows@859 (lifecycle) | pass | findings | 🔴 regressed |
| rvtools/windows@862 (lifecycle) | findings | pass | ✅ fixed |
| signal/darwin@865 (lifecycle) | pass | findings | 🔴 regressed |
| signal/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| signal/windows@863 (update_path) | pass | findings | 🔴 regressed |
| slack/windows@863 (lifecycle) | pass | environment | 🔴 regressed |
| slack/windows@863 (update_path) | pass | findings | 🔴 regressed |
| sublime-text/windows@861 (update_path) | skipped | findings | changed |
| visual-studio-2022-enterprise/windows@859 (lifecycle) | environment | pass | ✅ fixed |
| visual-studio-code/windows@863 (lifecycle) | pass | findings | 🔴 regressed |
| visual-studio-code/windows@863 (patch_when_closed) | pass | skipped | 🔴 regressed |
| visual-studio-code/windows@863 (update_path) | pass | skipped | 🔴 regressed |
| visual-studio-code/windows@864 (lifecycle) | pass | findings | 🔴 regressed |
| zoom/windows@863 (update_path) | pass | skipped | 🔴 regressed |

**5. Plan changes**

TODO: what changed in the plan this month.

**6. Close-out criteria**

1. Every failure shape (S1–S6) has an automated check whose teeth were shown on a pre-fix build or script — see the coverage plan's escape matrix
2. The whole catalog cycled at least once per platform — darwin: done, windows: done
3. One real upstream transition followed end to end (L3) — yes
4. The harness runs on GitHub Actions for a full week — not yet
5. Every finding in the month's digests is adjudicated (filed, linked, or triaged) — check the digests
