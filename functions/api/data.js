export async function onRequest(context) {
  const data = await context.env.COMMUNITY_KV.get("latest.json");
  return new Response(data, {
    headers: { "Content-Type": "application/json;charset=utf-8" }
  });
}
