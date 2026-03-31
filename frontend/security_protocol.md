## GET /analytics/admin/
    Admin-only. JWT must have role: "admin" or backend returns 403.

/**
 * SECURITY NOTE: The backend field is called "username" even
 * though the value is an email address. This is a FastAPI
 * OAuth2 convention. The UI labels it "Email" but the POST
 * body sends it as "username". axiosClient handles this mapping.
 */

## Security Note #1 — REQUEST INTERCEPTOR — Attach JWT to every outgoing request

We read the token from localStorage here as a fallback. The Zustand store is the primary source, but interceptors run outside of React, so we can't call useAuthStore() here. This is safe because we always re-validate with /auth/me on load.

/**
 * The user object stored in Zustand (in-memory).
 * Combines the token from /auth/login and profile from /auth/me.
 *
 * SECURITY NOTE: `token` lives in Zustand memory primarily.
 * We write it to localStorage only as a session-persistence
 * fallback, and re-validate it with /auth/me on every app load.
 * If /auth/me returns 401, we wipe localStorage immediately.
 */

/**
 * GET /auth/me response.
 *
 * SECURITY NOTE: We ALWAYS call this after login and on every
 * app load to confirm identity server-side. We never trust a
 * role that only lives in localStorage — a user could open
 * DevTools and change it. The JWT is cryptographically signed
 * so the role inside it is trustworthy for UI decisions, but
 * /auth/me gives us server confirmation, which is the gold standard.
 */

## RESPONSE INTERCEPTOR — Handle 401 globally

If any API call returns 401 (token expired or invalid), we clear storage and force the user back to login. This means you never need to handle 401 manually in any
individual API function.

`isLoading`: `true`, // Starts true in authStore.ts — app must verify session before rendering

## Immediately verify identity server-side — never trust the token payload alone
  const { data: meData } = await axiosClient.get<AuthMeResponse>("/auth/me");

## GET /auth/me
    Called on every app load to re-validate a persisted token. If this throws, the token is expired/invalid — caller handles cleanup.
    On every app load, check if we have a stored token and re-validate it with the server via GET /auth/me. This is what makes "remember me" work securely.

## src/components/ProtectedRoute.tsx
/**
 * Wraps any route that requires authentication.
 *
 * While isLoading is true (app is verifying the stored token with /auth/me),
 * we render nothing — this prevents a flash of the login page for valid sessions.
 *
 * Usage in App.tsx:
 *   <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
 *     <Route path="/admin/courses" element={<AdminDashboard />} />
 *   </Route>
 */

## 🔐 Security Note #2 — Why `ProtectedRoute` Uses `isLoading`

Without the `isLoading` guard, here's what happens on page refresh:

1. User refreshes /admin/courses
2. Zustand initializes with user: null (memory cleared)
3. ProtectedRoute sees null → redirects to /login  ← WRONG FLASH
4. getMe() resolves → user is valid → but they're already on /login

## POST /admin/upload
    Takes a File object from an <input type="file"> element.
    onProgress callback receives 0–100 so the UI can drive a progress bar.

- Why `onUploadProgress`?
Video files are large. Without a progress callback, the user sees nothing for 30–60 seconds and assumes the upload broke. 
This is called in the Axios config and fires as the browser streams bytes to the server.

## GET /analytics/user/
 * Trainee only.
 * user_id is extracted from the JWT on the backend — we send nothing in the body.

## GET /analytics/admin/
 * Admin only. Backend returns 403 if called with a trainee JWT.

## Security Note 3: Passing tokens in query params is necessary here because
   * the browser WebSocket API does not support custom headers.
   * The backend validates this token before accepting the connection.
   * Use HTTPS/WSS in production so the token is encrypted in transit.

## /**
 * SECURITY NOTE: user_id is intentionally absent from this payload.
 * The backend extracts it securely from the JWT token server-side.
 * Never send user_id from the client — it can be spoofed.
 */

 /**
 * SECURITY NOTE: audio_chunk is Base64-encoded MP3/WAV.
 * We decode it into a Blob URL for playback and immediately
 * revoke the URL after use to free memory and prevent leaks.
 */

 /**
 * CRITICAL — Two completely separate identifiers on this type:
 *
 *   session.id          → Use for: WebSocket URL, quiz endpoints
 *   session.video_s3_key → Use for: GET /admin/stream/{video_s3_key}
 *
 * NEVER swap these. The backend will silently 404 or
 * connect to the wrong session if you mix them up.
 */