export const workspaceStyles = `
.am-shell {
  --am-bg: #F5F9FC; --am-panel: #FFFFFF; --am-subtle: #EAF9FE; --am-border: #D8E8EF;
  --am-ink: #102D40; --am-muted: #526875; --am-accent: #3DC8F2; --am-accent-ink: #102D40;
  --am-focus: #08799C; --am-action: #08799C; --am-good: #18794E; --am-good-bg: #E7F5ED; --am-warn: #8A5A00; --am-warn-bg: #FFF3D6;
  --am-bad: #B42318; --am-bad-bg: #FDECEA;
  position: relative; height: 100vh; height: 100dvh; overflow: auto;
  color: var(--am-ink); background: var(--am-bg); display: grid;
  grid-template-columns: 224px minmax(0, 1fr); width: 100%;
  font-family: "DM Sans", system-ui, -apple-system, sans-serif; font-size: 15px;
}
.am-shell *, .am-shell *::before, .am-shell *::after { box-sizing: border-box; }
.am-shell :focus-visible { outline: 3px solid var(--am-focus); outline-offset: 2px; }
.am-skip { position: absolute; left: 12px; top: -80px; z-index: 10; padding: 12px 16px; background: var(--am-panel); color: var(--am-ink); }
.am-skip:focus { top: 10px; }
.am-main { min-width: 0; }
.am-sidebar { background: #102D40; color: #fff; min-height: 100vh; padding: 26px 14px;
  position: sticky; top: 0; align-self: start; height: 100vh; overflow-y: auto; }
.am-brand { display: flex; gap: 10px; align-items: center; padding: 4px 8px 24px; text-decoration: none; color: white; }
.am-brand-mark { height: 38px; width: 38px; border-radius: 10px; display: grid; place-items: center; color: #102D40;
  background: #3DC8F2; font-size: 20px; font-weight: 800; flex-shrink: 0; }
.am-brand strong, .am-brand small { display: block; }
.am-brand small { color: #D8E8EF; margin-top: 3px; }
.am-sidebar nav { display: grid; gap: 4px; }
.am-nav-link { display: flex; align-items: center; gap: 12px; min-height: 46px; padding: 9px 12px;
  border-radius: 8px; color: #EAF9FE; font-weight: 600; text-decoration: none; }
.am-nav-link:hover, .am-nav-link[aria-current=page] { background: #1E5068; color: #fff; }
.am-nav-link[aria-current=page] { box-shadow: inset 3px 0 #3DC8F2; }
.am-sidebar :focus-visible { outline-color: #69D7F7; }
.am-top { display: flex; align-items: center; justify-content: space-between; min-height: 66px; gap: 8px;
  padding: 8px clamp(12px, 3vw, 32px); background: var(--am-panel); border-bottom: 1px solid var(--am-border); }
.am-top-title, .am-top-actions { display: flex; align-items: center; gap: 8px; min-width: 0; }
.am-top-title { font-weight: 700; }
.am-top-title > svg { color: var(--am-action, #08799C); }
.am-user { color: var(--am-muted); max-width: 180px; text-overflow: ellipsis; overflow: hidden; white-space: nowrap; }
.am-top-icon { gap: 7px; }
.am-menu { display: none !important; }
.am-content { max-width: 1480px; margin: auto; padding: clamp(16px, 3vw, 38px); min-width: 0; }
.am-content:focus { outline: none; }
.am-flow { display: grid; gap: 20px; min-width: 0; }
.am-flow h1, .am-flow h2, .am-flow h3, .am-flow p { margin: 0; }
.am-flow h1 { font-size: clamp(26px, 4vw, 36px); letter-spacing: -.035em; line-height: 1.12; }
.am-flow h2 { font-size: 20px; line-height: 1.3; letter-spacing: -.015em; }
.am-flow p { line-height: 1.48; }
.am-page-head { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; justify-content: space-between; }
.am-page-head p { margin-top: 6px; color: var(--am-muted); }
.am-page-head > :first-child { min-width: min(100%, 260px); }
.am-flow :is(form, fieldset) { min-width: 0; }
.am-flow fieldset { border: 1px solid var(--am-border); border-radius: 12px; padding: 14px; }
.am-flow legend { padding-inline: 6px; color: var(--am-ink); font-weight: 700; }
.am-flow input[type="checkbox"], .am-flow input[type="radio"] { width: 18px; height: 18px; accent-color: var(--am-action); }
.am-flow :is(input,select,textarea):disabled { opacity: .62; cursor: not-allowed; }
.am-flow textarea { resize: vertical; min-height: 104px; }
.am-flow :is(input,select,textarea):invalid:not(:placeholder-shown) { border-color: var(--am-bad); }
.am-panel { border: 1px solid var(--am-border); border-radius: 16px; background: var(--am-panel);
  padding: clamp(16px, 2.2vw, 24px); min-width: 0; display: grid; gap: 16px; box-shadow: 0 4px 16px #102d400a; }
.am-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 9px; }
.am-actions svg, .am-button svg { flex: 0 0 auto; }
.am-inline-icon-label { display: inline-flex; gap: 7px; align-items: center; }
.am-form-grid { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%, 210px), 1fr));
  gap: 15px; align-items: end; }
.am-form-grid.am-filter-grid { padding: 16px; border: 1px solid var(--am-border); border-radius: 14px; background: var(--am-panel); }
.am-student-version { display: grid; gap: 6px; padding: 12px; border: 1px solid var(--am-border); border-radius: 10px; }
.am-student-link { color: var(--am-ink); text-decoration: underline; text-underline-offset: 3px; }
.am-student-text { white-space: pre-wrap; overflow-wrap: anywhere; }
.am-student-file-list { margin: 0; overflow-wrap: anywhere; }
.am-student-metrics { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit,minmax(min(100%, 180px), 1fr)); margin: 0; }
.am-student-metrics > div { display: grid; gap: 6px; background: var(--am-subtle); border: 1px solid var(--am-border); padding: 12px; border-radius: 10px; }
.am-student-metrics dt { color: var(--am-muted); font-weight: 600; }
.am-student-metrics dd { margin: 0; font-size: 1.35rem; font-weight: 750; }
.am-student-metrics dd .am-meta { display: block; margin-top: 4px; font-weight: 400; }
.am-assessment-fields { grid-template-columns: repeat(auto-fit,minmax(min(100%, 275px), 1fr)); align-items: start; }
.am-assessment-options { min-width: 0; margin: 0; padding: 0 8px; border: 1px solid var(--am-border); border-radius: 8px; }
.am-assessment-options legend { font-size: .86rem; font-weight: 700; }
.am-assessment-options label { display: flex; gap: 5px; align-items: center; min-height: 44px; }
.am-assessment-options input { accent-color: var(--am-accent); }
.am-field { display: grid; gap: 7px; min-width: 0; }
.am-field label { font-size: .86rem; font-weight: 700; color: var(--am-ink); }
.am-field input[type="search"] { padding-left: 38px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='%23526875' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: 11px center; }
.am-field :is(input,select,textarea), .am-flow :is(td input:not([type=checkbox]),td select) { width: 100%; min-height: 46px;
  min-width: 0; font: inherit; padding: 9px 12px; border: 1px solid var(--am-border); border-radius: 10px;
  color: var(--am-ink); background-color: var(--am-panel); transition: border-color .15s ease, box-shadow .15s ease; }
.am-field :is(input,select,textarea):focus, .am-flow :is(td input:not([type=checkbox]),td select):focus {
  border-color: var(--am-focus); outline: none; box-shadow: 0 0 0 3px color-mix(in srgb, var(--am-focus) 22%, transparent); }
.am-field :is(input,select,textarea)::placeholder { color: var(--am-muted); opacity: .85; }
.am-field input:disabled, .am-field select:disabled, .am-field textarea:disabled { opacity: .65; cursor: not-allowed; }
.am-button { display: inline-flex; justify-content: center; align-items: center; cursor: pointer;
  font: inherit; font-weight: 700; min-height: 44px; padding: 8px 13px; border: 1px solid var(--am-border);
  max-width: 100%; min-width: 0; overflow-wrap: anywhere; border-radius: 9px;
  color: var(--am-ink); background: var(--am-panel); text-decoration: none; line-height: 1.2; }
.am-button:hover:not(:disabled) { background: var(--am-subtle); transform: translateY(-1px); }
.am-button:active { transform: translateY(0); }
.am-button.am-primary { color: var(--am-accent-ink); background: var(--am-accent); border-color: var(--am-accent); }
.am-button.am-primary:hover:not(:disabled) { background: color-mix(in srgb, var(--am-accent) 88%, white); }
.am-button:disabled { opacity: .55; cursor: not-allowed; transform: none; }
.am-button:focus-visible, .am-icon-button:focus-visible { outline: 3px solid var(--am-focus); outline-offset: 2px; }
.am-icon-actions { display: flex; gap: 4px; align-items: center; }
.am-icon-button { width: 44px; height: 44px; display: inline-flex; align-items: center; justify-content: center;
  color: var(--am-ink); border: 1px solid var(--am-border); border-radius: 8px; background: var(--am-panel); cursor: pointer; }
.am-icon-button:hover { background: var(--am-subtle); }
.am-icon-button.am-danger { color: var(--am-bad); border-color: color-mix(in srgb, var(--am-bad) 34%, var(--am-border)); }
.am-icon-button:focus-visible, .am-theme-toggle:focus-visible { outline: 3px solid var(--am-focus); outline-offset: 2px; }
.am-dialog-backdrop { position: fixed; inset: 0; z-index: 20; display: flex; align-items: center; justify-content: center;
  padding: 18px; background: #102d40a8; }
.am-dialog-panel { width: min(100%, 720px); max-height: min(90vh, 900px); overflow: auto; padding: clamp(18px, 3vw, 28px);
  border: 1px solid var(--am-border); border-radius: 18px; background: var(--am-panel); color: var(--am-ink);
  box-shadow: 0 18px 50px #102d4033; }
.am-dialog-panel h2 { margin: 0 0 16px; }
.am-meta { color: var(--am-muted); font-size: .88rem; }
.am-badge { display: inline-flex; align-items: center; gap: 5px; border-radius: 20px; padding: 5px 10px; color: var(--am-muted);
  background: var(--am-subtle); font-weight: 700; font-size: .78rem; white-space: nowrap; }
.am-good::before { content: "✓"; }
.am-warn::before { content: "◷"; }
.am-good { background: var(--am-good-bg); color: var(--am-good); }
.am-warn { background: var(--am-warn-bg); color: var(--am-warn); }
.am-message { border-radius: 8px; padding: 10px 12px; background: var(--am-subtle); color: var(--am-ink); }
.am-message.am-error { background: var(--am-bad-bg); color: var(--am-bad); }
.am-steps { display: flex; list-style: none; padding: 0; margin: 0; gap: 8px; }
.am-steps li { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; overflow-wrap: anywhere;
  color: var(--am-muted); background: var(--am-panel); border: 1px solid var(--am-border); padding: 8px; border-radius: 10px; }
.am-steps li[aria-current=step] { border-color: var(--am-accent); font-weight: 750; color: var(--am-ink); }
.am-step-number { background: var(--am-subtle); min-width: 24px; min-height: 24px; display: grid; place-items: center; border-radius: 50%; }
.am-steps li[aria-current=step] .am-step-number { background: var(--am-accent); color: var(--am-accent-ink); }
.am-table-wrap { overflow-x: auto; min-width: 0; border: 1px solid var(--am-border); border-radius: 14px; background: var(--am-panel); }
.am-table { width: 100%; text-align: left; border-collapse: collapse; color: var(--am-ink); }
.am-table th, .am-table td { padding: 14px 13px; vertical-align: middle; border-bottom: 1px solid var(--am-border); overflow-wrap: anywhere; }
.am-table th[scope="col"] { text-transform: uppercase; letter-spacing: .045em; font-size: .74rem; font-weight: 750; }
.am-table thead { background: var(--am-subtle); color: var(--am-muted); }
.am-table tbody tr:last-child > * { border-bottom: 0; }
.am-table tbody tr:hover { background: color-mix(in srgb, var(--am-subtle) 48%, transparent); }
.am-table tbody th[scope="row"] { font-weight: 700; }
.am-table tbody tr + tr > * { border-top: 1px solid var(--am-border); }
.am-table .am-actions { gap: 6px; }
.am-table td > :is(input,select) { margin-top: 5px; }
.am-table label { min-height: 44px; display: inline-flex; align-items: center; gap: 6px; }
.am-table input[type=checkbox] { accent-color: var(--am-action, #08799C); width: 18px; height: 18px; }
.am-pager { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  padding: 10px; border: 1px solid var(--am-border); border-radius: 14px; background: var(--am-panel); }
.am-pager-status { display: inline-flex; align-items: center; justify-content: center; min-width: 92px; min-height: 40px;
  padding: 6px 12px; border-radius: 10px; background: var(--am-subtle); color: var(--am-ink); font-weight: 700; }
.am-pager .am-button { min-width: 112px; }
.am-review-list { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,170px),1fr)); gap: 12px; margin: 0; }
.am-review-list dt { color: var(--am-muted); font-size: .85rem; }
.am-review-list dd { margin: 3px 0 0; font-weight: 700; overflow-wrap: anywhere; }
@media (max-width: 820px) {
  .am-shell { display: block; }
  .am-sidebar { display: none; position: static; height: auto; min-height: 0; padding: 12px; }
  .am-sidebar[data-open=true] { display: block; position: absolute; z-index: 5; top: 66px; left: 0; right: 0;
    max-height: calc(100vh - 66px); box-shadow: 0 12px 24px #112e2b40; }
  .am-sidebar nav { grid-template-columns: repeat(auto-fit,minmax(135px,1fr)); }
  .am-menu { display: inline-flex !important; }
  .am-user { display: none; }
}
@media (max-width: 440px) {
  .am-top-icon span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
}
@media (max-width: 760px) {
  .am-top-title > span { display: none; }
  .am-top { padding-inline: 10px; }
  .am-top-actions { gap: 6px; }
  .am-top-icon { min-width: 44px; padding-inline: 9px; }
}
@media (max-width: 760px) {
  .am-top-title > span { display: none; }
  .am-steps { gap: 4px; font-size: .78rem; }
  .am-steps li { gap: 4px; padding: 6px 4px; }
  .am-step-number { min-width: 20px; min-height: 20px; }
  .am-table, .am-table tbody, .am-table tr, .am-table td, .am-table tbody th { display: block; width: 100%; }
  .am-table { padding: 10px; }
  .am-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .am-table tbody { display: grid; gap: 10px; }
  .am-table tbody tr { padding: 12px 14px; border: 1px solid var(--am-border); border-radius: 12px; background: var(--am-panel);
    box-shadow: 0 2px 8px #102d400a; }
  .am-table tbody tr + tr > * { border-top: 0; }
  .am-table td, .am-table th { border: 0; padding: 7px 0; }
  .am-table tbody th[scope="row"] { font-size: 1rem; padding-bottom: 9px; margin-bottom: 2px; border-bottom: 1px solid var(--am-border); }
  .am-table td[data-label] { display: grid; grid-template-columns: minmax(105px, .8fr) minmax(0, 1.5fr); gap: 10px; align-items: start; }
  .am-table td[data-label]::before { content: attr(data-label); display: block; color: var(--am-muted); font-size: .76rem; font-weight: 700; }
  .am-table td[data-label="Actions"] { display: flex; justify-content: flex-end; padding-top: 10px; margin-top: 3px; border-top: 1px solid var(--am-border); }
  .am-table td[data-label="Actions"]::before { display: none; }
  .am-table td[data-label="Actions"] .am-button { width: 100%; }
  .am-table .am-icon-button { border-color: transparent; background: var(--am-subtle); }
  .am-table-wrap { overflow: visible; border: 0; background: transparent; }
  .am-table tbody td:not([data-label]) { display: block; }
}
.am-shell[data-theme="dark"], .am-dialog-panel[data-theme="dark"] {
  --am-bg: #091922; --am-panel: #132733; --am-subtle: #1A3442; --am-border: #294552;
  --am-ink: #F2F8FA; --am-muted: #B7C9D1; --am-accent: #3DC8F2; --am-accent-ink: #102D40;
  --am-focus: #69D7F7; --am-action: #69D7F7; --am-good: #8FE0B5; --am-good-bg: #183D32; --am-warn: #FFD27A; --am-warn-bg: #40351F;
  --am-bad: #FFA69E; --am-bad-bg: #422927;
}
.am-dialog-panel[data-theme="light"] {
  --am-bg: #F5F9FC; --am-panel: #FFFFFF; --am-subtle: #EAF9FE; --am-border: #D8E8EF;
  --am-ink: #102D40; --am-muted: #526875; --am-accent: #3DC8F2; --am-accent-ink: #102D40;
  --am-focus: #08799C; --am-action: #08799C; --am-good: #18794E; --am-good-bg: #E7F5ED; --am-warn: #8A5A00; --am-warn-bg: #FFF3D6;
  --am-bad: #B42318; --am-bad-bg: #FDECEA;
}
.am-dialog-panel, .am-dialog-panel * { box-sizing: border-box; }
.am-dialog-panel { color: var(--am-ink); }
.am-dialog-panel :is(h1,h2,h3,p,label,legend,span) { color: var(--am-ink); }
.am-dialog-panel :is(input,select,textarea) { color: var(--am-ink); background: var(--am-panel); border-color: var(--am-border); }
.am-dialog-panel .am-meta { color: var(--am-muted); }
.am-dialog-panel .am-button { color: var(--am-ink); background: var(--am-panel); border-color: var(--am-border); }
.am-dialog-panel .am-button.am-primary { color: var(--am-accent-ink); background: var(--am-accent); border-color: var(--am-accent); }
.am-dialog-panel .am-button:focus-visible { outline-color: var(--am-focus); }
.am-theme-toggle { width: 44px; height: 44px; display: inline-flex; align-items: center; justify-content: center;
  font: inherit; font-size: 23px; color: var(--am-ink); border: 1px solid var(--am-border); border-radius: 8px;
  background: var(--am-panel); cursor: pointer; }
.am-theme-toggle:hover { background: var(--am-subtle); }
@media (max-width: 600px) {
  .am-content { padding: 16px 12px 24px; }
  .am-flow { gap: 14px; }
  .am-panel { border-radius: 14px; }
  .am-form-grid { grid-template-columns: minmax(0, 1fr); }
  .am-form-grid.am-filter-grid { padding: 12px; }
  .am-page-head { align-items: stretch; }
  .am-page-head > .am-actions { width: 100%; }
  .am-page-head > .am-actions > .am-button { flex: 1 1 auto; }
  .am-pager { display: grid; grid-template-columns: 1fr auto 1fr; gap: 6px; padding: 7px; }
  .am-pager .am-button { min-width: 0; padding-inline: 8px; }
  .am-pager-status { min-width: 0; padding-inline: 8px; }
  .am-dialog-backdrop { align-items: end; padding: 0; }
  .am-dialog-panel { width: 100%; max-height: 92dvh; border-radius: 20px 20px 0 0; }
}
@media (prefers-reduced-motion: reduce) {
  .am-shell *, .am-shell *::before, .am-shell *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; animation-duration: .01ms !important; }
}
`;
