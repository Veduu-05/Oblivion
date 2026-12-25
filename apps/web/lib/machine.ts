import * as THREE from "three";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { CATEGORIES, type Category } from "./challenges.ts";
import { WORDMARK } from "./wordmark.ts";

export const RED = new THREE.Color("#c8102e");
const BLACK = new THREE.Color("#2b2424");

export type Part = {
  group: THREE.Group;
  paint: THREE.MeshPhysicalMaterial;
  /** Position along the shaft once the machine is taken apart. */
  apart: number;
  /** Turns the moving pieces; `a` is the sun gear angle in radians. */
  turn: (a: number) => void;
  /** 0 = black, 1 = red. Eased by the scene that owns the part. */
  heat: number;
};

// 12-tooth sun and planets inside a 36-tooth ring: ring = sun + 2 x planet, so the teeth really mesh.
const MODULE = 0.12;
const SUN = 12;
const RING = 36;
const pitch = (teeth: number) => (teeth * MODULE) / 2;
const ORBIT = pitch(SUN) * 2;

const steel = () => new THREE.MeshStandardMaterial({ color: "#cfc7c3", metalness: 1, roughness: 0.24 });

function toothed(teeth: number, inward = false) {
  const sign = inward ? -1 : 1;
  const tip = pitch(teeth) + sign * MODULE;
  const root = pitch(teeth) - sign * MODULE * 1.2;
  const step = (Math.PI * 2) / teeth;
  const points: THREE.Vector2[] = [];
  for (let i = 0; i < teeth; i++) {
    for (const [offset, r] of [[-0.29, root], [-0.13, tip], [0.13, tip], [0.29, root]]) {
      const a = (i + offset) * step;
      points.push(new THREE.Vector2(Math.cos(a) * r, Math.sin(a) * r));
    }
  }
  return points;
}

const circle = (x: number, y: number, r: number) => new THREE.Path().absarc(x, y, r, 0, Math.PI * 2, true);

function plate(shape: THREE.Shape, depth: number, bevel = 0.025) {
  const g = new THREE.ExtrudeGeometry(shape, {
    depth: depth - bevel * 2, bevelSize: bevel, bevelThickness: bevel, bevelOffset: -bevel, bevelSegments: 2, curveSegments: 40,
  });
  return g.translate(0, 0, bevel - depth / 2);
}

/** Lathe profile given as [radius, z] pairs, turned around the shaft. */
const turned = (profile: number[][]) =>
  new THREE.LatheGeometry(profile.map(([r, z]) => new THREE.Vector2(r, z)), 96).rotateX(Math.PI / 2);

function ringOf(geometry: THREE.BufferGeometry, material: THREE.Material, count: number, r: number, z: number) {
  const mesh = new THREE.InstancedMesh(geometry, material, count);
  const m = new THREE.Matrix4();
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    mesh.setMatrixAt(i, m.makeRotationZ(a).setPosition(Math.cos(a) * r, Math.sin(a) * r, z));
  }
  return mesh;
}

