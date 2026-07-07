import type { Metadata } from "next";

import "./match.css";

export const metadata: Metadata = {
  title: "JobMatchAgent / Match",
  description: "Prototype-aligned match frontend"
};

export default function MatchLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return children;
}
