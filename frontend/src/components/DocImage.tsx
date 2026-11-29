import { useEffect, useRef, useState } from "react";

/** Shows the whole document inside the box (no scrolling at 100 %), honours rotation, and scrolls only when zoomed in. */
export default function DocImage({ src, zoom, rot, alt }: { src: string; zoom: number; rot: number; alt: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [sz, setSz] = useState({ w: 0, h: 0 });
  const [nat, setNat] = useState({ w: 0, h: 0 });
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const measure = () => setSz({ w: el.clientWidth - 24, h: el.clientHeight - 24 });
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const side = rot % 180 !== 0;
  const ready = nat.w > 0 && sz.w > 0;
  const fit = ready ? Math.min((side ? sz.h : sz.w) / nat.w, (side ? sz.w : sz.h) / nat.h) : 1;
  const w = nat.w * fit * zoom, h = nat.h * fit * zoom;
  const ow = side ? h : w, oh = side ? w : h;
  return (
    <div ref={box} className={`viewer-box ${zoom > 1 ? "zoomed" : ""}`}>
      <div style={{ width: ready ? ow : "100%", height: ready ? oh : "100%", position: "relative", flexShrink: 0, margin: "auto" }}>
        <img src={src} alt={alt} onLoad={(e) => setNat({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })}
          style={ready ? { position: "absolute", width: w, height: h, left: (ow - w) / 2, top: (oh - h) / 2, transform: `rotate(${rot}deg)`, transition: "transform .2s" }
            : { maxWidth: "100%", maxHeight: "100%", visibility: "hidden" }} />
      </div>
    </div>
  );
}
