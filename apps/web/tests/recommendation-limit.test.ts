import {
  DEFAULT_LIMIT,
  LIMIT_KEY,
  clampLimit,
  readLimit,
  saveLimit,
} from "../lib/recommendation-limit";

afterEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("the number of people shown per kind", () => {
  it("is three until the member chooses", () => {
    expect(readLimit()).toBe(DEFAULT_LIMIT);
    expect(DEFAULT_LIMIT).toBe(3);
  });

  it.each([
    [1, 1],
    [6, 6],
    [0, 1],
    [9, 6],
    [-4, 1],
    [2.5, 3],
    [Number.NaN, 3],
    ["4", 4],
    ["abc", 3],
    [undefined, 3],
  ])("clamps %j to %j", (value, expected) => {
    expect(clampLimit(value)).toBe(expected);
  });

  it("is kept in this browser and read back", () => {
    expect(saveLimit(5)).toBe(5);
    expect(window.localStorage.getItem(LIMIT_KEY)).toBe("5");
    expect(readLimit()).toBe(5);
  });

  it("ignores a stored value that is not a number from one to six", () => {
    window.localStorage.setItem(LIMIT_KEY, "banana");
    expect(readLimit()).toBe(3);
    window.localStorage.setItem(LIMIT_KEY, "40");
    expect(readLimit()).toBe(6);
  });

  it("falls back to the default when storage is not available", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(readLimit()).toBe(3);
    expect(saveLimit(4)).toBe(4);
    expect(readLimit()).toBe(4);
  });
});
