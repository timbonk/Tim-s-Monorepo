import { describe, it, expect } from 'vitest';
import { isEnumValue } from './isEnumValue';

enum StringEnum {
  FOO = 'foo',
  BAR = 'bar',
  BAZ = 'baz',
}

describe('isEnumValue', () => {
  it('returns true for valid enum values', () => {
    expect(isEnumValue(StringEnum, 'foo')).toBe(true);
    expect(isEnumValue(StringEnum, 'bar')).toBe(true);
    expect(isEnumValue(StringEnum, 'baz')).toBe(true);
  });

  it('returns true when using enum member directly', () => {
    expect(isEnumValue(StringEnum, StringEnum.FOO)).toBe(true);
    expect(isEnumValue(StringEnum, StringEnum.BAR)).toBe(true);
  });

  it('returns false for invalid values', () => {
    expect(isEnumValue(StringEnum, 'invalid')).toBe(false);
    expect(isEnumValue(StringEnum, 'FOO')).toBe(false); // key, not value
    expect(isEnumValue(StringEnum, '')).toBe(false);
  });

  it('returns false for non-string values', () => {
    expect(isEnumValue(StringEnum, null)).toBe(false);
    expect(isEnumValue(StringEnum, undefined)).toBe(false);
    expect(isEnumValue(StringEnum, 123)).toBe(false);
    expect(isEnumValue(StringEnum, {})).toBe(false);
    expect(isEnumValue(StringEnum, [])).toBe(false);
  });
});
