/**
 * Tests for API Zod schemas.
 */

import {
  HealthResponseSchema,
  ReadinessResponseSchema,
  AuthSyncResponseSchema,
  ErrorBodySchema,
  ErrorResponseSchema,
  UserRoleSchema,
  ErrorCodeSchema,
} from './api';

describe('API Schemas', () => {
  describe('UserRoleSchema', () => {
    it('accepts valid roles', () => {
      expect(UserRoleSchema.parse('USER')).toBe('USER');
      expect(UserRoleSchema.parse('ADMIN')).toBe('ADMIN');
    });

    it('rejects invalid roles', () => {
      expect(() => UserRoleSchema.parse('SUPERADMIN')).toThrow();
      expect(() => UserRoleSchema.parse('user')).toThrow();
    });
  });

  describe('ErrorCodeSchema', () => {
    it('accepts all valid error codes', () => {
      const validCodes = [
        'VALIDATION_ERROR',
        'UNAUTHENTICATED',
        'FORBIDDEN',
        'NOT_FOUND',
        'METHOD_NOT_ALLOWED',
        'PAYLOAD_TOO_LARGE',
        'PROFILE_REQUIRED',
        'RATE_LIMITED',
        'INTERNAL_ERROR',
        'PRICE_UNAVAILABLE',
        'SERVICE_UNAVAILABLE',
      ];

      for (const code of validCodes) {
        expect(ErrorCodeSchema.parse(code)).toBe(code);
      }
    });

    it('rejects invalid error codes', () => {
      expect(() => ErrorCodeSchema.parse('UNKNOWN_ERROR')).toThrow();
    });
  });

  describe('HealthResponseSchema', () => {
    it('accepts valid health response', () => {
      const result = HealthResponseSchema.parse({ status: 'ok' });
      expect(result).toEqual({ status: 'ok' });
    });

    it('rejects invalid status', () => {
      expect(() => HealthResponseSchema.parse({ status: 'error' })).toThrow();
    });

    it('rejects missing status', () => {
      expect(() => HealthResponseSchema.parse({})).toThrow();
    });
  });

  describe('ReadinessResponseSchema', () => {
    it('accepts valid readiness response', () => {
      const result = ReadinessResponseSchema.parse({
        status: 'ok',
        checks: { database: 'ok', cache: 'ok' },
      });
      expect(result).toEqual({
        status: 'ok',
        checks: { database: 'ok', cache: 'ok' },
      });
    });

    it('accepts empty checks object', () => {
      const result = ReadinessResponseSchema.parse({
        status: 'ok',
        checks: {},
      });
      expect(result.checks).toEqual({});
    });

    it('rejects missing checks', () => {
      expect(() =>
        ReadinessResponseSchema.parse({ status: 'ok' })
      ).toThrow();
    });
  });

  describe('AuthSyncResponseSchema', () => {
    it('accepts valid auth sync response with email', () => {
      const result = AuthSyncResponseSchema.parse({
        user_id: '123e4567-e89b-12d3-a456-426614174000',
        email: 'user@example.com',
        role: 'USER',
        has_profile: true,
      });

      expect(result).toEqual({
        user_id: '123e4567-e89b-12d3-a456-426614174000',
        email: 'user@example.com',
        role: 'USER',
        has_profile: true,
      });
    });

    it('accepts null email (Firebase phone auth)', () => {
      const result = AuthSyncResponseSchema.parse({
        user_id: '123e4567-e89b-12d3-a456-426614174000',
        email: null,
        role: 'USER',
        has_profile: false,
      });

      expect(result.email).toBeNull();
    });

    it('validates user_id as UUID', () => {
      expect(() =>
        AuthSyncResponseSchema.parse({
          user_id: 'not-a-uuid',
          email: 'user@example.com',
          role: 'USER',
          has_profile: false,
        })
      ).toThrow();
    });

    it('validates email format when present', () => {
      expect(() =>
        AuthSyncResponseSchema.parse({
          user_id: '123e4567-e89b-12d3-a456-426614174000',
          email: 'invalid-email',
          role: 'USER',
          has_profile: false,
        })
      ).toThrow();
    });

    it('validates role enum', () => {
      expect(() =>
        AuthSyncResponseSchema.parse({
          user_id: '123e4567-e89b-12d3-a456-426614174000',
          email: 'user@example.com',
          role: 'SUPERUSER',
          has_profile: false,
        })
      ).toThrow();
    });

    it('accepts ADMIN role', () => {
      const result = AuthSyncResponseSchema.parse({
        user_id: '123e4567-e89b-12d3-a456-426614174000',
        email: 'admin@example.com',
        role: 'ADMIN',
        has_profile: true,
      });

      expect(result.role).toBe('ADMIN');
    });
  });

  describe('ErrorBodySchema', () => {
    it('accepts error with details', () => {
      const result = ErrorBodySchema.parse({
        code: 'VALIDATION_ERROR',
        message: 'Invalid input',
        request_id: 'req-123',
        details: [
          { field: 'email', issue: 'Invalid email format' },
          { field: 'password', issue: 'Too short' },
        ],
      });

      expect(result.details).toHaveLength(2);
    });

    it('defaults details to empty array when missing', () => {
      const result = ErrorBodySchema.parse({
        code: 'UNAUTHENTICATED',
        message: 'Authentication required',
        request_id: 'req-456',
      });

      expect(result.details).toEqual([]);
    });

    it('defaults details to empty array when undefined', () => {
      const result = ErrorBodySchema.parse({
        code: 'NOT_FOUND',
        message: 'Resource not found',
        request_id: 'req-789',
        details: undefined,
      });

      expect(result.details).toEqual([]);
    });
  });

  describe('ErrorResponseSchema', () => {
    it('accepts valid error response', () => {
      const result = ErrorResponseSchema.parse({
        error: {
          code: 'FORBIDDEN',
          message: 'Access denied',
          request_id: 'req-abc',
          details: [],
        },
      });

      expect(result.error.code).toBe('FORBIDDEN');
    });

    it('requires error wrapper object', () => {
      expect(() =>
        ErrorResponseSchema.parse({
          code: 'FORBIDDEN',
          message: 'Access denied',
          request_id: 'req-abc',
        })
      ).toThrow();
    });
  });
});