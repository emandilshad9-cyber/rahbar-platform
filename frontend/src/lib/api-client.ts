/**
 * Type-safe API client for Rahbar backend.
 *
 * Handles:
 * - Base URL configuration (avoiding double /api/v1)
 * - Firebase ID token injection
 * - Zod response validation
 * - Structured error handling (401, 429, 503)
 * - 401 retry with token refresh
 */

import { z } from "zod";
import type { ErrorResponseParsed as ErrorResponse } from "@/lib/schemas/api";
import { ErrorResponseSchema } from "@/lib/schemas/api";

function getBaseUrl(): string {
  const envUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!envUrl) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL environment variable is not set");
  }
  return envUrl.replace(/\/+$/, "");
}

export class ApiError extends Error {
  public readonly status: number;
  public readonly body: ErrorResponse;
  public readonly retryAfter: number | null;

  constructor(status: number, body: ErrorResponse, retryAfter: number | null = null) {
    super(body.error.message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
    this.retryAfter = retryAfter;
  }

  get isUnauthenticated(): boolean {
    return this.status === 401 || this.body.error.code === "UNAUTHENTICATED";
  }

  get isRateLimited(): boolean {
    return this.status === 429 || this.body.error.code === "RATE_LIMITED";
  }

  get isServiceUnavailable(): boolean {
    return this.status === 503 || this.body.error.code === "SERVICE_UNAVAILABLE";
  }
}

export class ValidationError extends Error {
  public readonly zodError: z.ZodError;

  constructor(zodError: z.ZodError) {
    super(`Response validation failed: ${zodError.message}`);
    this.name = "ValidationError";
    this.zodError = zodError;
  }
}

export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NetworkError";
  }
}

type TokenProvider = () => Promise<string | null>;
type UnauthorizedHandler = () => Promise<void>;
type TokenRefresher = () => Promise<string | null>;

let tokenProvider: TokenProvider | null = null;
let unauthorizedHandler: UnauthorizedHandler | null = null;
let tokenRefresher: TokenRefresher | null = null;

export function setTokenProvider(provider: TokenProvider): void {
  tokenProvider = provider;
}

export function setUnauthorizedHandler(handler: UnauthorizedHandler): void {
  unauthorizedHandler = handler;
}

export function setTokenRefresher(refresher: TokenRefresher): void {
  tokenRefresher = refresher;
}

interface RequestOptions {
  skipAuth?: boolean;
  headers?: Record<string, string>;
  body?: unknown;
  signal?: AbortSignal;
  skipUnauthorizedHandler?: boolean;
  isRetry?: boolean;
}

function buildUrl(path: string): string {
  const baseUrl = getBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${baseUrl}${normalizedPath}`;
}

function parseRetryAfter(response: Response): number | null {
  const retryAfter = response.headers.get("Retry-After");
  if (!retryAfter) return null;

  const seconds = parseInt(retryAfter, 10);
  if (!isNaN(seconds)) return seconds;

  const date = Date.parse(retryAfter);
  if (!isNaN(date)) {
    const diff = Math.ceil((date - Date.now()) / 1000);
    return diff > 0 ? diff : null;
  }

  return null;
}

export async function request<T>(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  schema: z.ZodType<T>,
  options: RequestOptions = {}
): Promise<T> {
  const url = buildUrl(path);

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  if (!options.skipAuth && !options.isRetry && tokenProvider) {
    const token = await tokenProvider();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  if (!response.ok) {
    const retryAfter = parseRetryAfter(response);

    let errorResponse: ErrorResponse;
    try {
      const errorData: unknown = await response.json();
      const parseResult = ErrorResponseSchema.safeParse(errorData);
      if (parseResult.success) {
        errorResponse = parseResult.data;
      } else {
        errorResponse = {
          error: {
            code: "INTERNAL_ERROR",
            message: "Unexpected error response format",
            request_id: "unknown",
            details: [],
          },
        };
      }
    } catch {
      errorResponse = {
        error: {
          code: "INTERNAL_ERROR",
          message: `HTTP ${response.status}: ${response.statusText}`,
          request_id: "unknown",
          details: [],
        },
      };
    }

    const apiError = new ApiError(response.status, errorResponse, retryAfter);

    if (apiError.isUnauthenticated && !options.isRetry && tokenRefresher && !options.skipAuth) {
      try {
        const freshToken = await tokenRefresher();
        if (freshToken) {
          return request(method, path, schema, {
            ...options,
            isRetry: true,
            skipAuth: true,
            headers: {
              ...options.headers,
              Authorization: `Bearer ${freshToken}`,
            },
          });
        }
      } catch {
      }
    }

    if (apiError.isUnauthenticated && !options.skipUnauthorizedHandler && unauthorizedHandler) {
      await unauthorizedHandler();
    }

    throw apiError;
  }

  let data: unknown;
  try {
    data = await response.json();
  } catch {
    throw new NetworkError("Failed to parse JSON response");
  }

  const parseResult = schema.safeParse(data);

  if (!parseResult.success) {
    throw new ValidationError(parseResult.error);
  }

  return parseResult.data;
}

export const api = {
  get<T>(path: string, schema: z.ZodType<T>, options?: RequestOptions): Promise<T> {
    return request("GET", path, schema, options);
  },

  post<T>(
    path: string,
    schema: z.ZodType<T>,
    body?: unknown,
    options?: RequestOptions
  ): Promise<T> {
    return request("POST", path, schema, { ...options, body });
  },

  put<T>(
    path: string,
    schema: z.ZodType<T>,
    body?: unknown,
    options?: RequestOptions
  ): Promise<T> {
    return request("PUT", path, schema, { ...options, body });
  },

  patch<T>(
    path: string,
    schema: z.ZodType<T>,
    body?: unknown,
    options?: RequestOptions
  ): Promise<T> {
    return request("PATCH", path, schema, { ...options, body });
  },

  delete<T>(path: string, schema: z.ZodType<T>, options?: RequestOptions): Promise<T> {
    return request("DELETE", path, schema, options);
  },
} as const;