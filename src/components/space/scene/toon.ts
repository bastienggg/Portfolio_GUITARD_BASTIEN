import {
  BackSide,
  DataTexture,
  MeshBasicMaterial,
  MeshToonMaterial,
  NearestFilter,
  RedFormat,
} from "three";
import { INK } from "../sceneState";

/**
 * Dégradé à trois tons. Valeurs modérées car la lumière ambiante de la scène
 * éclaire déjà beaucoup : au-delà, les couleurs saturent vers le blanc.
 */
const gradientMap = new DataTexture(new Uint8Array([20, 85, 130]), 3, 1, RedFormat);
gradientMap.minFilter = gradientMap.magFilter = NearestFilter;
gradientMap.needsUpdate = true;

/** Couleurs peintes sur les sommets dans Blender (voir blender/planetes.py) */
export const toonMaterial = new MeshToonMaterial({ vertexColors: true, gradientMap });

/**
 * Contour encré : la même forme vue de l'intérieur et gonflée le long des normales.
 * L'épaisseur vise `px` pixels à l'écran, plafonnée à `max` unités de scène pour
 * que les petits détails ne deviennent pas des pâtés d'encre vus de loin.
 */
export function outlineMaterial(px: number) {
  const uniforms = { uPx: { value: px }, uPixel: { value: 0.001 }, uMax: { value: 0.02 } };
  const material = new MeshBasicMaterial({ color: INK, side: BackSide });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nuniform float uPx, uPixel, uMax;")
      .replace(
        "#include <project_vertex>",
        `#include <project_vertex>
        mvPosition.xyz += normalize(normalMatrix * normal) * min(uPx * uPixel * -mvPosition.z, uMax);
        gl_Position = projectionMatrix * mvPosition;`
      );
  };
  return { material, uniforms };
}
