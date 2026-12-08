# Third-party components and tools

Version 1.0, 8 December 2026. Required by Appendix 1, section 10.2 of the FEI Diploma Guideline
("authorship, third-party component and tool-use declarations").

## Software the system depends on

| Component | Used for | License / terms |
| --- | --- | --- |
| Autodesk 3ds Max 2024 / 2026 | Source modelling, host of the JK3DVR plugin | Autodesk education license |
| Corona Renderer 11 | Lights and materials in the source scene | Chaos license |
| Unreal Engine 5.8.4 | VR application, headless build | Epic Games EULA (royalty only above USD 1 million revenue) |
| Datasmith Exporter / Importer | Transfer from 3ds Max to Unreal | Part of Unreal Engine terms |
| OpenXR, PICO Connect, SteamVR | Headset connection | Vendor terms |
| Unreal VR Template | Base VR pawn, teleport | Unreal Engine terms |
| PySide2 / PySide6 | 3ds Max panel UI | LGPL v3 (bundled with 3ds Max) |
| FastAPI, Pydantic, SQLAlchemy, Uvicorn | AI Gateway | MIT / BSD |
| PostgreSQL 16 | Database | PostgreSQL License |
| Docker, Docker Compose | Deployment | Apache 2.0 |
| pytest | Automated tests | MIT |
| faster-whisper (Whisper "small" model) | Offline speech recognition | MIT |
| Ollama + Qwen2.5 7B | Offline answers of the guide | MIT (Ollama); Qwen license (Apache 2.0 for this size) |
| Anthropic Claude API | Online answers of the guide | Anthropic commercial terms |
| sounddevice, NumPy, requests | Microphone, audio, HTTP in the ask service | MIT / BSD / Apache 2.0 |
| Windows Speech (SAPI) voices Irina, Zira | Offline voice of the guide | Part of Windows |
| edge-tts | Neural voices in the AI Gateway when `TTS_PROVIDER=edge` (needs internet) | GPL v3 (to review before sale; offline SAPI voices are the alternative) |
| FloorGenerator (3ds Max) | Floor modelling in the pilot scene | Free version |

Versions are listed in `backend/requirements.txt` and in `plugins/unreal/JK3DPrepareVR/JK3DPrepareVR.uplugin`.
Licenses must be checked again before the patent application and any sale of the plugin.

## Assets

| Asset | Source |
| --- | --- |
| Apartment model and materials | Made by the author in 3ds Max (own JK3DStudio project) |
| Robot guide model | Built from primitives in Unreal and Blender after the author's own reference image |
| Promo video scenes | Generated in Google Flow (Veo, Nano Banana) from the author's prompts and frames |

## AI tools used in development

Claude (Anthropic) was used for research, drafting, code and debugging; Google Flow for promo images and video.
What the AI did and what the author did is described per stage in the Authorship and AI-use declaration
("Ориг-диклорация 01"). The author reviewed, tested in the headset and is responsible for all results.
