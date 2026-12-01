/**
 * Type-safe API client for Rahbar backend.
 *
 * Handles:
 * - Base URL configuration (avoiding double /api/v1)
 * - Firebase ID token injection
 * - Zod response validation
 * - Structured error handling (401, 429, 503)
 */

import { z } from "zod";
import type { ErrorResponseParsed as ErrorResponse } from "@/lib/schemas/api";
import { ErrorResponseSchema } from "@/lib/schemas/api";

// ============================================================================
// Configuration
// ============================================================================

/**
 * Get the API base URL from environment.
 * Strips trailing slash to avoid double slashes in paths.
 */
function getBaseUrl(): string {
  const envUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!envUrl) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL environment variable is not set");
  }
  return envUrl.replace(/\/+$/, "");
}

// ============================================================================
// Error Types
// ============================================================================

/**
 * Custom error class for API errors with structured error body.
 */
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

/**
 * Error thrown when response validation fails.
 */
export class ValidationError extends Error {
  public readonly zodError: z.ZodError;

  constructor(zodError: z.ZodError) {
    super(`Response validation failed: ${zodError.message}`);
    this.name = "ValidationError";
    this.zodError = zodError;
  }
}

/**
 * Error thrown for network failures.
 */
export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NetworkError";
  }
}

// ============================================================================
// Token Provider & Auth Handler
// ============================================================================

/**
 * Function type for getting the current Firebase ID token.
 * Returns null if user is not authenticated.
 */
type TokenProvider = () => Promise<string | null>;

/**
 * Handler called when a 401 response is received.
 * Should sign out the user and redirect to login.
 */
type UnauthorizedHandler = () => Promise<void>;

let tokenProvider: TokenProvider | null = null;
let unauthorizedHandler: UnauthorizedHandler | null = null;

/**
 * Set the token provider function.
 * This should be called once during app initialization with Firebase auth.
 */
export function setTokenProvider(provider: TokenProvider): void {
  tokenProvider = provider;
}

/**
 * Set the handler for 401 responses.
 * This should sign out the user and redirect to login.
 */
export function setUnauthorizedHandler(handler: UnauthorizedHandler): void {
  unauthorizedHandler = handler;
}

// ============================================================================
// API Client
// ============================================================================

interface RequestOptions {
  /** Skip authentication header (for public endpoints) */
  skipAuth?: boolean;
  /** Additional headers to include */
  headers?: Record<string, string>;
  /** Request body (will be JSON stringified) */
  body?: unknown;
  /** AbortSignal for request cancellation */
  signal?: AbortSignal;
  /** Skip calling unauthorized handler on 401 (to prevent loops) */
  skipUnauthorizedHandler?: boolean;
}

/**
 * Build full URL for an API endpoint.
 * Handles the case where base URL already ends with /api/v1.
 */
function buildUrl(path: string): string {
  const baseUrl = getBaseUrl();
  // Ensure path starts with /
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${baseUrl}${normalizedPath}`;
}

/**
 * Parse Retry-After header value.
 * Returns seconds to wait, or null if not present/invalid.
 */
function parseRetryAfter(response: Response): number | null {
  const retryAfter = response.headers.get("Retry-After");
  if (!retryAfter) return null;

  // Try parsing as seconds
  const seconds = parseInt(retryAfter, 10);
  if (!isNaN(seconds)) return seconds;

  // Try parsing as HTTP date
  const date = Date.parse(retryAfter);
  if (!isNaN(date)) {
    const diff = Math.ceil((date - Date.now()) / 1000);
    return diff > 0 ? diff : null;
  }

  return null;
}

/**
 * Make an authenticated API request with Zod validation.
 *
 * @param method - HTTP method
 * @param path - API path (e.g., "/health" or "/auth/sync")
 * @param schema - Zod schema for response validation
 * @param options - Additional request options
 * @returns Validated response data
 * @throws ApiError for HTTP errors with error body
 * @throws ValidationError for response validation failures
 * @throws NetworkError for network failures
 */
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

  // Add auth header unless skipped
  if (!options.skipAuth && tokenProvider) {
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
    // Network error (no response received)
    const message = err instanceof Error ? err.message : "Network request failed";
    throw new NetworkError(message);
  }

  // Handle error responses
  if (!response.ok) {
    const retryAfter = parseRetryAfter(response);

    let ErrorResponse: ErrorResponse;
    try {
      const errorData: unknown = await response.json();
      const parseResult = ErrorResponseSchema.safeParse(errorData);
      if (parseResult.success) {
        ErrorResponse = parseResult.data;
      } else {
        ErrorResponse = {
          error: {
            code: "INTERNAL_ERROR",
            message: "Unexpected error response format",
            request_id: "unknown",
            details: [],
          },
        };
      }
    } catch {
      ErrorResponse = {
        error: {
          code: "INTERNAL_ERROR",
          message: `HTTP ${response.status}: ${response.statusText}`,
          request_id: "unknown",
          details: [],
        },
      };
    }

    const apiError = new ApiError(response.status, ErrorResponse, retryAfter);

    // Handle 401 by calling unauthorized handler (unless skipped)
    if (apiError.isUnauthenticated && !options.skipUnauthorizedHandler && unauthorizedHandler) {
      await unauthorizedHandler();
    }

    throw apiError;
  }

  // Parse and validate successful response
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

// ============================================================================
// Convenience Methods
// ============================================================================

export const api = {
  /**
   * GET request with Zod validation.
   */
  get<T>(path: string, schema: z.ZodType<T>, options?: RequestOptions): Promise<T> {
    return request("GET", path, schema, options);
  },

  /**
   * POST request with Zod validation.
   */
  post<T>(
    path: string,
    schema: z.ZodType<T>,
    body?: unknown,
    options?: RequestOptions
  ): Promise<T> {
    return request("POST", path, schema, { ...options, body });
  },

  /**
   * PUT request with Zod validation.
   */
  put<T>(
    path: string,
    schema: z.ZodType<T>,
    body?: unknown,
    options?: RequestOptions
  ): Promise<T> {
    return request("PUT", path, schema, { ...options, body });
  },

  /**
   * PATCH request with Zod validation.
   */
  patch<T>(
    path: string,
    schema: z.ZodType<T>,
    body?: unknown,
    options?: RequestOptions
  ): Promise<T> {
    return request("PATCH", path, schema, { ...options, body });
  },

  /**
   * DELETE request with Zod validation.
   */
  delete<T>(path: string, schema: z.ZodType<T>, options?: RequestOptions): Promise<T> {
    return request("DELETE", path, schema, options);
  },
} as const;





