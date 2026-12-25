"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { CATEGORIES, type Category, type Challenge } from "@/lib/challenges";
import { HOME, buildBadge, buildParts, createStage, dragToTurn, paintPart } from "@/lib/machine";
import { Wordmark } from "./Wordmark";

const PART_NAME: Record<Category, string> = {
  Manufacturing: "The housing", Quality: "The ring gear", Automation: "The planet gears",
  Energy: "The drive shaft", Maintenance: "The bearing", Data: "The encoder",
};

// Scroll distances, in screen heights.
const FIRST = 1.1;
const EACH = 0.7;
const ease = THREE.MathUtils.smoothstep;
const mix = THREE.MathUtils.lerp;

export function Machine({ challenges }: { challenges: Challenge[] }) {
  const track = useRef<HTMLElement>(null);
  const screen = useRef<HTMLDivElement>(null);
  const headline = useRef<HTMLHeadingElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [active, setActive] = useState(-1);
  const [flat, setFlat] = useState(false);

  const goTo = (i: number) => {
    const top = track.current!.getBoundingClientRect().top + window.scrollY;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: top + (FIRST + EACH * (i + 0.5)) * window.innerHeight, behavior: still ? "auto" : "smooth" });
  };

  useEffect(() => {
    const el = canvas.current!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const parts = buildParts();
    const machine = new THREE.Group();
    const badge = buildBadge();
    for (const name of CATEGORIES) machine.add(parts[name].group);

    const drag = dragToTurn(el);
    const mouse = new THREE.Vector2();
    const pointer = new THREE.Vector2(9, 9);
    const ray = new THREE.Raycaster();
    let hovered = -1;
    let current = -1;
    let angle = 0.35;
    let shown = -1;

    const pick = () => {
      ray.setFromCamera(pointer, stage.camera);
      const hit = ray.intersectObject(machine, true)[0];
      return hit ? CATEGORIES.indexOf(hit.object.userData.part) : -1;
    };

    const frame = (dt: number) => {
      const scrolled = Math.max(0, -track.current!.getBoundingClientRect().top / window.innerHeight);
      // Reduced motion shows two finished states, together and apart, with no travel between them.
      const target = still ? (scrolled > 0.5 ? Math.max(scrolled, FIRST) : 0) : scrolled;
      shown = shown < 0 || still ? target : mix(shown, target, 1 - Math.exp(-9 * dt));

      const index = scrolled < FIRST - 0.35 ? -1 : THREE.MathUtils.clamp(Math.floor((scrolled - FIRST) / EACH), 0, CATEGORIES.length - 1);
      if (index !== current) {
        current = index;
        setActive(index);
      }

      const open = ease(shown, 0.3, 1.1);
      const { camera } = stage;
      const tall = camera.aspect < 1;
      const settle = 1 - Math.exp(-(still ? 60 : 6) * dt);

      if (!still) {
        angle += dt * mix(0.55, 0.25, open);
        mouse.lerp(pointer.x > 1 ? new THREE.Vector2() : pointer, 1 - Math.exp(-4 * dt));
      }
      if (!drag.spin.dragging) {
        const back = Math.exp(-(open > 0 && open < 1 ? 5 : 0.35) * dt);
        drag.spin.yaw *= back;
        drag.spin.pitch *= back;
      }

      CATEGORIES.forEach((name, i) => {
        const part = parts[name];
        const chosen = open > 0.6 && i === current;
        part.turn(angle);
        part.group.position.z = mix(HOME[name], part.apart, open);
        part.group.position.y += ((chosen ? 0.55 : 0) - part.group.position.y) * settle;
        paintPart(part, chosen ? 1 : i === hovered && open > 0.6 ? 0.55 : 0, settle);
      });

      const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const together = Math.max(3.7 / half, (tall ? 3 : 3.7) / (half * camera.aspect));
      const apart = tall ? Math.max(5.4 / (half * camera.aspect), 8 / half) : Math.max(5.2 / half, 8.6 / (half * camera.aspect));
      camera.position.z = mix(together, apart, open);

      machine.rotation.set(
        mix(0.22, 0.32, open) + drag.spin.pitch - mouse.y * 0.12,
        mix(-0.42, tall ? -0.85 : -0.98, open) + drag.spin.yaw + mouse.x * 0.16,
        mix(0, tall ? 0.5 : 0.12, open),
        "ZXY",
      );
      machine.position.set(mix(tall ? 0 : 0.5, tall ? -0.4 : 2.3, open), mix(tall ? 0.4 * half * camera.position.z : 0.1, tall ? 0.36 * half * camera.position.z : -0.5, open), 0);

      // The badge hangs in front of the machine, sized to the screen, and lifts away as you scroll.
      const depth = camera.position.z - 3.4;
      const wide = 2 * half * depth * camera.aspect;
      const lift = ease(shown, 0.02, 0.75);
      badge.scale.setScalar(wide * (tall ? 0.9 : 0.74));
      // On small upright phones the headline starts high, so the badge moves up to stay clear of it.
      const view = screen.current!.getBoundingClientRect();
      const clear = 0.5 - (headline.current!.getBoundingClientRect().top - view.top - view.width * 0.075 - 12) / view.height;
      badge.position.set(0, 2 * half * depth * (tall ? Math.max(0.21, clear) : 0.08) + lift * 2 * half * depth * 0.85, 3.4);
      badge.rotation.set(-mouse.y * 0.1 - lift * 1.1, mouse.x * 0.16, 0.05);
      badge.visible = lift < 1;

      const red = 1 - ease(shown, 0.25, 0.85);
      screen.current!.style.backgroundColor = `color-mix(in oklab, var(--color-red) ${red * 100}%, var(--color-ink))`;
    };

    let stage: ReturnType<typeof createStage>;
    try {
      stage = createStage(el, frame);
    } catch {
      drag.dispose();
      setFlat(true);
      return;
    }
    stage.scene.add(machine, badge);

    const onMove = (e: PointerEvent) => {
      const box = el.getBoundingClientRect();
      pointer.set(((e.clientX - box.left) / box.width) * 2 - 1, 1 - ((e.clientY - box.top) / box.height) * 2);
      hovered = e.pointerType === "mouse" && !drag.spin.dragging ? pick() : -1;
      el.style.cursor = drag.spin.dragging ? "grabbing" : hovered >= 0 && current >= 0 ? "pointer" : "grab";
    };
    const onLeave = () => { pointer.set(9, 9); hovered = -1; };
    const onClick = () => {
      if (drag.spin.moved > 6 || current < 0) return;
      const i = pick();
      if (i >= 0) goTo(i);
    };
    el.addEventListener("pointermove", onMove);
    el.addEventListener("pointerleave", onLeave);
    el.addEventListener("click", onClick);
    return () => {
      el.removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerleave", onLeave);
      el.removeEventListener("click", onClick);
      drag.dispose();
      stage.dispose();
    };
  }, []);

  const hero = active < 0;
  const category = CATEGORIES[Math.max(active, 0)];
  const example = challenges.find((c) => c.category === category);

  return (
    <section ref={track} aria-label="Introduction" style={{ height: `${(1 + FIRST + EACH * CATEGORIES.length) * 100}svh` }}>
      <div ref={screen} className="sticky top-0 h-svh overflow-hidden bg-red">
        <canvas ref={canvas} aria-hidden="true" className="absolute inset-0 size-full cursor-grab touch-pan-y select-none" />
        {flat && <Wordmark className="absolute inset-x-[5vw] top-1/3 w-[90vw]" />}

        <div inert={!hero} className={`shell pointer-events-none absolute inset-x-0 bottom-0 pb-8 transition-opacity duration-300 md:pb-12 ${hero ? "" : "opacity-0"}`}>
          <div className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
            <h1 ref={headline} className="max-w-[13ch] text-[clamp(2.4rem,5.4vw,5rem)] short:max-w-none short:text-3xl">
              <span className="sr-only">OBLIVION. </span>Industry is stuck. Take it apart.
            </h1>
            <div className="max-w-sm">
              <p className="mb-5 text-lg leading-snug short:hidden">Verified companies post the problems they can’t solve alone. Students, developers and engineers send back solutions.</p>
              <div className="pointer-events-auto flex flex-wrap gap-3">
                <Link href="/challenges" className="btn btn-ink">Find a challenge</Link>
                <Link href="/post" className="btn btn-line">Post a challenge</Link>
              </div>
            </div>
          </div>
        </div>

        <div inert={hero} className={`shell pointer-events-none absolute inset-x-0 bottom-0 pb-6 transition-opacity duration-300 wide:top-0 wide:flex wide:flex-col wide:justify-center wide:pb-0 ${hero ? "opacity-0" : ""}`}>
          <h2 className="mb-3 max-w-xs text-lg leading-snug text-ash short:hidden max-sm:hidden wide:mb-6">Six kinds of challenge, one machine. Drag it, or pick a part.</h2>
          <ul className="pointer-events-auto grid w-fit grid-cols-2 gap-x-6 wide:block">
            {CATEGORIES.map((name, i) => (
              <li key={name}>
                <button type="button" onClick={() => goTo(i)} aria-current={i === active || undefined}
                  className={`min-h-11 text-left text-2xl leading-none tracking-tight transition-colors wide:text-[clamp(2rem,3.6vw,3.4rem)] ${i === active ? "text-bone" : "text-[#8a7b78] hover:text-bone"}`}>
                  {name}
                </button>
              </li>
            ))}
          </ul>
          <div className="pointer-events-auto mt-4 min-h-32 short:mt-2 short:min-h-0 short:pt-1 max-w-sm border-t-4 border-red pt-4 wide:mt-8">
            <p className="text-ash short:hidden">{PART_NAME[category]}</p>
            {example && <Link href={`/challenges/${example.slug}`} className="block py-2 text-xl leading-tight underline decoration-red decoration-2 underline-offset-4 hover:decoration-bone">{example.title}</Link>}
            <Link href={`/challenges?category=${category}`} className="inline-flex min-h-11 items-center text-ash short:hidden hover:text-bone">All {category.toLowerCase()} challenges</Link>
          </div>
        </div>
      </div>
    </section>
  );
}
