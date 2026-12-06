# termTube
## Project Specification, Research Plan and Implementation Guide

**Project name:** termTube (working name)  
**Project type:** Terminal-native YouTube search and media player  
**Primary platform:** Fedora Linux  
**Primary development environment:** Local Fedora workstation  
**Primary user:** Single-user desktop environment  
**Status:** Research and development  
**Specification version:** 1.0

---

# 1. Project Vision

termTube is a terminal-native media application that allows users to discover, search, browse and play YouTube videos directly inside their existing terminal emulator.

The goal is to provide an experience that feels like a proper media application without requiring a browser or opening a separate graphical media-player window.

The application should have its own interface, playback controls, search experience, video quality selection, configuration system and media management capabilities.

It should take advantage of available hardware acceleration, efficient decoding, modern terminal graphics protocols and lightweight software architecture.

This is not intended to be another wrapper around `ytfzf`.

It is a standalone application with its own architecture and user experience. Existing tools such as MPV, yt-dlp and other relevant projects may be used as underlying components where they provide the best performance and reliability.

**The guiding principle: Build our own experience, not our own video decoder.**

# 2. The Problem We Are Solving

The initial experiment used:

- Fedora Linux.
- `ytfzf` for searching YouTube.
- MPV for video playback.
- MPV's `tct` video output driver for terminal rendering.

Although this successfully played videos inside the terminal, the experience was unacceptable.

Observed problems:

1. Extremely high CPU utilization.
2. Poor video quality caused by character-based rendering.
3. Blurry, mosaic-like video output.
4. Limited control over resolution and video quality.
5. No proper media-player interface.
6. Poor integration between search and playback.
7. No unified configuration or application experience.

The initial experiment demonstrated that terminal playback is possible, but also exposed the limitations of character-based rendering.

termTube must address these problems through a better rendering architecture.

# 3. Core Technical Objective

The application must display actual video frames inside the terminal emulator.

It must not rely on:

- ASCII video.
- Unicode half-block video.
- True-color character approximations.
- Repeated terminal text output to simulate a video player.

The preferred approach is to investigate terminal graphics protocols and their integration with an efficient media playback engine.

Potential approaches include:

1. Kitty Graphics Protocol.
2. Sixel graphics.
3. iTerm2 Inline Images Protocol.
4. Other modern terminal image-rendering protocols.
5. Alternative terminal-native rendering architectures discovered during research.

Do not assume that any protocol is supported by the user's current terminal.

Determine actual compatibility through inspection and working prototypes.

A particularly important distinction is that terminal graphics support and terminal video playback performance are separate problems. A protocol may display static images correctly but still perform poorly when used to continuously update video frames.

Both must be tested.

# 4. Hardware and Environment

The primary development and testing machine is a Lenovo ThinkPad T490s.

Previously reported specifications:

| Component | Specification |
|---|---|
| CPU | Intel Core i5-8365U |
| CPU architecture | x86_64 |
| GPU | Intel UHD Graphics 620 |
| RAM | 16 GB |
| Operating system | Fedora Linux, recently reported as Fedora 45 |
| Desktop | GNOME |
| Display server | Wayland |
| Terminal | Not yet confirmed |
| Shell | Bash |

These specifications are starting information, not guaranteed current system state.

**MANDATORY:** Before choosing the architecture, inspect the actual machine.

Collect:

- Distribution and version.
- Kernel version.
- CPU model, cores and available instruction sets.
- GPU model and driver.
- Available hardware video decoding capabilities.
- RAM and swap configuration.
- Desktop environment.
- Wayland or X11 session.
- Active terminal emulator and version.
- Terminal dimensions and pixel dimensions.
- Terminal graphics protocol support.
- Installed versions of MPV, FFmpeg, yt-dlp, Python, Rust, Go and relevant libraries.
- Available VA-API and Vulkan capabilities.
- Existing application configurations.
- Available storage and development environment.

Use read-only inspection commands wherever possible.

Never modify system configuration, install packages, change drivers or replace existing applications without explicit user approval.

# 5. Research-First Development Policy

This is one of the most important requirements.

The agent must not immediately begin coding based on assumptions.

