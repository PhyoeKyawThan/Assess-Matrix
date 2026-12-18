# Assess-Matrix — current UI design reference

Source snapshot from 18 December 2026. This reference describes the current source implementation for Android, desktop web, and mobile web. It is a design reference for copying or handing to a designer. Page behavior has been inspected in source. This document does not certify visual or accessibility testing on every device.

## 1. Product appearance

A university assessment information system using the UCSH sky-blue brand, neutral workspace surfaces, readable forms, and role-specific navigation.

- Primary brand color — `#3DC8F2`.
- Primary text on brand — deep navy `#102D40`.
- Desktop web sidebar — deep navy with light text and sky-blue active indicator.
- Content — bordered panels, subtle shadows, rounded corners, and clear headings.
- Directories — tables on desktop and labeled cards on mobile web. Android directories use native cards.
- Icons — outline icons on web. Android uses a combination of drawn icons and text glyphs.
- Languages — English and Myanmar, with a saved language selection.
- Themes — light and dark, initially following the device, with a saved user choice.

## 2. Color tokens

### Shared palette

| Token | Light | Dark |
|---|---|---|
| Brand | `#3DC8F2` | `#3DC8F2` |
| Brand text | `#102D40` | `#102D40` |
| Background | `#F5F9FC` | `#091922` |
| Surface | `#FFFFFF` | `#132733` |
| Border | `#D8E8EF` | `#294552` |
| Main text | `#102D40` | `#F2F8FA` |
| Muted text | `#526875` | `#B7C9D1` |
| Action | `#08799C` | `#69D7F7` |
| Action text | `#FFFFFF` | `#102D40` |
| Error | `#B42318` | `#FFA69E` |

### Web semantic colors

| State | Light foreground / background | Dark foreground / background |
|---|---|---|
| Success | `#18794E` / `#E7F5ED` | `#8FE0B5` / `#183D32` |
| Warning | `#8A5A00` / `#FFF3D6` | `#FFD27A` / `#40351F` |
| Error | `#B42318` / `#FDECEA` | `#FFA69E` / `#422927` |
| Subtle panel | `#EAF9FE` | `#1A3442` |

The shared native dark palette currently inherits the light success, warning, and brand-tint tokens. Web CSS overrides these independently. Match the platform-specific values when reproducing the current appearance.

## 3. Typography and spacing

| Element | Current web style |
|---|---|
| Font stack | `DM Sans`, system UI, Apple system, sans-serif |
| Body | 15px |
| Main page title | Responsive 26–36px, tight tracking |
| Section heading | 20px |
| Field label | Approximately 13px, bold |
| Supporting text | Approximately 13px, muted |
| Table column heading | Approximately 11px, uppercase, spaced lettering |
| Badge | Approximately 12px, bold |

The CSS font stack names DM Sans. Actual rendering depends on font availability. Native components generally use platform fonts.

Spacing tokens are `4, 8, 12, 16, 24, 32` logical pixels.

- Minimum touch target — 44px.
- Standard web field height — 46px.
- Typical page stack gap — 20px.
- Panel padding — responsive 16–24px.
- Panel radius — 16px.
- Input radius — 10px.
- Button radius — 9px.
- Icon action radius — 8px.
- Modal radius — 12px. Native assignment sheets use larger rounded top corners.

## 4. Application shell and responsive layout

### Desktop web

- Sidebar width is 224px.
- Header minimum height is 66px.
- Main content maximum width is 1480px.
- Content padding scales from 16px to 38px.
- Sidebar shows product identity, role, icon, and navigation label.
- Active destination uses a highlighted navy surface and a sky-blue left indicator.
- Header contains the current page identity, theme, language, inbox, and sign-out actions.
- Academic year and term are selected within the relevant workflows.

### Mobile web

- At 820px and below, navigation changes to a menu opened below the header.
- At 760px and below, shared tables become stacked labeled cards.
- At narrow widths, some header action labels are hidden while icons remain.
- Form columns wrap according to available space.

### Android

