# JK3DStudio VR: research questions and requirements

Version 1.0, 8 December 2026. Follows Appendix 1 of the FEI Diploma Guideline (sections 3 and 4).
The system must be complete by April 2027, before the patent application.

Status: **Done** works in the current build; **Partial** exists but not all acceptance criteria are met;
**Planned** is scheduled before April 2027.

## 0. Product editions

Decision of 8 December 2026:

| Edition | Contents | AI cost |
| --- | --- | --- |
| **JK3DVR Base** | 3ds Max plugin, automatic VR build, walking, openings, light and time of day, passport | No AI calls |
| **AI Guide add-on** (paid extra) | Robot guide, room lines in RU/EN, voice questions, speech generation and Fact Guard in the AI Gateway | Paid cloud AI (LLM, speech) is covered by the add-on price |

The add-on is switched on by the designer's license; usage of cloud AI is counted per designer so the
add-on price can be set from real costs. The offline model keeps the guide working without internet.

## 1. Research questions

**RQ1 (main).** Can a 3ds Max interior project be turned into an interactive, true-scale VR presentation
automatically in under 30 minutes, compared with several days of manual work in Unreal Engine?

**RQ2.** Does restricting the AI guide to facts from a designer-approved project passport (Fact Guard)
remove invented numbers from the guide's speech?

**RQ3.** Do clients judge room size and layout more confidently in the VR presentation than from renders
and 360° panoramas?

| Question | Evidence | Measure |
| --- | --- | --- |
| RQ1 | Timed runs of the JK3DVR pipeline on at least 3 different apartments | Minutes from "Export to VR" to a working .exe; share of doors, lights and rooms found without manual fixes |
| RQ2 | Automated tests + review of all generated guide texts | Number of unsupported numbers that reach the client (target 0) |
| RQ3 | User study with 5–10 designers and clients, questionnaire | Self-rated confidence (1–5) after renders vs after VR; comments |

## 2. Stakeholders

| Stakeholder | Role | Main need |
| --- | --- | --- |
| Interior designer | Prepares the project in 3ds Max, runs the show | Fast preparation without learning Unreal; control over what the guide says |
| Client (apartment owner) | Wears the headset | Feel the real size of rooms before renovation; open doors, change light |
| Client's family | Watches on a second screen | See what the client sees |
| Builders | Optional viewers | See where items go and at what height |
| AI service providers | External systems | Claude API (online answers), Ollama (offline), Whisper (speech recognition) |

## 3. Functional requirements

Priority: **M** must, **S** should, **C** could (MoSCoW).

| ID | Requirement | Priority | Acceptance criterion | Status |
| --- | --- | --- | --- | --- |
| FR-01 | The 3ds Max plugin scans the scene and finds rooms by floor objects `ROOM_<NAME>_FLOOR`, with area and ceiling height | M | All rooms of the test apartment found; area within ±1% of manual measure | Done |
| FR-02 | The plugin finds openings (doors, windows, partitions, fronts, drawers) and their opening type from the naming standard | M | All 6 openings of the test apartment found, no false openings | Done |
| FR-03 | The designer can correct any detected object by hand (add, remove, change type, split into parts) | M | Manual change is saved in the settings file and used by the build | Done |
| FR-04 | The plugin finds all lights by name and groups them by room and scenario | M | 49 of 49 lights found in the test apartment | Done |
| FR-05 | The designer sets colour temperature (any K), brightness and time-of-day scenarios with a preview in 3ds Max | M | Preview changes the scene and "Restore" returns exact original values | Done |
| FR-06 | The project passport is filled automatically from the scene; the designer edits and approves it | M | Export is blocked until the passport is approved; any edit removes approval | Done |
| FR-07 | One "Export to VR" button builds the VR application in the background (Datasmith → Unreal → .exe) | M | Packaged .exe runs without opening the Unreal editor | Done |
| FR-08 | A universal JK3D VR Player opens any exported project without a new build | S | Player loads a second apartment without recompiling | Planned |
| FR-09 | In VR the client walks at real scale (stick, teleport, physical walking); walls and furniture block movement | M | No passing through walls in a 10-minute walk test | Done |
| FR-10 | The client opens doors and furniture with either controller | M | Every opening works from both sides with left and right hand | Done (trigger); grab-the-handle version Planned |
| FR-11 | The client changes light per room (on/off, warm/neutral/cold) and the sun (morning → evening) from the VR menu | M | Each room remembers its own setting | Done |
| FR-12 | Wall switches control light scenarios per room | S | Each switch key cycles its scenarios | Planned |
| FR-13 | *(AI Guide add-on)* The guide robot greets the client and speaks an approved line in each room, in Russian or English | M | All 6 room zones play their line once per visit | Done |
| FR-14 | *(AI Guide add-on)* The client asks the guide questions by voice; the guide answers only about the interior and its strong sides | M | Off-topic questions (prices, politics) get a polite refusal | Done |
| FR-15 | *(AI Guide add-on)* The guide works offline (local model and passport answers) | M | Answers with the network disconnected | Done |
| FR-16 | Fact Guard rejects any number in guide speech that is not in the approved passport | M | Automated tests pass; 0 unsupported numbers in exported texts | Done |
| FR-17 | The designer approves every generated speech text before audio is produced | M | TTS endpoint refuses unapproved speech | Done |
| FR-18 | Finish variants (A/B/C) can be switched in VR | S | Client switches variants from the menu | Partial (set up in 3ds Max and build; menu button Planned) |
| FR-19 | The designer sees the client's view on the laptop and a second screen | S | Mirror view on HDMI screen during a show | Planned |
| FR-20 | After the show the designer gets a report (rooms visited, questions asked) | C | Report file created per show | Planned |
| FR-21 | Collision check: the plugin warns when an opening door or front hits furniture or a light | S | Known test case (cabinet vs ceiling light) is reported | Planned |
| FR-22 | The VR build works fully without the AI Guide add-on (no robot, no AI calls) | M | Base build passes all walk, opening and light tests with the guide disabled | Planned |
| FR-23 | The AI Guide add-on is enabled only for designers with an active add-on license; the check works offline for a limited grace period | M | Without license the guide tab is locked and the AI Gateway answers 402 | Partial (AI Gateway done; lock in the 3ds Max plugin Planned) |
| FR-24 | The AI Gateway counts cloud AI usage per designer (requests, tokens, audio seconds) | M | Monthly usage report per designer matches provider billing within 5% | Partial (requests and characters counted; tokens and audio seconds Planned) |

