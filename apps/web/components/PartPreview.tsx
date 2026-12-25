"use client";
import dynamic from "next/dynamic";

/** Loads three.js in the browser only. */
export const PartPreview = dynamic(() => import("./PartViewer"), { ssr: false });
