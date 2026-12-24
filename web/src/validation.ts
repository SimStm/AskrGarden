// Zod schemas built from the node catalog (kind, range, options): the inspector checks a value before it is sent
// to the server, and shows the message beside the field. The server still validates the whole document.
import { z } from "zod";
import { en, pt } from "zod/locales";
import type { Lang, ParamSpec } from "./types";

export function setValidationLang(lang: Lang): void {
  z.config(lang === "pt" ? pt() : en());
}

function numberSchema(spec: Pick<ParamSpec, "kind" | "min" | "max">): z.ZodNumber {
  let n = z.number();
  if (spec.kind === "int") n = n.int();
  if (spec.min !== null) n = n.min(spec.min);
  if (spec.max !== null) n = n.max(spec.max);
  return n;
}

const unit = z.number().min(0).max(1);

/** What a list holds, read from its default value (the catalog has one list kind for all of them). */
export type ListShape = "color" | "numbers" | "points" | "rects" | "profile" | "saved" | "edits" | "cutouts" | "json";
export function listShape(spec: ParamSpec): ListShape {
  const d = spec.default;
  if (!Array.isArray(d)) return "json";
  if (spec.name === "saved") return "saved";
  if (spec.name === "edits" || spec.name === "cutouts") return spec.name;
  if (spec.name === "radius_profile") return "profile";
  if (spec.name.includes("color") && d.length >= 3 && d.every((v) => typeof v === "number")) return "color";
  if (d.every((v) => typeof v === "number")) return "numbers";
  if (d.length && d.every((v) => Array.isArray(v) && v.length === 2)) return "points";
  if (d.length && d.every((v) => Array.isArray(v) && v.length === 4)) return "rects";
  return "json";
}

const cache = new Map<string, z.ZodType>();

export function schemaFor(spec: ParamSpec): z.ZodType {
  const key = `${spec.name}|${spec.kind}|${spec.min}|${spec.max}|${spec.varying}|${spec.options.join(",")}|${JSON.stringify(spec.default)}`;
  const hit = cache.get(key);
  if (hit) return hit;
  let s: z.ZodType;
  switch (spec.kind) {
    case "float":
    case "int": {
      const n = numberSchema(spec);
      const curveOf = (y: z.ZodType<number>) =>
        z
          .array(z.tuple([unit, y]))
          .min(2)
          .refine((pts) => pts.every((p, i) => i === 0 || p[0] >= pts[i - 1][0]), { error: "x: 0 → 1" });
      const domain = z.enum(["along_parent", "along_stem", "level"]);
      const more = { variance: z.number().min(0).optional(), above: z.array(curveOf(z.number())).optional(), even: z.boolean().optional() };
      s = spec.varying
        ? z.union([
            n,
            z.strictObject({ value: n, ...more }),
            z.strictObject({ value: n, curve: curveOf(z.number()), domain, ...more }), // the curve multiplies the value
            z.strictObject({ curve: curveOf(n), domain, ...more }),
          ])
        : n;
      break;
    }
    case "bool":
      s = z.boolean();
      break;
    case "enum":
      s = z.enum(spec.options as [string, ...string[]]);
      break;
    case "string":
      s = z.string().max(120);
      break;
    case "vec3":
      s = z.tuple([z.number(), z.number(), z.number()]);
      break;
    case "texture":
      s = z
        .object({
          path: z.string().min(1),
          color_space: z.enum(["srgb", "linear"]).optional(),
          channel: z.enum(["rgb", "rgba", "r", "g", "b", "a"]).optional(),
          normal_convention: z.enum(["opengl", "directx"]).optional(),
          invert: z.boolean().optional(),
        })
        .loose()
        .nullable();
      break;
    case "path":
      s = z.string().nullable();
      break;
    case "object":
      s = z.record(z.string(), z.unknown());
      break;
    case "list": {
      const shape = listShape(spec);
      if (shape === "color") s = z.array(unit).min(3).max(4);
      else if (shape === "numbers") {
        const item = spec.name === "lods" ? z.number().gt(0).max(1) : z.number().min(0);
        s = spec.name === "lods" ? z.array(item).min(1).max(8) : z.array(item);
      } else if (shape === "points") s = z.array(z.tuple([unit, unit])).min(2);
      else if (shape === "rects") s = z.array(z.tuple([unit, unit, unit, unit])).min(1);
      else if (shape === "profile") s = z.array(z.tuple([unit, z.number().min(0)]));
      else s = z.array(z.unknown());
      break;
    }
    default:
      s = z.unknown();
  }
  cache.set(key, s);
  return s;
}

/** The first problem of a value, as a short message, or null when it is fine. */
export function problemOf(spec: ParamSpec, value: unknown): string | null {
  const r = schemaFor(spec).safeParse(value);
  if (r.success) return null;
  const issue = r.error.issues[0];
  const where = issue.path.length ? `${issue.path.join(".")}: ` : "";
  return where + issue.message;
}