## 4. Non-functional requirements

| ID | Quality | Target | How it is measured | Status |
| --- | --- | --- | --- | --- |
| NFR-01 | Performance | ≥ 72 FPS in the headset, 90 FPS desirable | Unreal `stat fps` during a scripted walk through all rooms | Partial (measured in editor; headset measurement Planned) |
| NFR-02 | Preparation time | Scan + settings + export ≤ 30 minutes for a 2–3 room apartment (build time excluded) | Timed runs, RQ1 | Partial (export 57 s, build 13 min measured; full timed runs Planned) |
| NFR-03 | Guide latency | Voice answer starts within 4 s offline after model warm-up | Log timestamps in `ask_log.txt` | Done (1–4 s measured) |
| NFR-04 | Correctness of facts | 0 unsupported numbers reach the client | RQ2, Fact Guard tests | Done for scripted lines |
| NFR-05 | Reliability | The show runs without internet; online LLM failure falls back to offline in < 5 s | Network-off test | Done |
| NFR-06 | Security | All API endpoints except `/health` require a key; designers see only own projects; secrets never in Git (CI secret scan) | Tests `test_requests_without_key_are_rejected`; secret scan before each push | Done |
| NFR-07 | Privacy | Client voice is processed on the laptop; neither audio nor question text is stored after the answer | Code review of `services/ask` (audio only in memory; `log_questions` off by default) | Done |
| NFR-08 | Usability | A designer who knows 3ds Max prepares a project after a 15-minute introduction | User study | Planned |
| NFR-09 | Accessibility | Both hands supported; sitting mode with stick movement; RU/EN; eye height adjustable | Checklist in `docs/accessibility.md` | Partial |
| NFR-10 | Maintainability | Settings file has a schema version; old files migrate automatically | Load a v1 settings file in v0.3 | Done |
| NFR-11 | Portability | 3ds Max 2024 and 2026 | Plugin opens in both | Done |
| NFR-12 | Recoverability | Original .max file is never changed; work goes on a copy | Plugin export from a copy | Done |

## 5. Traceability

Requirement → component → evidence (test or check) → result.

| Req. | Component | Evidence | Result |
| --- | --- | --- | --- |
| FR-01, FR-02, FR-04 | `plugins/3dsmax/JK3DVR/jk3d_vr/scan_max.py` | Scan of `Apartment_VR_v2.max` (work log 04.12) | 5 rooms, 6 openings, 49 lights |
| FR-03 | `jk3d_vr/ui.py`, `model.py` | Split test object into `_P1`, `_P2`; Ctrl+Z | Passed |
| FR-05 | `jk3d_vr/lighting_preview.py` | 2700 K / 80% applied, restored to 5500 K / 50 | Passed |
| FR-06 | `jk3d_vr/ui.py` (passport tab); backend `routers/projects.py` | `test_approve_blocked_by_empty_required_field`, `test_passport_change_resets_approval` | Passed |
| FR-07 | `jk3d_vr/export.py`, `plugins/unreal/JK3DPrepareVR/.../jk3d_build.py` | Build log 04.12: 736 actors, 12 steps, 0 errors; BUILD SUCCESSFUL 12 min 57 s | Passed |
| FR-09, FR-10 | `jk3d_prepare/openings.py`, `nav.py`, `BP_MovablePart` | Headset tests 19–26.11 | Passed (manual) |
| FR-11 | `unreal/Scripts/jk3d_lighting.py`, VR menu widget | Headset test | Passed (manual) |
| FR-13 | `BP_JK3D_RoomZone`, `jk3d_language.py`, `jk3d_guide_texts.json` | PIE test 26.11: greeting → room line | Passed (manual) |
| FR-14, FR-15 | `services/ask/ask_service.py`, `unreal/Scripts/jk3d_ask.py` | Price and district questions refused; offline answers 1–4 s | Passed (manual) |
| FR-16 | `backend/app/factguard.py` | 9 unit tests in `test_factguard.py`; `test_hallucinated_number_is_rejected` | Passed |
| FR-17 | `backend/app/routers/speech.py` | `test_speech_blocked_until_approved`, `test_full_flow_speech_tts_export` | Passed |
| FR-23, FR-24 | `backend/app/security.py`, `routers/admin.py` | 8 tests in `test_designers.py` (add-on 402, expiry, isolation, key hashing, rotation, usage) | Passed |
| NFR-06 | `backend/app/security.py` | `test_health_needs_no_key`, `test_requests_without_key_are_rejected` | Passed |

Rows marked "manual" will get recorded test protocols (steps, expected, actual) in `docs/testing.md`.
Planned requirements get rows here when they are implemented.
