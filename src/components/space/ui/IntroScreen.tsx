"use client";

import Link from "next/link";
import { forwardRef } from "react";
import { profile } from "@/data/profile";
import { total } from "@/lib/projects";
import { overlayEls } from "../sceneState";

interface IntroScreenProps {
  gone: boolean;
  onEnter: (withSound: boolean) => void;
}

/** Écran « ENTRER » : le clic sert aussi de geste utilisateur pour lancer la musique */
export const IntroScreen = forwardRef<HTMLButtonElement, IntroScreenProps>(function IntroScreen(
  { gone, onEnter },
  enterRef
) {
  return (
    <div className={`intro${gone ? " gone" : ""}`} aria-hidden={gone}>
      <div className="intro-top">
        <span>&gt; bastien.guitard · portfolio</span>
        <span>Système chargé · {total} planètes</span>
      </div>

      <div className="intro-mid">
        <h1>{profile.name}</h1>
        <p className="role">{profile.role}</p>
        {/* Place réservée au soleil : CameraRig cadre la vraie scène 3D dessus */}
        <div
          className="intro-sun"
          aria-hidden="true"
          ref={(el) => {
            overlayEls.introSun = el;
          }}
        />
        <button ref={enterRef} className="enter" onClick={() => onEnter(true)} tabIndex={gone ? -1 : 0}>
          ENTRER
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M5 12h14" />
            <path d="M13 6l6 6-6 6" />
          </svg>
        </button>
        <span className="enter-sub">Avec musique et effets sonores</span>
      </div>

      <div className="intro-foot">
        <span className="intro-note">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M3 18v-6a9 9 0 0 1 18 0v6" />
            <path d="M21 19a2 2 0 0 1-2 2h-1v-6h3z" />
            <path d="M3 19a2 2 0 0 0 2 2h1v-6H3z" />
          </svg>
          Expérience sonore
        </span>
        <span className="intro-legal">
          <Link href="/mentions-legales" tabIndex={gone ? -1 : 0}>
            Mentions légales
          </Link>
          <Link href="/confidentialite" tabIndex={gone ? -1 : 0}>
            Confidentialité
          </Link>
        </span>
        <button className="mute-enter" onClick={() => onEnter(false)} tabIndex={gone ? -1 : 0}>
          Sans le son →
        </button>
      </div>
    </div>
  );
});