- Shared responsive tokens define phone widths below 600px, tablet widths from 600px, and desktop widths from 1024px.
- Native shell uses bottom navigation on phones, a compact side rail on tablets, and a sidebar at desktop widths.
- Modules can appear as a header shortcut for staff on phones.
- Content scrolls vertically.
- Native card lists show identity first, supporting details next, and actions at the bottom.

The older baseline document describes a 240px sidebar and one universal breakpoint system. The source currently uses the platform-specific dimensions above.

## 5. Shared component appearance and behavior

| Component | Appearance | Behavior |
|---|---|---|
| Page header | Large title, muted supporting text, primary action alongside | Wraps on narrow screens |
| Panel | Surface background, fine border, 16px corners, restrained shadow | Groups a form, directory, or detail section |
| Text field | Label above, 46px minimum web height, 10px corners | Disabled during relevant writes |
| Search | Same field style, search icon inside web input | Some pages apply immediately, others use Apply filters |
| Select | Themed native select or Android Picker | Related records load from the API |
| Textarea | Same borders and typography as inputs | Used for instructions, submission text, feedback, and reasons |
| Date | Browser date control or Android date dialog | Shows selected date |
| Date and time | Browser datetime control or Android date followed by time dialog | Uses Myanmar time for campus display |
| Primary button | Sky-blue web fill and navy text | Main action for the current section |
| Secondary button | Surface fill and border | Cancel, back, reload, or alternative action |
| Icon action | 44×44 bordered square, usually edit or delete | Accessible action name includes the record identity |
| Status badge | Rounded pill, compact bold label | Text and optional symbol describe status |
| Alert | Padded message with semantic colors | Error remains close to the affected form or section |
| Pager | Previous, current page, Next | Boundary actions are disabled |
| Review steps | Horizontal step indicators with active emphasis | Used by enrollment and assignment workflows |
| Table | Tinted header, row separators, bold record identity | Becomes labeled cards on mobile web |
| Mobile card | Surface, fine border, identity heading, details, action area | Preserves record identity and status hierarchy |

Focus uses a visible 3px outline or a field focus ring. Shared web styles use a dark action blue focus color in light mode and a light cyan focus color in dark mode.

## 6. Add, edit, delete, and detail presentations

The current app contains several editor presentations.

### A. Centered record dialog

Used by Modules add and edit.

- Dim navy backdrop `#102D40A8`.
- Surface panel centered within the viewport.
- Width up to 680px, limited to available screen width.
- Height limited to approximately 90% of the screen, with scrolling.
- Heading identifies Add module or Edit plus module code.
- Labeled fields arranged in a responsive grid on web.
- Save and Close/Cancel actions follow the fields.
- Theme is explicitly attached to the dialog panel because dialogs render outside the normal shell hierarchy.

### B. Delete confirmation dialog

Used by Modules delete.

- Same backdrop and surface treatment.
- Maximum width 480px.
- Shows Delete module?, module identity, and consequence text.
- Delete module and Cancel actions.
- API conflict or validation errors appear inside the dialog.

### C. Inline editor panel

Used by the Users web page and generic catalog pages.

- Appears in the page content flow.
- Heading and fields sit inside a bordered surface panel.
- Save/Create and Cancel actions close the operation after success.
- The directory remains part of the page, or returns when the editor is closed, depending on the screen.

### D. Dedicated editor or review workspace

Used by enrollment, web module assignment, assessments, grading, and verification.

- The list gives way to a focused content panel or workflow.
- Complex actions use steps or a confirmation area.
- Back and Cancel return to the list.
- The selected student, module, or term stays visible in the context heading.

### E. Native modal or bottom sheet

Used by Android user editing and module assignment.

- Dimmed backdrop.
- Surface panel with scrollable content.
- Assignment sheets align toward the bottom with rounded top corners.
- Heading and close action at the top.
- Fields or review details in the body.
- Save and Cancel/Back actions after the content.

## 7. Role navigation

| Role | Current navigation |
|---|---|
| Administrator | Overview, Users, Students, Academic calendar, Module assignments, Enrollment, Prepare Next Term, Modules, Teaching |
| Lecturer | My modules, Assessments, Result sheets, Analytics |
| Student Affairs | Enrollment, Student history, Modules, Progression, Prepare Next Term, Verification, Result publication, Reports |
| Student | Home, Tasks, Progress, Official results, More |
| All authenticated roles | Role-specific Inbox, theme, language, sign out |

