"use client";

import { useMemo } from "react";
import { useFrame } from "@react-three/fiber";
import { Vector3, type PerspectiveCamera } from "three";
import { projects } from "@/lib/projects";
import {
  CAMERA_FOV,
  isMobileWidth,
  outerOrbit,
  overlayEls,
  planetRadius,
  planetWorld,
  sceneState,
} from "../sceneState";

const MOBILE_TOP_BAR = 60;
const MOBILE_SIDE_ANGLE = 1.25;
const UP = new Vector3(0, 1, 0);
/** Envergure des satellites autour d'une planète, en rayons (avec une marge) */
const SATELLITE_REACH = 2.1;
/** Largeur du soleil avec ses rayons, et du système entier avec ses planètes */
const SUN_SPAN = 8.4;
const SYSTEM_SPAN = 2 * (outerOrbit + 1.6);

/** Distance à laquelle `span` unités occupent `px` pixels d'un écran haut de `h` */
const distanceFor = (span: number, px: number, h: number) =>
  (span * h) / (px * 2 * Math.tan((CAMERA_FOV * Math.PI) / 360));

/**
 * Caméra : vue d'ensemble ou cadrage sur la planète courante.
 * La position glisse vers sa cible (lissage indépendant du framerate) et
 * setViewOffset décale le cadrage pour laisser la place aux panneaux.
 */
export function CameraRig() {
  const cam = useMemo(
    () => ({
      pos: new Vector3(),
      look: new Vector3(),
      shiftX: 0,
      shiftY: 0,
      ready: false,
      tPos: new Vector3(),
      tLook: new Vector3(),
      tmp: new Vector3(),
    }),
    []
  );

  useFrame((state, delta) => {
    const dt = Math.min(0.05, delta);
    const camera = state.camera as PerspectiveCamera;
    const { width: w, height: h } = state.size;
    const mobile = isMobileWidth(w);
    const { view, cur, mode, pointer } = sceneState;

    let shiftX: number;
    let shiftY: number;
    const introSun = overlayEls.introSun;
    if (view === "focus" || view === "report") {
      const wp = planetWorld[cur];
      const radius = planetRadius(projects[cur].planet.size);
      const outward = cam.tmp.copy(wp).setY(0).normalize();
      let dist = 5.2 + radius * 3.2;
      shiftX = 0.21;
      shiftY = 0.02;
      if (mobile) {
        // Planète et satellites tiennent dans l'espace libre au-dessus du panneau
        const panelTop = document.getElementById("focus")?.offsetTop || h * 0.5;
        const free = Math.max(120, panelTop - MOBILE_TOP_BAR);
        dist = distanceFor(radius * 2 * SATELLITE_REACH, Math.min(free, w), h);
        // Vue de côté : le soleil ne passe plus derrière la planète
        outward.applyAxisAngle(UP, MOBILE_SIDE_ANGLE);
        shiftX = 0;
        shiftY = 0.5 - (MOBILE_TOP_BAR + free / 2) / h;
      }
      cam.tPos.copy(wp).addScaledVector(outward, dist);
      cam.tPos.y += dist * 0.35;
      cam.tLook.copy(wp);
    } else if (view === "intro" && introSun) {
      // Le soleil vient se placer dans l'emplacement réservé par l'écran d'intro
      const box = introSun.getBoundingClientRect();
      const dist = Math.max(
        distanceFor(SUN_SPAN, box.height, h),
        distanceFor(SYSTEM_SPAN, w, h)
      );
      const tilt = mobile ? 0.5 : 0.3;
      cam.tPos.set(0, Math.sin(tilt) * dist, Math.cos(tilt) * dist);
      cam.tLook.set(0, 0, 0);
      shiftX = 0;
      shiftY = 0.5 - (box.top + box.height / 2) / h;
    } else {
      const extent = outerOrbit + 8;
      cam.tPos.set(0, extent * 0.95, extent * 1.7);
      // Sur mobile, on recule jusqu'à voir toutes les orbites
      if (mobile) cam.tPos.setLength(Math.max(cam.tPos.length(), distanceFor(SYSTEM_SPAN, w, h)));
      cam.tLook.set(0, 0, 0);
      shiftX = mobile ? 0 : mode === "list" ? -0.12 : 0.16;
      shiftY = mobile ? -0.1 : 0;
    }

    if (!cam.ready) {
      cam.pos.copy(cam.tPos);
      cam.look.copy(cam.tLook);
      cam.shiftX = shiftX;
      cam.shiftY = shiftY;
      cam.ready = true;
    }

    const k = 1 - Math.pow(0.0015, dt);
    cam.pos.lerp(cam.tPos, k);
    cam.look.lerp(cam.tLook, k);
    cam.shiftX += (shiftX - cam.shiftX) * k;
    cam.shiftY += (shiftY - cam.shiftY) * k;

    const par = view === "system" ? 1.4 : 0.3;
    camera.position.set(cam.pos.x + pointer.x * par, cam.pos.y - pointer.y * par, cam.pos.z);
    camera.lookAt(cam.look);
    camera.setViewOffset(w, h, -cam.shiftX * w, cam.shiftY * h, w, h);
  });

  return null;
}
