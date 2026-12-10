/**
 * The login, settings and admin screens are UI only. They run against fake in-memory
 * data and exist only when the build sets VITE_PORTAL_MOCK=true. This is a build-time
 * constant, so a production build drops those screens and their fake data completely.
 */
export const PORTAL_MOCK = import.meta.env.VITE_PORTAL_MOCK === "true";
