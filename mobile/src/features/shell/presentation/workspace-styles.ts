export const workspaceStyles = `
.am-shell {
  --am-bg: #f3f6f5; --am-panel: #fff; --am-subtle: #f6faf8; --am-border: #d5dfdc;
  --am-ink: #172e2b; --am-muted: #465d57; --am-accent: #116650; --am-accent-ink: #fff;
  --am-focus: #087a68; --am-good: #14634a; --am-good-bg: #e6f5ec; --am-warn: #795719; --am-warn-bg: #fff3dc;
  --am-bad: #9a2424; --am-bad-bg: #fff0ef;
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
.am-sidebar { background: #142e2b; color: #fff; min-height: 100vh; padding: 26px 14px;
  position: sticky; top: 0; align-self: start; height: 100vh; overflow-y: auto; }
.am-brand { display: flex; gap: 10px; align-items: center; padding: 4px 8px 24px; text-decoration: none; color: white; }
.am-brand-mark { height: 38px; width: 38px; border-radius: 10px; display: grid; place-items: center; color: #103d32;
  background: #91e0bd; font-size: 20px; font-weight: 800; flex-shrink: 0; }
.am-brand strong, .am-brand small { display: block; }
.am-brand small { color: #bdd8cf; margin-top: 3px; }
.am-sidebar nav { display: grid; gap: 4px; }
.am-nav-link { display: flex; align-items: center; min-height: 44px; padding: 8px 12px;
  border-radius: 8px; color: #dbede7; font-weight: 600; text-decoration: none; }
.am-nav-link:hover, .am-nav-link[aria-current=page] { background: #244e44; color: #fff; }
.am-nav-link[aria-current=page] { box-shadow: inset 3px 0 #91e0bd; }
.am-sidebar :focus-visible { outline-color: #a1e7ce; }
.am-top { display: flex; align-items: center; justify-content: space-between; min-height: 66px; gap: 8px;
  padding: 8px clamp(12px, 3vw, 32px); background: var(--am-panel); border-bottom: 1px solid var(--am-border); }
.am-top-title, .am-top-actions { display: flex; align-items: center; gap: 8px; min-width: 0; }
.am-top-title { font-weight: 700; }
.am-user { color: var(--am-muted); max-width: 180px; text-overflow: ellipsis; overflow: hidden; white-space: nowrap; }
.am-menu { display: none !important; }
.am-content { max-width: 1420px; margin: auto; padding: clamp(14px, 3vw, 36px); min-width: 0; }
.am-content:focus { outline: none; }
.am-flow { display: grid; gap: 18px; min-width: 0; }
.am-flow h1, .am-flow h2, .am-flow h3, .am-flow p { margin: 0; }
.am-flow h1 { font-size: clamp(26px, 4vw, 36px); letter-spacing: -.035em; line-height: 1.12; }
.am-flow h2 { font-size: 20px; line-height: 1.3; letter-spacing: -.015em; }
.am-flow p { line-height: 1.48; }
.am-page-head { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; justify-content: space-between; }
.am-page-head p { margin-top: 6px; color: var(--am-muted); }
.am-panel { border: 1px solid var(--am-border); border-radius: 16px; background: var(--am-panel);
  padding: clamp(13px, 2vw, 22px); min-width: 0; display: grid; gap: 14px; box-shadow: 0 2px 10px #12352b08; }
.am-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.am-form-grid { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%, 172px), 1fr));
  gap: 12px; align-items: end; }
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
.am-field { display: grid; gap: 5px; min-width: 0; }
.am-field label { font-size: .86rem; font-weight: 700; }
.am-field :is(input,select,textarea), .am-flow :is(td input:not([type=checkbox]),td select) { width: 100%; min-height: 44px;
  min-width: 0; font: inherit; padding: 8px 10px; border: 1px solid var(--am-border); border-radius: 8px;
  color: var(--am-ink); background: var(--am-panel); }
.am-button { display: inline-flex; justify-content: center; align-items: center; cursor: pointer;
  font: inherit; font-weight: 700; min-height: 44px; padding: 8px 13px; border: 1px solid var(--am-border);
  max-width: 100%; min-width: 0; overflow-wrap: anywhere; border-radius: 9px;
  color: var(--am-ink); background: var(--am-panel); text-decoration: none; line-height: 1.2; }
.am-button:hover { background: var(--am-subtle); }
.am-button.am-primary { color: var(--am-accent-ink); background: var(--am-accent); border-color: var(--am-accent); }
.am-button:disabled { opacity: .6; cursor: default; }
.am-meta { color: var(--am-muted); font-size: .88rem; }
.am-badge { display: inline-block; border-radius: 20px; padding: 4px 9px; color: var(--am-muted);
  background: var(--am-subtle); font-weight: 700; font-size: .83rem; }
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
.am-table-wrap { overflow-x: auto; min-width: 0; }
.am-table { width: 100%; text-align: left; border-collapse: collapse; }
.am-table th, .am-table td { padding: 12px 9px; vertical-align: top; border-bottom: 1px solid var(--am-border); overflow-wrap: anywhere; }
.am-table thead { background: var(--am-subtle); font-size: .82rem; color: var(--am-muted); }
.am-table tbody tr:last-child > * { border-bottom: 0; }
.am-table td > :is(input,select) { margin-top: 5px; }
.am-table label { min-height: 44px; display: inline-flex; align-items: center; gap: 6px; }
.am-table input[type=checkbox] { accent-color: var(--am-accent); width: 18px; height: 18px; }
.am-pager { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px; }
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
@media (max-width: 600px) {
  .am-top-title > span { display: none; }
  .am-steps { gap: 4px; font-size: .78rem; }
  .am-steps li { gap: 4px; padding: 6px 4px; }
  .am-step-number { min-width: 20px; min-height: 20px; }
  .am-table, .am-table tbody, .am-table tr, .am-table td, .am-table tbody th { display: block; }
  .am-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .am-table tbody tr { border: 1px solid var(--am-border); border-radius: 10px; margin-bottom: 8px; padding: 5px 10px; }
  .am-table td, .am-table th { border: 0; padding: 6px 0; }
  .am-table td[data-label]::before { content: attr(data-label); display: block; color: var(--am-muted); font-size: .8rem; font-weight: 700; }
}
@media (prefers-color-scheme: dark) {
  .am-shell { --am-bg: #10201e; --am-panel: #182d29; --am-subtle: #223d35; --am-border: #466359;
    --am-ink: #eff8f3; --am-muted: #c0d7cc; --am-accent: #91e0bd; --am-accent-ink: #102c22; --am-focus: #a1e7ce;
    --am-good: #a1e7ce; --am-good-bg: #244539; --am-warn: #f8daa0; --am-warn-bg: #493822;
    --am-bad: #ffb3af; --am-bad-bg: #472727; }
}
`;
