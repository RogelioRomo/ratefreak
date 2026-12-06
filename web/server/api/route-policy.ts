import "server-only";
import { historyRoute } from "./history-policy";
import { avatarRoute } from "./avatar-policy";
import { feedRoute } from "./feed-policy";
import { notificationRoute } from "./notification-policy";
import { customCatalogRoute } from "./artwork-policy";
import { moderationRoute } from "./moderation-policy";
import { reportingRoute } from "./reporting-policy";
import { commentRoute } from "./comment-policy";
import { followRoute } from "./follow-policy";
import { collectionRoute } from "./collection-policy";
import { personalRoute } from "./personal-policy";
import { providerIdentity } from "./provider-policy";

export function isAllowedRoute(method: string, path: readonly string[]): boolean {
  if (method === "GET" && path.join("/") === "demo/capabilities") return true;
  if (path[0] === "users" && path[1] === "me" && path[2] === "data") return (path.length === 3 && method === "GET") || (path.length === 4 && method === "POST" && ["confirm", "export", "delete"].includes(path[3]));
  if (path.length === 3 && path[0] === "auth" && path[1] === "external") return (path[2] === "pending" && method === "GET") || (path[2] === "register" && method === "POST");
  if (method === "GET" && path.length === 3 && path[0] === "users" && path[1] === "me" && path[2] === "logins") return true;
  if (path[0] === "setup") return (path.length === 1 && method === "POST") || (path.length === 2 && path[1] === "status" && method === "GET");
  if (path[0] === "users" && path.length === 2 && path[1] === "me" && method === "PATCH") return true;
  if (method === "GET" && path.length === 3 && path[0] === "users" && path[1] === "by-handle" && /^[a-z0-9_]{3,30}$/i.test(path[2])) return true;
  if (historyRoute(method, path)) return true;
  if (avatarRoute(method,path)) return true;
  if (feedRoute(method,path)) return true;
  if (notificationRoute(method, path)) return true;
  if (customCatalogRoute(method, path)) return true;
  if (moderationRoute(method, path) || reportingRoute(method, path) || commentRoute(method, path) || followRoute(method, path) || collectionRoute(method, path) || personalRoute(method, path)) return true;
  if (path[0] === "media") {
    if (method === "POST" && path.length === 2 && path[1] === "import") return true;
    if (method === "GET" && path.length === 2 && path[1] === "providers") return true;
    if (method === "GET" && path[1] === "external") return (path.length === 3 && path[2] === "search") || (path.length === 5 && providerIdentity(path[2], path[3], path[4]) !== null);
  }
  if (method === "POST") return path.length === 2 && path[0] === "auth" &&
    ["register", "login", "logout", "recovery-code", "reset-password"].includes(path[1]);
  if (method === "GET" && path[0] === "media") return path.length === 1 || (path.length === 2 && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(path[1]));
  return method === "GET" && path.length === 2 && (
    (path[0] === "auth" && ["csrf", "recovery-status", "providers"].includes(path[1])) ||
    (path[0] === "users" && path[1] === "me")
  );
}
