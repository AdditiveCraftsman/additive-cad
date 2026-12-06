# Interactive 3D Viewer Template

## When to Use

Use when the user wants to inspect a part interactively (rotate, zoom) rather than just
seeing the static PNG. The matplotlib preview is always generated first; this is the
optional upgrade.

## Critical: Do NOT use GLTFLoader

`import("three/examples/jsm/loaders/GLTFLoader.js")` **silently fails** in the artifact
sandbox. The dynamic import resolves but the loader callback never fires. Symptom: grid
and axes render, camera orbit works, **the model never appears, and no error is thrown**.

Separately, `build123d.export_gltf()` produces degenerate near-empty GLB files (~241
bytes) on some parts — a second, independent reason to avoid the GLB path.

**Use raw `THREE.BufferGeometry` with base64 indexed data.** Verified working.

## Step 1 — Python: export indexed mesh data

```python
import trimesh, fast_simplification, numpy as np, base64

def mesh_to_indexed_b64(stl_path, target_reduction=0.95, agg=10):
    mesh = trimesh.load(stl_path)

    # Drop fillet-tessellation slivers, keep only real geometry
    bodies = mesh.split(only_watertight=False)
    real = [b for b in bodies if b.volume > 1.0]
    if real:
        mesh = real[0] if len(real) == 1 else trimesh.util.concatenate(real)

    if len(mesh.faces) > 1000:
        v, f = fast_simplification.simplify(
            mesh.vertices.astype(np.float32), mesh.faces.astype(np.int32),
            target_reduction=target_reduction, agg=agg)
        mesh = trimesh.Trimesh(vertices=v, faces=f)

    verts = mesh.vertices.astype(np.float32)
    faces = mesh.faces.astype(np.uint16 if mesh.faces.max() < 65536 else np.uint32)
    return {
        "v":  base64.b64encode(verts.tobytes()).decode(),
        "f":  base64.b64encode(faces.tobytes()).decode(),
        "ft": "u16" if faces.dtype == np.uint16 else "u32",
        "nf": len(mesh.faces),
    }

parts = {
    "Emitter Mount":  mesh_to_indexed_b64("/home/claude/emitter.stl"),
    "Receiver Case":  mesh_to_indexed_b64("/home/claude/receiver.stl"),
}
for k, v in parts.items():
    print(f"{k}: {v['nf']} faces, {(len(v['v'])+len(v['f']))/1024:.0f}KB b64")
```

Keep total embedding under ~200KB base64 across all parts.

## Step 2 — React component (.jsx artifact)

Paste the `v` / `f` / `ft` values into the `MESHES` object.

