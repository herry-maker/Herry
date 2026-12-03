# CLI-Hub registry snapshot

Snapshot of `registry.json` from HKUDS/CLI-Anything at commit 34f5195 (2026-09-22).
It goes stale. Run `cli-hub list` or `cli-hub search <kw>` for the live list.

79 harness CLIs. Install any of them with `cli-hub install <name>`, or with the pip command in the last column.
In that column, `MONO:<dir>` is short for `pip install "git+https://github.com/HKUDS/CLI-Anything.git#subdirectory=<dir>/agent-harness"`.

| name | category | needs on the machine | what it does | pip install |
|---|---|---|---|---|
| blender | 3d | blender >= 4.2 | 3D modeling, animation, and rendering via blender --background --python | `MONO:blender` |
| freecad | 3d | FreeCAD >= 1.1 (freecad.org) | Parametric 3D CAD modeling via FreeCAD CLI (258 commands: Part, Sketcher, PartDesign, Assembly, Mesh | `MONO:freecad` |
| meerk40t | 3d | MeerK40t (installed automatically) | Laser cutting/engraving via the real MeerK40t kernel — elements, operations, SVG/G-code export with  | `pip install cli-anything-meerk40t` |
| comfyui | ai | ComfyUI running at http://localhost:8188 | AI image generation workflow management via ComfyUI REST API | `MONO:comfyui` |
| dify-workflow | ai | Upstream dify-workflow CLI installed from https://github.com/Akabane71/dify-workflow-cli | CLI-Anything wrapper for the Dify workflow DSL editor covering create, inspect, validate, edit, expo | `MONO:dify-workflow` |
| magnific | ai | Node.js + npm (for the mcpc transport), Python 3.10+, Magnific account (OAuth) | Agent-native CLI harness for Magnific's remote MCP media-generation server — generate and upscale im | `pip install git+https://github.com/workcr/magnific-cli-anything.git` |
| minimax | ai | MINIMAX_API_KEY | Chat and TTS via MiniMax AI API — MiniMax-M3 and MiniMax-M2.7 chat models and speech-2.x TTS | `MONO:minimax` |
| notebooklm | ai | notebooklm CLI from notebooklm-py + valid local NotebookLM login session | Experimental NotebookLM harness scaffold wrapping the installed notebooklm CLI for notebook, source, | `MONO:notebooklm` |
| novita | ai | NOVITA_API_KEY | Access AI models via Novita's OpenAI-compatible API (DeepSeek, GLM, MiniMax) | `MONO:novita` |
| ollama | ai | Ollama running at http://localhost:11434 | Local LLM inference and model management via Ollama REST API | `MONO:ollama` |
| openwebui | ai | OpenWebUI instance running | Operate a running OpenWebUI backend through an agent-friendly CLI | `pip install git+https://github.com/ashaiful/cli-anything-openwebui.git` |
| audacity | audio | sox (apt install sox) | Audio editing and processing via sox | `MONO:audacity` |
| wavetone | audio | WaveTone 2.61 extracted on Windows; set WAVETONE_EXE or WAVETONE_HOME | Prepare WaveTone 2.61 audio transcription manifests, probe audio files, and launch the real Windows  | `MONO:wavetone` |
| eez-studio | automation | EEZ Studio source checkout built with npm run build; Docker for full LVGL simulator builds | EEZ Studio project, LVGL UI, and SCPI command automation via native .eez-project JSON and real EEZ S | `MONO:eez-studio` |
| macrocli | automation |  | Layered macro runtime that converts GUI workflows into parameterized, agent-callable macros — record | `MONO:macrocli` |
| n8n | automation | n8n >= 1.0.0 | Workflow automation via n8n REST API — 55+ commands | `MONO:n8n` |
| ve-twini | communication | Python 3.10+, bird (Twitter API), opencli | Unified Twitter/X CLI bridging bird (GraphQL API) and opencli (browser automation) | `pip install git+https://github.com/collectivewinca/ve-twini.git#subdirectory=agent-harness` |
| zoom | communication | Zoom account + OAuth app credentials | Meeting management via Zoom REST API (OAuth2) | `MONO:zoom` |
| chromadb | database | ChromaDB server running at localhost:8000 | Vector database operations — collections, documents, semantic search via ChromaDB HTTP API | `MONO:chromadb` |
| openrefine | database | OpenRefine 3.10.x or newer running as a local web server | Agent-native CLI for OpenRefine import, operation-history cleaning, row inspection, export, and sess | `MONO:openrefine` |
| lldb | debugging | LLDB installation with Python bindings available (for example LLVM.LLVM on Windows) | Stateful native debugging via LLDB with JSON CLI workflows and a stdio Debug Adapter Protocol server | `MONO:lldb` |
| unrealinsights | debugging | Windows + Unreal Engine source or installed build with UnrealEditor and Unreal trace support | Windows-first Unreal trace capture, background session control, engine-matched UnrealInsights builds | `MONO:unrealinsights` |
| inkstitch | design | Ink/Stitch extension installed (https://inkstitch.org/docs/install/) | Machine-embroidery digitization — set stitch params, validate, preview, and export to DST/PES/JEF/VP | `pip install cli-anything-inkstitch` |
| sketch | design | Node.js >= 16.0.0 | Generate Sketch design files (.sketch) from JSON design specifications via sketch-constructor | `cd sketch/agent-harness && npm install && npm link` |
| cc-switch | devops | CC Switch installed with active database | Manage AI coding tool configurations - inspect providers, skills, MCP servers, usage stats, and prox | `MONO:cc-switch` |
| eth2-quickstart | devops | local eth2-quickstart checkout with scripts/eth2qs.sh; Linux host required for real install workflows | Hardened Ethereum node deployment and operations via the eth2-quickstart automation scripts | `MONO:eth2-quickstart` |
| iterm2 | devops | iTerm2.app (macOS only) | Control a running iTerm2 instance — manage windows, tabs, split panes, send text, read output, run t | `MONO:iterm2` |
| jumpserver | devops | JumpServer v3.0+ instance | Bastion host management — manage assets, users, permissions, sessions, accounts, and audit logs via  | `MONO:jumpserver` |
| nslogger | devops | macOS for native Bonjour live capture; Python 3.10+ | Capture, parse, filter, export, and mirror NSLogger iOS/macOS logs from the CLI | `MONO:nslogger` |
| pm2 | devops | PM2 (npm install -g pm2) | Node.js process management — list, start, stop, restart, logs, and metrics via PM2 CLI | `MONO:pm2` |
| drawio | diagrams | draw.io desktop app | Diagram creation and export via draw.io CLI | `MONO:drawio` |
| mermaid | diagrams |  | Mermaid Live Editor state files and renderer URLs | `MONO:mermaid` |
| firefly-iii | finance | Firefly III instance and personal access token | Personal finance management via the Firefly III REST API | `MONO:firefly-iii` |
| slay_the_spire_ii | game | Slay the Spire 2 (Steam) with STS2_Bridge mod enabled | Control the real Slay the Spire 2 game via local STS2_Bridge HTTP API | `MONO:slay_the_spire_ii` |
| godot | gamedev | Godot 4.x (godotengine.org) | Game engine project management, scene editing, export and GDScript execution via Godot 4 headless mo | `MONO:godot` |
| sbox | gamedev | s&box installed via Steam (sbox.game) | Game engine project management for s&box (Source 2): scenes, prefabs, materials, sounds, codegen, as | `MONO:sbox` |
| ueatelier | gamedev | Unreal Engine 5.6 or 5.7 with the UEAtelier plugin extracted into <YourProject>/ | Unreal Editor 5.6/5.7 MCP self-extension workbench - editor automation, build diagnostics, Task Atla | `pip install git+https://github.com/edwinmeng163-oss/UEAtelier.git#subdirectory=Tools/UEAtelierCli` |
| anygen | generation | ANYGEN_API_KEY | Generate docs, slides, websites and more via AnyGen cloud API | `MONO:anygen` |
| 3mf | graphics | Python 3.10+; numpy, scipy, trimesh | Mesh geometry editor for 3D printing files — detect and resize cylindrical holes, repair meshes, com | `MONO:3MF` |
| cloudanalyzer | graphics | Python 3.10+; cloudanalyzer (`pip install cloudanalyzer`), Open3D for full IO/viewer paths | Point cloud and trajectory QA: Chamfer/AUC/F1, ATE/RPE/drift, ground segmentation metrics, config-dr | `MONO:cloudanalyzer` |
| cloudcompare | graphics | cloudcompare (CloudCompare application installed, e.g. via Flatpak or package manager) | 3D point cloud and mesh processing: load/save, color ops, normal estimation, Delaunay meshing, noise | `MONO:cloudcompare` |
| live2d | graphics | Python 3.10+ | Inspect, validate, edit, lint, diff, batch-manage, and deploy Live2D Cubism models (.model3.json, .m | `MONO:live2d` |
| nsight-graphics | graphics | NVIDIA Nsight Graphics installation with ngfx.exe plus optional split capture/replay tools | Windows-first Nsight Graphics CLI for Graphics/OpenGL capture, GPU Trace summary, Generate C++ Captu | `MONO:nsight-graphics` |
| renderdoc | graphics | renderdoc (Python bindings from RenderDoc installation) | GPU frame capture analysis: pipeline state, shader export, texture inspection, draw call browsing | `MONO:renderdoc` |
| gimp | image | gimp (apt install gimp) | Raster image processing via gimp -i -b (batch mode) | `MONO:gimp` |
| inkscape | image | inkscape (apt install inkscape) | SVG vector graphics with export via inkscape --export-filename | `MONO:inkscape` |
| krita | image | krita (krita.org) | Digital painting and raster image editing via Krita CLI export pipeline | `MONO:krita` |
| joplin | knowledge | Joplin terminal CLI installed and available in PATH as `joplin` (npm install -g joplin) | Note-taking and to-do automation — manage notebooks, notes, to-dos, tags, attachments, search, sync, | `MONO:joplin` |
| obsidian | knowledge | Obsidian desktop app with Local REST API plugin enabled | Knowledge management and note-taking — manage notes, search vault, execute commands via Obsidian Loc | `MONO:obsidian` |
| siyuan | knowledge-management | SiYuan running with HTTP API enabled (default http://127.0.0.1:6806) | Knowledge management and note-taking via SiYuan HTTP API — manage notebooks, documents, blocks, and  | `MONO:siyuan` |
| musescore | music | MuseScore 4 (musescore.org) | CLI for music notation — transpose, export PDF/audio/MIDI, extract parts, manage instruments | `MONO:musescore` |
| adguardhome | network | AdGuardHome instance running | DNS ad-blocking and network infrastructure management via AdGuardHome REST API | `MONO:adguardhome` |
| rms | network | RMS_API_TOKEN | Device management and monitoring via Teltonika RMS REST API | `MONO:rms` |
| calibre | office | Calibre (apt install calibre, brew install --cask calibre) | E-book library management — list, search, metadata editing, format conversion via calibredb, ebook-c | `MONO:calibre` |
| libreoffice | office | libreoffice | Create and manipulate ODF documents, export to PDF/DOCX/XLSX/PPTX via headless mode | `MONO:libreoffice` |
| mubu | office | Mubu desktop app | Knowledge management and outlining via local Mubu desktop data | `MONO:mubu` |
| zotero | office | Zotero 7/8 desktop app (running), Python 3.10+ | CLI & MCP server for Zotero 7/8 — 52 MCP tools + 70+ CLI commands for search, import, PDF, BibTeX, n | `pip install cli-anything-zotero` |
| intelwatch | osint | Node.js >=18 | Competitive intelligence, M&A due diligence, and OSINT directly from your terminal. | `MONO:intelwatch` |
| seaclip | project-management | SeaClip-Lite running at localhost:5200 | Kanban board, 6-agent AI pipeline, and issue management via SeaClip-Lite FastAPI + SQLite | `MONO:seaclip` |
| stata | science | Licensed Stata installation (StataMP/SE/BE 15+), Python 3.10+ | Run Stata do-files, batch jobs, and reproducible econometric projects from the terminal with JSON ou | `pip install git+https://github.com/LI-Meng420/stata-cli.git` |
| unimol_tools | science | PyTorch 1.12+, Uni-Mol Tools backend | Molecular property prediction — train and predict with 5 task types (classification, regression, mul | `MONO:unimol_tools` |
| qgis | scientific | QGIS with qgis_process on PATH, PyQGIS importable | Geospatial project authoring, layout export, and processing via PyQGIS and qgis_process | `MONO:QGIS` |
| exa | search | EXA_API_KEY (free tier at exa.ai) | AI-powered web search and content extraction via the Exa API | `MONO:exa` |
| hacker-feeds-cli | search | Python 3.10+, Node.js (hf CLI) | CLI for GitHub Trending, Hacker News, Reddit, Product Hunt, DEV.to, Lobsters, EchoJS, and V2EX feeds | `pip install git+https://github.com/collectivewinca/hacker-feeds-cli.git` |
| tigris | storage | Tigris CLI on PATH (`npm install -g @tigrisdata/cli` or `brew install tigrisdata/tap/tigris`) + `tigris login` | Object storage management — buckets, objects, presigned URLs, snapshots, IAM, scoped access keys. Wr | `MONO:tigris` |
| obs-studio | streaming | obs-studio | Create and manage streaming/recording scenes via command line | `MONO:obs-studio` |
| wiremock | testing | WireMock server running (java -jar wiremock-standalone.jar) | HTTP mock server management — create stubs, inspect requests, record traffic, and manage scenarios v | `MONO:wiremock` |
| kdenlive | video | melt (apt install melt) | Video editing and rendering via melt | `MONO:kdenlive` |
| openscreen | video | ffmpeg (apt install ffmpeg) | Screen recording editor — zoom, speed ramps, trim, crop, annotations, backgrounds, and polished expo | `MONO:openscreen` |
| palmier | video | Palmier Pro desktop app running its local MCP server at 127.0.0.1:19789, Python 3.10+ | Agent-native CLI harness for the Palmier Pro local MCP video editor — drive timeline editing, media, | `pip install git+https://github.com/workcr/palmier-cli-anything.git` |
| quietshrink | video | ffmpeg with hevc_videotoolbox + the quietshrink bash CLI (curl -fsSL https://raw.githubusercontent.com/achiya-automation/quietshrink/main/install.sh / bash) | Compress macOS screen recordings on Apple Silicon — 70-90% smaller files at visually lossless qualit | `MONO:quietshrink` |
| shotcut | video | melt (apt install melt), ffmpeg (apt install ffmpeg) | Video editing and rendering via melt/ffmpeg | `MONO:shotcut` |
| videocaptioner | video | videocaptioner (pip install videocaptioner), ffmpeg | AI-powered video captioning — transcribe speech, optimize/translate subtitles, burn styled subtitles | `MONO:videocaptioner` |
| browser | web | Node.js, npx, Chrome + DOMShell extension | Browser automation via DOMShell MCP server. Maps Chrome's Accessibility Tree to a virtual filesystem | `MONO:browser` |
| clibrowser | web | Rust toolchain (cargo) for source install, or manual binary download from GitHub Releases | Zero-dependency CLI browser for AI agents with search, extraction, forms, RSS, crawling, auth, and W | `cargo install --git https://github.com/allthingssecurity/clibrowser.git --tag v0.1.0 --locked` |
| mailchimp | web | MAILCHIMP_API_KEY | Mailchimp Marketing API v3.0 — manage audiences, campaigns, reports, automations, ecommerce, templat | `MONO:mailchimp` |
| safari | web | macOS, Safari, safari-mcp (npm install -g safari-mcp) | Native macOS Safari browser automation via safari-mcp — 84 tools for navigation, DOM, forms, network | `MONO:safari` |
| tinyfish | web | TinyFish API key (free at https://agent.tinyfish.ai/api-keys) | All four TinyFish products from the terminal: web search, clean page extraction, natural-language br | `pip install cli-anything-tinyfish` |
| web-yu-pri | web | Japan Post Web Yu-pri account, Playwright, Microsoft Edge/Chrome or Playwright Chromium | Japan Post Web Yu-pri browser workflow automation for login, inspection, screenshots, dry-run planni | `MONO:web-yu-pri` |
