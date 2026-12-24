# React + Vite

This template provides a minimal setup to get React working in Vite with HMR and some Oxlint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend using TypeScript with type-aware lint rules enabled. Check out the [TS template](https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts) for information on how to integrate TypeScript and Oxlint's TypeScript related rules in your project.

## MOD-SA frontend notes

- Routes (react-router, `BrowserRouter`): `/` landing, `/chat` chat, `/about`, `/faq`, `/privacy`. Nginx falls back to `index.html`, so direct loads work; `npm run build && npm run preview` does the same locally.
- Design tokens are CSS variables in `src/index.css` (light, plus a dark set under `[data-theme="dark"]`). Components are styled in `src/App.css`. Do not hard-code colors.
- Font: Inter + Noto Sans Thai, self-hosted through `@fontsource`. No CDN fonts.
- Page copy lives in `src/i18n/locales.ts` (Thai and English). Search for `TODO(owner)` for decisions that need the project owner: official logo, Student Affairs contact, privacy retention and wording.
- Visual checks without the backend: `node scripts/mock-browser-api.mjs` (port 8000), then `npm run dev`. Include `500`, `no-source` or `delay` in a question to trigger error, no-source and slow states.
