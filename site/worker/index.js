import { desk } from "./desk.js";

export default {
  fetch(request, env) {
    return desk(request, env.DB);
  },
};