Module assignments currently uses the internal route `/admin/yearly-lecturers` while displaying the new page label.

## 8. Page and form inventory

| Page | Directory and filters | Add/edit/detail appearance and content |
|---|---|---|
| Sign in | Centered authentication card with logo | Username and password, sign-in action, recovery link, theme and language controls |
| Password recovery | Authentication-style form | Email request or token/password confirmation according to recovery stage |
| Overview / Home | Role landing heading and workspace content | Read-oriented landing screen. Role landing components are currently minimal |
| Users | Account, role, status, actions. Filters for username/email, role, activation | Modal editor on web and Android. Add username, email, role, initial password. Edit email, role, activation, optional replacement password. Username is read-only during edit |
| Students (Administrator) | Student profiles tab lists recorded full name, username/roll number, account status, and profile actions. Enrollment tab reuses the placement directory, term/program/semester filters, enrollment wizard and Excel import. History tab searches archived student results and assessment evidence | Add/edit profile modal supports full name, username/roll number, status, and password. Enrollment and placement rules remain in the existing enrollment workflow. Deactivation blocks sign-in while preserving enrollment and academic history |
| Student history (Student Affairs) | Student search followed by historical placement and module details | Read-oriented selected-student workspace showing periods, semesters, modules, and assessment evidence |
| Academic calendar | Academic years and Academic periods tabs using generic directories | Inline catalog editor. Year has name, start date, end date. Period has academic year, term 1/2, start datetime, end datetime |
| Modules | Code, name, semester, actions. Desktop table, phone cards, pagination | Centered add/edit dialog. Add code, name, semester 1–10. Edit name and semester. Code is immutable. Edit and delete use icons. Delete opens confirmation |
| Module assignments | Academic year and term selectors. Module search, semester filter, assignment status | Web choose-lecturer and review workspace. Android modal review sheet. Select active lecturer, review module/year/term, save. One lecturer may hold multiple modules in a term |
| Enrollment | Student search, academic period, program, semester filters | Web wizard with Find student → Choose placement → Confirm. Placement contains period, program, available semester, roll number. Bulk import opens an inline import editor |
| Prepare Next Term | Source period, target period, student/review filters | Per-student promotion or pending choices, destination program when needed, confirmation action |
| Progression | Generic external-decision directory | Inline decision editor with source enrollment, external eligibility, reason. Apply flow asks for target period, target program, and roll number |
| Teaching | Module offerings, teaching assignments, roster tabs | Generic inline editors. Offering uses academic period and module. Assignment uses offering and lecturer. Roster is read-oriented |
| Lecturer My modules | Role landing and access to assigned teaching scope | Current landing presentation is minimal. Assigned offering choices are available inside lecturer workflows |
| Assessments | Plans, categories, items, extensions. Search, assigned offering, applicable status | Dedicated editor panel. Draft records expose editable fields. Lifecycle actions appear according to state |
| Markbook | Assessment search/status and selected assessment roster | Student grading panel with status, raw mark, comment/feedback. Save actions and release confirmation are explicit |
| Result sheets | Selected module offering, result summary and workflow state | Review workspace with evidence and submission actions |
| Verification | Queue search and workflow state | Selected sheet workspace. Return requires reason. Verify and lock use confirmation controls |
| Result publication | Academic term, semester, program, locked module selection, publication history | Review selected cohort and modules, confirm publication, download Excel or PDF |
| Official results (Student) | Paginated own published results | Responsive table or native cards displaying locked module total, allocation and exact ratio |
| Reports (Student Affairs) | Academic term selector, module search and paging | Term totals for enrollment, offerings, lecturer assignment and locked result sheets. Desktop table and Android/mobile web cards display each module’s result status and comparable released-mark analytics |
| Lecturer Analytics | Assigned module offering selector | Module-level comparable released-mark statistics |
| Student Tasks | Assessment search/status and selected task | Detail includes instructions, dates, materials, submission form, and version history. Submission can expose text, links, and file controls according to the assessment |
| Student Progress | Module and academic-term filters | Module detail shows released marks, contributions, feedback, and target-percentage editor |
| More | Generic role section | Current route is a minimal section heading |
| Inbox | Notification cards and paging | Mark read, Mark all read, notification preferences, and supported device registration |

