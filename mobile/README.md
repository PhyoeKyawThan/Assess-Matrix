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
