import { z } from 'zod';
import { api, ApiError, ValidationError, NetworkError, setTokenProvider, setUnauthorizedHandler, setTokenRefresher } from './api-client';

const mockFetch = jest.fn();
global.fetch = mockFetch;
const originalEnv = process.env.NEXT_PUBLIC_API_BASE_URL;

describe('api-client', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    process.env.NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000/api/v1';
    setTokenProvider(() => Promise.resolve(null));
    setUnauthorizedHandler(async () => {});
  });

  afterEach(() => {
    if (originalEnv !== undefined) {
      process.env.NEXT_PUBLIC_API_BASE_URL = originalEnv;
    } else {
      delete process.env.NEXT_PUBLIC_API_BASE_URL;
    }
  });

  describe('URL building', () => {
    it('builds correct URL', async () => {
      const schema = z.object({ status: z.string() });
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ status: 'ok' }) });
      await api.get('/health', schema, { skipAuth: true });
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/health', expect.objectContaining({ method: 'GET' }));
    });
  });

  describe('successful responses', () => {
    it('validates data', async () => {
      const schema = z.object({ status: z.literal('ok') });
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ status: 'ok' }) });
      const result = await api.get('/health', schema, { skipAuth: true });
      expect(result).toEqual({ status: 'ok' });
    });
  });

  describe('error handling', () => {
    it('throws ApiError for 401', async () => {
      const schema = z.object({ status: z.string() });
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 401,
        headers: new Headers(),
        json: () => Promise.resolve({ error: { code: 'UNAUTHENTICATED', message: 'Auth required', request_id: 'req-123', details: [] } }),
      });
      await expect(api.get('/test', schema, { skipUnauthorizedHandler: true })).rejects.toThrow(ApiError);
    });

    it('throws ValidationError', async () => {
      const schema = z.object({ status: z.literal('ok'), required_field: z.string() });
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ status: 'ok' }) });
      await expect(api.get('/health', schema, { skipAuth: true })).rejects.toThrow(ValidationError);
    });

    it('throws NetworkError', async () => {
      const schema = z.object({ status: z.string() });
      mockFetch.mockRejectedValueOnce(new Error('Network failure'));
      await expect(api.get('/health', schema, { skipAuth: true })).rejects.toThrow(NetworkError);
    });
  });

  describe('authentication', () => {
    it('adds Authorization header', async () => {
      setTokenProvider(() => Promise.resolve('test-token'));
      const schema = z.object({ user_id: z.string() });
      mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ user_id: '123' }) });
      await api.post('/auth/sync', schema);
      expect(mockFetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Bearer test-token' }) }));
    });
  });



  describe('401 retry with token refresh', () => {
    it('retries once with fresh token on 401', async () => {
      let callCount = 0;
      setTokenProvider(() => Promise.resolve('stale-token'));
      setTokenRefresher(() => {
        callCount++;
        return Promise.resolve('fresh-token');
      });

      const schema = z.object({ data: z.string() });
      
      mockFetch
        .mockResolvedValueOnce({
          ok: false,
          status: 401,
          headers: new Headers(),
          json: () => Promise.resolve({ 
            error: { code: 'UNAUTHENTICATED', message: 'Token expired', request_id: 'req-401', details: [] } 
          }),
        })
        .mockResolvedValueOnce({
          ok: true,
          json: () => Promise.resolve({ data: 'success' }),
        });

      const result = await api.get('/protected', schema);

      expect(result).toEqual({ data: 'success' });
      expect(mockFetch).toHaveBeenCalledTimes(2);
      expect(callCount).toBe(1);
      expect(mockFetch).toHaveBeenNthCalledWith(2, expect.any(String), 
        expect.objectContaining({ 
          headers: expect.objectContaining({ Authorization: 'Bearer fresh-token' }) 
        })
      );
    });

    it('calls unauthorized handler after retry fails', async () => {
      const unauthorizedHandler = jest.fn();
      setTokenProvider(() => Promise.resolve('stale-token'));
      setTokenRefresher(() => Promise.resolve('fresh-token'));
      setUnauthorizedHandler(unauthorizedHandler);

      const schema = z.object({ data: z.string() });
      
      mockFetch
        .mockResolvedValueOnce({
          ok: false,
          status: 401,
          headers: new Headers(),
          json: () => Promise.resolve({ 
            error: { code: 'UNAUTHENTICATED', message: 'Token expired', request_id: 'req-401-1', details: [] } 
          }),
        })
        .mockResolvedValueOnce({
          ok: false,
          status: 401,
          headers: new Headers(),
          json: () => Promise.resolve({ 
            error: { code: 'UNAUTHENTICATED', message: 'Still unauthorized', request_id: 'req-401-2', details: [] } 
          }),
        });

      await expect(api.get('/protected', schema)).rejects.toThrow(ApiError);

      expect(mockFetch).toHaveBeenCalledTimes(2);
      expect(unauthorizedHandler).toHaveBeenCalledTimes(1);
    });

    it('does not retry on other errors', async () => {
      setTokenProvider(() => Promise.resolve('token'));
      setTokenRefresher(() => Promise.resolve('fresh-token'));

      const schema = z.object({ data: z.string() });
      
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 404,
        headers: new Headers(),
        json: () => Promise.resolve({ 
          error: { code: 'NOT_FOUND', message: 'Not found', request_id: 'req-404', details: [] } 
        }),
      });

      await expect(api.get('/missing', schema)).rejects.toThrow(ApiError);

      expect(mockFetch).toHaveBeenCalledTimes(1);
    });
  });
  describe('environment validation', () => {
    it('throws when env not set', async () => {
      delete process.env.NEXT_PUBLIC_API_BASE_URL;
      const schema = z.object({ status: z.string() });
      await expect(api.get('/health', schema)).rejects.toThrow('NEXT_PUBLIC_API_BASE_URL environment variable is not set');
    });
  });
});