```jsx
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

const MESHES = {
  "Part A": { v: "__V_B64__", f: "__F_B64__", ft: "u16" },
  // "Part B": { v: "...", f: "...", ft: "u16" },
};

function b64ToArray(b64, type) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  if (type === "f32") return new Float32Array(bytes.buffer);
  if (type === "u16") return new Uint16Array(bytes.buffer);
  return new Uint32Array(bytes.buffer);
}

export default function PartViewer() {
  const mountRef = useRef(null);
  const [active, setActive] = useState(Object.keys(MESHES)[0]);
  const [dims, setDims] = useState("");

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const w = mount.clientWidth || 600, h = 500;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x1a1a1a);
    const camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 5000);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mount.appendChild(renderer.domElement);

    scene.add(new THREE.AmbientLight(0xffffff, 0.55));
    const d1 = new THREE.DirectionalLight(0xffffff, 0.85);
    d1.position.set(60, 100, 60); scene.add(d1);
    const d2 = new THREE.DirectionalLight(0xffffff, 0.3);
    d2.position.set(-60, -30, -60); scene.add(d2);

    // Build geometry — indexed BufferGeometry, no loader
    const m = MESHES[active];
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position",
      new THREE.BufferAttribute(b64ToArray(m.v, "f32"), 3));
    geo.setIndex(new THREE.BufferAttribute(b64ToArray(m.f, m.ft), 1));
    geo.computeVertexNormals();          // REQUIRED — else renders solid black
    geo.computeBoundingBox();

    const bb = geo.boundingBox;
    const size = new THREE.Vector3(); bb.getSize(size);
    const ctr = new THREE.Vector3(); bb.getCenter(ctr);
    geo.translate(-ctr.x, -ctr.y, -ctr.z);
    setDims(`${size.x.toFixed(1)} × ${size.y.toFixed(1)} × ${size.z.toFixed(1)} mm`);

    const mesh = new THREE.Mesh(geo, new THREE.MeshPhongMaterial({
      color: 0x4aa3df, flatShading: true, shininess: 25,
      side: THREE.DoubleSide,
    }));
    scene.add(mesh);

    const grid = new THREE.GridHelper(Math.max(size.x, size.y) * 2, 20, 0x555, 0x333);
    grid.position.y = -size.y / 2; scene.add(grid);

    let rotY = 0.7, rotX = 0.45, dist = Math.max(size.x, size.y, size.z) * 2.6;
    let drag = false, px = 0, py = 0, ptd = 0;

    const el = renderer.domElement;
    const md = e => { drag = true; px = e.clientX; py = e.clientY; };
    const mu = () => { drag = false; };
    const mm = e => {
      if (!drag) return;
      rotY += (e.clientX - px) * 0.008;
      rotX = Math.max(-1.4, Math.min(1.4, rotX + (e.clientY - py) * 0.008));
      px = e.clientX; py = e.clientY;
    };
    const wh = e => { e.preventDefault();
      dist = Math.max(5, Math.min(2000, dist + e.deltaY * 0.15)); };
    const ts = e => {
      if (e.touches.length === 1) { drag = true; px = e.touches[0].clientX; py = e.touches[0].clientY; }
      if (e.touches.length === 2) ptd = Math.hypot(
        e.touches[0].clientX - e.touches[1].clientX,
        e.touches[0].clientY - e.touches[1].clientY);
    };
    const tm = e => {
      e.preventDefault();
      if (e.touches.length === 1 && drag) {
        rotY += (e.touches[0].clientX - px) * 0.008;
        rotX = Math.max(-1.4, Math.min(1.4, rotX + (e.touches[0].clientY - py) * 0.008));
        px = e.touches[0].clientX; py = e.touches[0].clientY;
      }
      if (e.touches.length === 2) {
        const d = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY);
        dist = Math.max(5, Math.min(2000, dist - (d - ptd) * 0.6)); ptd = d;
      }
    };
    const te = () => { drag = false; };

    el.addEventListener("mousedown", md); el.addEventListener("mouseup", mu);
    el.addEventListener("mouseleave", mu); el.addEventListener("mousemove", mm);
    el.addEventListener("wheel", wh, { passive: false });
    el.addEventListener("touchstart", ts);
    el.addEventListener("touchmove", tm, { passive: false });
    el.addEventListener("touchend", te);

    let raf;
    const loop = () => {
      raf = requestAnimationFrame(loop);
      camera.position.set(
        dist * Math.cos(rotX) * Math.sin(rotY),
        dist * Math.sin(rotX),
        dist * Math.cos(rotX) * Math.cos(rotY));
      camera.lookAt(0, 0, 0);
      renderer.render(scene, camera);
    };
    loop();

    return () => {
      cancelAnimationFrame(raf);
      el.removeEventListener("mousedown", md); el.removeEventListener("mouseup", mu);
      el.removeEventListener("mouseleave", mu); el.removeEventListener("mousemove", mm);
      el.removeEventListener("wheel", wh);
      el.removeEventListener("touchstart", ts); el.removeEventListener("touchmove", tm);
      el.removeEventListener("touchend", te);
      geo.dispose(); renderer.dispose();
      if (el.parentNode === mount) mount.removeChild(el);
    };
  }, [active]);

  const keys = Object.keys(MESHES);
  return (
    <div style={{ fontFamily: "system-ui, sans-serif" }}>
      <div style={{ display: "flex", gap: 6, marginBottom: 8, flexWrap: "wrap" }}>
        {keys.map(k => (
          <button key={k} onClick={() => setActive(k)}
            style={{
              padding: "6px 14px", borderRadius: 6, fontSize: 13, cursor: "pointer",
              border: "1px solid " + (k === active ? "#4aa3df" : "#444"),
              background: k === active ? "#4aa3df" : "#222",
              color: k === active ? "#fff" : "#aaa",
            }}>{k}</button>
        ))}
      </div>
      <div ref={mountRef}
        style={{ width: "100%", height: 500, borderRadius: 8,
                 overflow: "hidden", cursor: "grab", background: "#1a1a1a" }} />
      <div style={{ display: "flex", justifyContent: "space-between",
                    fontSize: 12, color: "#888", padding: "6px 4px" }}>
        <span>{dims}</span>
        <span>drag to rotate · scroll/pinch to zoom</span>
      </div>
    </div>
  );
}
```

## Gotcha checklist

- `geo.computeVertexNormals()` is **required** — omit it and the model renders solid black
- Index the geometry — 685KB flat vs 114KB indexed on the same part
- Use `u16` indices when vertex count < 65536, else `u32`
- `THREE.OrbitControls` unavailable in r128 — manual orbit only
- `THREE.CapsuleGeometry` unavailable (r142+) — use Cylinder + Sphere
- Include touch handlers or the mobile app can't rotate the model
- Effect must depend on `[active]` so switching tabs rebuilds geometry
