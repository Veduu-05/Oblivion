"use client";
import { useEffect, useRef } from "react";
import * as THREE from "three";
import type { Category } from "@/lib/challenges";
import { buildParts, createStage, dragToTurn, paintPart } from "@/lib/machine";

export default function PartViewer({ category }: { category: Category }) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const { group, turn, ...part } = buildParts()[category];
    paintPart({ group, turn, ...part }, 0, 1);
    const holder = new THREE.Group().add(group);
    const size = new THREE.Box3().setFromObject(holder);
    group.position.sub(size.getCenter(new THREE.Vector3()));
    const radius = size.getSize(new THREE.Vector3()).length() / 2;
    const drag = dragToTurn(canvas.current!);
    let angle = 0;
    try {
      const stage = createStage(canvas.current!, (dt) => {
        if (!still) angle += dt * 0.5;
        turn(angle);
        holder.rotation.set(0.35 + drag.spin.pitch, -0.65 + drag.spin.yaw + (still ? 0 : Math.sin(angle * 0.6) * 0.25), 0);
        stage.camera.position.z = (radius * 1.02) / Math.sin(THREE.MathUtils.degToRad(15)) / Math.min(1, stage.camera.aspect);
      });
      stage.scene.add(holder);
      return () => { drag.dispose(); stage.dispose(); };
    } catch {
      // No WebGL: the page reads fine without the model.
      return drag.dispose;
    }
  }, [category]);

  return <canvas ref={canvas} aria-hidden="true" className="size-full cursor-grab touch-pan-y active:cursor-grabbing" />;
}