Before implementing the application, conduct a proper investigation of the local environment, available technologies, existing projects, current documentation and newer alternatives.

The research must answer:

- What is the fastest realistic way to render video inside this terminal?
- Which terminal graphics protocol provides the best performance?
- Can the current terminal support the required protocol?
- Would switching terminal emulators substantially improve the experience?
- Is MPV the best playback engine?
- Would libmpv provide better integration?
- Are there better alternatives to MPV?
- Can Intel UHD 620 hardware decoding be used?
- Which codecs are actually supported by this hardware?
- Is AV1 decoding practical on this machine?
- What is the most efficient way to retrieve YouTube streams?
- Can the application control playback without interfering with terminal rendering?
- Are there existing projects that have already solved some of these problems?
- Are there newer libraries, protocols or projects worth adopting?

Research should cover both mature technologies and emerging alternatives.

Prioritize working implementations, measurable performance and maintainability over novelty.

## 5.1 Research the local computer

Inspect the entire relevant development environment.

Useful inspection commands include:

```bash
uname -a
cat /etc/os-release
lscpu
free -h
lsblk
lspci -nnk
echo "$XDG_SESSION_TYPE"
echo "$TERM"
echo "$TERM_PROGRAM"
ps -p "$PPID" -o comm=
```

Investigate graphics and hardware decoding:

```bash
vainfo
```

```bash
mpv --version
mpv --vo=help
mpv --hwdec=help
```

```bash
ffmpeg -version
ffmpeg -hwaccels
ffmpeg -decoders
```

Inspect available terminal capabilities and installed development tools.

Commands may fail if a package is missing. Record that information instead of automatically installing it.

The agent should also inspect relevant existing configuration files and project dependencies, but must never expose or copy secrets, tokens, passwords, private keys or unrelated personal data into research documentation.

## 5.2 Research across the web

Use current primary sources wherever possible:

- Official project documentation.
- GitHub repositories.
- Release notes.
- Technical documentation.
- Issue trackers.
- Performance benchmarks.
- Developer discussions.
- Relevant academic or engineering publications.

Search for newer technologies and alternatives rather than restricting the investigation to the tools already mentioned in this specification.

For every important technology, establish:

- What it does.
- How it works.
- Its current maintenance status.
- Latest relevant release.
- Linux compatibility.
- Fedora compatibility.
- Wayland compatibility.
- Terminal compatibility.
- Hardware acceleration support.
- Performance characteristics.
- Known limitations.
- License.
- Installation and integration complexity.
- Whether it is appropriate for this project.

Do not treat GitHub stars, popularity or marketing claims as evidence of performance.

Where possible, test the actual software.

## 5.3 Research must be documented

All research findings must be saved inside:

```text
doc/
```

Every distinct research topic must have its own Markdown file.

Do not dump all findings into one research document.

Use the following structure as a starting point:

```text
doc/
├── README.md
├── research/
│   ├── system-environment.md
│   ├── terminal-emulator-analysis.md
│   ├── terminal-graphics-protocols.md
│   ├── terminal-video-rendering.md
│   ├── mpv-vs-libmpv.md
│   ├── alternative-media-engines.md
│   ├── hardware-video-decoding.md
│   ├── intel-uhd-620-capabilities.md
│   ├── youtube-stream-extraction.md
│   ├── video-codec-compatibility.md
│   ├── programming-language-comparison.md
│   ├── tui-framework-comparison.md
│   ├── terminal-input-and-event-handling.md
│   ├── performance-optimization.md
│   ├── existing-projects-and-prior-art.md
│   └── dependency-and-license-audit.md
├── architecture/
│   ├── system-design.md
│   ├── rendering-architecture.md
│   ├── playback-architecture.md
│   ├── application-lifecycle.md
│   └── architecture-decisions.md
├── benchmarks/
│   ├── benchmark-methodology.md
│   ├── baseline-results.md
│   ├── rendering-comparison.md
│   └── playback-comparison.md
└── implementation/
    ├── development-roadmap.md
    ├── testing-strategy.md
    ├── installation.md
    └── known-limitations.md
```

The agent may add, remove or rename files when research establishes a better organization. However, each research topic must remain independently documented.

Every research document should contain:

1. Research objective.
2. Date of investigation.
3. System or software versions examined.
4. Technologies investigated.
5. Technical findings.
6. Advantages.
7. Disadvantages.
8. Compatibility findings.
9. Performance findings, if available.
10. Sources and direct URLs.
11. Final recommendation.
12. Unresolved questions.

Clearly distinguish measured results from estimates, assumptions and third-party claims.

Do not fabricate benchmark results or claim a technology was tested when it was only researched.

Include source publication or release dates where available. Revisit time-sensitive findings before implementation.

# 6. Technology Investigation

The following technologies are candidates, not predetermined choices.

## 6.1 Media playback

Investigate:

**MPV**

- Existing video playback engine.
- Hardware decoding.
- Codec support.
- Kitty, Sixel and other video output drivers.
- Performance and resource consumption.
- IPC capabilities.

**libmpv**

- Embedding MPV functionality.
- Playback control through an application API.
- Rendering integration.
- Event handling.
- Whether it provides a cleaner architecture than spawning MPV as a subprocess.

**FFmpeg**

- Codec support.
- Hardware acceleration.
- Stream handling.
- Media metadata.
- Whether direct FFmpeg integration provides any advantage.

Investigate other media engines if there are credible alternatives.

Do not rewrite a mature decoding engine without a compelling technical reason.

## 6.2 Terminal graphics

Investigate:

- Kitty Graphics Protocol.
- Kitty shared-memory image transfer.
- Kitty Unicode placeholder mode.
- Sixel.
- iTerm2 image protocol.
- Other relevant protocols.

Determine which protocol offers the best combination of:

- Actual pixel rendering.
- Frame update performance.
- Low CPU overhead.
- Low memory consumption.
- Compatibility.
- Resizing support.
- Cleanup and redraw reliability.

Investigate whether the terminal emulator can display animated or frequently updated images without severe flickering.

Test image transfer methods and frame-update strategies.

## 6.3 Hardware acceleration

The Intel UHD Graphics 620 is a key part of the performance investigation.

Investigate:

- Intel VA-API.
- Supported hardware decode profiles.
- H.264.
- HEVC.
- VP9.
- AV1.
- Software decoding fallbacks.
- FFmpeg hardware acceleration.
- MPV `hwdec=auto`.
- Whether hardware decoding can coexist with the selected terminal rendering method.

Do not assume that hardware decoding will automatically make terminal rendering fast.

The graphics transfer and terminal display stages may become the bottleneck even when decoding is hardware accelerated.

Benchmark the complete pipeline.

## 6.4 YouTube integration

Investigate:

**yt-dlp**

- YouTube search.
- Metadata extraction.
- Stream URL extraction.
- Format selection.
- Subtitle retrieval.
- Thumbnail retrieval.
- Playlist handling.
- Authentication requirements.
- API usage and update mechanisms.

Compare other actively maintained solutions where appropriate.

Do not scrape YouTube's web interface unnecessarily if a maintained extraction library already handles the required functionality.

The application should not download entire videos just to play them.

Prefer streaming selected formats.

Never bypass DRM, access restrictions or paid content controls.

## 6.5 Application language

Compare at least:

- Python.
- Rust.
- Go.
- Other credible options.

Evaluate:

- Runtime performance.
- Startup time.
- Memory consumption.
- TUI ecosystem.
- Media-player integration.
- Terminal graphics libraries.
- Development complexity.
- Packaging.
- Cross-platform potential.
- Long-term maintainability.

Do not choose a language simply because it is fashionable.

The final decision must be based on the architecture and the actual requirements.

## 6.6 TUI frameworks

Investigate suitable terminal UI libraries.

Potential starting points:

- Textual.
- Rich.
- prompt_toolkit.
- Ratatui.
- Bubble Tea.
- Other modern terminal UI frameworks.

Compare their rendering model, input handling, resizing, event loop, concurrency, image support and integration with media playback.

The chosen framework must not prevent the application from displaying video frames in the intended terminal region.

# 7. Product Experience

The application should have a clean, intentional interface.

It should feel like a terminal application designed for media consumption rather than a collection of shell commands.

## 7.1 Main interface

The main interface should provide:

