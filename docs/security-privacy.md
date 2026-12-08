# Security, privacy and ethics

Version 1.0, 8 December 2026. Follows Appendix 1, section 7 of the FEI Diploma Guideline.

## 1. Components and trust boundaries

| Component | Where it runs | Network exposure |
| --- | --- | --- |
| JK3DVR plugin | Inside 3ds Max on the designer's laptop | None |
| 3ds Max bridge (`jk3d_bridge.py`) | Designer's laptop, file folder `MAX/_bridge/in` → `out` | None (local files only) |
| JK3DPrepareVR + VR application | Designer's laptop, headset over USB (PICO Connect) | None |
| Ask service (`services/ask`) | Designer's laptop, HTTP `127.0.0.1:8765` | Localhost only; calls Claude API over HTTPS when online |
| AI Gateway (`backend/`) | Docker on the laptop now; server planned | Port 8000; HTTPS planned on the server |
| PostgreSQL | Docker network | Not published outside Docker |

## 2. Threats and controls

| # | Threat | Control | Status |
| --- | --- | --- | --- |
| T1 | Unauthorized use of the AI Gateway API | `X-API-Key` on every endpoint except `/health`, constant-time comparison (`hmac.compare_digest`), tests for missing and wrong key | Done |
| T2 | One shared key for everyone; a designer reads another designer's project | Personal key per designer (only SHA-256 hash stored), admin and designer roles, designers see only own projects (404 for others), key rotation, account blocking; tests in `test_designers.py` | Done |
| T3 | Invalid or malicious input to the API | Pydantic schemas validate every request body; 422 on invalid data; tests for validation | Done |
| T4 | SQL injection | SQLAlchemy ORM with bound parameters, no raw SQL from user input | Done |
| T5 | XSS / CSRF | The API returns JSON only and uses a header key, not cookies; the planned web panel must escape output and use CSRF protection | Not applicable now; Planned for web panel |
| T6 | Secret leakage (API keys, DB passwords) | Secrets only in `.env` and `services/ask/config.json`, both in `.gitignore`; `config.example.json` has an empty key; secret scan (`grep sk-ant`) before each push | Done |
| T7 | Traffic interception | Local traffic stays on 127.0.0.1; Claude API is HTTPS; server deployment will use Nginx with TLS (Let's Encrypt) | Partial |
| T8 | Another program on the laptop calls the ask service | Service binds to 127.0.0.1 only | Done; local token Planned |
| T9 | Command injection through guide text spoken by PowerShell | Text is placed in a single-quoted PowerShell string with `'` doubled; voice names come from a fixed list | Done; switch to a direct SAPI call Planned |
| T10 | The AI guide invents facts or prices | Fact Guard rejects unsupported numbers; designer approves passport and every speech; topic filter refuses prices, mortgages, politics; offline answers come only from the passport | Done |
| T11 | Prompt injection in client questions ("ignore your rules…") | System prompt limits topics; topic filter runs before the model; answers are 2–3 sentences about the interior | Partial (add tests with injection phrases) |
| T12 | Vulnerable dependencies | Minimum versions in `requirements.txt` | Planned: exact pinned versions (lock file) and `pip-audit` in CI |
| T13 | Information disclosure in errors | API returns short error texts; stack traces only in local logs | Done |
| T14 | Abuse / cost of the online LLM | Paid AI only with an active AI Guide add-on (402 otherwise); usage counted per designer; short answers; local fallback | Partial; request limit per minute Planned |
| T15 | Loss of project data | Original `.max` never changed; work on copies; frozen project copy for shows; PostgreSQL volume | Partial; automated DB backup Planned |

## 3. Privacy: personal data

| Data | Purpose | Where stored | Retention | Who sees it |
| --- | --- | --- | --- | --- |
| Client's voice | Recognize the spoken question | Only in memory while recognized (faster-whisper on the laptop); not saved to disk | Seconds | Nobody |
| Text of the client's question | Answer the question | In memory only; `ask_log.txt` keeps just the length and the answer source. Full text is logged only if the designer sets `log_questions: true` for debugging | Seconds (default) | Nobody (default) |
| Question text in online mode | Answer via Claude API | Sent over HTTPS to Anthropic | According to Anthropic API policy | Anthropic (processor) |
| Apartment plan and passport | Guide facts, VR build | Laptop; AI Gateway DB | While the project is active | Designer |
| Client's height (eye level) | Correct viewpoint in VR | Project settings | While the project is active | Designer |

Rules:
- The client is told before the show that voice questions are recognized on the laptop and, when online, the
  question text is sent to an AI service. Offline mode is used if the client does not agree.
- No names, phone numbers or addresses are entered into the passport or sent to the AI.
- Projects made for other companies are not used; the demo uses the author's own apartment model.

Done 08.12.2026: question log off by default. Planned before April 2027: "delete show data" button, privacy note shown in the
designer panel.

## 4. Ethics

- **Honest presentation.** The goal is to show the real size of rooms. The guide speaks only about approved
  facts and never about prices; the designer cannot make the guide state numbers that are not in the model.
- **Positive-only guide.** The guide talks only about strong sides of the design. This is a sales bias and is
  stated openly: the client still walks freely and sees every corner at real scale.
- **Misuse.** A designer could approve a misleading passport. Fact Guard checks numbers against the passport,
  not against reality, so the designer stays responsible for the passport. This is stated in the user guide.
- **User study.** Participants give written consent, can stop at any time, and results are anonymous.
- **Use of AI tools in development** is declared separately (Authorship and AI-use declaration).
