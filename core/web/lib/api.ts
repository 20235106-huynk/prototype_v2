/** Gọi máy chủ. Mọi lỗi đều thành `ApiError` có câu hiện được cho giáo viên. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

export async function callApi<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: body === undefined ? undefined : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "offline", "Không kết nối được. Bạn kiểm tra mạng rồi thử lại.");
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (response.ok && data !== null) return data as T;
  throw new ApiError(
    response.status,
    data?.code ?? "unknown",
    data?.message ?? "Hệ thống gặp lỗi. Bạn thử lại sau ít phút.",
    data?.details,
  );
}

// Thẻ A2 thay kiểu viết tay này bằng kiểu sinh từ OpenAPI.
export type Me = {
  id: string;
  email: string;
  name: string;
  role: "teacher" | "admin";
  credit_balance: number;
};
