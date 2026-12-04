export async function api(path, options = {}) {
  const requestOptions = {
    cache: "no-store",
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {})
    }
  };

  const response = await fetch(path, requestOptions);
  const contentType = response.headers.get("content-type") || "";
  let payload = null;

  if (contentType.includes("application/json")) {
    payload = await response.json();
  } else {
    payload = await response.text();
  }

  if (!response.ok) {
    let message = "请求失败";
    if (payload && typeof payload === "object" && payload.detail) {
      if (typeof payload.detail === "string") {
        message = payload.detail;
      } else if (Array.isArray(payload.detail)) {
        message = payload.detail.map(item => item.msg || JSON.stringify(item)).join("；");
      } else {
        message = JSON.stringify(payload.detail);
      }
    } else if (typeof payload === "string" && payload.trim()) {
      message = payload.trim();
    }
    throw new Error(message);
  }
  return payload;
}