export function buildParts(): Record<Category, Part> {
  const metal = steel();
  const parts = {} as Record<Category, Part>;
  const add = (name: Category, apart: number, build: (group: THREE.Group, paint: THREE.Material) => Part["turn"]) => {
    const group = new THREE.Group();
    const paint = new THREE.MeshPhysicalMaterial({ color: BLACK, metalness: 0.55, roughness: 0.38, clearcoat: 1, clearcoatRoughness: 0.18, side: THREE.DoubleSide });
    parts[name] = { group, paint, apart, heat: 0, turn: build(group, paint) };
  };

  // Finned housing with a bolted flange.
  add("Manufacturing", -3.5, (g, paint) => {
    const profile = [[0.55, -1.35], [1.5, -1.35], [1.62, -1.2], [2.6, -1.2]];
    for (let z = -1.1; z < 0; z += 0.2) profile.push([2.98, z], [2.98, z + 0.08], [2.74, z + 0.1], [2.74, z + 0.18]);
    profile.push([3.25, 0.1], [3.25, 0.36], [2.72, 0.36], [2.72, -0.95], [0.55, -0.95], [0.55, -1.35]);
    g.add(new THREE.Mesh(turned(profile), paint));
    g.add(ringOf(new THREE.CylinderGeometry(0.1, 0.1, 0.12, 6).rotateX(Math.PI / 2), metal, 16, 3, 0.42));
    return () => {};
  });

  // Fixed ring gear.
  add("Quality", -1.9, (g, paint) => {
    const shape = new THREE.Shape().absarc(0, 0, 2.7, 0, Math.PI * 2);
    shape.holes.push(new THREE.Path(toothed(RING, true).reverse()));
    for (let i = 0; i < 12; i++) {
      const a = ((i + 0.5) / 12) * Math.PI * 2;
      shape.holes.push(circle(Math.cos(a) * 2.5, Math.sin(a) * 2.5, 0.075));
    }
    g.add(new THREE.Mesh(plate(shape, 0.62), paint));
    return () => {};
  });

  // Three planet gears on their carrier.
  add("Automation", -0.35, (g, paint) => {
    const gear = new THREE.Shape(toothed(SUN));
    gear.holes.push(circle(0, 0, 0.2));
    const geometry = plate(gear, 0.56);
    const pin = new THREE.CylinderGeometry(0.19, 0.19, 0.95, 32).rotateX(Math.PI / 2);
    const planets = [0, 1, 2].map((i) => {
      const a = (i / 3) * Math.PI * 2;
      const planet = new THREE.Mesh(geometry, paint);
      const axle = new THREE.Mesh(pin, metal);
      planet.position.set(Math.cos(a) * ORBIT, Math.sin(a) * ORBIT, 0);
      axle.position.copy(planet.position);
      g.add(planet, axle);
      return planet;
    });
    const arm = new THREE.Shape().absarc(0, 0, 1.75, 0, Math.PI * 2);
    arm.holes.push(circle(0, 0, 0.6));
    for (let i = 0; i < 3; i++) {
      const a = ((i + 0.5) / 3) * Math.PI * 2;
      arm.holes.push(circle(Math.cos(a) * 1.2, Math.sin(a) * 1.2, 0.42));
    }
    const carrier = new THREE.Mesh(plate(arm, 0.14), metal);
    carrier.position.z = -0.42;
    g.add(carrier);
    return (a) => {
      g.rotation.z = a / 4;
      // Half a tooth of offset puts planet gaps on sun teeth; -3/4 is the spin relative to the carrier.
      for (const p of planets) p.rotation.z = Math.PI / SUN - (a * 3) / 4;
    };
  });

  // Sun gear on the drive shaft.
  add("Energy", 1.05, (g, paint) => {
    g.add(new THREE.Mesh(plate(new THREE.Shape(toothed(SUN)), 0.6), paint));
    g.add(new THREE.Mesh(turned([[0, -1.7], [0.3, -1.7], [0.34, -1.64], [0.34, -0.35], [0.46, -0.35], [0.46, 0.6], [0.36, 0.6], [0.36, 1.55], [0.3, 1.62], [0, 1.62]]), metal));
    return (a) => { g.rotation.z = a; };
  });

  // Ball bearing.
  add("Maintenance", 2.55, (g, paint) => {
    const race = (inner: number, outer: number, groove: number) => {
      const profile = [[inner, -0.2], [outer, -0.2], [outer, 0.2], [inner, 0.2], [inner, -0.2]];
      const dip = groove === outer ? [[outer, -0.12], [outer - 0.06, 0], [outer, 0.12]] : [[inner, 0.12], [inner + 0.06, 0], [inner, -0.12]];
      profile.splice(groove === outer ? 2 : 4, 0, ...dip);
      return turned(profile);
    };
    g.add(new THREE.Mesh(race(0.84, 1.08, 0.84), paint));
    const inner = new THREE.Group();
    inner.add(new THREE.Mesh(race(0.38, 0.56, 0.56), paint));
    const balls = ringOf(new THREE.SphereGeometry(0.155, 24, 16), metal, 11, 0.7, 0);
    g.add(inner, balls);
    return (a) => { inner.rotation.z = a; balls.rotation.z = a * 0.4; };
  });

  // Slotted encoder disc and its reader.
  add("Data", 3.8, (g, paint) => {
    const disc = new THREE.Shape().absarc(0, 0, 0.98, 0, Math.PI * 2);
    for (let i = 0; i < 32; i++) {
      const a = (i / 32) * Math.PI * 2;
      const corner = (r: number, d: number) => new THREE.Vector2(Math.cos(a + d) * r, Math.sin(a + d) * r);
      disc.holes.push(new THREE.Path([corner(0.68, 0.045), corner(0.68, -0.045), corner(0.9, -0.045), corner(0.9, 0.045)]));
    }
    disc.holes.push(circle(0, 0, 0.2));
    const wheel = new THREE.Group();
    wheel.add(new THREE.Mesh(plate(disc, 0.07, 0.01), paint));
    wheel.add(new THREE.Mesh(turned([[0.2, -0.14], [0.42, -0.14], [0.42, 0.14], [0.2, 0.14], [0.2, -0.14]]), metal));
    const reader = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.42, 0.36), metal);
    reader.position.y = 1.02;
    g.add(wheel, reader);
    return (a) => { wheel.rotation.z = a; };
  });

  for (const name of CATEGORIES) {
    parts[name].group.traverse((o) => {
      o.castShadow = o.receiveShadow = true;
      o.userData.part = name;
    });
  }
  return parts;
}

