# Accessibility

Version 1.0, 8 December 2026. Follows Appendix 1, section 7 of the FEI Diploma Guideline.
The main client is a VR application, so web checks (keyboard focus, contrast, alt text) apply to the planned
web panel and to the 3ds Max panel; for VR, comfort and motor access matter most.

## VR application (client)

| Need | What the system does | Status |
| --- | --- | --- |
| Left-handed users | Doors, menu and laser work from either controller | Done |
| Little free space at home, or the client sits | Smooth movement with the stick and teleport, not only physical walking | Done |
| Different heights | Eye height set by the designer or taken from the headset | Done |
| Motion sickness | Teleport available; turning with the right stick | Done; snap turning and vignette while moving Planned |
| Language | Guide and menu in Russian and English; more languages can be added in the plugin | Done |
| Reading the guide's text | Text stays at least 3 s, never hidden by walls; voice duplicates the text | Done |
| Hearing | Every voice line is also shown as text | Done |
| Eye comfort | Menu laser colour softened after headset tests | Done |
| Control without the headset | Designer controls light and time of day from the laptop keys | Done |

## 3ds Max panel (designer)

| Need | Status |
| --- | --- |
| Clear labels on every field, errors in plain words ("Texture not found: …") | Done |
| Required passport fields marked; export explains why it is blocked | Done |
| Works with the 3ds Max interface scaling | To check |

## Known limitations

- Blind users cannot use the VR presentation; the passport can be given as a text document instead.
- People who cannot use hand controllers can only watch the mirrored view; voice commands for doors and light are
  not planned before April 2027.
- Kyrgyz voice is not included yet (no good offline voice found); planned as a later update.
- The planned web panel will be checked against WCAG 2.1 AA (keyboard, contrast, form labels, error messages).
