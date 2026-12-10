// Run with node evals/check_viewer.cjs <directory containing the test's node_modules>.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');
const workspace = path.resolve(process.argv[2]);
const packages = createRequire(path.join(workspace, 'package.json'));
const { chromium } = packages('playwright-core');
const esbuild = packages('esbuild');

function box(x, y, z) {
  const vertices = new Float32Array([0,0,0, x,0,0, x,y,0, 0,y,0, 0,0,z, x,0,z, x,y,z, 0,y,z]);
  const faces = new Uint16Array([0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7]);
  return { v: Buffer.from(vertices.buffer).toString('base64'), f: Buffer.from(faces.buffer).toString('base64'), ft: 'u16' };
}

async function run() {
  const guide = fs.readFileSync(path.join(__dirname, '../additive-cad/references/viewer_template.md'), 'utf8').replace(/\r\n/g, '\n');
  const component = guide.split('```jsx\n')[1].split('\n```')[0];
  const data = { Plate: box(12, 20, 4), Tower: box(7, 9, 29) };
  const jsx = component.replace(/const MESHES = \{[\s\S]*?\n\};/, 'const MESHES = ' + JSON.stringify(data) + ';');
  const app = jsx + "\nimport { createRoot } from 'react-dom/client'; createRoot(document.getElementById('root')).render(<PartViewer/>);";
  const bundle = await esbuild.build({ stdin: { contents: app, resolveDir: workspace, loader: 'jsx' },
    jsx: 'automatic', bundle: true, write: false, define: { 'process.env.NODE_ENV': '"production"' } });
  const browser = await chromium.launch({channel: 'msedge', headless: true, args: ['--enable-unsafe-swiftshader']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.setContent('<div id="root"></div>');
    await page.addScriptTag({content: bundle.outputFiles[0].text});
    await page.getByText('12.0 × 20.0 × 4.0 mm').waitFor();
    const canvas = page.locator('canvas');
    const shot = await canvas.screenshot();
    const blue = await page.evaluate(async b64 => {
      const img = new Image();
      img.src = 'data:image/png;base64,' + b64;
      await img.decode();
      const c = document.createElement('canvas');
      c.width = img.width; c.height = img.height;
      const ctx = c.getContext('2d');
      ctx.drawImage(img, 0, 0);
      const pixels = ctx.getImageData(0, 0, c.width, c.height).data;
      let count = 0;
      for (let i = 0; i < pixels.length; i += 4)
        if (pixels[i+2] > pixels[i]+30 && pixels[i+1] > pixels[i]+15) count++;
      return count;
    }, shot.toString('base64'));
    assert(blue > 100, 'model did not render above the neutral grid');
    await canvas.hover({position:{x:200,y:200}});
    await page.mouse.down();
    await page.mouse.move(300, 225, {steps:8});
    await page.mouse.up();
    assert(!shot.equals(await canvas.screenshot()), 'orbit did not change the rendered image');
    await page.getByRole('button', {name:'Tower'}).click();
    await page.getByText('7.0 × 9.0 × 29.0 mm').waitFor();
    assert.deepEqual(errors, []);
    console.log('PASS: rendered mesh pixels=' + blue + ', orbit changed image, part switching and dimensions passed.');
  } finally { await browser.close(); }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
