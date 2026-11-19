import { answer } from "./util.mjs";
const r = await fetch("./data.txt"); window.value = answer() + (await r.text()).trim().length;
if (new URLSearchParams(location.search).get("bad")) console.error("deliberate");
document.getElementById("c").getContext("2d").fillRect(0, 0, 8, 8); window.done = true;
