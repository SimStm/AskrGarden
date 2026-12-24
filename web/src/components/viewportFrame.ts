// Size of the tree in the preview, measured from the GLB's bounding box when it loads. The lighting, the fog,
// the scene handles and the height ruler all size themselves from it.
import * as THREE from "three";

export interface TreeFrame {
  box: THREE.Box3;
  centre: THREE.Vector3;
  size: THREE.Vector3;
  /** height of the tree top above the ground (trees grow from the origin, so the ground is y = 0) */
  height: number;
  /** half of the wider ground footprint */
  crownRadius: number;
  /** radius of a sphere around the box: the shadow camera and the camera distance use it */
  sphereRadius: number;
  /** radius of the trunk at the ground */
  trunkRadius: number;
}

export function treeFrame(box: THREE.Box3, trunkRadius = 0.1): TreeFrame {
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  const sphere = box.getBoundingSphere(new THREE.Sphere());
  return {
    box: box.clone(),
    centre,
    size,
    height: Math.max(box.max.y, 0.05),
    crownRadius: Math.max(size.x, size.z) * 0.5,
    sphereRadius: Math.max(sphere.radius, 0.5),
    trunkRadius,
  };
}

/** Placeholder before the first GLB arrives, so the light, the fog and the handles start at a sensible size. */
export const DEFAULT_FRAME: TreeFrame = treeFrame(
  new THREE.Box3(new THREE.Vector3(-1.2, 0, -1.2), new THREE.Vector3(1.2, 5, 1.2)),
);
