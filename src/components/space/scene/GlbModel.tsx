"use client";

import { useEffect, useMemo } from "react";
import { useGLTF } from "@react-three/drei";
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { Box3, Quaternion, Vector3, type Mesh, type Object3D, type PerspectiveCamera } from "three";
import { outlineMaterial, toonMaterial } from "./toon";

interface GlbModelProps {
  url: string;
  /** Rayon voulu dans la scène : le modèle est mis à l'échelle pour l'atteindre */
  radius: number;
  onPointerOver?: (e: ThreeEvent<PointerEvent>) => void;
  onPointerOut?: (e: ThreeEvent<PointerEvent>) => void;
  onClick?: (e: ThreeEvent<MouseEvent>) => void;
}

const OUTLINE_PX = 2;
const UP = new Vector3(0, 1, 0);
const center = new Vector3();
const dir = new Vector3();
const parentQ = new Quaternion();

/**
 * Modèle .glb ramené à un rayon donné.
 *
 * Les planètes générées par blender/planetes.py portent des propriétés (userData) :
 * `planetRadius` (rayon du globe, sans les éléments en orbite), `spin` (rotation
 * continue, rad/s), `bob` (oscillation) et `billboard` (face à la caméra). Elles reçoivent le rendu toon + contour.
 * Un autre .glb est simplement centré et mis à l'échelle selon sa boîte englobante.
 */
export function GlbModel({ url, radius, ...events }: GlbModelProps) {
  const { scene } = useGLTF(url);

  const model = useMemo(() => {
    const object = scene.clone(true);
    const spinning: { o: Object3D; speed: number }[] = [];
    const bobbing: { o: Object3D; y: number; amp: number; phase: number }[] = [];
    const facing: Object3D[] = [];
    const meshes: Mesh[] = [];
    let planetRadius = 0;

    object.traverse((o) => {
      const { planetRadius: r, spin, bob, billboard } = o.userData;
      if (r) planetRadius = r;
      if (spin) spinning.push({ o, speed: spin });
      if (billboard) facing.push(o);
      if (bob) bobbing.push({ o, y: o.position.y, amp: bob, phase: bobbing.length * 1.7 });
      if ((o as Mesh).isMesh) meshes.push(o as Mesh);
    });
    // La sphère invisible ci-dessous capte la souris à la place du modèle détaillé
    meshes.forEach((m) => (m.raycast = () => null));

    const outline = outlineMaterial(OUTLINE_PX);
    if (planetRadius) {
      meshes.forEach((m) => {
        m.material = toonMaterial;
        const ink = m.clone(false);
        ink.position.set(0, 0, 0);
        ink.quaternion.identity();
        ink.scale.set(1, 1, 1);
        ink.userData = {};
        ink.material = outline.material;
        ink.raycast = () => null;
        m.add(ink);
      });
      return { object, spinning, bobbing, facing, outline, scale: radius / planetRadius };
    }

    const box = new Box3().setFromObject(object);
    const half = Math.max(...box.getSize(new Vector3()).toArray()) / 2;
    object.position.sub(box.getCenter(new Vector3()));
    return { object, spinning, bobbing, facing, outline, scale: radius / (half || 1) };
  }, [scene, radius]);

  useEffect(() => () => model.outline.material.dispose(), [model]);

  useFrame(({ camera, size, clock }, delta) => {
    const dt = Math.min(0.05, delta);
    model.spinning.forEach(({ o, speed }) => o.rotateY(speed * dt));
    model.bobbing.forEach(({ o, y, amp, phase }) => {
      o.position.y = y + Math.sin(clock.elapsedTime * 1.4 + phase) * amp;
    });
    model.facing.forEach((o) => {
      // L'axe Y local vise la caméra, quelle que soit la rotation du parent
      o.getWorldPosition(center);
      dir.copy(camera.position).sub(center).normalize();
      if (o.parent) dir.applyQuaternion(o.parent.getWorldQuaternion(parentQ).invert());
      o.quaternion.setFromUnitVectors(UP, dir);
    });
    const { uPixel, uMax } = model.outline.uniforms;
    const fov = ((camera as PerspectiveCamera).fov * Math.PI) / 180;
    uPixel.value = (2 * Math.tan(fov / 2)) / size.height;
    uMax.value = radius * 0.022;
  });

  return (
    <>
      <group scale={model.scale}>
        <primitive object={model.object} />
      </group>
      <mesh visible={false} {...events}>
        <sphereGeometry args={[radius * 1.2, 16, 12]} />
      </mesh>
    </>
  );
}
