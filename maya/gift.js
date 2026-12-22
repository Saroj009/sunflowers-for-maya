// Joins a piece to the bouquet in maya/. It does nothing unless the page was opened from there (?gift),
// so the piece's own link stays exactly as it was.
if (new URLSearchParams(location.search).has("gift")) {
  const { piece, home } = document.currentScript.dataset, KEY = "maya-bouquet", ALL = 6;
  const seen = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch { return []; } };
  const open = () => {
    const s = seen();
    if (s.includes(piece)) return;
    try { localStorage.setItem(KEY, JSON.stringify([...s, piece])); sessionStorage.setItem("maya-fresh", piece); } catch {}
  };
  const style = document.createElement("style");
  style.textContent = `
.gift-home{position:fixed;z-index:9;right:12px;top:calc(env(safe-area-inset-top) + 10px);width:46px;height:46px;border-radius:50%;background:#f59db2;display:grid;place-items:center}
.gift-home svg{width:34px;height:34px;display:block}
.gift-next{position:fixed;z-index:9;left:50%;bottom:calc(env(safe-area-inset-bottom) + 16px);transform:translateX(-50%);display:grid;place-items:center;min-height:54px;padding:0 26px;border-radius:27px;background:#f59db2;color:#5a0f2e;font:19px/1.2 Georgia,"Times New Roman",serif;text-decoration:none;white-space:nowrap}
.gift-next[hidden]{display:none}
.gift-home:focus-visible,.gift-next:focus-visible{outline:3px solid #fff;outline-offset:3px}
@media (prefers-reduced-motion:no-preference){.gift-next{animation:gift-in .6s cubic-bezier(.3,1.4,.5,1)}@keyframes gift-in{from{opacity:0;translate:0 30px}}}`;
  document.head.append(style);
  document.documentElement.classList.add("gift");

  const back = document.createElement("a");
  back.className = "gift-home"; back.href = home; back.setAttribute("aria-label", "Back to your bouquet");
  back.innerHTML = `<svg viewBox="-50 -50 100 100" aria-hidden="true">${Array.from({ length: 12 }, (_, i) => `<path d="M0-14C-13-30-9-42 0-49 9-42 13-30 0-14Z" fill="${i % 2 ? "#ffc51f" : "#ffd84a"}" transform="rotate(${i * 30})"/>`).join("")}<circle r="19" fill="#5a2a0e"/></svg>`;
  const next = document.createElement("a");
  next.className = "gift-next"; next.href = home; next.hidden = true;
  document.body.append(back, next);

  // the date question only counts once she has said yes
  if (piece !== "date") open();
  addEventListener("pagehide", () => document.querySelectorAll("audio,video").forEach(m => m.pause()));
  window.gift = {
    open,
    // a piece calls this when it has reached its end, and with false when it starts again
    end(on = true) {
      next.textContent = seen().length < ALL ? "Next surprise" : "Back to your bouquet";
      next.hidden = !on;
      document.documentElement.classList.toggle("gift-end", on);
    },
  };
}
