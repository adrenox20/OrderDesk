import { reviews } from "./reviews.js";
import { desk } from "./desk.js";

export default {
  fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (path.startsWith("/review") || path.startsWith("/api/review"))
      return reviews(request, env.DB, env.REVIEW_ADMIN_DIGEST);
    return desk(request, env.DB);
  },
};
