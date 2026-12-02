import { proxyWrite } from "../../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ skillId: string }> };

async function skillPath({ params }: Context) {
  const { skillId } = await params;
  return `/api/v1/me/skills/${encodeURIComponent(skillId)}`;
}

export async function PATCH(request: Request, context: Context) {
  return proxyWrite(request, await skillPath(context));
}

export async function DELETE(request: Request, context: Context) {
  return proxyWrite(request, await skillPath(context));
}
