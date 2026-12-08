# Design system and responsive wireframes
Status: proposed design baseline, not a tested UI. Use Expo universal components and platform adapters. Neutral slate surfaces, restrained indigo primary, semantic success/warning/error with text labels. Light and dark themes; verify contrast rather than assume. 4/8/12/16/24/32 spacing, 44 logical pixel minimum touch target, visible focus, scalable text, no decorative dashboard gradients. Typography uses system fonts with Myanmar fallback; test actual glyph rendering.
## Shells
Desktop >=1024: 240px sidebar, flexible main workspace, header with period selector and account menu. Tablet 600–1023: compact navigation rail; mobile <600: header, scrollable content, bottom navigation (max four primary destinations plus More). Preserve URL, filters and unsaved-change warning. No horizontal page scrolling; markbook may use explicitly scrollable grid.
## Screen inventory
| Role | Primary screens | Mobile adaptation |
|---|---|---|
| Admin | Overview, users, academic years/periods, programs/curriculum, modules, sections, offerings, teaching assignments, audit | Searchable lists, dedicated create/edit pages |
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
