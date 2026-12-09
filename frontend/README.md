# Web app

The reviewer's screens, built with Next.js and Tailwind. All data comes from the backend
through this app's `/api` proxy, so the browser only ever talks to one address.

| Screen | Path | What it is for |
|---|---|---|
| Homepage | `/` | What the app is for and how it works. Open to everyone; shows no live data. |
| Sign-in | `/login` | Choose a seeded development user. Stands in for real sign-in. |
| Inbox | `/inbox` | Open requests, most urgent deadline first, with lane, proposed amount and why. |
| New request | `/upload` | Upload pre-authorisation documents. The only screen a hospital desk user sees. |
| Case | `/cases/{id}` | Documents with evidence boxes, values read, charges and deductions, checks, draft reply, decision, history. |
| Policies | `/policies` | Each policy's structured terms with clause numbers; confirm them. |
| Dashboard | `/dashboard` | Counts and timings from the requests in the system. |

## Run

Start the backend API and worker first (see the repository README), then:

```sh
npm install
npm run dev        # http://localhost:3000
```

`BACKEND_URL` sets where `/api` is passed on to (default `http://127.0.0.1:8000`).

```sh
npm run lint
npm run build
```

## Notes

- Dark mode is a `dark` class on `<html>`, set before first paint by `ThemeScript` from the
  saved choice or the device setting. `app/globals.css` turns each colour scale upside down
  under that class, so screens need no per-element dark styles.
- The homepage animates with Motion (`components/home/Motion.tsx`, `CasePreview.tsx`) and a
  small three.js scene (`PaperField.tsx`). three.js is loaded only on wide screens, pauses
  off screen, and everything honours the device's reduce-motion setting.
- Sign-in keeps the chosen development user in the browser and sends it as a header. The
  backend refuses this outside local and test environments. Real sign-in replaces it in
  Phase 6.
- Page images are fetched with that header and shown from memory, because an `<img>` tag
  cannot send one.
- Evidence boxes are in the pixel space of the page image the backend renders, and are drawn
  as a share of the image size, so they stay in place at any zoom.
- The case screen refreshes every few seconds, and several times a second while a request is
  being read, so the progress panel follows the reader page by page and a correction's
  re-check appears without a reload.
