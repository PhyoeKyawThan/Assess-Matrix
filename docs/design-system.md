# Design system and responsive wireframes
Status: proposed design baseline, not a tested UI. Use Expo universal components and platform adapters. UCSH logo-derived sky blue #3DC8F2 is the approved primary brand color, replacing indigo. Neutral surfaces and semantic success/warning/error with text labels. Light and dark themes; verify contrast rather than assume. 4/8/12/16/24/32 spacing, 44 logical pixel minimum touch target, visible focus, scalable text, no decorative dashboard gradients. Typography uses system fonts with Myanmar fallback; test actual glyph rendering.
## Brand tokens
Primary #3DC8F2 (representative RGB 61,200,242 sampled from the supplied logo background). Proposed supporting tokens: primary tint #EAF9FE, action blue #08799C, on-primary/deep navy #102D40, surface #FFFFFF, background #F5F9FC, border #D8E8EF. Use dark text on sky blue; use white text on darker action blue only after contrast verification. Dark theme retains sky-blue accents with dark neutral surfaces. Yellow from the crest is optional, not a required secondary color. Use semantic colors independently of branding. Apply consistently across all four roles, Android and responsive web. No indigo default. Do not distort or recolor the university crest. Supplied image is cropped; obtain approved full-resolution crest before shipping logo assets. Verify WCAG 2.2 AA contrast in implemented states.
## Shells
Desktop >=1024: 240px sidebar, flexible main workspace, header with period selector and account menu. Tablet 600–1023: compact navigation rail; mobile <600: header, scrollable content, bottom navigation (max four primary destinations plus More). Preserve URL, filters and unsaved-change warning. No horizontal page scrolling; markbook may use explicitly scrollable grid.
## Screen inventory
| Role | Primary screens | Mobile adaptation |
|---|---|---|
| Admin | Overview, users, curriculum, calendar and sections, yearly lecturer assignments, modules, teaching | Separate academic setup pages follow the setup order: curriculum and modules → calendar and sections → lecturer assignments |
| Lecturer | Assigned modules, plan builder, activity editor, submissions, markbook, result review, analytics, inbox | Student-by-student grading, category accordion, sticky save |
| Student Affairs | Enrollment, bulk import, progression, verification queue, sheet detail, publication preview, reports | Queue cards, full-screen review, explicit confirmation |
| Student | Overview, modules, deadlines, activity detail, submission history, progress, targets, AI insights, inbox | Deadline cards, upload progress, accessible charts |
## Low-fidelity wireframes
```text
ADMIN DESKTOP
+----------------+--------------------------------------------------+
| Assess-Matrix  | Academic setup / Module offerings    [New]       |
| Overview       | Period [2026–27 I v]  Search [____________]      |
| Users          | Code       Module          Section     Lecturer |
| Academics      | CST-5123   Data Mining     5CS1        Assigned |
| Curriculum     | ...                                              |
| Teaching       | [Previous]                     [Next]            |
+----------------+--------------------------------------------------+
LECTURER DESKTOP
+----------------+--------------------------------------------------+
| My modules     | Data Mining / Markbook        [Save draft]       |
| Plans          | Plan 40 marks | Graded 45/60 | [Review results]  |
| Assessments    | Student     Quiz /10  Assignment /10  Total /40  |
| Submissions    | Synthetic A [ 8 ]     [ 9 ]           34         |
| Markbook       | Synthetic B [ --]     [ 7 ]           Pending    |
| Results        | Legend: missing != zero    [Release marks]      |
+----------------+--------------------------------------------------+
STUDENT AFFAIRS DESKTOP
+----------------+--------------------------------------------------+
| Enrollment     | Verification / 5CS1             [Period v]      |
| Progression    | Submitted sheets: 5   Verified: 3   Locked: 2   |
| Verification   | Module       Status       Completeness [Review] |
| Announcements  | Selected sheet: totals, exceptions, audit trail  |
| Reports        | [Return with reason] [Verify] [Lock if verified] |
+----------------+--------------------------------------------------+
STUDENT MOBILE
+--------------------------------+
| Assess-Matrix          Inbox   |
| Semester I 2026–27              |
| Current achievement 85%        |
| Earned progress 34/40          |
| Upcoming: Assignment           |
| Due date / status              |
| [View activity]                |
| Recent feedback                |
| Home | Tasks | Progress | More |
+--------------------------------+
LECTURER MOBILE
+--------------------------------+
| < Markbook / Quiz              |
| Student 1 of 60                |
| Synthetic A                   |
| Raw score [16] /20             |
| Contribution 2.4 /3            |
| Status [Graded v]              |
| Feedback [____________]        |
| [Save draft] [Next student]    |
+--------------------------------+
```
Illustrative synthetic values, not university data. Student achievement and earned progress must show distinct denominators and unavailable state. Lecturer contribution preview uses server calculation; never authoritative client math. Lock/publish confirmation displays exact scope and consequences, waits for server success. Upload screen shows file restrictions, progress, retry, deadline and receipt. All screens require loading, empty, error, denied and offline states; destructive or irreversible actions require confirmation. Test keyboard, screen reader, 320px width, tablet and desktop, Burmese expansion, slow network, denied access and Android back navigation. No unapproved public display of individual marks.
Theme mode follows the device by default and can be switched between light and dark from the workspace header or sign-in/reset screens. The selected mode is saved across reloads and applies to web portals, native views, and custom directory screens.

The interface supports English and Myanmar through `mobile/src/shared/i18n/en.json` and `my.json`. The language selector is available before and after sign-in; the selected language is saved on the device and applies to navigation, page text, forms, filters, tables/cards, and shared status messages. New user-facing strings should be added to both locale files.

Web directories show semantic tables on desktop and convert each row into a labeled card at phone widths. Native directories use the same card hierarchy. Shared UCSH color tokens, keyboard focus treatment, 44px action targets, and a consistent inline icon set are used for forms, filters, navigation, status, and row actions.

## Shared component rules

All web role shells load the shared `workspace-styles.ts` component layer. Form controls, labels, validation, fieldsets, disabled states, buttons, dialogs, table/card views, alerts, and pagination use the same theme variables and responsive rules. On phones, page actions wrap, filters stack, dialogs become bottom sheets, and pagination keeps previous/status/next controls visible without horizontal page scrolling. Motion is reduced when the operating system requests reduced motion.

Native screens derive their surfaces, text, actions, semantic statuses, and selected navigation states from `tokens.ts`. Light and dark palettes must provide their own brand tint and status colors rather than inheriting light-only values. New native controls should follow the existing 44px touch target, 46px field, and shared spacing scale.
