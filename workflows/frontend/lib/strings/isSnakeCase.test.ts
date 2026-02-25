import { describe, it, expect } from 'vitest';
import { isSnakeCase } from './isSnakeCase';

describe('isSnakeCase', () => {
  describe('valid snake_case names', () => {
    it('accepts simple lowercase names', () => {
      expect(isSnakeCase('hello')).toBe(true);
      expect(isSnakeCase('world')).toBe(true);
    });

    it('accepts names with underscores', () => {
      expect(isSnakeCase('get_user')).toBe(true);
      expect(isSnakeCase('get_user_info')).toBe(true);
      expect(isSnakeCase('my_long_function_name')).toBe(true);
    });

    it('accepts names with numbers', () => {
      expect(isSnakeCase('get_user_v2')).toBe(true);
      expect(isSnakeCase('parse123')).toBe(true);
      expect(isSnakeCase('step1_process')).toBe(true);
    });

    it('accepts names starting with underscore', () => {
      expect(isSnakeCase('_private')).toBe(true);
      expect(isSnakeCase('_get_user')).toBe(true);
      expect(isSnakeCase('_internal_func')).toBe(true);
    });
  });

  describe('invalid names - Python identifier rules', () => {
    it('rejects names starting with a digit', () => {
      expect(isSnakeCase('1test')).toBe(false);
      expect(isSnakeCase('123abc')).toBe(false);
      expect(isSnakeCase('1_foo')).toBe(false);
    });

    it('rejects names with only underscore followed by digit', () => {
      expect(isSnakeCase('_1test')).toBe(false);
      expect(isSnakeCase('_123')).toBe(false);
    });
  });

  describe('invalid names - format rules', () => {
    it('rejects uppercase letters', () => {
      expect(isSnakeCase('Hello')).toBe(false);
      expect(isSnakeCase('getUser')).toBe(false);
      expect(isSnakeCase('GET_USER')).toBe(false);
      expect(isSnakeCase('camelCase')).toBe(false);
    });

    it('rejects hyphens', () => {
      expect(isSnakeCase('get-user')).toBe(false);
      expect(isSnakeCase('my-function')).toBe(false);
    });

    it('rejects spaces', () => {
      expect(isSnakeCase('get user')).toBe(false);
      expect(isSnakeCase(' hello')).toBe(false);
      expect(isSnakeCase('hello ')).toBe(false);
    });

    it('rejects special characters', () => {
      expect(isSnakeCase('get@user')).toBe(false);
      expect(isSnakeCase('hello!')).toBe(false);
      expect(isSnakeCase('func$name')).toBe(false);
    });

    it('rejects empty string', () => {
      expect(isSnakeCase('')).toBe(false);
    });

    it('rejects double underscores in middle', () => {
      expect(isSnakeCase('get__user')).toBe(false);
      expect(isSnakeCase('hello___world')).toBe(false);
    });

    it('rejects trailing underscores', () => {
      expect(isSnakeCase('hello_')).toBe(false);
      expect(isSnakeCase('get_user_')).toBe(false);
    });

    it('rejects leading double underscores', () => {
      expect(isSnakeCase('__init__')).toBe(false);
      expect(isSnakeCase('__private')).toBe(false);
    });
  });
});
