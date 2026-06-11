import { describe, it, expect } from 'vitest';
import { toLwcTime } from '../timeFormat';

describe('toLwcTime', () => {
  describe('Daily/Weekly/Monthly format (length === 10)', () => {
    it('should return string as-is for daily format "YYYY-MM-DD"', () => {
      const result = toLwcTime('2024-02-26');
      expect(result).toBe('2024-02-26');
      expect(typeof result).toBe('string');
    });

    it('should return string as-is for weekly format', () => {
      const result = toLwcTime('2024-02-26');
      expect(result).toBe('2024-02-26');
    });

    it('should return string as-is for monthly format', () => {
      const result = toLwcTime('2024-02-01');
      expect(result).toBe('2024-02-01');
    });

    it('should handle edge case: exact 10 characters', () => {
      const input = '2024-12-31';
      expect(input.length).toBe(10);
      const result = toLwcTime(input);
      expect(result).toBe('2024-12-31');
    });
  });

  describe('Intraday format (length > 10)', () => {
    it('should return Unix timestamp (seconds) for intraday format "YYYY-MM-DDTHH:MM:SS"', () => {
      const result = toLwcTime('2024-02-26T09:30:00');
      expect(typeof result).toBe('number');
      // 2024-02-26T09:30:00 in Unix timestamp (seconds)
      // This is timezone dependent, so we'll check it's a reasonable number
      expect(result).toBeGreaterThan(1700000000); // After 2023-11-14
      expect(result).toBeLessThan(1800000000); // Before 2027-02-13
    });

    it('should return different timestamps for different times', () => {
      const result1 = toLwcTime('2024-02-26T09:30:00');
      const result2 = toLwcTime('2024-02-26T10:00:00');
      expect(result1).not.toBe(result2);
      expect(result2).toBeGreaterThan(result1);
    });

    it('should handle intraday format with single digit month/day/hour', () => {
      const result = toLwcTime('2024-1-2T9:3:0');
      expect(typeof result).toBe('number');
    });
  });

  describe('Edge cases and error handling', () => {
    it('should handle empty string', () => {
      const result = toLwcTime('');
      // Empty string has length 0, not 10, so it goes to intraday branch
      // new Date('') returns Invalid Date, getTime() returns NaN
      expect(result).toBeNaN();
    });

    it('should handle null/undefined input', () => {
      // @ts-expect-error Testing invalid input
      expect(() => toLwcTime(null)).toThrow();
      // @ts-expect-error Testing invalid input
      expect(() => toLwcTime(undefined)).toThrow();
    });

    it('should handle malformed date string with length 10 (treated as daily)', () => {
      const result = toLwcTime('not-a-date');
      // 'not-a-date' has length 10, so it's treated as daily format
      // Function returns string as-is (potential issue: no validation)
      expect(result).toBe('not-a-date');
    });

    it('should handle malformed date string with length > 10 (returns NaN)', () => {
      const result = toLwcTime('2024-02-26T25:70:00'); // Invalid time
      // new Date('2024-02-26T25:70:00') returns Invalid Date
      // getTime() returns NaN, Math.floor(NaN) returns NaN
      expect(result).toBeNaN();
    });

    it('should handle string with exactly 10 chars but invalid format', () => {
      const result = toLwcTime('abcdefghij');
      // Length is 10, returns string as-is (even though it's not a valid date)
      expect(result).toBe('abcdefghij');
    });
  });

  describe('Consistency checks', () => {
    it('should return string type for daily data', () => {
      const dailyResult = toLwcTime('2024-02-26');
      expect(typeof dailyResult).toBe('string');
    });

    it('should return number type for intraday data', () => {
      const intradayResult = toLwcTime('2024-02-26T09:30:00');
      expect(typeof intradayResult).toBe('number');
    });

    it('should be pure function (same input = same output)', () => {
      const input = '2024-02-26T09:30:00';
      const result1 = toLwcTime(input);
      const result2 = toLwcTime(input);
      expect(result1).toBe(result2);
    });
  });
});
