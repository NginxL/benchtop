# Third-party software

Benchtop's own code is MIT licensed (see LICENSE). Release builds include the following.

| Component | License | Notes |
| --- | --- | --- |
| [FFmpeg](https://ffmpeg.org) (`ffmpeg`, `ffprobe`) | GPL v3 (these builds include libx264) | Shipped as separate programs that Benchtop runs. Source: https://ffmpeg.org/download.html. Windows and Linux builds from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds); macOS builds from [ffmpeg.martin-riedl.de](https://ffmpeg.martin-riedl.de). Each build's exact source is linked from those pages. |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | Filler-word engine. |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2) | MIT | Used by faster-whisper. |
| Whisper `base.en` model (via Systran's CTranslate2 conversion) | MIT | Downloaded on request, not bundled. |
| [pywebview](https://github.com/r0x0r/pywebview) | BSD-3-Clause | App window. |
| [Outfit](https://github.com/Outfitio/Outfit-Fonts) | SIL OFL 1.1 | `benchtop/ui/fonts/OFL-Outfit.txt` |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) | SIL OFL 1.1 | `benchtop/ui/fonts/OFL-JetBrainsMono.txt` |
| Python runtime (bundled by PyInstaller) | PSF License | |

DaVinci Resolve and Blackmagic Design are trademarks of Blackmagic Design Pty Ltd. Benchtop talks to Resolve only through its documented scripting API and standard interchange files.