- Search input.
- Search results.
- Video title.
- Channel name.
- Duration.
- Thumbnail where supported.
- Selected video information.
- Playback state.
- Keyboard shortcut hints.

Use a responsive layout that adapts to terminal dimensions.

Avoid clutter.

## 7.2 Search

Users should be able to:

- Search YouTube.
- Navigate results using arrow keys.
- Select a result.
- Open a video.
- Return to previous results.
- Search again without restarting the application.

Search should support reasonable loading states and error handling.

## 7.3 Playback

Playback should be integrated into the application.

Required controls:

| Action | Expected behavior |
|---|---|
| Space | Pause/resume |
| Left arrow | Seek backward |
| Right arrow | Seek forward |
| Up arrow | Increase volume |
| Down arrow | Decrease volume |
| M | Mute/unmute |
| Q | Return to search or exit playback |
| F | Toggle playback layout/fullscreen where supported |
| S | Subtitle selection |
| R | Resolution selection |
| H | Display keyboard shortcuts |

These are proposed defaults. Avoid conflicts with the chosen TUI framework and document the final mapping.

The playback area must support terminal resizing and clean restoration when playback ends.

## 7.4 Video quality

Provide an explicit quality selection interface.

Possible options:

- 144p.
- 240p.
- 360p.
- 480p.
- 720p.
- 1080p.
- Best available.

The application must only display formats that are actually available.

Quality selection should account for:

- Resolution.
- Codec.
- Frame rate.
- Video bitrate.
- Audio quality.
- Hardware decoding compatibility.
- Network conditions.

Allow the user to configure a preferred default quality.

Do not automatically select a high-resolution AV1 stream if it causes unacceptable playback performance.

The selection engine should consider the capabilities of the local hardware.

## 7.5 Audio-only playback

Provide an audio-only mode.

Requirements:

- No video rendering.
- Low resource consumption.
- Playback controls.
- Audio quality selection where available.
- Track information.
- Optional background playback while navigating other application screens.

## 7.6 Subtitles

Support:

- Available YouTube subtitles.
- Manual subtitle selection.
- Language selection.
- Subtitle enable/disable.
- Subtitle synchronization where supported by the playback engine.

Do not promise that every video has subtitles.

## 7.7 History and configuration

Support:

- Search history.
- Recently played videos.
- Preferred resolution.
- Preferred audio quality.
- Volume settings.
- Default playback mode.
- Rendering backend preference.
- Hardware decoding preference.

Use local storage.

Do not require user accounts, cloud synchronization, analytics or telemetry.

Do not store sensitive authentication credentials in plain-text configuration files.

# 8. Architecture Requirements

The architecture should be modular.

A possible conceptual design:

```text
                  termTube
                      |
              Application Core
                      |
          +-----------+-----------+
          |           |           |
       Search      Playback    Configuration
       Engine       Manager       Manager
          |           |           |
       yt-dlp      Media Engine   Local DB
                      |
              Video Rendering
                      |
             Terminal Graphics
                      |
              Terminal Emulator
```

This is a starting model, not a final architecture.

The agent must refine it after research.

## 8.1 Separation of responsibilities

Keep these responsibilities separate:

**Application interface**

Handles navigation, menus, layout and user interaction.

**Search engine**

Handles queries, metadata, results and thumbnails.

**Stream resolver**

Retrieves available formats and stream URLs.

**Playback manager**

Controls playback, position, volume, subtitles and state.

**Media engine**

Handles actual decoding and audio/video playback.

**Rendering backend**

Displays video frames in the terminal.

**Configuration manager**

Manages preferences and persistent settings.

**History manager**

Stores local search and playback history.

**Hardware capability detector**

Detects supported codecs, hardware decoders and terminal graphics capabilities.

## 8.2 Process management

If the application uses external processes:

- Manage their lifecycle carefully.
- Capture errors.
- Handle unexpected exits.
- Avoid orphan processes.
- Clean up temporary files.
- Restore terminal state on crashes and interruptions.
- Handle Ctrl+C and SIGTERM gracefully.
- Avoid blocking the UI while media operations are running.

Use asynchronous processing where appropriate.

## 8.3 Rendering isolation

The video renderer must not corrupt the TUI.

