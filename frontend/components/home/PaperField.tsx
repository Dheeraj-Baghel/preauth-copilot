"use client";

import { useEffect, useRef } from "react";
import { useDark } from "@/components/Theme";

const MARKS = ["#f43f5e", "#0ea5e9", "#10b981"]; // deduction, value read, check passed

// Draws one made-up document page: a heading, some rows, and one marked row.
function drawPage(dark: boolean, seed: number): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 344;
  const c = canvas.getContext("2d")!;
  const line = dark ? "#475569" : "#cbd5e1";
  c.fillStyle = dark ? "#1e293b" : "#ffffff";
  c.fillRect(0, 0, 256, 344);
  c.strokeStyle = dark ? "#334155" : "#d5dbe5";
  c.lineWidth = 4;
  c.strokeRect(2, 2, 252, 340);
  c.fillStyle = dark ? "#64748b" : "#94a3b8";
  c.fillRect(24, 26, 120 + (seed % 3) * 20, 12);
  c.fillStyle = line;
  c.fillRect(24, 48, 80, 7);
  const marked = 2 + (seed % 5);
  for (let row = 0; row < 9; row++) {
    const y = 84 + row * 26;
    c.fillStyle = line;
    c.fillRect(24, y, 110 + ((row * 37 + seed * 13) % 50), 7);
    c.fillRect(196, y, 36, 7);
    if (row === marked) {
      const colour = MARKS[seed % MARKS.length];
      c.fillStyle = colour + "33";
      c.fillRect(16, y - 9, 224, 25);
      c.strokeStyle = colour;
      c.lineWidth = 3;
      c.strokeRect(16, y - 9, 224, 25);
    }
  }
  return canvas;
}

// Loose document pages drifting in 3D behind the hero picture: the pile of paper the
// reviewer would otherwise read. Decoration only; hidden on small screens.
export function PaperField() {
  const holder = useRef<HTMLDivElement | null>(null);
  const dark = useDark();

  useEffect(() => {
    const el = holder.current;
    if (!el || el.clientWidth === 0) return; // hidden on small screens: load nothing
    let dispose = () => {};
    let cancelled = false;

    void import("three").then((THREE) => {
      if (cancelled) return;
      let renderer: import("three").WebGLRenderer;
      try {
        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
      } catch {
        return; // no WebGL: the page is fine without the decoration
      }
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
      const canvas = renderer.domElement;
      canvas.style.cssText = "width:100%;height:100%;display:block;opacity:0;transition:opacity 1.2s ease";
      el.appendChild(canvas);

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
      camera.position.z = 10;
      const group = new THREE.Group();
      scene.add(group);

      const geometry = new THREE.PlaneGeometry(1, 1.34);
      const count = 11;
      const pages = Array.from({ length: count }, (_, i) => {
        const texture = new THREE.CanvasTexture(drawPage(dark, i));
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.anisotropy = 4;
        const material = new THREE.MeshBasicMaterial({ map: texture, side: THREE.DoubleSide, transparent: true, opacity: 0.92 });
        const mesh = new THREE.Mesh(geometry, material);
        // Spread around the edge of the view, so they frame the picture in front.
        const angle = (i / count) * Math.PI * 2 + 0.3;
        const depth = -2.5 + ((i * 7) % 5);
        const home = new THREE.Vector3(Math.cos(angle) * (3.5 + (i % 3) * 0.35), Math.sin(angle) * (2.25 + (i % 2) * 0.3), depth);
        mesh.position.copy(home);
        mesh.scale.setScalar(0.85 + (i % 4) * 0.12);
        const tilt = new THREE.Euler(((i * 53) % 40 - 20) / 60, ((i * 31) % 50 - 25) / 45, ((i * 17) % 60 - 30) / 80);
        mesh.rotation.copy(tilt);
        group.add(mesh);
        return { mesh, material, texture, home, tilt, phase: i * 1.7 };
      });

      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const pointer = { x: 0, y: 0 };
      const onMove = (e: PointerEvent) => {
        pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
        pointer.y = (e.clientY / window.innerHeight) * 2 - 1;
      };

      const draw = (seconds: number) => {
        for (const p of pages) {
          p.mesh.position.y = p.home.y + Math.sin(seconds * 0.5 + p.phase) * 0.16;
          p.mesh.position.x = p.home.x + Math.cos(seconds * 0.35 + p.phase) * 0.1;
          p.mesh.rotation.x = p.tilt.x + Math.sin(seconds * 0.4 + p.phase) * 0.12;
          p.mesh.rotation.y = p.tilt.y + Math.sin(seconds * 0.3 + p.phase * 2) * 0.22;
        }
        group.rotation.y += (pointer.x * 0.12 - group.rotation.y) * 0.05;
        group.rotation.x += (pointer.y * 0.08 - group.rotation.x) * 0.05;
        renderer.render(scene, camera);
      };

      const resize = () => {
        const width = el.clientWidth;
        const height = el.clientHeight;
        if (!width || !height) return;
        renderer.setSize(width, height, false);
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
        if (still) draw(0);
      };
      const sized = new ResizeObserver(resize);
      sized.observe(el);
      resize();

      // Only spend battery while the hero is on screen and the tab is showing.
      const timer = new THREE.Timer();
      timer.connect(document);
      const loop = () => {
        timer.update();
        draw(timer.getElapsed());
      };
      const seen = new IntersectionObserver(([entry]) => {
        if (!still) renderer.setAnimationLoop(entry.isIntersecting ? loop : null);
      });
      seen.observe(el);
      if (!still) window.addEventListener("pointermove", onMove, { passive: true });
      requestAnimationFrame(() => (canvas.style.opacity = "1"));

      dispose = () => {
        renderer.setAnimationLoop(null);
        seen.disconnect();
        sized.disconnect();
        timer.dispose();
        window.removeEventListener("pointermove", onMove);
        for (const p of pages) {
          p.texture.dispose();
          p.material.dispose();
        }
        geometry.dispose();
        renderer.dispose();
        canvas.remove();
      };
      if (cancelled) dispose();
    });

    return () => {
      cancelled = true;
      dispose();
    };
  }, [dark]);

  return <div ref={holder} aria-hidden className="pointer-events-none absolute -inset-y-24 -left-12 -right-24 hidden [mask-image:linear-gradient(to_right,transparent,black_22%)] lg:block" />;
}
