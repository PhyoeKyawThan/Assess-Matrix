export const workspaceStyles = `
.am-shell {
  --am-bg: #F5F4EF; --am-panel: #FFFEFA; --am-subtle: #D9EEE8; --am-border: #E3E4DC;
  --am-ink: #1C2C2A; --am-muted: #606E68; --am-accent: #D8EF91; --am-accent-ink: #1C2C2A;
  --am-focus: #176B62; --am-action: #176B62; --am-action-ink: #FFFFFF; --am-good: #326846; --am-good-bg: #DEEEE2; --am-warn: #806632; --am-warn-bg: #F6EDCF;
  --am-bad: #98463D; --am-bad-bg: #F6E1DC;
  position: relative; height: 100vh; height: 100dvh; overflow: auto; scroll-padding: 82px 0;
  color: var(--am-ink); background: var(--am-bg); display: grid;
  grid-template-columns: 258px minmax(0, 1fr); width: 100%;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, sans-serif; font-size: 14px; line-height: 1.5;
}
.am-shell *, .am-shell *::before, .am-shell *::after { box-sizing: border-box; }
.am-shell :focus-visible { outline: 3px solid var(--am-focus); outline-offset: 2px; }
.am-skip { position: absolute; left: 12px; top: -80px; z-index: 10; padding: 12px 16px; background: var(--am-panel); color: var(--am-ink); }
.am-skip:focus { top: 10px; }
.am-main { min-width: 0; }

.am-sidebar { background: #174b44; color: white; padding: 22px 15px; position: sticky; top: 0;
  align-self: start; height: 100dvh; overflow-y: auto; scrollbar-width: thin; scrollbar-color: #56847b transparent; }
.am-shell[data-theme=dark] { color-scheme: dark; }
.am-shell[data-theme=dark] .am-sidebar { background: #193b35; }
.am-brand-row, .am-brand, .am-role, .am-nav-link, .am-top, .am-top-actions, .am-top-title, .am-profile summary,
.am-kicker { display: flex; align-items: center; gap: 10px; }
.am-brand-row { justify-content: space-between; min-height: 52px; margin: 0 5px 20px; }
.am-brand-row button { background: transparent; color: white; border: 0; width: 44px; height: 44px; cursor: pointer; }
.am-brand { color: white; text-decoration: none; letter-spacing: -.015em; }
.am-brand-mark { height: 40px; width: 40px; border-radius: 14px; display: grid; place-items: center; color: #1c2c2a;
  background: #d8ef91; font-size: 18px; font-weight: 850; flex-shrink: 0; }
.am-brand small { display: block; color: #c2d8d0; margin-top: 2px; font-size: 11px; }
.am-caption, .am-kicker { font-size: 10px; font-weight: 750; letter-spacing: .1em; text-transform: uppercase; }
.am-caption { color: #bed2cb; margin: 0 7px 7px; }
.am-role { background: #22564d; border: 1px solid #46756b; border-radius: 11px; padding: 10px 12px; margin-bottom: 20px; font-size: 13px; }
.am-sidebar nav { display: grid; gap: 4px; }
.am-nav-link { min-height: 42px; padding: 8px 12px; border-radius: 11px; color: #dce9e4; font-size: 13px;
  font-weight: 600; text-decoration: none; transition: background .16s ease; }
.am-nav-link svg { color: #b2d4c8; flex: none; }
.am-nav-link:hover { background: #ffffff12; color: white; }
.am-nav-link[aria-current=page] { background: #2a665c; color: #fff; box-shadow: inset 3px 0 #d8ef91; }
.am-nav-link[aria-current=page] svg { color: #d8ef91; }
.am-unread { background: #d8ef91; color: #174b44; border-radius: 99px; padding: 1px 7px; font-size: 11px; margin-left: auto; }
.am-sidebar :focus-visible { outline-color: #d8ef91; }
.am-top { position: sticky; top: 0; z-index: 4; justify-content: space-between; min-height: 68px;
  padding: 8px clamp(12px, 3vw, 32px); background: var(--am-panel); border-bottom: 1px solid var(--am-border); }
.am-top-title, .am-top-actions { gap: 8px; min-width: 0; }
.am-top-title { font-size: 13px; }
.am-term { display: inline-flex; align-items: center; gap: 7px; font-size: 12px; font-weight: 600; color: var(--am-action);
  background: var(--am-subtle); padding: 7px 12px; border-radius: 30px; white-space: nowrap; margin-right: 6px; }
@media (max-width: 1180px) { .am-term { display: none; } }
.am-top-title span, .am-profile small { color: var(--am-muted); }
.am-top-title strong, .am-profile summary span, .am-bottom span { white-space: nowrap; text-overflow: ellipsis; overflow: hidden; }
.am-top .am-top-icon, .am-top .am-menu { width: 44px; flex: none; position: relative; padding: 0; border-radius: 11px; }
.am-top-icon i { position: absolute; top: 7px; right: 7px; width: 7px; height: 7px; border-radius: 50%; background: #dd6748; }
.am-profile { position: relative; }
.am-profile summary { list-style: none; border: 1px solid var(--am-border); padding: 5px 9px 5px 5px;
  border-radius: 12px; font-size: 12px; font-weight: 700; line-height: 1.25; cursor: pointer; }
.am-profile summary::-webkit-details-marker { display: none; }
.am-profile summary:hover { background: var(--am-bg); }
.am-profile summary b { display: grid; place-items: center; border-radius: 10px; background: var(--am-subtle);
  color: var(--am-action); width: 32px; height: 32px; }
.am-profile summary span { max-width: 148px; }
.am-profile small { display: block; font-weight: 400; }
.am-profile summary svg { transform: rotate(90deg); }
.am-profile > div { position: absolute; top: calc(100% + 8px); right: 0; width: 230px; background: var(--am-panel);
  border-radius: 14px; padding: 16px; border: 1px solid var(--am-border); box-shadow: 0 12px 32px #12251f20; overflow-wrap: anywhere; }
.am-profile button { margin-top: 12px; width: 100%; }
.am-top .am-menu, .am-bottom { display: none; }
.am-drawer { border: 0; padding: 0; margin: 0; max-height: 100dvh; background: #174b44; width: min(310px, 90vw); }
.am-drawer::backdrop { background: #10231f70; }
.am-shell:has(.am-drawer[open]) { overflow: hidden; }
.am-content { max-width: 1520px; margin: auto; padding: clamp(20px, 3vw, 36px); min-width: 0; }
.am-content:focus { outline: none; }
.am-kicker { color: var(--am-action); margin-bottom: 9px; gap: 7px; font-size: 11px; }
.am-flow > *, .am-panel > *, .am-form-grid > * { min-width: 0; }
.am-split { display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(270px, .75fr); gap: 18px; align-items: start; }
.am-shell a.am-button { display: inline-flex; align-items: center; justify-content: center; padding: 8px 13px; min-height: 44px; font-weight: 700; text-decoration: none; border: 1px solid var(--am-border); color: var(--am-ink); background: var(--am-panel); }
.am-shell a.am-button.am-primary { color: var(--am-action-ink); background: var(--am-action); border-color: var(--am-action); }
.am-shell .am-button { gap: 7px; font-size: 13px; border-radius: 11px; }
.am-shell .am-flow, .am-shell .am-panel, .am-shell .users-screen { grid-template-columns: minmax(0,1fr); }
.am-shell .am-flow h1, .am-shell .users-screen h1 { font-size: clamp(26px, 3vw, 34px); }
.am-shell .am-flow h2 { font-size: 18px; }
.am-shell label.am-field :is(input,select) { font-size: 14px; font-weight: 400; }
.am-shell .am-field label, .am-shell label.am-field { font-weight: 700; font-size: 13px; }
.am-shell .am-table thead th { overflow-wrap: normal; background: var(--am-bg); font-size: 12px; color: var(--am-muted); }
.am-shell .am-table tbody tr:hover { background: color-mix(in srgb, var(--am-subtle) 28%, var(--am-panel)); }
.am-shell .am-student-metrics > div { border-radius: 15px; padding: 16px; background: var(--am-panel); }
.am-shell .am-student-metrics dd { font-size: 24px; letter-spacing: -.025em; }
.am-shell .am-steps li[data-done=true] { background: var(--am-good-bg); color: var(--am-good); }
.am-shell .am-steps li[data-done=true] .am-step-number { background: var(--am-good); color: var(--am-panel); }
.am-meter { appearance: none; width: 100%; display: block; border: 0; border-radius: 10px; overflow: hidden; height: 9px;
  background: var(--am-border); accent-color: var(--am-action); }
.am-meter::-webkit-progress-bar { background: var(--am-border); }
.am-meter::-webkit-progress-value { background: var(--am-action); border-radius: 10px; }
.am-meter::-moz-progress-bar { background: var(--am-action); border-radius: 10px; }
.am-line { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 14px 0; border-top: 1px solid var(--am-border); }
.am-selection { display: flex; align-items: center; gap: 12px; padding: 14px; cursor: pointer;
  border-radius: 12px; border: 1px solid var(--am-border); overflow-wrap: anywhere; }
.am-selection:has(:checked) { border-color: var(--am-action); background: var(--am-subtle); }
.am-selection input { flex: none; }
.am-allocation { display: grid; gap: 8px; border-radius: 12px; padding: 14px; background: var(--am-bg); }
.am-summary-row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; }
.am-summary-row .am-meta { flex: 1 1 250px; }
.am-line-copy { flex: 1 1 150px; min-width: 0; overflow-wrap: anywhere; }
.am-line-icon { display: grid; place-items: center; padding: 8px; min-width: 46px; min-height: 46px; border-radius: 13px;
  color: var(--am-action); background: var(--am-subtle); font-weight: 750; line-height: 1.15; }
.am-line-icon small { font-weight: 500; font-size: 11px; }
.am-segments { display: flex; flex-wrap: wrap; padding: 4px; border: 1px solid var(--am-border);
  border-radius: 14px; gap: 4px; background: var(--am-panel); width: fit-content; max-width: 100%; }
.am-segments .am-button { min-height: 42px; border-color: transparent; background: transparent; color: var(--am-muted); }
.am-segments .am-button[aria-pressed=true], .am-segments .am-button[aria-pressed=true]:hover:not(:disabled) { background: var(--am-subtle); color: var(--am-action); }
.am-flow { display: grid; gap: 20px; min-width: 0; }
.am-flow h1, .am-flow h2, .am-flow h3, .am-flow p { margin: 0; }
.am-flow h1 { font-size: clamp(26px, 4vw, 36px); letter-spacing: -.035em; line-height: 1.12; }
.am-flow h2 { font-size: 20px; line-height: 1.3; letter-spacing: -.015em; }
.am-flow p { line-height: 1.48; }
.am-page-head { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; justify-content: space-between; }
.am-page-head p { margin-top: 6px; color: var(--am-muted); }
.am-page-head > :first-child { min-width: 0; overflow-wrap: anywhere; }
.am-flow :is(form, fieldset) { min-width: 0; }
.am-flow fieldset { border: 1px solid var(--am-border); border-radius: 12px; padding: 14px; }
.am-flow legend { padding-inline: 6px; color: var(--am-ink); font-weight: 700; }
.am-flow input[type="checkbox"], .am-flow input[type="radio"] { width: 18px; height: 18px; accent-color: var(--am-action); }
.am-flow :is(input,select,textarea):disabled { opacity: .62; cursor: not-allowed; }
.am-flow textarea { resize: vertical; min-height: 104px; }
.am-flow :is(input,select,textarea):invalid:not(:placeholder-shown) { border-color: var(--am-bad); }
.am-panel { border: 1px solid var(--am-border); border-radius: 18px; background: var(--am-panel);
  padding: clamp(17px, 2.2vw, 26px); min-width: 0; display: grid; gap: 16px; box-shadow: 0 12px 28px #293d3210; }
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
.am-button.am-primary { color: var(--am-action-ink); background: var(--am-action); border-color: var(--am-action); }
.am-button.am-primary:hover:not(:disabled) { background: color-mix(in srgb, var(--am-action) 88%, white); }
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
  background: var(--am-subtle); font-weight: 700; font-size: .78rem; max-width: 100%; white-space: normal; overflow-wrap: anywhere; }
.am-good::before { content: "✓"; }
.am-warn::before { content: "◷"; }
.am-good { background: var(--am-good-bg); color: var(--am-good); }
.am-warn { background: var(--am-warn-bg); color: var(--am-warn); }
.am-message { border-radius: 8px; padding: 10px 12px; background: var(--am-subtle); color: var(--am-ink); }
.am-message.am-error { background: var(--am-bad-bg); color: var(--am-bad); }
.am-steps { display: flex; list-style: none; padding: 0; margin: 0; gap: 8px; }
.am-steps li { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; overflow-wrap: anywhere;
  color: var(--am-muted); background: var(--am-panel); border: 1px solid var(--am-border); padding: 8px; border-radius: 10px; }
.am-steps li[aria-current=step] { border-color: var(--am-action); font-weight: 750; color: var(--am-ink); }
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
.am-table .am-meter { margin-top: 7px; }
.am-table-wrap:has(.am-assignments) th:last-child { width: 140px; }
.am-table td > :is(input,select) { margin-top: 5px; }
.am-table label { min-height: 44px; display: inline-flex; align-items: center; gap: 6px; }
.am-table input[type=checkbox] { accent-color: var(--am-action, #176B62); width: 18px; height: 18px; }
.am-pager { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  padding: 10px; border: 1px solid var(--am-border); border-radius: 14px; background: var(--am-panel); }
.am-pager-status { display: inline-flex; align-items: center; justify-content: center; min-width: 92px; min-height: 40px;
  padding: 6px 12px; border-radius: 10px; background: var(--am-subtle); color: var(--am-ink); font-weight: 700; }
.am-pager .am-button { min-width: 112px; }
.am-review-list { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,170px),1fr)); gap: 12px; margin: 0; }
.am-review-list dt { color: var(--am-muted); font-size: .85rem; }
.am-review-list dd { margin: 3px 0 0; font-weight: 700; overflow-wrap: anywhere; }
@media (max-width: 1100px) {
  .am-split { grid-template-columns: minmax(0,1fr); }
}
@media (max-width: 960px) {
  .am-shell { display: block; scroll-padding-bottom: 90px; }
  .am-shell > .am-sidebar { display: none; }
  .am-top .am-menu { display: inline-flex; }
  .am-shell .am-content { padding-bottom: calc(94px + env(safe-area-inset-bottom)); }
  .am-bottom { position: fixed; bottom: 0; inset-inline: 0; z-index: 3; display: flex; padding: 6px 6px calc(6px + env(safe-area-inset-bottom));
    border-top: 1px solid var(--am-border); background: var(--am-panel); }
  .am-bottom a { flex: 1; min-width: 0; text-align: center; display: grid; grid-template-columns: minmax(0,1fr);
    gap: 4px; padding: 7px 4px; border-radius: 11px; color: var(--am-muted); font-size: 11px; font-weight: 600; text-decoration: none; }
  .am-bottom svg { margin: auto; }
  .am-bottom a[aria-current=page] { background: var(--am-subtle); color: var(--am-action); }
}
@media (max-width: 680px) {
  .am-top-title > span, .am-profile summary :is(svg,span) { display: none; }
  .am-profile summary { padding: 5px; }
  .am-top { padding-inline: 10px; min-height: 60px; }
  .am-top-actions { gap: 5px; }
}
@media (max-width: 390px) { .am-top-title strong { display: none; } }
@media (max-width: 760px) {
  .am-steps { gap: 4px; font-size: .78rem; }
  .am-steps li { gap: 4px; padding: 6px 4px; }
  .am-step-number { min-width: 20px; min-height: 20px; }
  .am-table, .am-table tbody, .am-table tr, .am-table td, .am-table tbody th { display: block; width: 100%; }
  .am-table { padding: 10px; }
  .am-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .am-table tbody { display: grid; grid-template-columns: minmax(0,1fr); gap: 10px; }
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
  --am-bg: #111A18; --am-panel: #1A2724; --am-subtle: #24453E; --am-border: #34423D;
  --am-ink: #F2F3ED; --am-muted: #B4BEB8; --am-accent: #D8EF91; --am-accent-ink: #1C2C2A;
  --am-focus: #80C6B5; --am-action: #80C6B5; --am-action-ink: #10231F; --am-good: #9BD2AA; --am-good-bg: #253B2B; --am-warn: #E5C97A; --am-warn-bg: #39331F;
  --am-bad: #E5A299; --am-bad-bg: #422927;
}
.am-dialog-panel[data-theme="light"] {
  --am-bg: #F5F4EF; --am-panel: #FFFEFA; --am-subtle: #D9EEE8; --am-border: #E3E4DC;
  --am-ink: #1C2C2A; --am-muted: #606E68; --am-accent: #D8EF91; --am-accent-ink: #1C2C2A;
  --am-focus: #176B62; --am-action: #176B62; --am-action-ink: #FFFFFF; --am-good: #326846; --am-good-bg: #DEEEE2; --am-warn: #806632; --am-warn-bg: #F6EDCF;
  --am-bad: #98463D; --am-bad-bg: #F6E1DC;
}
.am-dialog-panel, .am-dialog-panel * { box-sizing: border-box; }
.am-dialog-panel { color: var(--am-ink); font: 14px/1.5 Inter, ui-sans-serif, system-ui, sans-serif; }
.am-dialog-panel .am-button { gap: 7px; }
.am-dialog-panel input[type=checkbox] { accent-color: var(--am-action); width: 18px; height: 18px; }
.am-dialog-panel :is(h1,h2,h3,p,label,legend,span) { color: var(--am-ink); }
.am-dialog-panel :is(input,select,textarea) { color: var(--am-ink); background: var(--am-panel); border-color: var(--am-border); }
.am-dialog-panel .am-meta { color: var(--am-muted); }
.am-dialog-panel .am-button { color: var(--am-ink); background: var(--am-panel); border-color: var(--am-border); }
.am-dialog-panel .am-button.am-primary { color: var(--am-action-ink); background: var(--am-action); border-color: var(--am-action); }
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