Investigate whether the selected graphics protocol supports a dedicated image region, image identifiers, deletion and replacement of frames.

The application should maintain a clear boundary between:

- Video rendering.
- Terminal UI rendering.
- Keyboard input.
- Playback state updates.

The interface must recover correctly after switching between search and playback.

# 9. Performance Requirements

Performance is a core product requirement, not a final optimization task.

Benchmark the application on the actual ThinkPad.

Measure:

- CPU utilization.
- Per-core CPU utilization.
- Memory consumption.
- GPU utilization where measurable.
- Playback startup time.
- Frame rate.
- Dropped frames.
- Rendering latency.
- Buffering behavior.
- Network throughput.
- Battery and power impact where practical.

Compare the following scenarios:

1. Normal MPV graphical playback.
2. MPV `tct` output.
3. MPV Kitty output.
4. Other discovered terminal rendering approaches.
5. Audio-only playback.
6. Hardware decoding enabled.
7. Hardware decoding disabled.
8. Different resolutions and codecs.

Use identical video samples and comparable conditions.

Record the exact commands, configuration, codec, resolution, frame rate and terminal emulator used.

### Performance goals

These are initial targets, not claims about current capability.

| Metric | Initial target |
|---|---|
| Application startup | Under 2 seconds on a warm start |
| Search interface | Responsive during background operations |
| Playback controls | Immediate response |
| Video rendering | Stable 30 FPS where source and hardware permit |
| CPU overhead | Significantly lower than the existing TCT experiment |
| Memory | No unexplained growth during extended playback |
| Terminal recovery | Reliable after playback ends |
| Quality selection | Works without restarting the application |

For video playback, benchmark multiple resolutions, including 360p, 480p and 720p.

1080p should be tested, but must not be treated as a guaranteed target on every codec and terminal.

The primary goal is stable playback at the best practical quality for the hardware.

# 10. Terminal Compatibility

The application must identify the active terminal emulator and its capabilities.

Do not assume that all terminals support the same graphics protocols.

If the current terminal does not support the preferred protocol, provide a clear explanation and recommend compatible alternatives.

Investigate terminals such as:

- Kitty.
- WezTerm.
- Ghostty.
- Konsole.
- GNOME Terminal.
- Ptyxis.
- Other relevant Linux terminal emulators.

The application should support multiple rendering backends when practical.

Proposed backend priority:

1. Best supported native graphics protocol.
2. Alternative supported graphics protocol.
3. Optional lower-quality terminal renderer.
4. Audio-only playback.

The fallback must be explicit.

Do not silently switch from actual video to a blurry character-based renderer.

# 11. Error Handling

The application should gracefully handle:

- Network disconnection.
- YouTube extraction failures.
- Unavailable videos.
- Age restrictions.
- Unavailable formats.
- Expired stream URLs.
- Unsupported codecs.
- Missing media engines.
- Missing terminal graphics support.
- Hardware decoding failures.
- Terminal resizing.
- Playback engine crashes.
- Interrupted playback.

Display understandable messages rather than raw stack traces.

Provide diagnostic logs when troubleshooting is necessary.

Do not expose authentication credentials or private tokens in logs.

# 12. Security and Privacy

The application should be local-first.

Requirements:

- No analytics.
- No telemetry.
- No unnecessary network requests.
- No automatic background downloads.
- No arbitrary shell execution from search results.
- No unsafe evaluation of metadata.
- No storing credentials in plain text.
- Validate external process arguments.
- Keep dependencies minimal.
- Audit dependency licenses.
- Respect applicable platform terms and content restrictions.

# 13. Proposed Repository Structure

The final structure should reflect the selected language and architecture.

A possible starting point:

```text
termTube/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── pyproject.toml
├── .gitignore
│
├── doc/
│   ├── README.md
│   ├── research/
│   ├── architecture/
│   ├── benchmarks/
│   └── implementation/
│
├── src/
│   └── termtube/
│       ├── __init__.py
│       ├── main.py
│       ├── app/
│       ├── ui/
│       ├── search/
│       ├── extraction/
│       ├── playback/
│       ├── rendering/
│       ├── hardware/
│       ├── config/
│       ├── history/
│       └── utils/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── playback/
│   ├── rendering/
│   └── performance/
│
├── scripts/
│
└── assets/
```

