import "@testing-library/jest-dom/vitest";
import { configure } from "@testing-library/react";

// findBy* and waitFor give up after one second by default. When the whole suite runs on a busy
// machine, a screen can take longer than that to settle, and an unrelated test fails once. A
// test that is really wrong still fails; it only waits a little longer to say so.
configure({ asyncUtilTimeout: 5000 });
