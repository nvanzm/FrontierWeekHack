import { describe, expect, it } from "vitest";

import { ScrollFocus } from "../src/domain/ScrollFocus";

describe("ScrollFocus", () => {
  const focus = new ScrollFocus(200);

  it("is 0 at the top, 1 after the range and clamped in between", () => {
    expect(focus.progress(0)).toBe(0);
    expect(focus.progress(100)).toBe(0.5);
    expect(focus.progress(5000)).toBe(1);
    expect(focus.progress(-30)).toBe(0);
  });
});