If Rust, Go or another language is selected, adapt the structure accordingly.

Do not force Python into the project if research establishes that another language provides a materially better architecture.

# 14. Development Roadmap

Development should happen in phases.

Do not attempt to implement everything simultaneously.

## Phase 0: Discovery and Research

Tasks:

- Inspect the local system.
- Identify the terminal emulator.
- Test graphics protocol support.
- Investigate MPV and libmpv.
- Investigate hardware decoding.
- Research alternatives.
- Audit dependencies.
- Create all research documents.
- Establish the benchmark methodology.

Deliverables:

- Completed `doc/research/`.
- Initial architecture proposal.
- Technology comparison.
- Documented system capabilities.
- Recommended technology stack.

**Exit condition:** There is a technically justified implementation plan.

## Phase 1: Rendering Proof of Concept

This is the most important technical milestone.

Before building the interface, prove that actual video can be displayed inside the user's terminal.

Build small independent prototypes to test:

- Kitty graphics output.
- Sixel output where supported.
- MPV integration.
- Hardware decoding.
- Frame updates.
- Terminal resizing.
- CPU and memory consumption.

Use real YouTube streams and local video samples.

Compare the results.

**Exit condition:** At least one rendering path provides genuinely usable in-terminal video playback, with measured performance and documented limitations.

If no acceptable rendering path works in the existing terminal, investigate whether using a different terminal emulator is necessary.

Do not hide this limitation.

## Phase 2: Core Playback Engine

Implement:

- Stream extraction.
- Media engine integration.
- Play and pause.
- Seeking.
- Volume.
- Audio-only mode.
- Resolution selection.
- Subtitle selection.
- Playback state management.

**Exit condition:** The playback system works reliably without depending on the complete TUI.

## Phase 3: Terminal Interface

Implement:

- Main screen.
- Search.
- Result navigation.
- Video metadata.
- Thumbnail display.
- Playback screen.
- Keyboard shortcuts.
- Loading states.
- Error states.

**Exit condition:** The user can search, select and play a video without leaving the terminal.

## Phase 4: Application Features

Implement:

- Search history.
- Recently played.
- Persistent configuration.
- Quality preferences.
- Backend selection.
- Better error messages.
- Playback recovery.

## Phase 5: Performance Engineering

Profile the complete application.

Investigate:

- CPU bottlenecks.
- Frame transfer overhead.
- Memory allocations.
- Decoder configuration.
- Hardware acceleration.
- Network buffering.
- Terminal redraw behavior.

Optimize based on evidence.

Do not add unnecessary caching or concurrency without measurements.

## Phase 6: Testing and Reliability

Test:

- Short videos.
- Long videos.
- High-resolution videos.
- Different codecs.
- Audio-only playback.
- Subtitles.
- Network failures.
- Terminal resizing.
- Application interruptions.
- Repeated playback.
- Extended playback sessions.

Ensure the terminal is restored correctly after every test.

## Phase 7: Packaging and Release

Provide:

- Installation instructions.
- Fedora installation support.
- Dependency checks.
- Configuration documentation.
- Uninstallation instructions.
- Troubleshooting guide.
- Release notes.

The application should be installable without requiring the user to manually modify multiple system configuration files.

# 15. Testing and Acceptance Criteria

The project is not considered complete just because a video plays.

It must pass the following acceptance criteria.

**Rendering**

- Actual video frames are displayed inside the terminal.
- No separate graphical video window is opened.
- No character-based mosaic is used as the primary video renderer.
- Video resizing works.
- The terminal is restored after playback.

**Playback**

- Search results can be selected and played.
- Pause and resume work.
- Seeking works.
- Volume controls work.
- Resolution selection works where formats are available.
- Audio-only playback works.
- Subtitles work where available.

**Performance**

- CPU usage is benchmarked.
- Hardware decoding is investigated and tested.
- The selected rendering approach is justified by measured results.
- Long playback does not cause uncontrolled memory growth.
- The application does not freeze during search or metadata retrieval.

**Reliability**

- Errors are handled gracefully.
- The application can recover from failed playback.
- Interruptions do not leave the terminal unusable.
- External processes are cleaned up.
- Search and playback can be repeated.

