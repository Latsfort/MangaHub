export async function request(path: string, body?: object) {
  const response = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    throw Error(
      typeof detail === "string"
        ? detail
        : "Requête refusée · HTTP " + response.status,
    );
  }
  return response.json();
}