/** Where each part sits along the shaft when assembled. */
export const HOME: Record<Category, number> = { Manufacturing: 0, Quality: 0, Automation: 0, Energy: 0, Maintenance: 0.86, Data: 1.34 };

export function paintPart(part: Part, target: number, ease: number) {
  part.heat += (target - part.heat) * ease;
  part.paint.color.lerpColors(BLACK, RED, part.heat);
  part.paint.metalness = 0.55 - 0.4 * part.heat;
}

/** The wordmark as a cast badge, one unit wide and centred. */
export function buildBadge() {
  const { paths } = new SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${WORDMARK.path}"/></svg>`);
  const geometry = new THREE.ExtrudeGeometry(paths.flatMap((p) => p.toShapes()), {
    depth: 34, bevelSize: 2.2, bevelThickness: 4, bevelSegments: 3, curveSegments: 10,
  }).translate(-WORDMARK.width / 2, -WORDMARK.height / 2, 0);
  const face = new THREE.MeshPhysicalMaterial({ color: "#f6eeea", metalness: 0, roughness: 0.35, clearcoat: 1 });
  const side = new THREE.MeshStandardMaterial({ color: "#0c0a0a", metalness: 0.7, roughness: 0.3 });
  const badge = new THREE.Mesh(geometry, [face, side]);
  badge.castShadow = true;
  badge.scale.set(1 / WORDMARK.width, -1 / WORDMARK.width, 1 / WORDMARK.width);
  return new THREE.Group().add(badge);
}

/** Renderer, studio lighting, resizing and cleanup shared by every 3D view. Throws when WebGL is unavailable. */
export function createStage(canvas: HTMLCanvasElement, frame: (dt: number) => void) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = window.innerWidth >= 768;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);

  // Softboxes for the metal to reflect: a big overhead, a side strip, a red bounce.
  const studio = new THREE.Scene();
  studio.background = new THREE.Color("#0d0909");
  for (const [color, power, w, h, x, y, z] of [
    ["#ffffff", 9, 7, 3, 0, 7, 3], ["#fff1ea", 7, 1.2, 8, -7, 1, 3], ["#ffffff", 5, 1, 7, 7, 2, 5], ["#ff1a35", 5, 7, 4, 3, -6, 2], ["#ffffff", 2, 5, 2, 0, 1, 9],
  ] as const) {
    const box = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide }));
    box.position.set(x, y, z);
    box.lookAt(0, 0, 0);
    studio.add(box);
  }
  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(studio, 0.02);
  scene.environment = env.texture;
  pmrem.dispose();

  const key = new THREE.DirectionalLight("#ffffff", 2.4);
  key.position.set(-5, 8, 9);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.bias = -0.0006;
  key.shadow.normalBias = 0.03;
  Object.assign(key.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 1, far: 30 });
  scene.add(key);

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const sizes = new ResizeObserver(resize);
  sizes.observe(canvas);
  resize();

  let last = 0;
  const tick = (now: number) => {
    const dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    frame(dt);
    renderer.render(scene, camera);
  };
  const seen = new IntersectionObserver(([e]) => renderer.setAnimationLoop(e.isIntersecting ? tick : null));
  seen.observe(canvas);

  const freeScene = (root: THREE.Object3D) => root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.geometry.dispose();
    for (const m of [o.material].flat()) m.dispose();
    if (o instanceof THREE.InstancedMesh) o.dispose();
  });
  freeScene(studio);

  return {
    scene, camera,
    dispose() {
      renderer.setAnimationLoop(null);
      seen.disconnect();
      sizes.disconnect();
      freeScene(scene);
      key.shadow.dispose();
      env.dispose();
      renderer.dispose();
    },
  };
}

/** Drag to turn. Vertical swipes still scroll the page because the canvas sets touch-action: pan-y. */
export function dragToTurn(canvas: HTMLCanvasElement) {
  const spin = { yaw: 0, pitch: 0, dragging: false, moved: 0 };
  let x = 0, y = 0;
  const down = (e: PointerEvent) => {
    spin.dragging = true;
    spin.moved = 0;
    x = e.clientX; y = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  };
  const move = (e: PointerEvent) => {
    if (!spin.dragging) return;
    spin.yaw += (e.clientX - x) * 0.007;
    if (e.pointerType === "mouse") spin.pitch = THREE.MathUtils.clamp(spin.pitch + (e.clientY - y) * 0.005, -0.9, 0.9);
    spin.moved += Math.abs(e.clientX - x) + Math.abs(e.clientY - y);
    x = e.clientX; y = e.clientY;
  };
  const up = () => { spin.dragging = false; };
  canvas.addEventListener("pointerdown", down);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerup", up);
  canvas.addEventListener("pointercancel", up);
  return {
    spin,
    dispose() {
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerup", up);
      canvas.removeEventListener("pointercancel", up);
    },
  };
}
