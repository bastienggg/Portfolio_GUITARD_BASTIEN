import type { Metadata } from "next";
import { Archivo, JetBrains_Mono, Schoolbell } from "next/font/google";
import { Analytics } from "@/components/consent/Analytics";
import { CookieBanner } from "@/components/consent/CookieBanner";
import { profile } from "@/data/profile";
import "./globals.css";

const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  axes: ["wdth"],
});

const jetbrains = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
  weight: ["400", "500", "700"],
});

const schoolbell = Schoolbell({
  variable: "--font-schoolbell",
  subsets: ["latin"],
  weight: ["400"],
});

export const metadata: Metadata = {
  metadataBase: new URL("https://bastienguitard.fr"),
  title: {
    default:
      "Bastien Guitard - Développeur & UX designer | Portfolio 3D",
    template: "%s | Bastien Guitard",
  },
  description:
    "Portfolio interactif 3D de Bastien Guitard, développeur et UX designer passionné par les expériences web immersives. Étudiant BUT MMI, spécialisé en React, Next.js, Three.js, Node.js et UX design.",
  keywords: [
    "Bastien Guitard",
    "développeur",
    "UX designer",
    "portfolio 3D",
    "React",
    "Next.js",
    "Three.js",
    "TypeScript",
    "Node.js",
    "développement web",
    "BUT MMI",
    "UX design",
    "WebGL",
    "expérience interactive",
    "système solaire 3D",
    "Polictic’s",
    "Trois Fois Rien",
  ],
  authors: [{ name: "Bastien Guitard", url: "https://bastienguitard.fr" }],
  creator: "Bastien Guitard",
  publisher: "Bastien Guitard",
  alternates: {
    canonical: "https://bastienguitard.fr",
  },
  openGraph: {
    type: "website",
    locale: "fr_FR",
    url: "https://bastienguitard.fr",
    title: "Bastien Guitard - Développeur & UX designer | Portfolio 3D",
    description:
      "Explorez mon univers de développeur et UX designer à travers un portfolio 3D interactif. Découvrez mes projets web innovants : Polictic’s, Trois Fois Rien et plus encore.",
    siteName: "Bastien Guitard - Portfolio",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "Bastien Guitard - Portfolio 3D Interactif",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Bastien Guitard - Développeur & UX designer",
    description:
      "Portfolio 3D interactif avec système solaire. Découvrez mes projets web innovants.",
    images: ["/og-image.png"],
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      "max-video-preview": -1,
      "max-image-preview": "large",
      "max-snippet": -1,
    },
  },
  verification: {
    // Ajouter Google Search Console verification code ici si disponible
    // google: 'ton-code-verification',
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // JSON-LD Schema pour SEO
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: profile.name,
    jobTitle: profile.role,
    description:
      "Développeur et UX designer, étudiant en 3ème année BUT MMI",
    url: profile.url,
    sameAs: [profile.github, profile.linkedin],
    knowsAbout: [
      "React",
      "Next.js",
      "TypeScript",
      "Node.js",
      "Three.js",
      "WebGL",
      "Développement Web",
      "UX design",
    ],
  };

  return (
    <html
      lang="fr"
      className={`${archivo.variable} ${jetbrains.variable} ${schoolbell.variable}`}
    >
      <head>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
        <link rel="manifest" href="/manifest.json" />
        <meta name="theme-color" content="#F3EFE3" />
        <meta
          name="apple-mobile-web-app-status-bar-style"
          content="black-translucent"
        />
        <meta name="msapplication-navbutton-color" content="#F3EFE3" />
        <meta name="apple-mobile-web-app-capable" content="yes" />
      </head>
      <body>
        {children}
        <CookieBanner />
        <Analytics />
      </body>
    </html>
  );
}