**Documentation**

- Research is documented in individual Markdown files.
- Architecture decisions are documented.
- Benchmarks are reproducible.
- Installation and troubleshooting are documented.

# 16. Development Rules for the Coding Agent

Follow these rules throughout development.

1. Research before making major architectural decisions.
2. Inspect the local system before assuming capabilities.
3. Verify current documentation before relying on APIs.
4. Prefer maintained libraries and established media engines.
5. Benchmark competing approaches before selecting the final renderer.
6. Do not invent benchmark results.
7. Do not install or remove system packages without approval.
8. Do not overwrite existing user configurations.
9. Do not introduce unnecessary dependencies.
10. Keep modules small and responsibilities clear.
11. Write tests for important components.
12. Keep research and architecture documentation updated.
13. Document every significant architectural decision.
14. Record known limitations honestly.
15. Do not sacrifice reliability for visual effects.
16. Do not claim a feature works until it has been tested.
17. Do not silently fall back to an inferior rendering method.
18. Do not make changes outside the project directory unless explicitly authorized.

When a major technical decision is made, add an Architecture Decision Record (ADR) under:

```text
doc/architecture/architecture-decisions.md
```

Record the problem, alternatives, evidence, decision and consequences.

# 17. First Assignment to the Agent

Do not begin implementing the complete application immediately.

Your first assignment is to execute Phase 0.

Work in the following order:

1. Inspect the user's computer and development environment.
2. Identify the active terminal emulator and determine its actual graphics capabilities.
3. Inspect MPV, FFmpeg, yt-dlp and available hardware acceleration.
4. Research alternative rendering protocols and media engines.
5. Investigate comparable open-source terminal media applications.
6. Compare programming languages and TUI frameworks.
7. Build small rendering experiments if necessary to validate research findings.
8. Benchmark the available approaches on the actual hardware.
9. Create the research documentation in the project's `doc/` directory.
10. Produce a final technology recommendation and implementation plan.

Do not stop after finding that MPV supports Kitty graphics.

Investigate whether the terminal supports it, whether the complete rendering pipeline performs well, and whether another implementation would be faster.

The agent should be proactive in discovering better solutions.

If a new project, library or technique is discovered during research, investigate it and document it in its own Markdown file where it merits a separate research topic.

At the end of Phase 0, produce:

- `doc/README.md`
- Individual research reports.
- System environment report.
- Technology comparison.
- Architecture proposal.
- Benchmark results.
- Implementation roadmap.
- List of unresolved technical risks.

Then present the findings and recommended architecture before proceeding with the full implementation.

# 18. Definition of Success

termTube succeeds when a user can open an ordinary terminal tab, launch the application, search YouTube, select a video and watch it directly inside that same terminal tab.

The experience should be responsive, visually clear, controllable through the keyboard and efficient enough to run on the target ThinkPad.

It should feel like a real application rather than a terminal experiment.

Most importantly, the architecture must be based on verified technical findings, not assumptions.

**Build for actual performance. Measure everything that matters. Document what is learned. Never pretend something works when it does not.**

---

# Initial Research References

These are starting points, not an exhaustive research list. Verify current documentation and versions before implementation.

1. MPV manual: https://mpv.io/manual/stable/
2. MPV source repository: https://github.com/mpv-player/mpv
3. MPV video output documentation: https://github.com/mpv-player/mpv/blob/master/DOCS/man/vo.rst
4. yt-dlp repository: https://github.com/yt-dlp/yt-dlp
5. yt-dlp documentation: https://github.com/yt-dlp/yt-dlp#usage-and-options
6. FFmpeg documentation: https://ffmpeg.org/documentation.html
7. Kitty graphics protocol: https://sw.kovidgoyal.net/kitty/graphics-protocol/
8. Intel media driver: https://github.com/intel/media-driver
9. VA-API documentation: https://github.com/intel/libva
10. Ratatui: https://ratatui.rs/
11. Textual: https://textual.textualize.io/
12. Bubble Tea: https://github.com/charmbracelet/bubbletea
13. WezTerm: https://wezterm.org/
14. Ghostty: https://ghostty.org/

End of specification.
