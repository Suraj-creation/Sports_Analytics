# Revision verification

## 12 December 2026 · Motion studies

Source review only. The public frontend was opened locally. No tests, builds, device matrix, performance measurements or deployment checks were run. The following historical results apply only to the earlier one-page version.

## 29 October 2026 · Archived one-page report

29 October 2026. Revised source: C:/Users/Govin/Desktop/Badminton_analytics/client-website. This revision was completed locally; no remote GPU operation or deployment was performed.

## Automated checks

- **npm test: 38 passed, 0 failed.** Pure analytics totals, unknown retention, within-rally transitions, evidence IDs, deterministic highlights, supported and unsupported questions, brief validation, pose coordinate bounds and confidence filtering, isolated build behaviour, file boundaries, MIME types, subpaths, symlinks and traversal.
- **npm run build: passed.** The reference checker validated 33 public files before building the static output. All font/media/module references remain inside the package.
- Video tests verify actual MP4 bytes for bounded, open-ended and suffix ranges; complete GET, body-free HEAD and invalid/unsatisfiable range responses.
- The initial “Which rallies had at least 10 shots?” browser wording was added as a regression test: failed before the allowed-scope vocabulary repair, passed afterward.
- Actual complete source copied outside the repository to C:/Users/Govin/AppData/Local/Temp/rally-standalone-revision-2a457bec62e144edbf733071a03a46cb. Its checker and build passed without installed packages, parent files, Python or credentials.

## Browser validation

Used the supported native CUA/in-app browser on the local preview at http://127.0.0.1:14178/. Batched desktop/mobile review, a correction batch, then confirmation. A final targeted correction fixed the image's HTML height attribute overriding its responsive proportions and the narrow header labels wrapping.

| Viewport | Result |
| --- | --- |
| 1440 × 1000 | Hero pose alignment, full page composition, analytics and event record inspected. |
| 768 × 1024 | Tablet composition inspected; document scroll width equals client width. |
| 390 × 844 | Mobile menu, stacked evidence workspace, all catalogue categories and patterns inspected. |
| 320 × 740 | Smallest required layout inspected; no horizontal overflow, title adapts to three lines. |
| 360 × 800 | Header stays on one line, title breaks correctly, human photo retains 4:3 proportions. Document scroll width equals client width. |

Confirmed:

- Hero pose toggles the actual SVG hidden attribute in both directions.
- Both scene selectors change image and pose coordinates. Source, pose, illustrative movement and event controls change real visible state. Methodology notes open/close.
- All six catalogue views render. Unknown labels remain visible. Progress is an explicit planned state.
- Definitions show their formula, denominator, exclusions and evidence; patterns use 48 within-rally pairs and highlights explain their selection rule.
- Rally bar activation preserves keyboard focus on the replacement selected bar.
- Citations from the chart, pattern list, highlights and guided answers open the actual synthetic rally record, with duration, stroke IDs/labels, unknowns and an explicit separation from imagery.
- Initial long-rally question resolves to R2/R4/R6. Active play resolves to 70 seconds and all six records. Speed/biomechanics requests abstain with no invented measurement or source citation.
- Reference chapter controls seek to the real 5- and 11-second positions. Browser media duration is 16.966667 seconds. Seeking leaves the player paused; native controls govern playback. The complete video keeps its source aspect ratio.
- Intent and future-domain controls update their associated text and development-state labels.
- Native navigation and disclosures work. Brief preparation, copy, actual text download and Edit were exercised. The downloaded content matched the chosen Coach/Phone/goal inputs and said it had not been sent.
- Final browser console: no warnings or errors.

Reduced motion and no-JavaScript fallbacks were source-reviewed. The browser API did not expose those emulation modes. Content is visible by default; controls start disabled until setup; native FAQ/navigation remain usable. CSS disables transitions/animations under prefers-reduced-motion, and the WAAPI observer also honours and reacts to that preference.

## Design detector and source review

Impeccable detect ran once over changed UI files. Its findings drove removal of repeated decorative kicker/number labels and a minimum 12px CSS font floor. Coloured full-width section wrapper padding findings were false positives: the actual text is inset by the nested wrap and section rules. The Unknown chart's hatch is a functional distinction, not background decoration.

Independent read-only code review found two important issues: citations originally led to an unrelated visual study, and bar replacement dropped keyboard focus. Both were repaired and verified in the browser. No critical issue was reported.

## Deliverable boundaries

The supplied basketball clip is a labelled reference for the broader direction, not a Rally basketball output. Model estimates, illustrative overlays and synthetic events are identified separately. The deployment contains neither a model nor Python dependencies. The optional contact address remains empty; the brief form has no fake submission success.

No unrelated platform sources, training jobs or tunnel were changed. The working brand and separate publication remain owner decisions. The previous version's archive is preserved separately.
