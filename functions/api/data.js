export async function onRequest(context) {
  try {
    // 아까 바인딩한 COMMUNITY_KV 창고에서 latest.json 파일을 꺼내옵니다.
    const data = await context.env.COMMUNITY_KV.get("latest.json");
    
    return new Response(data, {
      headers: {
        "Content-Type": "application/json;charset=utf-8",
        "Access-Control-Allow-Origin": "*"
      }
    });
  } catch (err) {
    return new Response("데이터를 불러오는 중 오류가 발생했습니다.", { status: 500 });
  }
}
