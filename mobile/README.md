# Assess-Matrix universal application

Expo SDK 58 application for Android and responsive web. Route files under
`src/app` only select role shells; authentication, navigation and UI behavior
live under `src/features` and `src/shared`.

```bash
npm ci
npm run typecheck
npm run lint
npm run test
npm run export:web
```

Native sessions store JWTs in SecureStore. Web sessions use same-origin
HttpOnly cookies and CSRF. Browser JavaScript does not receive JWTs.

Run the Django development server on port 8000 and use `npm run web` on
`http://localhost:8081`. The Expo server forwards `/api/v1/` to Django.
For Android, start an emulator and use `npm run android`. The default API
address uses the emulator's host bridge. A physical device needs its own
`EXPO_PUBLIC_API_URL`. Production web must serve the API on the app's origin.

Academic calendars and assessment schedules use browser date and time controls
on web and system pickers on Android. Datetimes are selected in Myanmar time.


## Responsive workspaces

The Expo routes use the design in `design-reference/`. The reference is standalone and uses sample data. The running app keeps its existing authentication, role gates and API clients. A user can only navigate the workspace assigned to their account.

- Desktop web uses a fixed-width sidebar. At 960 px and below, the menu opens a drawer and the five most common destinations remain in the bottom bar. The account menu contains sign-out. Native sign-out is in the navigation drawer or sidebar.
- Theme and language use the existing saved preferences. The calendar chip appears for administrators and Student Affairs when one period covers the current time.
- The lecturer can open an assigned offering, select a draft plan, and add named items with allocated marks. The available balance reflects the saved plan allocations. The server still validates the plan and all publication transitions. The current API saves the allocation and item in separate requests. If item creation fails after an allocation is saved, retry the form or use **Finish item** on the web draft plan.
- Shared React Native headings, panels, metrics and progress bars live in `src/shared/components/workspace.tsx`. Shared web controls, table breakpoints and dialog styles live in `src/features/shell/presentation/workspace-styles.ts`.
