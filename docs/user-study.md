# User study plan

Version 1.0, 8 December 2026. Answers RQ1 and RQ3 from [requirements.md](requirements.md) and the guideline
rule that "a supervisor demo is not user evaluation" (Appendix 1, section 8.2).
Planned for February–March 2027, so results are ready for the second pre-defense in April.

## 1. Participants

| Group | Number | Who | What they test |
| --- | --- | --- | --- |
| A. Designers | 5 | Interior designers from Bishkek studios who work in 3ds Max | Preparing a project with JK3DVR (RQ1, NFR-08) |
| B. Clients | 5–10 | People who are planning or recently made a renovation, without design training | The VR presentation compared with renders and a 360° panorama (RQ3) |

Exclusion: people with epilepsy or strong motion sickness; children under 18.

## 2. Ethics and consent

- Each participant signs a short consent form (section 6) before the session.
- Participation is voluntary; a participant can stop at any moment, including in the headset.
- No names in the results: participants get codes (D1…D5, C1…C10). No video of faces.
- Seated mode and short sessions (≤ 15 minutes in the headset) to reduce motion sickness.
- The supervisor is informed; if the university requires ethics approval, it is requested before February.

## 3. Procedure

**Designers (≈ 45 minutes each).**
1. 15-minute introduction to the naming standard and the JK3DVR panel.
2. Task: prepare a test apartment (3 rooms, unfamiliar to the designer) from scan to "Export to VR".
3. Measured: time to a working build, number of manual corrections, errors that needed help.
4. Short interview and questionnaire (section 5, part D).

**Clients (≈ 30 minutes each).**
1. Look at 4 renders and a 360° panorama of the same apartment (5 minutes). Answer: estimate the area of the
   living room and the ceiling height; rate how well you imagine the space (1–5).
2. Walk through the same apartment in VR with the guide (10 minutes): open doors, change light and time of day,
   ask the guide one question.
3. Answer the same estimates again and the questionnaire (section 5, parts C).

Order is swapped for half of the clients (VR first) to reduce learning effects.

## 4. Measures

| Measure | Question | Target |
| --- | --- | --- |
| Preparation time | RQ1 | ≤ 30 minutes for a 3-room apartment (build time excluded) |
| Manual corrections | RQ1 | ≤ 5 per project |
| Area estimate error, renders vs VR | RQ3 | Smaller error after VR |
| Confidence in imagining the space (1–5), renders vs VR | RQ3 | Higher after VR |
| System Usability Scale (SUS) for designers | NFR-08 | ≥ 68 |
| Simulator sickness (short form, 0–3 per symptom) | Safety | No participant above "moderate" |
| Guide answers judged correct by the designer | RQ2 | 100 % of numbers correct |

With 5–10 people per group, results are reported as numbers per participant, medians and ranges; no claims of
statistical significance.

## 5. Questionnaire

**C. Clients** (1 = strongly disagree, 5 = strongly agree)
1. After the renders/panorama I understand how big the rooms are.
2. After VR I understand how big the rooms are.
3. Opening doors and furniture helped me check the layout.
4. Changing the light helped me choose the light temperature.
5. The guide's explanations were clear and correct.
6. I would like to see my own future apartment this way before renovation.
7. I felt discomfort (dizziness, nausea) in the headset. (1 = none, 5 = strong)
8. Open question: what was missing or confusing?

**D. Designers**
1. SUS, 10 standard items.
2. The naming standard is easy to follow in my usual work.
3. I trust the automatic detection of doors and lights.
4. I would offer VR presentations to my clients as a service. If yes, at what price?
5. Would you pay extra for the AI Guide add-on? (yes / no / depends on price)
6. Open question: what would stop you from using JK3DVR?

## 6. Consent form (short)

> I agree to take part in testing JK3DStudio VR for the diploma project of Kiyalbek kyzy Jasmina
> (Ala-Too International University). I understand that I can stop at any time, that my answers are anonymous,
> and that no recordings of my face or voice are kept. I have no known epilepsy and will tell the researcher if I
> feel unwell in the headset.
> Name, signature, date.

## 7. Outputs

- Table of results per participant (anonymous) in `docs/results/` and in Section 4 of the thesis.
- Letters from participating studios about interest in the tool; these also support Section 5 (Application).
