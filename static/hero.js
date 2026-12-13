/* Hero 3D scene: text -> spreadsheet -> dashboard. Purely illustrative (labelled as such in the UI). */
window.mountHero = function (root, texts) {
  const stack = root.querySelector(".stack"), pt = root.querySelector(".prompt-t"), cells = root.querySelectorAll(".cells i"), flow = root.querySelectorAll(".flow span");
  let stage = 0, ti = 0, timers = [], txt = texts[0];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  function setStage(s) {
    stage = s; stack.dataset.s = s; flow.forEach((f, i) => f.classList.toggle("on", i === s));
    if (s === 0) { cells.forEach(c => c.classList.remove("on")); type(); }
    if (s === 1) { let k = 0; const hs = [...cells]; const iv = setInterval(() => { if (k >= hs.length) return clearInterval(iv); if (!hs[k].classList.contains("h")) hs[k].classList.add("on"); k += 1; }, 28); timers.push(iv); }
  }
  function type() {
    txt = texts[ti++ % texts.length]; let i = 0; pt.textContent = "";
    if (reduce) { pt.textContent = txt; return; }
    const iv = setInterval(() => { pt.textContent = txt.slice(0, ++i); if (i >= txt.length) clearInterval(iv); }, 26); timers.push(iv);
  }
  setStage(0);
  const durations = [3600, 2600, 3400];
  let to; (function loop() { to = setTimeout(() => { setStage((stage + 1) % 3); loop(); }, durations[stage]); })();
  const move = e => {
    const r = root.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    const rtl = document.documentElement.dir === "rtl";
    stack.style.transform = `rotateX(${52 - y * 14}deg) rotateZ(${(rtl ? 28 : -28) + x * 16}deg) translateY(10px)`;
  };
  if (!reduce) root.addEventListener("pointermove", move);
  root.addEventListener("pointerleave", () => { stack.style.transform = ""; });
  return () => { clearTimeout(to); timers.forEach(clearInterval); root.removeEventListener("pointermove", move); };
};
