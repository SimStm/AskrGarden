// Send a file from the computer to the working folder. Images that are not PNG are converted here first: the core
// reads PNG only (treegen/imageio.py).
import { api } from "./api";

const PNG = [0x89, 0x50, 0x4e, 0x47];

async function isPng(b: Blob): Promise<boolean> {
  const head = new Uint8Array(await b.slice(0, 4).arrayBuffer());
  return PNG.every((v, i) => head[i] === v);
}

export async function toPng(file: Blob): Promise<Blob> {
  if (await isPng(file)) return file;
  const bmp = await createImageBitmap(file);
  const canvas = document.createElement("canvas");
  canvas.width = bmp.width;
  canvas.height = bmp.height;
  canvas.getContext("2d")!.drawImage(bmp, 0, 0);
  bmp.close();
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("could not convert the image to PNG"))), "image/png"),
  );
}

export const isImage = (f: File) => f.type.startsWith("image/") || /\.(png|jpe?g|webp|bmp|gif|avif)$/i.test(f.name);
export const isMesh = (f: File) => /\.(glb|gltf|obj|fbx)$/i.test(f.name);

/** Upload a texture; returns its path relative to the project folder (what a texture slot stores). */
export async function uploadTexture(file: File | Blob, name: string, project: string | null): Promise<string> {
  const png = await toPng(file);
  const base = name.replace(/\.[^.]+$/, "") || "texture";
  return (await api.upload(png, `${base}.png`, project, "texture")).path;
}

export async function uploadFile(file: File, project: string | null, kind: "mesh" | "manifest"): Promise<string> {
  return (await api.upload(file, file.name, project, kind)).path;
}