### Assessment editor fields

| Record | Fields |
|---|---|
| Plan | Module offering, allocated marks |
| Category | Draft plan, category title, allocated marks |
| Assessment item | Category, title, optional description, optional instructions, delivery mode, allowed submission types, maximum raw mark, allocated marks, opens at, closes at |
| Extension | Published assessment, student roster entry, extended deadline, reason |

Delivery modes are Online, In person, and Hybrid. Submission types are File, Text, and Link.

## 9. State and feedback reference

- Loading appears near the directory or form whose data is being fetched.
- Empty directories explain whether there are no records or no filter matches.
- Validation and server errors appear inside the affected editor or section.
- Buttons show disabled or saving states during writes.
- Successful saves close the editor or refresh the directory and may display a status message.
- Protected routes depend on role-specific layouts and backend authorization.
- Status labels accompany semantic colors.
- Assessment marks and contribution values are displayed from backend responses.

Offline behavior, unsaved-change protection, focus trapping, contrast, and keyboard interactions require screen-by-screen verification before being described as universally complete.

## 10. Current variations and unfinished consistency work

1. Form presentation differs by feature and platform. A universal add/edit modal pattern is not yet implemented.
2. Modules currently mounts a modal editor and also reaches a generic inline-editor branch while editing. This should be reviewed if reproducing the intended modal-only interaction.
3. Web and Android have different breakpoint rules and some different dark semantic colors.
4. Several new or dynamic strings still require a translation coverage review.
5. Some labels still mention sections, and the older design document includes removed curriculum/section workflows.
6. Native navigation currently renders the configured role items directly. The baseline's four-destination-plus-More consolidation is not universal.
7. Role landing pages and Student More are minimal, so detailed dashboard widgets should be treated as additional design work.

## 11. Source map

- Shared palette and dimensions — `mobile/src/shared/theme/tokens.ts`.
- Web layout and components — `mobile/src/features/shell/presentation/workspace-styles.ts`.
- Role navigation — `mobile/src/features/shell/domain/navigation.ts`.
- Web and native shells — `mobile/src/features/shell/presentation/app-shell.web.tsx` and `app-shell.tsx`.
- Catalog fields — `mobile/src/features/academics/domain/catalog.ts`.
- Catalog forms and module dialogs — `mobile/src/features/academics/presentation/catalog-screen.tsx`.
- Module table/cards — `mobile/src/features/academics/presentation/module-directory.tsx`.
- User forms — `mobile/src/features/users/presentation/users-screen.tsx` and `users-screen.native.tsx`.
- Assignment screens — `mobile/src/features/academics/presentation/yearly-lecturers.tsx` and `yearly-lecturers-page.native.tsx`.
- Date controls — `mobile/src/shared/components/date-picker-field.tsx` and its web adapter.
- Icons — `mobile/src/shared/components/icon.tsx` and `icon-button.tsx`.
- Translation dictionaries — `mobile/src/shared/i18n/en.json` and `my.json`.

## 12. Shared design refresh

The web component layer has a unified form treatment across all role screens: consistent fieldsets, labels, select/text/textarea borders, validation and disabled states, primary/secondary actions, and visible keyboard focus. Responsive filters collapse to one column on phones. Dialogs use a wider desktop panel and a full-width bottom sheet on phones. Buttons and dialogs respect reduced-motion preferences.

Pagination now uses a bordered control group with a centered page indicator, accessible previous/next names, and an announced page status. It collapses to three compact columns on narrow screens. Mobile table cards keep record actions in the action row without decorative symbols.

Dark native views now use a dark surface tint and dark-theme success and warning foreground colors. New components should use `useAppTheme().palette` rather than fixed colors so the same screens remain legible in both themes.
